"""Score candidate wallets against the assignment criteria (one‑sided, volume, consistency)."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from dataclasses import dataclass

import httpx
from config import SOL_MINT, TARGET_WALLET, HELIUS_API_KEY_FIND_WALLET
from fetcher import fetch_all_swap_transactions, CACHE_DIR
from analyzer import analyze_transactions
from models import ParsedSwap, SwapDirection


def _cache_file_for_wallet(wallet: str) -> Path:
    """Unique cache path per wallet (avoids collision when addresses differ only by case on macOS)."""
    key = hashlib.sha256(wallet.encode()).hexdigest()[:20]
    return CACHE_DIR / f"find_wallet_{key}.json"


def _load_cached_transactions(wallet: str) -> tuple[Path, list[dict]] | None:
    """Load from cache if present. Tries new path first, then legacy path (find_wallet_<first12>.json). Returns (cache_file, list) or None."""
    cache_file = _cache_file_for_wallet(wallet)
    if cache_file.exists():
        try:
            with open(cache_file) as f:
                data = json.load(f)
            if data:
                return cache_file, data
        except (json.JSONDecodeError, OSError):
            pass
    # Legacy path (avoids re-fetch after we changed to hash-based names)
    legacy = CACHE_DIR / f"find_wallet_{wallet[:12].replace('/', '_')}.json"
    if legacy.exists():
        try:
            with open(legacy) as f:
                data = json.load(f)
            if data:
                return legacy, data
        except (json.JSONDecodeError, OSError):
            pass
    return None


# ---------------------------------------------------------------------------
# Candidate wallets to evaluate
# Add addresses that trade SOL/USDC on Raydium, Orca, etc.
# Get more from: Raydium leaderboard, DexScreener "Top traders", Birdeye
# ---------------------------------------------------------------------------
CANDIDATE_WALLETS: list[str] = [
    "MfDuWeqSHEqTFVYZ7LoexgAK9dxk7cy4DFJWjWMGVWa",
    "GRV6aYozLxNaH1Yj6T2h2qfEog9ctssas6brwCcbuSK5",
    "CreQJ2t94QK5dsxUZGXfPJ8Nx7wA9LHr5chxjSMkbNft",
    "3nMNd89AxwHUa1AFvQGqohRkxFEQsTsgiEyEyqXFHyyH",
     "BMnT51N4iSNhWU5PyFFgWwFvN1jgaiiDr9ZHgnkm3iLJ",
     "4swoALYuvetDK6N3ak1Knc1bMLbm7nzkxCW1nqjPWGRV",
     "avg1twbiWyaGiaw8o7gF9uYho5CvBRSwt6xJZuEZuME",
    "93U65rT9tdPCwzpXVp4o6FUax7w4nmxtat44nmZtqV3x",
    "AHBoJBkSZwipA8wf31WgyGM9H8k8GzYAb9Mqih4mEPbB",
     "J8hVkBNKobntWqLspa3yhXEkvb8vZ9S9NiHgirN9yvV3",
    "ggEzRKFZz4V7wU6mizcUrMqHNB5ptQsLT7sxRkyoe4e",
    "YubQzu18FDqJRyNfG8JqHmsdbxhnoQqcKUHBdUkN6tP",
    "RustUSBDaDcRRbT8JRmJ8GpomiXiMdgt3iYwbA59xvB",
    "GHigB15jr7wZ8GitjD4Hf5naqyUJfMbKa1n1PmSiBhUc",
    "FXUp75vGn16urTBv3WUAqGccHyECwpRsedovaCVkR9cb",
]


# USDC mint (Solana mainnet) — we only care about SOL/USDC, not SOL/USDT
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


# ---------------------------------------------------------------------------
# SOL/USDC only filter
# ---------------------------------------------------------------------------
def is_sol_usdc_swap(swap: ParsedSwap) -> bool:
    """True if this swap is exactly SOL vs USDC (no USDT or other pairs)."""
    mints = {swap.token_in_mint, swap.token_out_mint}
    return mints == {SOL_MINT, USDC_MINT}


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
@dataclass
class WalletScore:
    wallet: str
    total_swaps: int
    sol_usdc_swaps: int
    buy_count: int
    sell_count: int
    buy_pct: float
    sell_pct: float
    one_sided_score: float   # 0 = 50/50, higher = more one-sided (max 50)
    volume_usd: float
    volume_score: float     # log-scale
    trades_per_day: float
    consistency_score: float
    primary_dex: str
    combined_score: float


def score_swaps(wallet: str, swaps: list[ParsedSwap], primary_dex: str) -> WalletScore | None:
    """Score a wallet from its parsed swaps. Returns None if too few SOL/USDC trades."""
    sol_usdc = [s for s in swaps if is_sol_usdc_swap(s)]
    if len(sol_usdc) < 10:
        return None

    total = len(sol_usdc)
    buy_count = sum(1 for s in sol_usdc if s.direction == SwapDirection.BUY)
    sell_count = sum(1 for s in sol_usdc if s.direction == SwapDirection.SELL)
    buy_pct = (buy_count / total * 100) if total else 0
    sell_pct = (sell_count / total * 100) if total else 0

    # One-sided: how far from 50/50? max(buy_pct, sell_pct) - 50 → 0 to 50
    one_sided_score = max(buy_pct, sell_pct) - 50.0

    # Volume: USDC side only (SOL/USDC pair)
    volume_usd = 0.0
    for s in sol_usdc:
        if s.token_in_mint == USDC_MINT:
            volume_usd += float(s.token_in_amount)
        if s.token_out_mint == USDC_MINT:
            volume_usd += float(s.token_out_amount)
    volume_score = math.log1p(volume_usd)  # log scale so we don't overweight one whale

    # Consistency: trades per day over the sample
    if len(swaps) >= 2:
        span_seconds = swaps[0].timestamp - swaps[-1].timestamp
        span_days = max(span_seconds / 86400, 0.01)
        trades_per_day = total / span_days
    else:
        span_days = 0.01
        trades_per_day = 0
    consistency_score = min(trades_per_day / 10, 100)  # cap, 10+ trades/day = full score

    # Combined: weight one-sided most, then volume, then consistency
    combined = (
        one_sided_score * 2.0 +   # primary requirement
        volume_score * 0.5 +
        consistency_score * 0.1
    )

    return WalletScore(
        wallet=wallet,
        total_swaps=len(swaps),
        sol_usdc_swaps=total,
        buy_count=buy_count,
        sell_count=sell_count,
        buy_pct=round(buy_pct, 1),
        sell_pct=round(sell_pct, 1),
        one_sided_score=round(one_sided_score, 1),
        volume_usd=round(volume_usd, 2),
        volume_score=round(volume_score, 1),
        trades_per_day=round(trades_per_day, 1),
        consistency_score=round(consistency_score, 1),
        primary_dex=primary_dex,
        combined_score=round(combined, 2),
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Find a wallet that fits: one-sided, volume, consistency")
    parser.add_argument("--pages", type=int, default=25, help="Max API pages per wallet (sample size)")
    parser.add_argument("--no-fetch", action="store_true", help="Skip fetch; use per-wallet cache if present")
    parser.add_argument("--delay", type=float, default=0.6, help="Seconds between API calls (default 0.6 = ~1.7/s to avoid 429)")
    args = parser.parse_args()

    candidates = [w.strip() for w in CANDIDATE_WALLETS if w.strip()]
    if not candidates:
        print("Add wallet addresses to CANDIDATE_WALLETS in find_wallet.py")
        print("Get them from Raydium leaderboard, DexScreener top traders, or Birdeye.")
        return

    print("=" * 60)
    print("  WALLET DISCOVERY — Assignment criteria")
    print("  Requirements: one-sided (buy or sell dominant), volume, consistency")
    if HELIUS_API_KEY_FIND_WALLET:
        print("  Using HELIUS_API_KEY_FIND_WALLET for API calls")
    print("=" * 60)

    results: list[WalletScore] = []

    for i, wallet in enumerate(candidates):
        short = wallet[:8] + "..." + wallet[-4:]
        print(f"\n--- Candidate {i + 1}/{len(candidates)}: {short} ---")

        cache_file = _cache_file_for_wallet(wallet)

        if args.no_fetch:
            cached = _load_cached_transactions(wallet)
            if not cached:
                print(f"  No cache for {short}; run without --no-fetch first.")
                continue
            _path, transactions = cached
            print(f"  Loaded {len(transactions)} from cache")
        else:
            # Use cached data if we already have it (so we don't re-fetch after a crash or 400 skip)
            cached = _load_cached_transactions(wallet)
            if cached:
                _path, transactions = cached
                print(f"  Using cached data ({len(transactions)} tx); skipping fetch")
                cache_file = _cache_file_for_wallet(wallet)
                if _path != cache_file:
                    # Migrate to new path so next time we use the unique file
                    try:
                        cache_file.parent.mkdir(parents=True, exist_ok=True)
                        with open(cache_file, "w") as f:
                            json.dump(transactions, f)
                    except OSError:
                        pass
            else:
                transactions = None

            if not transactions:
                api_key = HELIUS_API_KEY_FIND_WALLET or None  # use alternate key for find_wallet if set
                try:
                    transactions = fetch_all_swap_transactions(
                        wallet=wallet,
                        max_pages=args.pages,
                        cache_file=cache_file,
                        delay=args.delay,
                        resume=False,
                        api_key=api_key,
                    )
                except httpx.HTTPStatusError as e:
                    if e.response.status_code in (400, 404):
                        print(f"  Invalid address or no data ({e.response.status_code}); skipping.")
                    else:
                        print(f"  API error {e.response.status_code}; skipping.")
                    continue
            if not transactions:
                print(f"  No transactions for {short}; skipping.")
                continue

        try:
            swaps, report = analyze_transactions(transactions, wallet=wallet)
        except ValueError as e:
            print(f"  Analysis failed: {e}")
            continue

        score = score_swaps(wallet, swaps, report.primary_dex)
        if score is None:
            print(f"  Too few SOL/USDC swaps (need >=10); skipping.")
            continue

        results.append(score)
        print(f"  SOL/USDC swaps: {score.sol_usdc_swaps} | BUY: {score.buy_pct}% | SELL: {score.sell_pct}%")
        print(f"  One-sided score: {score.one_sided_score} | Volume (USD proxy): ${score.volume_usd:,.0f} | Trades/day: {score.trades_per_day}")

    if not results:
        print("\nNo wallet met the minimum (>=10 SOL/USDC swaps). Add more candidates or increase --pages.")
        return

    # Sort by combined score (one-sided + volume + consistency)
    results.sort(key=lambda s: s.combined_score, reverse=True)
    best = results[0]

    # Write report with all candidates' scores
    report_path = Path("wallet_selection_report.md")
    report_lines = [
        "# Wallet Discovery — All Candidates by Score",
        "",
        f"**Generated:** {__import__('datetime').datetime.now().isoformat()}",
        f"**Candidates evaluated:** {len(results)} (of {len(candidates)} total; others skipped for no data or <10 SOL/USDC swaps)",
        "",
        "---",
        "",
        "## Recommended wallet (highest combined score)",
        "",
        f"- **Address:** `{best.wallet}`",
        f"- **Primary DEX:** {best.primary_dex}",
        f"- **SOL/USDC trades:** {best.sol_usdc_swaps} (of {best.total_swaps} total)",
        f"- **Direction:** BUY {best.buy_pct}% | SELL {best.sell_pct}% → **{'Buy-dominant' if best.buy_pct > best.sell_pct else 'Sell-dominant'}**",
        f"- **Volume (USD proxy):** ${best.volume_usd:,.2f}",
        f"- **Trades/day:** {best.trades_per_day}",
        f"- **Combined score:** {best.combined_score}",
        "",
        "---",
        "",
        "## All candidates (by combined score)",
        "",
        "| Rank | Address | Primary DEX | SOL/USDC | BUY% | SELL% | One-sided | Volume (USD) | Trades/day | Combined |",
        "|------|---------|-------------|----------|------|-------|-----------|--------------|------------|----------|",
    ]
    for rank, r in enumerate(results, 1):
        short = r.wallet[:12] + "..." + r.wallet[-4:]
        report_lines.append(
            f"| {rank} | `{short}` | {r.primary_dex} | {r.sol_usdc_swaps} | {r.buy_pct} | {r.sell_pct} | {r.one_sided_score} | ${r.volume_usd:,.0f} | {r.trades_per_day} | **{r.combined_score}** |"
        )
    report_lines.extend([
        "",
        "---",
        "",
        "### Score components",
        "",
        "- **One-sided:** max(buy%, sell%) − 50 (0 = 50/50, higher = more one-sided).",
        "- **Volume (USD):** Sum of USDC amounts in SOL/USDC swaps (proxy for volume).",
        "- **Trades/day:** SOL/USDC trades per day over the sample period.",
        "- **Combined:** `one_sided × 2 + log1p(volume) × 0.5 + min(trades_per_day/10, 100) × 0.1`.",
        "",
    ])
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"\n[find_wallet] Report with all scores saved to {report_path}")

    print("\n" + "=" * 60)
    print("  RECOMMENDED WALLET (best fit for assignment)")
    print("=" * 60)
    print(f"  Address: {best.wallet}")
    print(f"  Primary DEX: {best.primary_dex}")
    print(f"  SOL/USDC trades: {best.sol_usdc_swaps} (of {best.total_swaps} total)")
    print(f"  Direction: BUY {best.buy_pct}% | SELL {best.sell_pct}%  ->  {'Buy-dominant' if best.buy_pct > best.sell_pct else 'Sell-dominant'}")
    print(f"  Volume (sample): ${best.volume_usd:,.2f}  |  Trades/day: {best.trades_per_day}")
    print(f"  Combined score: {best.combined_score}")
    print()
    print("  To use this wallet for the full report:")
    print(f"    1. Set TARGET_WALLET in config.py to: {best.wallet}")
    print("    2. Run: python main.py --fetch --days 7  (or more)")
    print("    3. Report will satisfy: one-sided, volume, consistency")
    print()

    if len(results) > 1:
        print("  All candidates (by score):")
        for r in results:
            side = "buy-dominant" if r.buy_pct > r.sell_pct else "sell-dominant"
            print(f"    {r.wallet[:12]}...  {r.buy_pct}% buy / {r.sell_pct}% sell ({side})  one_sided={r.one_sided_score}  vol=${r.volume_usd:,.0f}  trades/day={r.trades_per_day}  score={r.combined_score}")


if __name__ == "__main__":
    main()
