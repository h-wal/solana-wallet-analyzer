"""CLI entrypoint that fetches transactions, runs analysis, and writes report.md."""

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

from config import TARGET_WALLET
from fetcher import (
    fetch_all_swap_transactions,
    load_cached_transactions,
    load_find_wallet_cache,
    DEFAULT_CACHE_FILE,
)
from analyzer import analyze_transactions
from models import WalletReport, ParsedSwap


def _decimal_to_float(obj):
    """Convert Decimals to float for JSON serialization."""
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _decimal_to_float(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_decimal_to_float(v) for v in obj]
    return obj


def report_to_dict(report: WalletReport) -> dict:
    """Serialize WalletReport to a JSON-serializable dict."""
    ep = report.execution_pattern
    pnl = report.sample_pnl
    cb = report.cost_basis_pnl

    data = {
        "wallet_address": report.wallet_address,
        "analysis_timestamp": report.analysis_timestamp,
        "total_transactions_analyzed": report.total_transactions_analyzed,
        "time_span_seconds": report.time_span_seconds,
        "estimated_trades_per_minute": report.estimated_trades_per_minute,
        "primary_dex": report.primary_dex,
        "dex_distribution": [
            {"dex": d.dex, "trade_count": d.trade_count, "percentage": d.percentage}
            for d in report.dex_distribution
        ],
        "routing": {
            "system": report.routing_system,
            "direct_dex_count": ep.direct_dex_count,
            "direct_dex_pct": ep.direct_dex_pct,
            "aggregator_count": ep.uses_aggregator_count,
            "aggregator_pct": ep.uses_aggregator_pct,
        },
        "execution": {
            "jito_bundle_count": ep.jito_bundle_count,
            "jito_bundle_pct": ep.jito_bundle_pct,
            "priority_fee_count": ep.priority_fee_count,
            "priority_fee_pct": ep.priority_fee_pct,
            "custom_bot_count": ep.custom_bot_program_count,
            "custom_bot_pct": ep.custom_bot_program_pct,
            "avg_fee_lamports": ep.avg_fee_lamports,
        },
        "sample_pnl": {
            "sample_size": pnl.sample_size,
            "sample_period_seconds": pnl.sample_period_seconds,
            "stablecoins_spent": float(pnl.stablecoins_spent),
            "stablecoins_received": float(pnl.stablecoins_received),
            "net_stablecoin_flow": float(pnl.net_stablecoin_flow),
            "sol_net_change": float(pnl.sol_net_change),
            "unique_tokens_traded": pnl.unique_tokens_traded,
            "total_volume_usd": float(pnl.total_volume_usd),
            "avg_trade_size_usd": float(pnl.avg_trade_size_usd),
        },
        "cost_basis_pnl": None,
    }
    if cb:
        data["cost_basis_pnl"] = {
            "realized_pnl_usd": float(cb.realized_pnl_usd),
            "unrealized_pnl_usd": float(cb.unrealized_pnl_usd),
            "total_pnl_usd": float(cb.total_pnl_usd),
            "total_volume_usd": float(cb.total_volume_usd),
            "winning_trades": cb.winning_trades,
            "losing_trades": cb.losing_trades,
            "breakeven_trades": cb.breakeven_trades,
            "trades_with_pnl": cb.trades_with_pnl,
            "open_positions": [
                {"mint": p.mint, "amount": float(p.amount), "cost_basis_usd": float(p.cost_basis_usd)}
                for p in cb.open_positions
            ],
            "methodology_note": cb.methodology_note,
        }
    return data


def generate_report(report: WalletReport, swaps: list[ParsedSwap], output_path: Path = Path("report.md")) -> str:
    """
    Generate report.md with PnL analysis and explicit calculations (formulas + values).
    """
    pnl = report.sample_pnl
    cb = report.cost_basis_pnl
    ep = report.execution_pattern

    # Flow method calculations
    received = float(pnl.stablecoins_received)
    spent = float(pnl.stablecoins_spent)
    net_flow = float(pnl.net_stablecoin_flow)
    sol_change = float(pnl.sol_net_change)

    md = f"""# PnL Analysis Report
## Wallet: `{report.wallet_address}`

**Transactions:** {report.total_transactions_analyzed:,}  
**Sample period:** {report.time_span_seconds:,} s ({report.time_span_seconds / 86400:.1f} days)  
**Primary DEX:** {report.primary_dex}

---

## 1. Execution & Infrastructure (Assignment Requirements)

### Bundling (Jito)
```
Jito bundle usage = {ep.jito_bundle_count:,} / {ep.total_transactions:,} = {ep.jito_bundle_pct:.2f}%
```

### How transactions are sent (priority fees)
```
Priority fee usage = {ep.priority_fee_count:,} / {ep.total_transactions:,} = {ep.priority_fee_pct:.2f}%
Avg base fee (lamports) = {ep.avg_fee_lamports:,.2f}
```

### Routing / Aggregator
```
Jupiter-routed swaps = {ep.uses_aggregator_count:,} / {ep.total_transactions:,} = {ep.uses_aggregator_pct:.2f}%
Direct-to-DEX swaps  = {ep.direct_dex_count:,} / {ep.total_transactions:,} = {ep.direct_dex_pct:.2f}%
```

### Custom bot / infrastructure signal
```
Custom bot program flagged = {ep.custom_bot_program_count:,} / {ep.total_transactions:,} = {ep.custom_bot_program_pct:.2f}%
```

---

## 2. Flow Method (Net Stablecoin)

### Formula
```
Net Stablecoin Flow = Stablecoins Received − Stablecoins Spent
```

### Calculation
```
Stablecoins Received  = {received:,.2f}
Stablecoins Spent     = {spent:,.2f}
─────────────────────────────────────
Net Stablecoin Flow   = {received:,.2f} − {spent:,.2f} = {net_flow:,.2f}
```

### SOL Net Change
```
SOL Net Change = {sol_change:,.4f} SOL
```

---

## 3. Cost-Basis PnL (Audit-Grade)

### Method
- **Average-cost:** On each BUY, add to position: `cost_basis += usd_spent`
- **On SELL:** `realized_pnl += proceeds_usd − cost_for_sold`
- `cost_for_sold = amount_sold × (cost_basis_total / amount_held)`
- **Unrealized:** For each open position: `amount × last_price − cost_basis`

### Results
"""

    if cb:
        md += f"""| Metric | Value |
|--------|-------|
| Realized PnL | ${cb.realized_pnl_usd:,.2f} |
| Unrealized PnL | ${cb.unrealized_pnl_usd:,.2f} |
| **Total PnL** | ${cb.total_pnl_usd:,.2f} |
| Total Volume (USD) | ${cb.total_volume_usd:,.2f} |
| Winning Trades | {cb.winning_trades} |
| Losing Trades | {cb.losing_trades} |
| Breakeven Trades | {cb.breakeven_trades} |

### Calculation
```
Total PnL = Realized + Unrealized
          = {float(cb.realized_pnl_usd):,.2f} + {float(cb.unrealized_pnl_usd):,.2f}
          = {float(cb.total_pnl_usd):,.2f}
```

"""

    md += f"""---

## 4. Flow Summary (Reference)

| Metric | Value |
|--------|-------|
| Stablecoins Spent | ${pnl.stablecoins_spent:,.2f} |
| Stablecoins Received | ${pnl.stablecoins_received:,.2f} |
| Net Stablecoin Flow | ${pnl.net_stablecoin_flow:,.2f} |
| SOL Net Change | {pnl.sol_net_change:,.4f} SOL |
| Unique Tokens | {pnl.unique_tokens_traded} |
| Total Volume (flow) | ${pnl.total_volume_usd:,.2f} |
"""

    if cb and cb.open_positions:
        md += """
### Open Positions (at period end)
| Mint | Amount | Cost Basis (USD) |
|------|--------|------------------|
"""
        for p in cb.open_positions:
            md += f"| {p.mint[:16]}... | {float(p.amount):,.6f} | {float(p.cost_basis_usd):,.2f} |\n"
        md += "\n"

    md += f"""
---

## 5. Methodology

{cb.methodology_note if cb else ""}

---

## 6. Transaction Sample (Most Recent 50 Swaps)

| Signature | Timestamp | Direction | In (amount symbol) | Out (amount symbol) | DEX | Agg | Jito | PF | Bot |
|----------|-----------|-----------|---------------------|----------------------|-----|-----|------|----|-----|
"""

    # Show the most recent 50 swaps (by timestamp)
    recent_swaps = sorted(swaps, key=lambda s: s.timestamp, reverse=True)[:50]
    for s in recent_swaps:
        sig = s.signature[:8] + "..."
        direction = s.direction.value if hasattr(s.direction, "value") else str(s.direction)
        agg_flag = "Y" if s.uses_aggregator else "N"
        jito_flag = "Y" if s.uses_jito else "N"
        pf_flag = "Y" if s.priority_fee_used else "N"
        bot_flag = "Y" if s.has_custom_bot_program else "N"
        md += (
            f"| {sig} | {s.timestamp} | {direction} | "
            f"{float(s.token_in_amount):,.4f} {s.token_in_symbol} | "
            f"{float(s.token_out_amount):,.4f} {s.token_out_symbol} | "
            f"{s.dex_protocol.value} | "
            f"{agg_flag} | {jito_flag} | {pf_flag} | {bot_flag} |\n"
        )

    output_path.write_text(md, encoding="utf-8")
    print(f"\n[main] Report saved to {output_path}")
    return md


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Solana Wallet Analyzer")
    parser.add_argument("--fetch", action="store_true", help="Fetch fresh data from Helius")
    parser.add_argument("--pages", type=int, default=50, help="Max pages to fetch (used when --days is not set)")
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        metavar="N",
        help="Fetch all swaps from the last N days (overrides --pages; may take hours for 30+ days)",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Use faster fetch (shorter delay between API calls; requires higher Helius plan to avoid 429)",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Ignore existing cache and fetch from scratch (only applies with --fetch --days)",
    )
    parser.add_argument(
        "--wallet",
        type=str,
        default=None,
        metavar="ADDRESS",
        help="Analyze this wallet (uses find_wallet cache if present; overrides TARGET_WALLET)",
    )
    args = parser.parse_args()

    wallet = args.wallet or TARGET_WALLET

    print("=" * 60)
    print("  SOLANA WALLET ANALYZER — Question 1 Pipeline")
    print(f"  Target: {wallet}")
    print("=" * 60)

    # Step 1: Load data
    if args.fetch or not DEFAULT_CACHE_FILE.exists():
        print("\n[Step 1] Fetching transactions from Helius API...")
        # Faster fetch: 0.05s ≈ 20 req/s (Business), default from config ≈ 10 req/s (Developer)
        fetch_delay = 0.05 if args.fast else None
        if args.days is not None:
            # Time-based fetch: last N days. Use high page limit so we stop on time cutoff.
            max_age_seconds = args.days * 86400
            # ~256 tx/min → 30 days ≈ 11M tx → ~110k pages; 150k pages is safe for 30+ days
            max_pages = max(150_000, args.days * 4000)
            print(f"  Mode: last {args.days} days (max {max_pages:,} pages, ~{args.days * 24 * 60 * 256 / 100:,.0f} API calls possible)")
            transactions = fetch_all_swap_transactions(
                wallet=wallet,
                max_pages=max_pages,
                max_age_seconds=max_age_seconds,
                delay=fetch_delay,
                resume=not args.no_resume,
            )
        else:
            transactions = fetch_all_swap_transactions(
                wallet=wallet,
                max_pages=args.pages,
                delay=fetch_delay,
            )
    else:
        print("\n[Step 1] Loading cached transactions...")
        # Prefer find_wallet cache when --wallet is specified
        if args.wallet:
            transactions = load_find_wallet_cache(wallet)
            if transactions:
                print(f"[fetcher] Loaded {len(transactions):,} from find_wallet cache for {wallet[:12]}...")
        if not transactions:
            transactions = load_cached_transactions(DEFAULT_CACHE_FILE, wallet)

    if not transactions:
        print("ERROR: No transaction data available.")
        sys.exit(1)

    print(f"  Loaded {len(transactions):,} transactions")

    # Step 2: Analyze
    print("\n[Step 2] Running analysis...")
    swaps, report = analyze_transactions(transactions, wallet=wallet)

    # Step 3: Generate report
    print("\n[Step 3] Generating report...")
    generate_report(report, swaps)

    print(f"\n{'=' * 60}")
    print("  DONE — See report.md for full analysis")
    print("=" * 60)


if __name__ == "__main__":
    main()
