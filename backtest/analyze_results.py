import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

df = pd.read_csv("backtest/results.csv", parse_dates=["date"])
df = df.sort_values("date").reset_index(drop=True)

print(df.head())
print(df.tail())

# Historical percentile of mispricing
# Cheaper = lower mispricing → lower percentile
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

summary = (
    df.groupby("bucket")[["ret_12m", "ret_24m"]]
    .agg(["mean", "median", "count"])
)

print("\n=== Forward Returns by Valuation Bucket ===\n")
print(summary)
print(df.groupby("bucket")["mispricing"].median())

print("\n=== Average Forward Returns ===")
print("Overall 12m:", df["ret_12m"].mean())
print("Overall 24m:", df["ret_24m"].mean())

print("\n=== Hit Rates (Positive Returns) ===")
print(
    df.groupby("bucket")[["ret_12m", "ret_24m"]]
    .apply(lambda x: (x > 0).mean())
)



df.boxplot(column="ret_24m", by="bucket")
plt.title("24M Forward Returns by Valuation Bucket")
plt.suptitle("")
plt.show()
