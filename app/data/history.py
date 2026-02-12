# app/data/history.py
import requests
import pandas as pd
import time
import os


BLOCKCHAIN_CHART = "https://api.blockchain.info/charts/{chart}"
COINMETRICS = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
CACHE_PATH = "data_cache/market_history.csv"



def fetch_blockchain_est_tx_value(days=3650):
    # estimated-transaction-volume-usd is on-chain transfer proxy
    r = requests.get(
        BLOCKCHAIN_CHART.format(chart="estimated-transaction-volume-usd"),
        params={"format":"json","timespan":f"{days}days","rollingAverage":"1days"},
        timeout=30
    )
    r.raise_for_status()
    j = r.json()
    df = pd.DataFrame(j["values"])
    df["date"] = pd.to_datetime(df["x"], unit="s").dt.date
    df = df.rename(columns={"y":"tx_value_usd"})[["date","tx_value_usd"]]
    return df

def fetch_coinmetrics_active_addresses(days=3650):
    r = requests.get(
        COINMETRICS,
        params={
            "assets":"btc",
            "metrics":"AdrActCnt",
            "frequency":"1d",
            "page_size": min(days, 10000)
        },
        timeout=30
    )
    r.raise_for_status()
    data = r.json()["data"]
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["time"]).dt.date
    df["active_addresses"] = pd.to_numeric(df["AdrActCnt"], errors="coerce")
    return df[["date","active_addresses"]]

def load_history(days=3650):
    df_mkt = fetch_market_history(days)
    df_tx  = fetch_blockchain_est_tx_value(days)
    df_aa  = fetch_coinmetrics_active_addresses(days)

    df = df_mkt.merge(df_tx, on="date", how="left").merge(df_aa, on="date", how="left")
    df = df.sort_values("date").reset_index(drop=True)
    df = df.dropna(subset=["price","mcap"])  # must have market data
    return df

def fetch_blockchain_price(days=3650):
    """
    Fetch BTC daily USD price from Blockchain.com (free, unlimited).
    """
    r = requests.get(
        BLOCKCHAIN_CHART.format(chart="market-price"),
        params={
            "format": "json",
            "timespan": f"{days}days",
            "rollingAverage": "1days"
        },
        timeout=30
    )
    r.raise_for_status()
    j = r.json()

    df = pd.DataFrame(j["values"])
    df["date"] = pd.to_datetime(df["x"], unit="s").dt.date
    df = df.rename(columns={"y": "price"})[["date", "price"]]
    return df

def btc_circulating_supply(date):
    """
    Deterministic BTC supply schedule.
    Approximate is sufficient for log-scale calibration.
    """
    GENESIS_YEAR = 2009
    HALVING_YEARS = [2012, 2016, 2020, 2024]

    year = date.year
    blocks_per_year = 52_560
    reward = 50.0
    supply = 0.0
    current_year = GENESIS_YEAR

    for h in HALVING_YEARS:
        years = min(year, h) - current_year
        if years > 0:
            supply += years * blocks_per_year * reward
            reward /= 2
            current_year = h

    years = year - current_year
    if years > 0:
        supply += years * blocks_per_year * reward

    return min(supply, 21_000_000)

def fetch_market_history(days=3650):
    os.makedirs("data_cache", exist_ok=True)

    # cache guard
    
    if os.path.exists(CACHE_PATH):
        try:
            df = pd.read_csv(CACHE_PATH, parse_dates=["date"])
            if (
                len(df) > 0
                and {"date", "price", "mcap"}.issubset(df.columns)
            ):
                print("Loaded cached market history (Blockchain.com)")
                return df
            else:
                print("Cache exists but is invalid — rebuilding")
        except Exception:
            print("Error loading cache — rebuilding")

    price_df = fetch_blockchain_price(days)
    price_df["supply"] = price_df["date"].apply(btc_circulating_supply)
    price_df["mcap"] = price_df["price"] * price_df["supply"]

    price_df.to_csv(CACHE_PATH, index=False)
    print(f"Saved market history → {CACHE_PATH}")
    return price_df
