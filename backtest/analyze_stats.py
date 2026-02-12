# backtest/analyze_stats.py
import pandas as pd
import numpy as np
from scipy.stats import spearmanr

# -------------------------
# Load results
# -------------------------
df = pd.read_csv("backtest/results.csv", parse_dates=["date"])
df = df.dropna().reset_index(drop=True)

print(df.head())
print("\nRows:", len(df))

# -------------------------
# Valuation percentiles
# -------------------------
df["valuation_pctile"] = (
    df["mispricing"]
    .expanding()
    .apply(lambda x: (x >= x.iloc[-1]).mean())
)

def bucket(p):
    if p <= 0.25:
        return "CHEAP"
    elif p >= 0.90:
        return "EXPENSIVE"
    else:
        return "NEUTRAL"

df["bucket"] = df["valuation_pctile"].apply(bucket)

# -------------------------
# Rank correlation (correct metric)
# -------------------------
rho_12m, p_12m = spearmanr(df["valuation_pctile"], df["ret_12m"])
rho_24m, p_24m = spearmanr(df["valuation_pctile"], df["ret_24m"])

print("\n=== RANK CORRELATION (Spearman) ===")
print(f"Valuation percentile vs 12m return: rho={rho_12m:.3f}, p={p_12m:.3f}")
print(f"Valuation percentile vs 24m return: rho={rho_24m:.3f}, p={p_24m:.3f}")

# -------------------------
# Bucket performance (PRIMARY RESULT)
# -------------------------
bucket_stats = (
    df
    .groupby("bucket")[["ret_12m", "ret_24m"]]
    .agg(["mean", "median", "count"])
)

print("\n=== FORWARD RETURNS BY VALUATION BUCKET ===")
print(bucket_stats)

# -------------------------
# Hit rates
# -------------------------
hit_rates = (
    df
    .groupby("bucket")[["ret_12m", "ret_24m"]]
    .apply(lambda x: (x > 0).mean())
)

print("\n=== HIT RATES (Positive Returns) ===")
print(hit_rates)

# -------------------------
# Regime interaction (SECONDARY)
# -------------------------
regime_stats = (
    df
    .groupby("regime")[["ret_12m", "ret_24m"]]
    .agg(["mean", "median", "count"])
)

print("\n=== PERFORMANCE BY REGIME ===")
print(regime_stats)

print("\n=== REGIME COUNTS ===")
print(df["regime"].value_counts())
