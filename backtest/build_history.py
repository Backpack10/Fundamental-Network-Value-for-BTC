# backtest/build_history.py
import pandas as pd
import numpy as np
import os
import time
import requests

# -------------------------
# URLs (free)
# -------------------------
BLOCKCHAIN_CHART = "https://api.blockchain.info/charts/{chart}"
COINMETRICS = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"

OUT_PATH = "backtest/btc_fundamental_history.csv"
os.makedirs("backtest", exist_ok=True)

# -------------------------
# Helpers
# -------------------------
def fetch_blockchain_chart(chart, days=6000):
    r = requests.get(
        BLOCKCHAIN_CHART.format(chart=chart),
        params={"format": "json", "timespan": f"{days}days"},
        timeout=30,
    )
    r.raise_for_status()
    j = r.json()
    df = pd.DataFrame(j["values"])
    df["date"] = pd.to_datetime(df["x"], unit="s")
    df = df.rename(columns={"y": chart})
    return df[["date", chart]]

def fetch_active_addresses():
    r = requests.get(
        COINMETRICS,
        params={
            "assets": "btc",
            "metrics": "AdrActCnt",
            "frequency": "1d",
            "page_size": 10000,
        },
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()["data"]
    df = pd.DataFrame(data)

    # Normalize timezone → naive UTC
    df["date"] = pd.to_datetime(df["time"], utc=True).dt.tz_localize(None)

    df["active_addresses"] = pd.to_numeric(df["AdrActCnt"], errors="coerce")
    return df[["date", "active_addresses"]]


def btc_supply(date):
    # deterministic approximation (good enough monthly)
    years = (date - pd.Timestamp("2009-01-01")).days / 365.25
    supply = min(21_000_000, 50 * 52560 * (1 - 0.5 ** (years / 4)))
    return supply

# -------------------------
# Build dataset
# -------------------------
if os.path.exists(OUT_PATH):
    print(f"History already exists → {OUT_PATH}")
    exit(0)

print("Fetching BTC price...")
price = fetch_blockchain_chart("market-price")

print("Fetching on-chain tx value...")
tx_value = fetch_blockchain_chart("estimated-transaction-volume-usd")

print("Fetching active addresses...")
addresses = fetch_active_addresses()

# -------------------------
# Merge & resample monthly
# -------------------------
df = price.merge(tx_value, on="date", how="inner")
df = df.merge(addresses, on="date", how="left")

df = df.rename(columns={
    "market-price": "price",
    "estimated-transaction-volume-usd": "tx_value_usd",
})

df = df.set_index("date").resample("MS").mean().dropna()

df["supply"] = df.index.to_series().apply(btc_supply)

df = df.reset_index()

df.to_csv(OUT_PATH, index=False)
print(f"Saved → {OUT_PATH}")
