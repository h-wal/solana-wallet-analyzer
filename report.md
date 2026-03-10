# PnL Analysis Report
## Wallet: `2dRR9CaNrEsHm3UqZacEf8AoDuDx4NGQyMhGxG71NzkN`

**Transactions:** 5,849  
**Sample period:** 85,854 s (1.0 days)  
**Primary DEX:** JUPITER

---

## 1. Execution & Infrastructure (Assignment Requirements)

### Bundling (Jito)
```
Jito bundle usage = 0 / 5,849 = 0.00%
```

### How transactions are sent (priority fees)
```
Priority fee usage = 5,849 / 5,849 = 100.00%
Avg base fee (lamports) = 15,748.55
```

### Routing / Aggregator
```
Jupiter-routed swaps = 5,849 / 5,849 = 100.00%
Direct-to-DEX swaps  = 0 / 5,849 = 0.00%
```

### Custom bot / infrastructure signal
```
Custom bot program flagged = 0 / 5,849 = 0.00%
```

---

## 2. Flow Method (Net Stablecoin)

### Formula
```
Net Stablecoin Flow = Stablecoins Received − Stablecoins Spent
```

### Calculation
```
Stablecoins Received  = 787,528.89
Stablecoins Spent     = 366,775.99
─────────────────────────────────────
Net Stablecoin Flow   = 787,528.89 − 366,775.99 = 420,752.89
```

### SOL Net Change
```
SOL Net Change = 5.0244 SOL
```

---

## 3. Cost-Basis PnL (Audit-Grade)

### Method
- **Average-cost:** On each BUY, add to position: `cost_basis += usd_spent`
- **On SELL:** `realized_pnl += proceeds_usd − cost_for_sold`
- `cost_for_sold = amount_sold × (cost_basis_total / amount_held)`
- **Unrealized:** For each open position: `amount × last_price − cost_basis`

### Results
| Metric | Value |
|--------|-------|
| Realized PnL | $107,130.88 |
| Unrealized PnL | $-44.91 |
| **Total PnL** | $107,085.97 |
| Total Volume (USD) | $2,898,702.80 |
| Winning Trades | 757 |
| Losing Trades | 396 |
| Breakeven Trades | 129 |

### Calculation
```
Total PnL = Realized + Unrealized
          = 107,130.88 + -44.91
          = 107,085.97
```

---

## 4. Flow Summary (Reference)

| Metric | Value |
|--------|-------|
| Stablecoins Spent | $366,775.99 |
| Stablecoins Received | $787,528.89 |
| Net Stablecoin Flow | $420,752.89 |
| SOL Net Change | 5.0244 SOL |
| Unique Tokens | 104 |
| Total Volume (flow) | $1,154,304.88 |

### Open Positions (at period end)
| Mint | Amount | Cost Basis (USD) |
|------|--------|------------------|
| J1toso1uCk3RLmjo... | 15.835323 | 1,752.14 |
| 27G8MtK7VtTcCHkp... | 450.133695 | 1,688.91 |
| USD1ttGY1N17NEEH... | 19,203.367318 | 19,187.80 |
| 3NZ9JMVBmGAqocyb... | 0.012036 | 826.14 |
| 98sMhvDwXj1RQi5c... | 0.172597 | 6.05 |
| DezXAZ8z7PnrnRJj... | 1,018,551.592110 | 6.05 |
| JUPyiwrYJFskUPiH... | 653.805133 | 113.32 |
| So11111111111111... | 17.053237 | 1,466.09 |
| mSoLzYCxHdYgdzU1... | 1.456053 | 170.84 |
| Ce2gx9KGXJ6C9Mp5... | 206.264842 | 4.75 |
| 3dQTr7ror2QPKQ3G... | 562.999832 | 111.04 |
| a3W4qutoEJA4232T... | 661.963525 | 27.97 |
| 9BB6NFEcjBCtnNLF... | 755.991223 | 115.08 |
| 2zMMhcVQEXDtdE6v... | 1,682.006038 | 11.93 |
| oreoU2P8bN6jkk3j... | 0.034403 | 2.00 |
| orcaEKTdK7LKz57v... | 42.486706 | 40.67 |
| 5CvySD4GB7mrp3X5... | 37,390.934289 | 8.63 |
| fRfKGCriduzDwSud... | 414.546984 | 3.00 |
| Dfh5DzRgSvvCFDoY... | 350.137426 | 123.92 |
| EicWvteVi2fWepEz... | 7.156174 | 7.64 |
| 6p6xgHyF7AeE6TZk... | 1.506599 | 4.40 |
| jupSoLaHXQiZZTSf... | 0.107831 | 11.01 |


---

## 5. Methodology

Cost-basis accounting (average-cost method). USD values derived from swap ratios (stablecoins = $1). Realized PnL = proceeds - cost basis on each sell. Unrealized PnL = mark-to-market of open positions using last known price. Immune to double-counting from routing; handles multi-token swaps.

---

## 6. Transaction Sample (Most Recent 50 Swaps)

| Signature | Timestamp | Direction | In (amount symbol) | Out (amount symbol) | DEX | Agg | Jito | PF | Bot |
|----------|-----------|-----------|---------------------|----------------------|-----|-----|------|----|-----|
| 2cWAHgEU... | 1773137001 | buy | 32.4606 USDC | 32.4785 USD1ttGY... | Jupiter V6 | Y | N | Y | N |
| 2WDYXxGX... | 1773137001 | unknown | 0.1000 J1toso1u... | 0.1000 J1toso1u... | Jupiter V6 | Y | N | Y | N |
| 4WZaLDQx... | 1773137001 | buy | 19.4451 USDT | 19.4451 USDT | Jupiter V6 | Y | N | Y | N |
| 3XGutk6L... | 1773136998 | buy | 33.3859 USDT | 33.3859 USDT | Jupiter V6 | Y | N | Y | N |
| 4xXtFMh3... | 1773136992 | buy | 19.4537 USDC | 19.4537 USDC | Jupiter V6 | Y | N | Y | N |
| 2PjunRdv... | 1773136987 | buy | 16.0169 USDC | 16.0169 USDC | Jupiter V6 | Y | N | Y | N |
| DP1pHoV1... | 1773136987 | buy | 16.0169 USDC | 16.0169 USDC | Jupiter V6 | Y | N | Y | N |
| 4XyjdDLs... | 1773136977 | buy | 32.4709 USDC | 32.4892 USD1ttGY... | Jupiter V6 | Y | N | Y | N |
| 2ZcG84sp... | 1773136977 | buy | 4.4226 USDT | 4.4226 USDT | Jupiter V6 | Y | N | Y | N |
| 3krsW5fN... | 1773136977 | buy | 11.0539 USDC | 11.0535 USDT | Jupiter V6 | Y | N | Y | N |
| 46y4hxcK... | 1773136967 | buy | 74.0546 USDT | 74.0546 USDT | Jupiter V6 | Y | N | Y | N |
| 2PFLY9bo... | 1773136960 | buy | 0.9696 USDC | 0.9696 USDC | Jupiter V6 | Y | N | Y | N |
| bJjcKyg6... | 1773136958 | buy | 33.3438 USDT | 33.3438 USDT | Jupiter V6 | Y | N | Y | N |
| 41SiAFbk... | 1773136952 | buy | 33.3477 USDT | 33.3477 USDT | Jupiter V6 | Y | N | Y | N |
| 3hoS5vE8... | 1773136944 | buy | 15.9937 USDC | 15.9937 USDC | Jupiter V6 | Y | N | Y | N |
| 3TaYkFED... | 1773136943 | buy | 15.9926 USDC | 15.9926 USDC | Jupiter V6 | Y | N | Y | N |
| 5ug9kpcC... | 1773136922 | buy | 96.1753 USDC | 96.1753 USDC | Jupiter V6 | Y | N | Y | N |
| 3Te9HukF... | 1773136922 | buy | 15.9936 USDC | 15.9936 USDC | Jupiter V6 | Y | N | Y | N |
| TSgK8iUc... | 1773136920 | buy | 15.9877 USDC | 15.9877 USDC | Jupiter V6 | Y | N | Y | N |
| 34JiveFK... | 1773136900 | buy | 33.3423 USDT | 33.3423 USDT | Jupiter V6 | Y | N | Y | N |
| yE7pXqgP... | 1773136900 | buy | 25.5173 USDC | 25.5172 USDC | Jupiter V6 | Y | N | Y | N |
| keNsfYKZ... | 1773136900 | buy | 21.9756 USDC | 21.9756 USDC | Jupiter V6 | Y | N | Y | N |
| 2fVP7kmw... | 1773136900 | buy | 21.9747 USDC | 21.9747 USDC | Jupiter V6 | Y | N | Y | N |
| 5D8cjDif... | 1773136900 | buy | 15.9845 USDT | 15.9845 USDT | Jupiter V6 | Y | N | Y | N |
| 2yS5ej38... | 1773136899 | buy | 21.9766 USDC | 21.9766 USDC | Jupiter V6 | Y | N | Y | N |
| 4kjqXgES... | 1773136888 | buy | 33.3554 USDT | 33.3554 USDT | Jupiter V6 | Y | N | Y | N |
| 5eMjJWVZ... | 1773136861 | buy | 50.2304 USDT | 50.2304 USDT | Jupiter V6 | Y | N | Y | N |
| 3uvGqMPV... | 1773136861 | buy | 15.9983 USDC | 15.9983 USDC | Jupiter V6 | Y | N | Y | N |
| tRSjfvcW... | 1773136841 | buy | 33.3157 USDT | 33.3157 USDT | Jupiter V6 | Y | N | Y | N |
| 52wLCipc... | 1773136840 | buy | 26.9765 USDC | 26.9765 USDC | Jupiter V6 | Y | N | Y | N |
| 5JSbQLVP... | 1773136838 | buy | 32.4290 USDC | 32.4476 USD1ttGY... | Jupiter V6 | Y | N | Y | N |
| Xsghnecd... | 1773136838 | buy | 21.9814 USDC | 21.9814 USDC | Jupiter V6 | Y | N | Y | N |
| 5GTA7g6L... | 1773136838 | buy | 21.9824 USDC | 21.9824 USDC | Jupiter V6 | Y | N | Y | N |
| 5g5j3TnF... | 1773136838 | buy | 11.0392 USDC | 11.0388 USDT | Jupiter V6 | Y | N | Y | N |
| 5QCMufSA... | 1773136836 | buy | 33.3234 USDT | 33.3234 USDT | Jupiter V6 | Y | N | Y | N |
| 3uFdWT5Z... | 1773136836 | buy | 33.3564 USDT | 33.3564 USDT | Jupiter V6 | Y | N | Y | N |
| 3EXWzCqu... | 1773136814 | buy | 15.9963 USDT | 15.9963 USDT | Jupiter V6 | Y | N | Y | N |
| snJhLBvY... | 1773136814 | buy | 14.7096 USDC | 14.7096 USDC | Jupiter V6 | Y | N | Y | N |
| 58vbMT9T... | 1773136801 | unknown | 2,322.6195 DEffWzJy... | 2,322.6195 DEffWzJy... | Jupiter V6 | Y | N | Y | N |
| YJnSPsXj... | 1773136799 | unknown | 1,772.8981 766whddp... | 1,772.8981 766whddp... | Jupiter V6 | Y | N | Y | N |
| 4THpP9BP... | 1773136795 | buy | 19.4417 USDC | 19.4417 USDC | Jupiter V6 | Y | N | Y | N |
| 2fG86X5R... | 1773136795 | sell | 0.0006 cbbtcf3a... | 44.8250 USDC | Jupiter V6 | Y | N | Y | N |
| 2tEPFvsE... | 1773136795 | buy | 4.4190 USDC | 4.4190 USDC | Jupiter V6 | Y | N | Y | N |
| 2mWo8Ywv... | 1773136791 | buy | 14.7101 USDC | 14.7101 USDC | Jupiter V6 | Y | N | Y | N |
| RuVEv45B... | 1773136778 | buy | 33.3300 USDT | 33.3300 USDT | Jupiter V6 | Y | N | Y | N |
| 2j4JCxuS... | 1773136766 | buy | 25.5354 USDC | 25.5354 USDC | Jupiter V6 | Y | N | Y | N |
| 2ZAF2Dbx... | 1773136718 | buy | 50.2418 USDT | 50.2418 USDT | Jupiter V6 | Y | N | Y | N |
| JAvPyw1g... | 1773136714 | unknown | 5.0026 USD1ttGY... | 185.5204 8opvqaWy... | Jupiter V6 | Y | N | Y | N |
| 3H2qFr3Y... | 1773136698 | buy | 25.5360 USDC | 25.5360 USDC | Jupiter V6 | Y | N | Y | N |
| 4FAA8pvs... | 1773136698 | buy | 33.3657 USDT | 33.3657 USDT | Jupiter V6 | Y | N | Y | N |
