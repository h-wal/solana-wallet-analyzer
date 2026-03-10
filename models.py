"""Dataclasses and enums shared across the wallet analyzer."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# Enums — constrained string types that catch typos at definition time
# ---------------------------------------------------------------------------

class SwapDirection(Enum):
    """Direction of the wallet's trade in a swap."""
    BUY = "buy"
    SELL = "sell"
    UNKNOWN = "unknown"


class DexProtocol(Enum):
    """Each known DEX protocol. UNKNOWN catches new/unrecognized programs."""
    RAYDIUM_V4 = "Raydium V4 AMM"
    RAYDIUM_CLMM = "Raydium CLMM"
    ORCA_WHIRLPOOL = "Orca Whirlpool"
    ORCA_V2 = "Orca V2"
    JUPITER_V6 = "Jupiter V6"
    METEORA_DLMM = "Meteora DLMM"
    METEORA_POOLS = "Meteora Pools"
    PUMP_FUN = "Pump.fun"
    PUMP_AMM = "Pump AMM"
    UNKNOWN = "Unknown"


# ---------------------------------------------------------------------------
# Core Data Models
# ---------------------------------------------------------------------------

@dataclass
class TokenTransfer:
    """
    A single token movement within a swap transaction.
    Extracted from Helius's tokenTransfers or events.swap fields.
    """
    mint: str
    amount: Decimal
    decimals: int
    symbol: Optional[str] = None

    @property
    def human_amount(self) -> Decimal:
        """Convert raw on-chain amount to human-readable (e.g. 1000000 → 1.0 USDC)."""
        return self.amount / Decimal(10 ** self.decimals)


@dataclass
class ParsedSwap:
    """
    A fully parsed swap event from one transaction.
    This is the core unit of analysis — every trade the wallet makes
    becomes one of these, feeding into PnL and pattern analysis.
    """
    signature: str
    timestamp: int
    source_label: str                       # Helius "source" field (RAYDIUM, ORCA, etc.)
    dex_program_id: str                     # actual program ID from instructions
    dex_protocol: DexProtocol               # classified protocol enum
    token_in_mint: str                      # token the wallet sent
    token_in_amount: Decimal                # amount sent (human-readable)
    token_in_symbol: str                    # symbol if known
    token_out_mint: str                     # token the wallet received
    token_out_amount: Decimal               # amount received (human-readable)
    token_out_symbol: str                   # symbol if known
    direction: SwapDirection                # BUY or SELL
    fee_lamports: int = 0                   # transaction fee in lamports
    uses_aggregator: bool = False           # routed through Jupiter?
    aggregator_name: Optional[str] = None
    uses_jito: bool = False                 # submitted via Jito bundle?
    has_custom_bot_program: bool = False     # uses the proprietary bot program?
    priority_fee_used: bool = False         # uses ComputeBudget instructions?


@dataclass
class DexDistribution:
    """Aggregated DEX usage statistics."""
    dex: str
    trade_count: int
    percentage: float


@dataclass
class ExecutionPattern:
    """Summary of how the wallet executes transactions."""
    total_transactions: int
    uses_aggregator_count: int
    uses_aggregator_pct: float
    direct_dex_count: int
    direct_dex_pct: float
    jito_bundle_count: int
    jito_bundle_pct: float
    custom_bot_program_count: int
    custom_bot_program_pct: float
    priority_fee_count: int
    priority_fee_pct: float
    avg_fee_lamports: float


@dataclass
class SamplePnL:
    """
    PnL calculated from a sample of transactions.
    Includes methodology notes for transparency.
    """
    sample_size: int
    sample_period_seconds: int
    total_volume_usd: Decimal
    stablecoins_spent: Decimal              # USD value going out (buying tokens)
    stablecoins_received: Decimal           # USD value coming in (selling tokens)
    net_stablecoin_flow: Decimal            # received - spent
    sol_net_change: Decimal                 # net SOL change
    unique_tokens_traded: int
    avg_trade_size_usd: Decimal
    methodology_note: str


@dataclass
class Position:
    """Open position in a token (for cost-basis accounting)."""
    mint: str
    amount: Decimal
    cost_basis_usd: Decimal                 # total USD cost for this amount


@dataclass
class CostBasisPnL:
    """
    Audit-grade PnL using cost-basis accounting.
    - Realized PnL: profit/loss from closed positions (sell price - cost basis)
    - Unrealized PnL: mark-to-market on open positions (current value - cost basis)
    - Uses average-cost method for inventory; prices derived from swap ratios.
    """
    realized_pnl_usd: Decimal
    unrealized_pnl_usd: Decimal
    total_pnl_usd: Decimal
    total_volume_usd: Decimal
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    trades_with_pnl: int
    open_positions: list[Position]
    methodology_note: str


@dataclass
class WalletReport:
    """
    Complete analysis report — the top-level deliverable.
    Maps directly to what Question 1 of the assignment asks for.
    """
    # Identity
    wallet_address: str
    analysis_timestamp: str

    # DEX Usage
    primary_dex: str
    dex_distribution: list[DexDistribution]

    # Routing
    routing_system: str
    routing_detail: str

    # Execution Pattern
    execution_pattern: ExecutionPattern

    # PnL
    sample_pnl: SamplePnL
    cost_basis_pnl: Optional["CostBasisPnL"] = None

    # Birdeye verified (manually input)
    birdeye_30d_realized_pnl: Optional[str] = None
    birdeye_30d_total_pnl: Optional[str] = None
    birdeye_30d_volume: Optional[str] = None
    birdeye_30d_transactions: Optional[str] = None
    birdeye_win_rate: Optional[str] = None

    # Raw counts
    total_transactions_analyzed: int = 0
    time_span_seconds: int = 0
    estimated_trades_per_minute: float = 0.0
