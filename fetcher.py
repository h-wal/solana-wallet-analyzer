"""HTTP/Helius fetch helpers and local transaction cache management."""

import json
import time
import os
from pathlib import Path
from typing import Optional

import httpx

from config import (
    HELIUS_API_KEY,
    HELIUS_BASE_URL,
    TARGET_WALLET,
    HELIUS_FETCH_DELAY,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CACHE_DIR = Path("cache")
DEFAULT_CACHE_FILE = CACHE_DIR / "transactions.json"
HELIUS_PAGE_LIMIT = 100      # Helius caps at 100 per request
RATE_LIMIT_DELAY = 0.2       # seconds between API calls (respectful rate limiting)
CHECKPOINT_EVERY_PAGES = 500  # save progress every N pages so stop/restart doesn't lose data
RATE_LIMIT_RETRY_WAIT = 15   # seconds to wait when 429 received, then retry
RATE_LIMIT_MAX_RETRIES = 3   # max retries per request when 429


# ---------------------------------------------------------------------------
# Single Page Fetch
# ---------------------------------------------------------------------------
def fetch_wallet_transactions(
    wallet: str = TARGET_WALLET,
    tx_type: str = "SWAP",
    limit: int = 100,
    before: Optional[str] = None,
    api_key: Optional[str] = None,
) -> list[dict]:
    """
    Fetch one page of parsed transactions from Helius Enhanced API.

    WHY Helius Enhanced API:
        Returns pre-parsed swap data including source DEX label,
        token amounts, and instruction breakdown. This eliminates
        the need to manually decode Solana instruction bytes.

    Args:
        wallet:  Solana wallet address (base58)
        tx_type: Transaction type filter (SWAP, TRANSFER, etc.)
        limit:   Results per page (max 100)
        before:  Cursor — signature of last tx from previous page
        api_key: Override Helius API key (e.g. for find_wallet). If None, uses config.HELIUS_API_KEY.

    Returns:
        List of transaction dicts in Helius Enhanced format
    """
    url = f"{HELIUS_BASE_URL}/addresses/{wallet}/transactions"
    key = api_key if api_key else HELIUS_API_KEY
    params = {
        "api-key": key,
        "type": tx_type,
        "limit": min(limit, HELIUS_PAGE_LIMIT),
    }
    if before:
        params["before"] = before

    for attempt in range(RATE_LIMIT_MAX_RETRIES + 1):
        response = httpx.get(url, params=params, timeout=30)
        if response.status_code == 429:
            if attempt < RATE_LIMIT_MAX_RETRIES:
                wait = RATE_LIMIT_RETRY_WAIT * (attempt + 1)
                print(f"[fetcher] 429 rate limit — waiting {wait}s before retry ({attempt + 1}/{RATE_LIMIT_MAX_RETRIES})")
                time.sleep(wait)
            else:
                response.raise_for_status()
        else:
            response.raise_for_status()
            return response.json()
    return response.json()  # unreachable but keeps type checker happy


# ---------------------------------------------------------------------------
# Paginated Fetch with Time Cutoff
# ---------------------------------------------------------------------------
def fetch_all_swap_transactions(
    wallet: str = TARGET_WALLET,
    max_pages: int = 50,
    max_age_seconds: Optional[int] = None,
    cache_file: Optional[Path] = DEFAULT_CACHE_FILE,
    delay: Optional[float] = None,
    resume: bool = True,
    api_key: Optional[str] = None,
) -> list[dict]:
    """
    Fetch ALL swap transactions using cursor-based pagination.

    WHY pagination:
        Helius caps at 100 per request. Active wallets need multiple
        pages. We use the 'before' parameter as a cursor — each page
        starts from the last signature of the previous page.

    WHY time cutoff:
        This wallet executes ~256 trades/minute. Without a cutoff,
        fetching 30 days would require ~110,000 API calls. The cutoff
        stops pagination once we reach transactions older than the
        specified age.

    Args:
        wallet:           Solana wallet address
        max_pages:        Safety limit to prevent infinite loops
        max_age_seconds:  Stop when reaching txs older than this (None = no limit)
        cache_file:       Path to save results (None = don't save)
        delay:            Seconds between API calls (default: config.HELIUS_FETCH_DELAY). Lower = faster; watch for 429.
        resume:           If True, when doing time-based fetch and cache exists, continue from oldest cached tx.
        api_key:          Override Helius API key (e.g. HELIUS_API_KEY_FIND_WALLET). If None, uses config.HELIUS_API_KEY.

    Returns:
        Complete list of swap transaction dicts
    """
    all_transactions: list[dict] = []
    last_signature: Optional[str] = None
    cutoff_timestamp = int(time.time()) - max_age_seconds if max_age_seconds else 0
    rate_delay = delay if delay is not None else HELIUS_FETCH_DELAY

    start_page = 0
    if resume and max_age_seconds and cache_file and cache_file.exists():
        try:
            with open(cache_file) as f:
                existing = json.load(f)
            if existing:
                oldest_ts = existing[-1].get("timestamp", 0)
                if oldest_ts >= cutoff_timestamp:
                    all_transactions = existing
                    last_signature = existing[-1]["signature"]
                    start_page = len(existing) // HELIUS_PAGE_LIMIT
                    print(f"[fetcher] Resuming from cache: {len(existing):,} tx already; fetching older")
        except (json.JSONDecodeError, KeyError, IndexError):
            pass

    for page in range(start_page, max_pages):
        print(f"[fetcher] Page {page + 1} | fetched: {len(all_transactions)}")

        batch = fetch_wallet_transactions(
            wallet=wallet,
            before=last_signature,
            api_key=api_key,
        )

        # Empty response = no more transactions
        if not batch:
            print(f"[fetcher] No more data. Total: {len(all_transactions)}")
            break

        all_transactions.extend(batch)
        last_signature = batch[-1]["signature"]

        # Time-based cutoff: stop if oldest tx in batch is past our window
        if max_age_seconds:
            oldest_in_batch = batch[-1].get("timestamp", 0)
            if oldest_in_batch < cutoff_timestamp:
                # Trim transactions outside the time window
                all_transactions = [
                    tx for tx in all_transactions
                    if tx.get("timestamp", 0) >= cutoff_timestamp
                ]
                print(f"[fetcher] Time cutoff reached. Total: {len(all_transactions)}")
                break

        # Rate limiting — be respectful to the API
        time.sleep(rate_delay)

        # Checkpoint: save progress so stopping (e.g. to change delay) doesn't lose data
        if cache_file and (page + 1) % CHECKPOINT_EVERY_PAGES == 0:
            save_transactions(all_transactions, cache_file, quiet=True)
            print(f"[fetcher] Checkpoint: {len(all_transactions):,} tx saved")

    # Cache to disk
    if cache_file:
        save_transactions(all_transactions, cache_file)

    return all_transactions


# ---------------------------------------------------------------------------
# Cache Management
# ---------------------------------------------------------------------------
def save_transactions(transactions: list[dict], filepath: Path = DEFAULT_CACHE_FILE, quiet: bool = False) -> None:
    """Save transactions to JSON file for reuse."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w") as f:
        json.dump(transactions, f)
    if not quiet:
        print(f"[fetcher] Saved {len(transactions)} transactions to {filepath}")


def load_find_wallet_cache(wallet: str) -> list[dict] | None:
    """
    Load transactions from find_wallet cache (hash-based or legacy path).
    Returns list if found, None otherwise.
    """
    import hashlib
    key = hashlib.sha256(wallet.encode()).hexdigest()[:20]
    cache_file = CACHE_DIR / f"find_wallet_{key}.json"
    if cache_file.exists():
        try:
            with open(cache_file) as f:
                data = json.load(f)
            if data:
                return data
        except (json.JSONDecodeError, OSError):
            pass
    legacy = CACHE_DIR / f"find_wallet_{wallet[:12].replace('/', '_')}.json"
    if legacy.exists():
        try:
            with open(legacy) as f:
                data = json.load(f)
            if data:
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return None


def load_cached_transactions(filepath: Path = DEFAULT_CACHE_FILE, wallet: Optional[str] = None) -> list[dict]:
    """
    Load previously fetched transactions from disk.
    
    If the main cache file is truncated/corrupt (e.g. fetch was stopped mid-write),
    tries the legacy find_wallet cache for the given wallet if available.
    """
    if not filepath.exists():
        raise FileNotFoundError(
            f"No cached data at {filepath}. Run fetch first."
        )
    try:
        with open(filepath) as f:
            transactions = json.load(f)
    except json.JSONDecodeError as e:
        # Main cache may be truncated (e.g. fetch stopped mid-write). Try legacy find_wallet cache.
        if not wallet:
            raise
        legacy = filepath.parent / f"find_wallet_{wallet[:12].replace('/', '_')}.json"
        if legacy.exists():
            with open(legacy) as f:
                transactions = json.load(f)
            print(f"[fetcher] Main cache truncated; using find_wallet cache: {legacy.name} ({len(transactions):,} tx)")
        else:
            raise FileNotFoundError(
                f"Cache at {filepath} is truncated or corrupt. "
                f"No fallback found at {legacy}. Re-run fetch or use a valid cache."
            ) from e
    print(f"[fetcher] Loaded {len(transactions)} cached transactions from {filepath}")
    return transactions


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    from datetime import datetime

    print("=" * 60)
    print("Solana Wallet Transaction Fetcher")
    print("=" * 60)

    # Check for cached data first
    if DEFAULT_CACHE_FILE.exists():
        print(f"\nFound cached data at {DEFAULT_CACHE_FILE}")
        txns = load_cached_transactions(DEFAULT_CACHE_FILE, TARGET_WALLET)
    else:
        print(f"\nNo cache found. Fetching from Helius API...")
        txns = fetch_all_swap_transactions()

    if not txns:
        print("No transactions found. Check wallet address and API key.")
        exit(1)

    # Summary statistics
    sources: dict[str, int] = {}
    program_ids: set[str] = set()

    for tx in txns:
        src = tx.get("source", "UNKNOWN")
        sources[src] = sources.get(src, 0) + 1
        for ix in tx.get("instructions", []):
            program_ids.add(ix["programId"])

    newest = txns[0]["timestamp"]
    oldest = txns[-1]["timestamp"]
    span_seconds = newest - oldest

    print(f"\n{'=' * 60}")
    print(f"Total transactions: {len(txns)}")
    print(f"\nTime range:")
    print(f"  Newest: {datetime.fromtimestamp(newest)}")
    print(f"  Oldest: {datetime.fromtimestamp(oldest)}")
    print(f"  Span:   {span_seconds} seconds ({span_seconds / 60:.1f} minutes)")
    if span_seconds > 0:
        print(f"  Rate:   {len(txns) / (span_seconds / 60):.1f} trades/minute")

    print(f"\nDEX distribution:")
    for dex, count in sorted(sources.items(), key=lambda x: -x[1]):
        print(f"  {dex}: {count} ({count / len(txns) * 100:.1f}%)")

    print(f"\nUnique programs:")
    for pid in sorted(program_ids):
        print(f"  {pid}")
