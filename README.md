## Solana Wallet Analyzer

Small Python toolkit for analyzing a Solana wallet’s DEX trading: routing (Jupiter vs direct), Jito bundling, custom bot infrastructure, priority fees, and PnL using audit‑grade cost‑basis accounting.

### 1. Requirements

- Python 3.10+ recommended
- A Helius Enhanced Transactions API key

Install dependencies:

```bash
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file (or use `.env.example` as a template):

```bash
cp .env.example .env
```

Set:

- `HELIUS_API_KEY` — main key for `main.py` / `fetcher.py`
- `HELIUS_API_KEY_FIND_WALLET` (optional) — alternate key for `find_wallet.py`
- `HELIUS_FETCH_DELAY` (optional) — seconds between Helius requests (default `0.1`)

Target wallet and Solana program IDs live in `config.py`. Change `TARGET_WALLET` there or pass `--wallet` to the CLI.

### 3. Main workflow

Most submissions will only need `main.py`.

```bash
# 1) Analyze a wallet with a fresh 1‑day sample
python main.py --fetch --days 1 --wallet <WALLET_ADDRESS>

# 2) Re‑run analysis using the cached data in cache/transactions.json
python main.py --wallet <WALLET_ADDRESS>
```

`main.py` will:

1. Fetch or load cached Helius Enhanced Transactions for the wallet.
2. Parse swaps and compute:
   - DEX / protocol distribution
   - Routing (Jupiter vs direct)
   - Bundling (Jito tip accounts)
   - Priority fee usage and average fee
   - Custom bot / infrastructure flags
   - Cost‑basis PnL (realized, unrealized, total)
3. Write `report.md` with explicit formulas, numbers, and a table of recent swaps.

### 4. Finding a good assignment wallet (optional)

If you want to automatically pick a wallet that matches the assignment criteria (one‑sided SOL/USDC, volume, consistency), use `find_wallet.py`:

```bash
# Fetch and score candidate wallets defined in find_wallet.py
python find_wallet.py --pages 20
```

This:

- Fetches swap data for each candidate in `CANDIDATE_WALLETS`.
- Scores them on one‑sidedness, volume, and trades/day.
- Writes `wallet_selection_report.md` with a ranked table and a recommended wallet.

You can then set `TARGET_WALLET` in `config.py` or pass the recommended address to `main.py`.

### 5. Repairing a truncated cache (only if needed)

If a long fetch is interrupted, `cache/transactions.json` may be left truncated and fail to load. To repair it:

```bash
python repair_cache.py
```

This script trims the file at the last complete transaction boundary, closes the JSON array, and validates the result.

### 6. Notes and assumptions

- All numbers are derived **only** from on‑chain / Helius data; there are no external PnL APIs involved.
- PnL uses an average‑cost inventory model; this is documented again in `report.md`.
- For very large wallets, you typically do not need the full history; a 1–7 day window is usually enough to estimate routing/bundling/priority‑fee percentages. Adjust `--days` accordingly.

