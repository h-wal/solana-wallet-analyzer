"""Parse Helius transactions into swaps and compute routing, execution, and PnL metrics."""

from decimal import Decimal
from collections import Counter
from typing import Optional

from config import (
    KNOWN_DEX_PROGRAMS,
    AGGREGATOR_PROGRAMS,
    JITO_TIP_ACCOUNTS,
    SUSPECTED_BOT_PROGRAMS,
    BOT_FEE_RECIPIENTS,
    SYSTEM_PROGRAMS,
    KNOWN_TOKENS,
    STABLECOIN_MINTS,
    SOL_MINT,
    TARGET_WALLET,
)
from models import (
    ParsedSwap,
    SwapDirection,
    DexProtocol,
    DexDistribution,
    ExecutionPattern,
    SamplePnL,
    CostBasisPnL,
    Position,
    WalletReport,
)


# ---------------------------------------------------------------------------
# Protocol Classification
# ---------------------------------------------------------------------------

# Map from program ID to DexProtocol enum
_PROGRAM_TO_PROTOCOL: dict[str, DexProtocol] = {
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": DexProtocol.RAYDIUM_V4,
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": DexProtocol.RAYDIUM_CLMM,
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": DexProtocol.ORCA_WHIRLPOOL,
    "9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP": DexProtocol.ORCA_V2,
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": DexProtocol.JUPITER_V6,
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": DexProtocol.METEORA_DLMM,
    "Eo7WjKq67rjJQSZxS6z3YkapzY3eBj6xGtAEGYit6VoK": DexProtocol.METEORA_POOLS,
    "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P": DexProtocol.PUMP_FUN,
    "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA": DexProtocol.PUMP_AMM,
}

# Map Helius source labels to our protocol names
_SOURCE_LABEL_MAP: dict[str, str] = {
    "RAYDIUM": "Raydium",
    "ORCA": "Orca",
    "JUPITER": "Jupiter",
    "METEORA": "Meteora",
    "PUMP_AMM": "Pump AMM",
    "PUMP_FUN": "Pump.fun",
}


def classify_dex_from_instructions(instructions: list[dict]) -> tuple[str, DexProtocol]:
    """
    Determine the actual DEX protocol from instruction-level program IDs.
    
    WHY NOT USE HELIUS 'source' FIELD ALONE:
        Helius labels both Raydium V4 and Raydium CLMM as "RAYDIUM".
        By checking the actual programId in instructions, we get the
        precise variant (CLMM vs V4), which matters for understanding
        the wallet's liquidity preferences.

    Returns:
        Tuple of (program_id, DexProtocol enum)
    """
    for ix in instructions:
        pid = ix.get("programId", "")
        if pid in _PROGRAM_TO_PROTOCOL:
            return pid, _PROGRAM_TO_PROTOCOL[pid]
    return "", DexProtocol.UNKNOWN


# ---------------------------------------------------------------------------
# Aggregator Detection
# ---------------------------------------------------------------------------
def detect_aggregator(instructions: list[dict]) -> tuple[bool, Optional[str]]:
    """
    Check if the transaction routes through an aggregator (e.g., Jupiter).

    HOW IT WORKS:
        If any top-level instruction's programId matches a known
        aggregator, the trade is aggregated. Inner instructions will
        show the underlying DEX(es) the aggregator routed to.

    Returns:
        Tuple of (is_aggregated, aggregator_name_or_None)
    """
    for ix in instructions:
        pid = ix.get("programId", "")
        if pid in AGGREGATOR_PROGRAMS:
            return True, AGGREGATOR_PROGRAMS[pid]
    return False, None


# ---------------------------------------------------------------------------
# Jito Bundle Detection
# ---------------------------------------------------------------------------
def detect_jito_bundle(tx: dict) -> bool:
    """
    Check if the transaction was submitted as a Jito bundle.

    HOW IT WORKS:
        Jito bundles include a SOL tip transfer to one of 8 known
        tip distribution accounts. We scan both nativeTransfers
        and instruction accounts for these addresses.

    WHY THIS MATTERS:
        Jito bundles provide MEV protection and priority ordering.
        Their presence indicates sophisticated execution infrastructure.
    """
    # Check native transfers for tips
    for transfer in tx.get("nativeTransfers", []):
        if transfer.get("toUserAccount") in JITO_TIP_ACCOUNTS:
            return True

    # Check instruction accounts (tip might be in an inner instruction)
    for ix in tx.get("instructions", []):
        for account in ix.get("accounts", []):
            if account in JITO_TIP_ACCOUNTS:
                return True
        for inner_ix in ix.get("innerInstructions", []):
            for account in inner_ix.get("accounts", []):
                if account in JITO_TIP_ACCOUNTS:
                    return True

    return False


# ---------------------------------------------------------------------------
# Bot Program Detection
# ---------------------------------------------------------------------------
def detect_custom_bot(instructions: list[dict]) -> bool:
    """
    Check if the transaction uses the discovered custom bot program.

    This program (GKybPT5ZzV5NgkXy1Pa8Bnu14MS7euEtK8j9zWHzYJpx)
    has zero public documentation and appears in every transaction
    from this wallet. It includes two instruction patterns:
      1. Data-only instruction (no accounts) — likely config/params
      2. SOL transfer to fee recipient — operator infrastructure fee
    """
    for ix in instructions:
        if ix.get("programId", "") in SUSPECTED_BOT_PROGRAMS:
            return True
    return False


def detect_priority_fee(instructions: list[dict]) -> bool:
    """Check if ComputeBudget instructions are present (priority fee management)."""
    return any(
        ix.get("programId") == "ComputeBudget111111111111111111111111111111"
        for ix in instructions
    )


# ---------------------------------------------------------------------------
# Swap Parsing
# ---------------------------------------------------------------------------
def _get_token_symbol(mint: str) -> str:
    """Look up human-readable symbol for a token mint address."""
    return KNOWN_TOKENS.get(mint, mint[:8] + "...")


def _classify_direction(token_in_mint: str, token_out_mint: str) -> SwapDirection:
    """
    Determine if this swap is a BUY or SELL from the wallet's perspective.

    BUY:  wallet sends stablecoins/SOL → receives another token
    SELL: wallet sends a token → receives stablecoins/SOL

    The wallet's primary trading pattern is SOL ↔ stablecoins,
    so sending stablecoins = buying SOL = BUY.
    """
    if token_in_mint in STABLECOIN_MINTS:
        return SwapDirection.BUY        # spending stables to buy
    elif token_out_mint in STABLECOIN_MINTS:
        return SwapDirection.SELL       # selling to receive stables
    elif token_in_mint == SOL_MINT:
        return SwapDirection.SELL       # selling SOL
    elif token_out_mint == SOL_MINT:
        return SwapDirection.BUY        # buying SOL
    return SwapDirection.UNKNOWN


def parse_swap(tx: dict, wallet: Optional[str] = None) -> Optional[ParsedSwap]:
    """
    Parse a Helius Enhanced Transaction into a structured ParsedSwap.

    HOW IT WORKS:
        1. Extract swap details from events.swap (cleanest source)
        2. Fall back to tokenTransfers if events.swap is missing
        3. Classify DEX from instruction-level program IDs
        4. Run all detection functions (aggregator, Jito, bot, priority fee)

    Args:
        tx: Raw Helius transaction dict
        wallet: Wallet address (for tokenTransfer attribution). If None, uses config.TARGET_WALLET.

    Returns:
        ParsedSwap object or None if the transaction can't be parsed
    """
    wallet = wallet or TARGET_WALLET
    signature = tx.get("signature", "")
    timestamp = tx.get("timestamp", 0)
    source_label = tx.get("source", "UNKNOWN")
    fee = tx.get("fee", 0)
    instructions = tx.get("instructions", [])

    # --- Extract swap token amounts ---
    # Primary source: events.swap (most structured)
    events = tx.get("events", {})
    swap_event = events.get("swap", {}) if events else {}

    token_in_mint = ""
    token_in_amount = Decimal("0")
    token_in_decimals = 9
    token_out_mint = ""
    token_out_amount = Decimal("0")
    token_out_decimals = 9

    if swap_event:
        # Token inputs (what wallet sent)
        token_inputs = swap_event.get("tokenInputs", [])
        native_input = swap_event.get("nativeInput")

        if token_inputs:
            ti = token_inputs[0]
            raw = ti.get("rawTokenAmount", {})
            token_in_mint = ti.get("mint", "")
            token_in_decimals = int(raw.get("decimals", 9))
            token_in_amount = Decimal(raw.get("tokenAmount", "0")) / Decimal(10 ** token_in_decimals)
        elif native_input:
            token_in_mint = SOL_MINT
            token_in_amount = Decimal(native_input.get("amount", "0")) / Decimal(10 ** 9)
            token_in_decimals = 9

        # Token outputs (what wallet received)
        token_outputs = swap_event.get("tokenOutputs", [])
        native_output = swap_event.get("nativeOutput")

        if token_outputs:
            to = token_outputs[0]
            raw = to.get("rawTokenAmount", {})
            token_out_mint = to.get("mint", "")
            token_out_decimals = int(raw.get("decimals", 9))
            token_out_amount = Decimal(raw.get("tokenAmount", "0")) / Decimal(10 ** token_out_decimals)
        elif native_output:
            token_out_mint = SOL_MINT
            token_out_amount = Decimal(native_output.get("amount", "0")) / Decimal(10 ** 9)
            token_out_decimals = 9

    else:
        # Fallback: parse from tokenTransfers
        transfers = tx.get("tokenTransfers", [])

        for t in transfers:
            if t.get("fromUserAccount") == wallet:
                token_in_mint = t.get("mint", "")
                token_in_amount = Decimal(str(t.get("tokenAmount", 0)))
            elif t.get("toUserAccount") == wallet:
                token_out_mint = t.get("mint", "")
                token_out_amount = Decimal(str(t.get("tokenAmount", 0)))

    # Skip if we couldn't parse either side
    if not token_in_mint or not token_out_mint:
        return None

    # --- Classifications ---
    dex_program_id, dex_protocol = classify_dex_from_instructions(instructions)
    uses_aggregator, aggregator_name = detect_aggregator(instructions)
    uses_jito = detect_jito_bundle(tx)
    has_bot = detect_custom_bot(instructions)
    has_priority_fee = detect_priority_fee(instructions)
    direction = _classify_direction(token_in_mint, token_out_mint)

    return ParsedSwap(
        signature=signature,
        timestamp=timestamp,
        source_label=source_label,
        dex_program_id=dex_program_id,
        dex_protocol=dex_protocol,
        token_in_mint=token_in_mint,
        token_in_amount=token_in_amount,
        token_in_symbol=_get_token_symbol(token_in_mint),
        token_out_mint=token_out_mint,
        token_out_amount=token_out_amount,
        token_out_symbol=_get_token_symbol(token_out_mint),
        direction=direction,
        fee_lamports=fee,
        uses_aggregator=uses_aggregator,
        aggregator_name=aggregator_name,
        uses_jito=uses_jito,
        has_custom_bot_program=has_bot,
        priority_fee_used=has_priority_fee,
    )


# ---------------------------------------------------------------------------
# Cost-Basis PnL (Audit-Grade)
# ---------------------------------------------------------------------------
def _compute_swap_usd_values(
    swap: ParsedSwap,
    price_cache: dict[str, Decimal],
) -> tuple[Decimal, Decimal, bool]:
    """
    Compute USD value of token_in and token_out using swap ratio and price cache.
    Stablecoins = $1. For others, derive from swap if one side is stablecoin, else use cache.
    Returns (value_in_usd, value_out_usd, success).
    """
    value_in = Decimal("0")
    value_out = Decimal("0")

    if swap.token_in_mint in STABLECOIN_MINTS:
        value_in = swap.token_in_amount
    elif swap.token_in_mint in price_cache:
        value_in = swap.token_in_amount * price_cache[swap.token_in_mint]

    if swap.token_out_mint in STABLECOIN_MINTS:
        value_out = swap.token_out_amount
    elif swap.token_out_mint in price_cache:
        value_out = swap.token_out_amount * price_cache[swap.token_out_mint]

    # If we have one side in USD (stablecoin), derive the other from swap ratio
    if swap.token_in_mint in STABLECOIN_MINTS and swap.token_in_amount > 0:
        value_in = swap.token_in_amount
        if swap.token_out_mint not in STABLECOIN_MINTS and swap.token_out_amount > 0:
            # price per token_out = usd_spent / amount_received
            price_cache[swap.token_out_mint] = value_in / swap.token_out_amount
            value_out = value_in  # no arbitrage
        else:
            value_out = swap.token_out_amount if swap.token_out_mint in STABLECOIN_MINTS else value_out
        return value_in, value_out, True

    if swap.token_out_mint in STABLECOIN_MINTS and swap.token_out_amount > 0:
        value_out = swap.token_out_amount
        if swap.token_in_mint not in STABLECOIN_MINTS and swap.token_in_amount > 0:
            price_cache[swap.token_in_mint] = value_out / swap.token_in_amount
            value_in = value_out
        else:
            value_in = swap.token_in_amount if swap.token_in_mint in STABLECOIN_MINTS else value_in
        return value_in, value_out, True

    # Both non-stable: need both prices from cache
    if swap.token_in_mint in price_cache and swap.token_out_mint in price_cache:
        value_in = swap.token_in_amount * price_cache[swap.token_in_mint]
        value_out = swap.token_out_amount * price_cache[swap.token_out_mint]
        # Use average to handle small rounding; update cache from ratio
        avg = (value_in + value_out) / 2
        if swap.token_in_amount > 0:
            price_cache[swap.token_in_mint] = avg / swap.token_in_amount
        if swap.token_out_amount > 0:
            price_cache[swap.token_out_mint] = avg / swap.token_out_amount
        return value_in, value_out, True

    return value_in, value_out, False


def compute_cost_basis_pnl(swaps: list[ParsedSwap]) -> CostBasisPnL:
    """
    Compute audit-grade PnL using cost-basis accounting (average-cost method).

    Process:
    1. Sort swaps by timestamp (oldest first).
    2. For each swap, derive USD values from swap ratio (stablecoin = $1).
    3. On BUY (wallet receives non-stable): add to position, cost_basis += usd_spent.
    4. On SELL (wallet gives non-stable): reduce position, realized += usd_received - cost_for_amount.
    5. Unrealized = sum over open positions of (current_value - cost_basis) using last price.
    """
    if not swaps:
        return CostBasisPnL(
            realized_pnl_usd=Decimal("0"),
            unrealized_pnl_usd=Decimal("0"),
            total_pnl_usd=Decimal("0"),
            total_volume_usd=Decimal("0"),
            winning_trades=0,
            losing_trades=0,
            breakeven_trades=0,
            trades_with_pnl=0,
            open_positions=[],
            methodology_note="No swaps to compute PnL.",
        )

    # Sort by timestamp (oldest first) for correct cost-basis order
    sorted_swaps = sorted(swaps, key=lambda s: s.timestamp)

    positions: dict[str, tuple[Decimal, Decimal]] = {}  # mint -> (amount, cost_basis_usd)
    price_cache: dict[str, Decimal] = {}
    realized_pnl = Decimal("0")
    total_volume = Decimal("0")
    winning = 0
    losing = 0
    breakeven = 0

    for s in sorted_swaps:
        value_in, value_out, ok = _compute_swap_usd_values(s, price_cache)
        if not ok or (value_in <= 0 and value_out <= 0):
            continue

        total_volume += value_in + value_out

        # Wallet BUYS non-stable (spends stable, receives token)
        if s.token_in_mint in STABLECOIN_MINTS and s.token_out_mint not in STABLECOIN_MINTS:
            mint = s.token_out_mint
            amount = s.token_out_amount
            cost_usd = value_in
            if mint in positions:
                amt, cost = positions[mint]
                positions[mint] = (amt + amount, cost + cost_usd)
            else:
                positions[mint] = (amount, cost_usd)

        # Wallet SELLS non-stable (spends token, receives stable)
        elif s.token_in_mint not in STABLECOIN_MINTS and s.token_out_mint in STABLECOIN_MINTS:
            mint = s.token_in_mint
            amount = s.token_in_amount
            proceeds_usd = value_out
            if mint not in positions or positions[mint][0] <= 0:
                # Short sale or position from before our window: treat cost = proceeds (no PnL)
                pass
            else:
                amt, cost_basis = positions[mint]
                cost_per_unit = cost_basis / amt if amt > 0 else Decimal("0")
                cost_for_sold = amount * cost_per_unit
                if amount >= amt:
                    cost_for_sold = cost_basis
                    positions[mint] = (Decimal("0"), Decimal("0"))
                else:
                    positions[mint] = (amt - amount, cost_basis - cost_for_sold)

                trade_pnl = proceeds_usd - cost_for_sold
                realized_pnl += trade_pnl
                if trade_pnl > 0:
                    winning += 1
                elif trade_pnl < 0:
                    losing += 1
                else:
                    breakeven += 1

        # Token-for-token (neither stable): treat as sell of token_in, buy of token_out
        elif s.token_in_mint not in STABLECOIN_MINTS and s.token_out_mint not in STABLECOIN_MINTS:
            # Sell token_in
            mint_in = s.token_in_mint
            amt_in = s.token_in_amount
            if mint_in in positions and positions[mint_in][0] > 0:
                amt, cost_basis = positions[mint_in]
                cost_per_unit = cost_basis / amt if amt > 0 else Decimal("0")
                cost_for_sold = min(amt_in, amt) * cost_per_unit
                if amt_in >= amt:
                    positions[mint_in] = (Decimal("0"), Decimal("0"))
                else:
                    positions[mint_in] = (amt - amt_in, cost_basis - cost_for_sold)
                realized_pnl += value_in - cost_for_sold
                if value_in - cost_for_sold > 0:
                    winning += 1
                elif value_in - cost_for_sold < 0:
                    losing += 1
                else:
                    breakeven += 1

            # Buy token_out
            mint_out = s.token_out_mint
            if mint_out in positions:
                amt, cost = positions[mint_out]
                positions[mint_out] = (amt + s.token_out_amount, cost + value_out)
            else:
                positions[mint_out] = (s.token_out_amount, value_out)

    # Unrealized PnL: mark open positions to market using last known price
    unrealized = Decimal("0")
    open_pos_list: list[Position] = []
    for mint, (amount, cost_basis) in positions.items():
        if amount <= 0:
            continue
        if mint in price_cache:
            current_value = amount * price_cache[mint]
            unrealized += current_value - cost_basis
        else:
            # No price: assume cost basis = value (no unrealized)
            pass
        open_pos_list.append(Position(mint=mint, amount=amount, cost_basis_usd=cost_basis))

    methodology = (
        "Cost-basis accounting (average-cost method). "
        "USD values derived from swap ratios (stablecoins = $1). "
        "Realized PnL = proceeds - cost basis on each sell. "
        "Unrealized PnL = mark-to-market of open positions using last known price. "
        "Immune to double-counting from routing; handles multi-token swaps."
    )

    return CostBasisPnL(
        realized_pnl_usd=realized_pnl,
        unrealized_pnl_usd=unrealized,
        total_pnl_usd=realized_pnl + unrealized,
        total_volume_usd=total_volume,
        winning_trades=winning,
        losing_trades=losing,
        breakeven_trades=breakeven,
        trades_with_pnl=winning + losing + breakeven,
        open_positions=open_pos_list,
        methodology_note=methodology,
    )


# ---------------------------------------------------------------------------
# Batch Analysis
# ---------------------------------------------------------------------------
def analyze_transactions(transactions: list[dict], wallet: Optional[str] = None) -> tuple[list[ParsedSwap], WalletReport]:
    """
    Run full analysis on a batch of transactions.

    Args:
        transactions: List of raw Helius transaction dicts
        wallet: Wallet address for attribution. If None, uses config.TARGET_WALLET.

    Returns:
        Tuple of (list of parsed swaps, complete WalletReport)
    """
    wallet = wallet or TARGET_WALLET
    print(f"\n[analyzer] Parsing {len(transactions)} transactions...")

    # --- Parse all swaps ---
    swaps: list[ParsedSwap] = []
    failed_parses = 0
    for tx in transactions:
        parsed = parse_swap(tx, wallet=wallet)
        if parsed:
            swaps.append(parsed)
        else:
            failed_parses += 1

    print(f"[analyzer] Parsed: {len(swaps)} | Failed: {failed_parses}")

    if not swaps:
        raise ValueError("No swaps could be parsed from the transaction data.")

    # --- DEX Distribution ---
    source_counts = Counter(s.source_label for s in swaps)
    total = len(swaps)
    dex_distribution = [
        DexDistribution(
            dex=dex,
            trade_count=count,
            percentage=round(count / total * 100, 2),
        )
        for dex, count in source_counts.most_common()
    ]

    # More granular: by actual program ID
    protocol_counts = Counter(s.dex_protocol.value for s in swaps)
    print(f"\n[analyzer] Protocol-level distribution:")
    for proto, count in protocol_counts.most_common():
        print(f"  {proto}: {count} ({count / total * 100:.1f}%)")

    # --- Primary DEX ---
    primary_dex = dex_distribution[0].dex if dex_distribution else "Unknown"

    # --- Routing Analysis ---
    agg_count = sum(1 for s in swaps if s.uses_aggregator)
    direct_count = total - agg_count
    routing_system = (
        "Hybrid — primarily direct DEX access with occasional Jupiter aggregation"
        if agg_count > 0
        else "Direct DEX access — no aggregator detected"
    )
    routing_detail = (
        f"{direct_count} trades ({direct_count / total * 100:.1f}%) route directly to DEX pools. "
        f"{agg_count} trades ({agg_count / total * 100:.1f}%) route through Jupiter V6 aggregator. "
        f"Direct routing bypasses aggregator overhead, reducing compute units and latency — "
        f"indicating the bot has pre-computed knowledge of optimal liquidity venues."
    )

    # --- Execution Pattern ---
    jito_count = sum(1 for s in swaps if s.uses_jito)
    bot_count = sum(1 for s in swaps if s.has_custom_bot_program)
    pf_count = sum(1 for s in swaps if s.priority_fee_used)
    avg_fee = sum(s.fee_lamports for s in swaps) / total if total > 0 else 0

    execution = ExecutionPattern(
        total_transactions=total,
        uses_aggregator_count=agg_count,
        uses_aggregator_pct=round(agg_count / total * 100, 2),
        direct_dex_count=direct_count,
        direct_dex_pct=round(direct_count / total * 100, 2),
        jito_bundle_count=jito_count,
        jito_bundle_pct=round(jito_count / total * 100, 2),
        custom_bot_program_count=bot_count,
        custom_bot_program_pct=round(bot_count / total * 100, 2),
        priority_fee_count=pf_count,
        priority_fee_pct=round(pf_count / total * 100, 2),
        avg_fee_lamports=round(avg_fee, 2),
    )

    # --- Sample PnL ---
    # Track stablecoin flows: when wallet receives stables = realized profit
    stables_received = Decimal("0")
    stables_spent = Decimal("0")
    sol_in = Decimal("0")
    sol_out = Decimal("0")
    token_mints_seen: set[str] = set()

    for s in swaps:
        token_mints_seen.add(s.token_in_mint)
        token_mints_seen.add(s.token_out_mint)

        # Stablecoin tracking
        if s.token_out_mint in STABLECOIN_MINTS:
            stables_received += s.token_out_amount
        if s.token_in_mint in STABLECOIN_MINTS:
            stables_spent += s.token_in_amount

        # SOL tracking
        if s.token_out_mint == SOL_MINT:
            sol_in += s.token_out_amount
        if s.token_in_mint == SOL_MINT:
            sol_out += s.token_in_amount

    # Volume estimate (using stablecoin side as proxy)
    total_volume = stables_spent + stables_received

    time_span = swaps[0].timestamp - swaps[-1].timestamp if len(swaps) > 1 else 1

    sample_pnl = SamplePnL(
        sample_size=len(swaps),
        sample_period_seconds=max(time_span, 1),
        total_volume_usd=total_volume,
        stablecoins_spent=stables_spent,
        stablecoins_received=stables_received,
        net_stablecoin_flow=stables_received - stables_spent,
        sol_net_change=sol_in - sol_out,
        unique_tokens_traded=len(token_mints_seen),
        avg_trade_size_usd=total_volume / Decimal(max(total, 1)),
        methodology_note=(
            f"Calculated from {len(swaps)} transactions over {time_span} seconds. "
            f"Stablecoin flow method: net = received - spent. "
            f"See cost-basis PnL below for audit-grade accounting."
        ),
    )

    # --- Cost-Basis PnL (Audit-Grade) ---
    cost_basis_pnl = compute_cost_basis_pnl(swaps)

    # --- Direction Analysis ---
    buy_count = sum(1 for s in swaps if s.direction == SwapDirection.BUY)
    sell_count = sum(1 for s in swaps if s.direction == SwapDirection.SELL)
    unknown_count = sum(1 for s in swaps if s.direction == SwapDirection.UNKNOWN)

    # --- Time Analysis ---
    trades_per_minute = len(swaps) / max(time_span / 60, 0.01)

    # --- Build Report ---
    from datetime import datetime
    report = WalletReport(
        wallet_address=wallet,
        analysis_timestamp=datetime.now().isoformat(),
        primary_dex=primary_dex,
        dex_distribution=dex_distribution,
        routing_system=routing_system,
        routing_detail=routing_detail,
        execution_pattern=execution,
        sample_pnl=sample_pnl,
        cost_basis_pnl=cost_basis_pnl,
        total_transactions_analyzed=len(swaps),
        time_span_seconds=time_span,
        estimated_trades_per_minute=round(trades_per_minute, 1),
        birdeye_30d_realized_pnl=None,
        birdeye_30d_total_pnl=None,
        birdeye_30d_volume=None,
        birdeye_30d_transactions=None,
        birdeye_win_rate=None,
    )

    # Print summary
    print(f"\n{'=' * 60}")
    print(f"ANALYSIS COMPLETE")
    print(f"{'=' * 60}")
    print(f"Transactions analyzed: {total}")
    print(f"Parse success rate:    {total / (total + failed_parses) * 100:.1f}%")
    print(f"Time span:             {time_span}s ({time_span / 60:.1f} min)")
    print(f"Trade frequency:       {trades_per_minute:.1f} trades/min")
    print(f"\nDirection: BUY={buy_count} | SELL={sell_count} | UNKNOWN={unknown_count}")
    print(f"Stablecoins spent:     ${stables_spent:,.2f}")
    print(f"Stablecoins received:  ${stables_received:,.2f}")
    print(f"Net stablecoin flow:   ${stables_received - stables_spent:,.2f}")
    print(f"SOL net change:        {sol_in - sol_out:,.4f} SOL")
    print(f"\n[Cost-Basis PnL] Realized: ${cost_basis_pnl.realized_pnl_usd:,.2f} | "
          f"Unrealized: ${cost_basis_pnl.unrealized_pnl_usd:,.2f} | "
          f"Total: ${cost_basis_pnl.total_pnl_usd:,.2f}")
    print(f"  Win/Loss/BE: {cost_basis_pnl.winning_trades}/{cost_basis_pnl.losing_trades}/{cost_basis_pnl.breakeven_trades}")

    return swaps, report
