# Audit & Upgrade Plan — Bitcoin Regime-Aware Fundamental Valuation Model

## WP1: Model Correctness

### 1.1 NVT Component

Findings  
- Formula: `implied_mcap = target_nvt * tx_value_usd` (app/models/nvt.py:7).  
- `target_nvt` = median historical `mcap / tx_vol` over trailing 1460‑day window (walkforward.py:34–42); no smoothing on live `tx_value_usd`.  
- Source: Blockchain.com `estimated-transaction-volume-usd` with `rollingAverage=1days` (exchange‑estimated, not pure on‑chain settlement).  
- No Lightning/off‑chain volume adjustment.

### 1.2 Network Effects / Metcalfe

Findings  
- Formula: `implied_mcap = scale * active_addresses**exponent` (network.py:4–9).  
- Adoption proxy: CoinMetrics `AdrActCnt` (daily active addresses).  
- Exponent OLS‑fitted in log‑log space: `log(mcap) = a + b*log(active_addresses)` (walkforward.py:18–32).  
- Frozen backtest: `MET_EXP = 1.001` (run_backtest.py:26) → effectively linear (n¹).  
- No documentation of why 1.001 vs n² or n¹·⁵.  
- Log‑transform and scaling are correct.

### 1.3 MVRV Component

Findings  
- Live formula: `implied_mcap = avg_price * supply * target_mvrv`, `target_mvrv = 1.8` (mvrv.py:1–3).  
- `avg_price` = arithmetic mean of sparse cached prices over 1460 days (data/data.py:91–109); not UTXO‑based.  
- Walk‑forward: `mvrv_cap = mcap * (mvrv_fair / mvrv_now)` (walkforward.py:59–61) — internally consistent but disconnected from live.  
- `price` param in `synthetic_mvrv_valuation(price, supply, avg_price, ...)` is unused (mvrv.py:1).  
- `target_mvrv = 1.8` hardcoded with no empirical justification.  
- MVRV proxy: `price / rolling_mean_price` — acceptable but understates old‑coin cost basis.

### 1.4 Production Cost

Findings  
- Formula: `annual_cost = hashrate_TH_s * efficiency_J_per_TH * 8760 / 1000 * energy_cost_$/kWh` (production.py:13–23).  
- Output = raw annual energy spend in USD used directly as implied market‑cap floor.  
- `ENERGY_COST = 0.06`, `ASIC_EFFICIENCY = 25` J/TH hardcoded (main.py:49–50).  
- No miner PnL margin; no per‑BTC conversion.  
- Backtest hashrate synthetic: `200e6 + i * 5e6` TH/s (run_backtest.py:43).  
- Production leg absent from walk‑forward: `production_cap = None` at walkforward.py:222 ⇒ `w_production = 0`.

### 1.5 Composite Valuation

Findings  
- Composite = weighted mean of non‑None, positive legs; weights renormalized (aggregator.py:31–40).  
- Regime‑prior weights duplicated: `REGIME_WEIGHTS` (aggregator.py:2–7, unused) and `DEFAULT_PRIORS` (live_params.py:5–10, operative).  
- Walk‑forward computes confidence‑adjusted weights via `confidence_weights(priors, leg_rmse, gamma=2, cap=0.45)` (walkforward.py:146–168).  
- `_cap_weights()` (aggregator.py:12–17) defined, never called.  
- `bound_valuation()` defined twice (aggregator.py:19–29 and 42–52), never called.  
- No circular dependency: regime classifier uses `mvrv_ratio = price / realized_price_proxy`.

### 1.6 Regime Classifier

Findings  
- Two divergent classifiers:  
  - Live (regime.py): thresholds 1.0 / 1.5 / 2.5; deque‑of‑7 stability (switch if candidate ≥5 of last 7).  
  - Calibration (walkforward.py:74–144): entry thresholds 1.0 / 1.7 / 2.7 / 3.2; exit 1.1 / 1.6 / 2.5 / 3.0; min 14‑day dwell.  
- `regime.py:22` returns `_REGIME_MEMORY[0]` (oldest) when stability not met → should return last confirmed regime.  
- Thresholds hardcoded; no calibration vs MVRV quantiles.

### 1.7 General

Findings  
- Bubble compression `1 / (1 + exp(0.7*(mvrv - 3.5)))` applied to `fair_price` in backtest only (run_backtest.py:69–73); absent in live (main.py).  
- `inf` values pass aggregator filter (`float("inf") > 0` is True) (aggregator.py:32).  
- Two supply formulas: iterative (history.py:77–102) vs geometric approx (build_history.py:55–58).  
- `__int__.py` typos in `calibration/`, `data/`, `data_cache/`, `scripts/` prevent package imports.

### WP1 Action Items

**P0**  
1. Fix `regime.py:22` — return last confirmed regime, not `_REGIME_MEMORY[0]`.  
2. Reconcile live and calibration regime classifiers (identical thresholds and logic).  
3. Add production leg to walk‑forward calibration (source historical hashrate via `build_history.py`).  
4. Align bubble compression: either add to live or remove from backtest (choose one and document).

**P1**  
5. Document and justify `target_mvrv = 1.8`; make it a calibrated output of walk‑forward.  
6. Align `synthetic_mvrv_valuation` signature with walk‑forward MVRV formula; remove unused `price` param.  
7. Add NVT signal smoothing (e.g., 30‑day trailing median of `tx_value_usd`) before implied cap.  
8. Filter `inf` in `aggregator.py:32`.  
9. Remove dead code: `REGIME_WEIGHTS`, `_cap_weights`, duplicate `bound_valuation`.  
10. Document Metcalfe exponent choice; consider n¹·⁵ vs fitted OLS vs n².  
11. Fix `__int__.py` → `__init__.py` in all subpackages.

**P2**  
12. Add Lightning/off‑chain volume commentary to NVT (post‑2018 distortion).  
13. Unify supply calculation across `history.py` and `build_history.py`.

---

## WP2: Backtest Upgrade

### Findings

- Current metrics (analyze_stats.py):  
  - Spearman rank correlation of `valuation_pctile` vs `ret_12m`, `ret_24m`.  
  - Bucket mean/median returns (CHEAP ≤ p25, EXPENSIVE ≥ p90).  
  - Bucket hit rates.  
- Missing: rolling IC, annualized return/vol/Sharpe, drawdown, ICIR, directional hit rate, bootstrap CIs, sub‑period splits, equity curve.  
- Percentile inconsistency:  
  - `analyze_results.py`: `(x >= current).mean()` (reverse CDF — low cheap).  
  - `analytics/percentiles.py`: `(historical < value).mean()` (standard CDF — high expensive).  
- Bubble compression applied in backtest but not live → IC not measuring live signal.

### Issues

1. IC reported as a single full‑sample number — no decay detection.  
2. No return‑based strategy simulation ⇒ no Sharpe, drawdown, equity curve.  
3. No bootstrap CI ⇒ no significance for IC.  
4. Signal vs live mismatch (bubble compression).  
5. Inconsistent percentile sign convention.

### WP2 Action Items

**P0**  
1. Fix percentile direction consistency (choose standard `(historical < value)` convention).

**P1**  
2. Add rolling IC (e.g., 36‑month window) to `analyze_stats.py`.  
3. Compute ICIR = mean(IC) / std(IC), IC t‑stat, IC hit rate.  
4. Implement long/flat strategy (long BTC when CHEAP; flat otherwise); compute:  
   - CAGR, vol, Sharpe, Sortino, Calmar  
   - Max drawdown (depth, duration, recovery)  
   - Ulcer index, profit factor, win rate  
5. Add IR vs buy‑and‑hold BTC benchmark.  
6. Add sub‑period stability split (first vs second half).  
7. Add ±1‑month signal‑shift leakage test.  
8. Add bootstrap CIs (e.g., 1000 resamples) on mean IC and Sharpe.  
9. Add regime‑conditional performance table (IC and returns per regime).  
10. Add FLAM decomposition: \( IR^* = IC \times \sqrt{BR} \), \( BR = 12 \).

**P2**  
11. Equity curve chart with drawdown subplot.  
12. Rolling IC time‑series chart.  
13. Signal‑to‑noise ratio: `var(signal) / var(residual)` from OLS of forward returns on signal.

---

## WP3: Expected Return & Fund Metrics

### Findings

- No expected return module, no Kelly sizing, no risk dashboard, no scenario analysis.  
- `main.py` outputs only: `fair_price`, `mispricing`, `mispricing_pct`, `regime`.  
- No conditional return distribution, no allocation recommendation.

### Issues

1. PM has no actionable output beyond a percentile.  
2. No position‑sizing framework.  
3. No scenario / what‑if analysis.

### WP3 Action Items

**P1**  
1. Add `expected_return.py`:  
   - Bin historical mispricing into quintiles.  
   - Report median, mean, p25/p75 of 12m and 24m forward returns per bin.  
   - Output conditional distribution for current bin.  
2. Add Kelly sizing: \( f^* \approx E[R] / E[R^2] \) using conditional distribution; report half‑Kelly; cap by max‑drawdown limit.  
3. Add risk dashboard to `main.py` output:  
   - Regime, mispricing percentile, conditional E[12m return] ± range, rolling IC z‑score (if backtest run), allocation bucket (UNDERWEIGHT / NEUTRAL / OVERWEIGHT / MAX CONVICTION).  
4. Add scenario analysis: ±20% and ±40% BTC price shocks → recompute mispricing and regime.

**P2**  
5. Fit parametric model: `forward_return = a + b * mispricing_zscore + ε` (OLS); report slope, R², confidence band.

---

## WP4: Hardcoded Values & Data Sourcing

### Findings

Hardcoded constants (excerpt):

- `ENERGY_COST = 0.06` (main.py:49, run_backtest.py:27) — partially dynamic; no free live API; Cambridge BECI annual CSV.  
- `ASIC_EFFICIENCY = 25` J/TH (main.py:50, run_backtest.py:28) — trending downward over time; can be modeled via year‑indexed lookup.  
- `target_mvrv = 1.8` (mvrv.py:1) — should be walk‑forward median.  
- `NVT_TARGET = 132.24` (run_backtest.py:24) — already in `calibration_output.csv`.  
- `MET_SCALE`, `MET_EXP` — likewise in `calibration_output.csv`.  
- `hashrate_th_s = 200e6 + i*5e6` (run_backtest.py:43) — synthetic; should be historical.  
- `BUBBLE_MVRV = 3.5`, `ALPHA = 0.7` (run_backtest.py:69–70) — ad‑hoc compression.  
- Regime thresholds in `regime.py` and `walkforward.py`.  
- Misc: `lookback_days`, `window_days`, `HALVING_YEARS`.

API robustness:  
- No rate‑limit handling in `data.py`, `history.py`, `mining.py`, `onchain.py`.  
- No fallback/cache.  
- No data‑freshness logging.

### WP4 Action Items

**P0**  
1. Add historical hashrate column to `build_history.py` using Blockchain.com or CoinMetrics; use in backtest production leg.

**P1**  
2. Parameterize `ENERGY_COST` and `ASIC_EFFICIENCY` via config/YAML; document values and sensitivity.  
3. Make `ASIC_EFFICIENCY` time‑varying via year‑indexed table (e.g., 2016:50, 2018:40, 2020:30, 2022:25, 2024:17).  
4. Add retry logic (3 attempts, exponential backoff) to all API calls.  
5. Add stale‑cache fallback; return last cached value with warning.  
6. Log data freshness (fetch timestamp + last data date) per source.  
7. Fill `requirements.txt` with pinned dependencies: `requests`, `pandas`, `numpy`, `scipy`, `matplotlib`.

**P2**  
8. Derive regime MVRV thresholds from historical percentiles (e.g., 10th/40th/75th).  
9. Extend `HALVING_YEARS` through 2028+.

---

## WP5: Architecture & Code Quality

### Findings

- Separation: data ingestion mostly in `app/data/`, but `run_backtest.py` re‑implements model logic inline.  
- Two `get_btc_onchain_data` functions: one in `data/data.py` (dead), one in `data/onchain.py` (live).  
- `run_backtest.py` does not import from `app/models/`.  
- No single pipeline entry (sequence: build_history → run_calibration → run_backtest → analyze_stats).  
- `requirements.txt` empty.  
- No tests.  
- `redme.md` typo; dead code in `aggregator.py`.

### WP5 Action Items

**P0**  
1. Rewrite `run_backtest.py` to use `app/models/` (`nvt_valuation`, `network_effects_valuation`, `synthetic_mvrv_valuation`, `production_cost_valuation`) with historical data.

**P1**  
2. Delete `get_btc_onchain_data` from `data/data.py`; keep only `onchain.py`.  
3. Create `scripts/pipeline.py` or Makefile: fetch history → calibrate → backtest → analyze.  
4. Fill `requirements.txt` with pinned versions.  
5. Add unit tests for:  
   - `nvt_valuation`, `network_effects_valuation`, `synthetic_mvrv_valuation`, `production_cost_valuation`  
   - `aggregate_value`, `detect_regime`, `confidence_weights`, percentile computation.  
6. Rename `__int__.py` → `__init__.py` in all subpackages.  
7. Add inline formula comments to `models/` and `walkforward.py`.

**P2**  
8. Rename `redme.md` → `README.md`.  
9. Remove `REGIME_WEIGHTS`, `_cap_weights`, duplicate `bound_valuation` from `aggregator.py`.

---

## Summary: Priority‑Ordered Action List

### P0 — Blockers

1. Fix `regime.py:22` — return last confirmed stable regime, not `_REGIME_MEMORY[0]`.  
2. Reconcile regime classifiers (`regime.py` vs `walkforward.py:RegimeStateMachine`).  
3. Add historical hashrate to `build_history.py`; remove synthetic ramp in `run_backtest.py`.  
4. Add production leg to walk‑forward calibration (`production_cap` not None).  
5. Remove bubble compression from backtest or add to live — make signals consistent.  
6. Rewrite `run_backtest.py` to import and call `app/models/`.  
7. Replace `target_mvrv = 1.8` with walk‑forward calibrated output.

### P1 — Important

8. Fix percentile sign convention.  
9. Add rolling IC, ICIR, IC t‑stat, IC hit rate.  
10. Implement return‑based strategy simulation and risk metrics.  
11. Add IR vs BTC benchmark.  
12. Add sub‑period split and ±1‑month leakage test.  
13. Add bootstrap CIs on IC and Sharpe.  
14. Add regime‑conditional performance table.  
15. Add FLAM decomposition.  
16. Add `expected_return.py` and Kelly sizing.  
17. Add risk dashboard and allocation bucket.  
18. Add scenario analysis.  
19. Parameterize `ENERGY_COST`/`ASIC_EFFICIENCY` + time‑varying table.  
20. Add retry logic + stale‑cache fallback.  
21. Log data freshness per source.  
22. Fill `requirements.txt`.  
23. Delete dead `get_btc_onchain_data`.  
24. Create `scripts/pipeline.py` or Makefile.  
25. Add unit tests (priority: `aggregate_value`, `detect_regime`, `nvt_valuation`, `confidence_weights`, `compute_percentile`, `production_cost_valuation`).  
26. Rename `__int__.py` → `__init__.py`.  
27. Add inline formula comments.  
28. Add NVT 30‑day smoothing in live path.  
29. Filter `inf` in `aggregator.py:32`.  
30. Add NVT Lightning/off‑chain distortion note.  
31. Remove unused `price` param from `synthetic_mvrv_valuation`.

### P2 — Nice‑to‑Have

32. Equity curve chart + drawdown subplot.  
33. Rolling IC time series.  
34. Signal‑to‑noise ratio metric.  
35. Parametric expected return model (OLS).  
36. Regime thresholds from historical percentiles.  
37. Extend `HALVING_YEARS` to 2028+.  
38. Rename `redme.md` → `README.md`.  
39. Remove remaining dead code in `aggregator.py`.

