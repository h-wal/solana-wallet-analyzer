# Wallet Discovery — Candidate Scoring and Selection

**Generated:** 2026-03-09  
**Candidates evaluated:** 8 (of 15 total; others skipped for no data or \<10 SOL/USDC swaps)

---

## Recommended wallet (highest combined score)

- **Address:** `FXUp75vGn16urTBv3WUAqGccHyECwpRsedovaCVkR9cb`
- **Primary DEX:** ORCA (Orca Whirlpool)
- **SOL/USDC trades:** 615 (of 615 total)
- **Direction:** BUY 27.0% | SELL 73.0% → **Sell-dominant**
- **Volume (USD proxy):** $8,815.44
- **Trades/day (sample window):** 74.8
- **Combined score:** 51.31

**Why this wallet was chosen:**  
FXUp is the cleanest fit for the assignment:

- **Pure SOL/USDC focus:** 100% of its 615 swaps in the sample are SOL/USDC on Orca Whirlpool.  
- **Clearly one-sided:** 73% of SOL/USDC swaps are sells (one‑sided score 23.0), which is much more skewed than MfDuWeqS… (3.8) or CreQJ2t… (7.9).  
- **Consistent but not extreme activity:** ~75 SOL/USDC trades/day is active enough to be interesting, but not so extreme that it becomes unrealistic for a narrative trader profile.

By contrast, some other wallets (e.g. GRV6aYoz…, CreQJ2t…, MfDuWeqS…) have much larger USD volume and very high trades/day, but their buy/sell mix is closer to balanced and they operate across multiple protocols, which makes them less “one‑sided SOL/USDC trader” and more generalized HFT/market‑maker profiles.

---

## All candidates (by combined score)

The table below summarizes all wallets that met the minimum threshold of **≥10 SOL/USDC trades** and shows how they scored.

| Rank | Address | Primary DEX | SOL/USDC | BUY% | SELL% | One-sided | Volume (USD) | Trades/day | Combined |
|------|---------|-------------|----------|------|-------|-----------|--------------|------------|----------|
| 1 | `FXUp75vGn16u...R9cb` | ORCA     | 615  | 27.0 | 73.0 | 23.0 | $8,815    | 74.8    | **51.31** |
| 2 | `GRV6aYozLxNa...uSK5` | ORCA/RAY | 1964 | 62.2 | 37.8 | 12.2 | $4,021,058 | 32,439.2 | **41.94** |
| 3 | `avg1twbiWyaG...ZuME` | PUMP_AMM | 64   | 62.5 | 37.5 | 12.5 | $6,511    | 402.6   | **33.42** |
| 4 | `CreQJ2t94QK5...bNft` | RAYDIUM/ORCA | 577 | 42.1 | 57.9 | 7.9 | $1,500,871 | 10,332.2 | **32.88** |
| 5 | `3nMNd89AxwHU...HyyH` | UNKNOWN  | 13   | 38.5 | 61.5 | 11.5 | $8        | 197.4   | **26.14** |
| 6 | `MfDuWeqSHEqT...GVWa` | RAYDIUM/ORCA | 1016 | 46.2 | 53.8 | 3.8 | $1,222,529 | 101,600.0 | **24.69** |
| 7 | `BMnT51N4iSNh...3iLJ` | RAYDIUM  | 715  | 52.7 | 47.3 | 2.7 | $1,358,309 | 27,023.6 | **22.52** |
| 8 | `GHigB15jr7wZ...BhUc` | JUPITER  | 10   | 50.0 | 50.0 | 0.0 | $4        | 17.7    | **0.97** |

---

## Interpretation of the scores

- **FXUp75vGn16u… (Rank 1, score 51.31):**  
  Strongly sell‑dominant (73% sells) on SOL/USDC, clean Orca Whirlpool concentration, and a human‑narratable trade frequency. This is the best match for “one‑sided SOL/USDC trader” for the assignment.

- **GRV6aYozLxNa… (Rank 2, score 41.94):**  
  High‑volume buyer (62.2% buys) across Orca and Raydium with very large SOL/USDC volume. It is an excellent buy‑dominant candidate but is less cleanly focused and more “industrial/HFT” in activity than FXUp.

- **avg1twbiWyaG… (Rank 3, score 33.42):**  
  Pump‑AMM focused wallet with a clear buy skew (62.5% buys) but relatively modest volume. Interesting behaviorally, but it trades on a more niche venue and with less scale than the top two.

- **CreQJ2t94QK5… (Rank 4, score 32.88):**  
  Large Raydium/Orca SOL/USDC volume and sell‑dominant (57.9% sells), but its one‑sidedness is weaker (7.9) than FXUp and it spreads activity across multiple DEXes.

- **3nMNd89AxwHU… (Rank 5, score 26.14):**  
  Very few SOL/USDC trades (13) and tiny USD volume. The one‑sided score is decent (11.5), but the low scale makes it a poor primary subject.

- **MfDuWeqSHEqT… (Rank 6, score 24.69):**  
  Extremely high activity and volume across Raydium and Orca, but SOL/USDC is only mildly sell‑dominant (53.8% sells; one‑sided score 3.8). It’s more of a symmetric market‑maker than a clearly one‑sided trader.

- **BMnT51N4iSNh… (Rank 7, score 22.52):**  
  Substantial volume on Raydium with a slight buy skew (52.7% buys). Again, this is closer to balanced flow than strongly directional trading.

- **GHigB15jr7wZ… (Rank 8, score 0.97):**  
  Barely meets the minimum with exactly 10 SOL/USDC swaps and a perfect 50/50 buy/sell split. Useful as a control example of a non–one‑sided wallet.

---

### Score components (for reference)

- **One‑sided:** `max(buy%, sell%) − 50`  
  - 0 = perfectly balanced 50/50  
  - Higher values mean more strongly one‑sided.
- **Volume (USD):** Sum of USDC amounts in SOL/USDC swaps (proxy for volume in the sample).
- **Trades/day:** SOL/USDC trades per day over the sampled time window.
- **Combined score:**  
  \\\\( \\text{one\\_sided} \\times 2 \\\\; + \\\\; \\log(1 + \\text{volume}) \\times 0.5 \\\\; + \\\\; \\min(\\text{trades\\_per\\_day}/10, 100) \\times 0.1 \\\\)  
  This weighting makes one‑sidedness the primary driver, with volume and consistency as tie‑breakers.
