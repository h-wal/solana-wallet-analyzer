"""Central configuration and Solana constants for the wallet analyzer."""

import os
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Environment Setup
# ---------------------------------------------------------------------------
load_dotenv()

# ---------------------------------------------------------------------------
# API Configuration
# ---------------------------------------------------------------------------
HELIUS_API_KEY: str = os.getenv("HELIUS_API_KEY", "")
# Optional second key for find_wallet.py (e.g. another plan to avoid 429). If set, find_wallet uses it.
HELIUS_API_KEY_FIND_WALLET: str = (os.getenv("HELIUS_API_KEY_FIND_WALLET", "") or "").strip() or ""
HELIUS_BASE_URL: str = "https://api.helius.xyz/v0"
HELIUS_RPC_URL: str = f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"

# Jupiter Price API — free, no key required
JUPITER_PRICE_URL: str = "https://lite-api.jup.ag/price/v2"

# Fetch rate limit: seconds between Wallet API calls (Helius allows 2–100 req/s by plan).
# Lower = faster fetch but risk 429 if over plan limit. Developer≈10/s → 0.1, Business≈50/s → 0.02.
HELIUS_FETCH_DELAY: float = float(os.getenv("HELIUS_FETCH_DELAY", "0.1"))

# ---------------------------------------------------------------------------
# Target Wallet
# ---------------------------------------------------------------------------
TARGET_WALLET: str = "2dRR9CaNrEsHm3UqZacEf8AoDuDx4NGQyMhGxG71NzkN"

# ---------------------------------------------------------------------------
# Known DEX Program IDs
# Mapped from on-chain program address → human-readable protocol name.
# These were verified by analyzing 4,098 transactions from the target wallet
# and cross-referencing with official Solana program registries.
# ---------------------------------------------------------------------------
KNOWN_DEX_PROGRAMS: dict[str, str] = {
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": "Raydium V4 AMM",
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": "Raydium CLMM",
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": "Orca Whirlpool",
    "9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP": "Orca V2",
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter V6",
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": "Meteora DLMM",
    "Eo7WjKq67rjJQSZxS6z3YkapzY3eBj6xGtAEGYit6VoK": "Meteora Pools",
    "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P": "Pump.fun",
    "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA": "Pump AMM",
}

# ---------------------------------------------------------------------------
# Aggregator Program IDs
# If a transaction's outer instruction uses one of these, the trade
# is being routed through an aggregator rather than hitting a DEX directly.
# ---------------------------------------------------------------------------
AGGREGATOR_PROGRAMS: dict[str, str] = {
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter V6",
    "JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcPX73": "Jupiter V4",
}

# ---------------------------------------------------------------------------
# Jito Bundle Tip Accounts
# If a transaction includes a SOL transfer to any of these addresses,
# it was submitted as a Jito bundle (MEV protection / priority ordering).
# These are the 8 official Jito tip distribution accounts.
# ---------------------------------------------------------------------------
JITO_TIP_ACCOUNTS: set[str] = {
    "96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5",
    "HFqU5x63VTqvQss8hp11i4bPGBiSVnKkDmzmMaFas1Q3",
    "Cw8CFyM9FkoMi7K7Crf6HNQqf4uEMzpKw6QNghXLvLkY",
    "ADaUMid9yfUC67HyGE7fPENBShn7tpWGNELRZkVnbwVj",
    "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh",
    "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt",
    "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL",
    "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6jT",
}

# ---------------------------------------------------------------------------
# Suspected Bot / Infrastructure Programs
# Discovered during analysis — present in every transaction but have
# zero public documentation. Strong indicator of proprietary bot infra.
# ---------------------------------------------------------------------------
SUSPECTED_BOT_PROGRAMS: dict[str, str] = {
    "GKybPT5ZzV5NgkXy1Pa8Bnu14MS7euEtK8j9zWHzYJpx": "Custom Trading Bot Program",
}

BOT_FEE_RECIPIENTS: dict[str, str] = {
    "GGVcAqyddSf3Qa1pToyrTJtMaxsuC4KEUnwGzMpLGUrG": "Bot Operator Fee Recipient",
}

# ---------------------------------------------------------------------------
# Well-Known Token Mints
# Used to classify swap direction (stablecoin vs volatile asset)
# ---------------------------------------------------------------------------
KNOWN_TOKENS: dict[str, str] = {
    "So11111111111111111111111111111111111111112": "SOL (Wrapped)",
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT",
}

STABLECOIN_MINTS: set[str] = {
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
}

SOL_MINT: str = "So11111111111111111111111111111111111111112"

# ---------------------------------------------------------------------------
# System Programs (not DEXes — used for filtering)
# ---------------------------------------------------------------------------
SYSTEM_PROGRAMS: set[str] = {
    "11111111111111111111111111111111",                 # System Program
    "ComputeBudget111111111111111111111111111111",       # Compute Budget
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",    # SPL Token
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",    # Token-2022
    "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",   # Memo Program
}

# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
if not HELIUS_API_KEY:
    raise EnvironmentError(
        "HELIUS_API_KEY not found in environment. "
        "Create a .env file with: HELIUS_API_KEY=your_key_here"
    )
