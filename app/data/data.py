import requests
import csv
import os
from statistics import mean
from datetime import datetime

CACHE_PATH = "data_cache/btc_prices.csv"
COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/bitcoin"

BLOCKCHAIN_CHART = "https://api.blockchain.info/charts/{chart}"
# docs: https://www.blockchain.com/api/charts_api  (no key)

def _ensure_cache_header():
    os.makedirs("data_cache", exist_ok=True)
    if not os.path.exists(CACHE_PATH) or os.path.getsize(CACHE_PATH) == 0:
        with open(CACHE_PATH, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "price"])

def get_btc_live_market_data():
    """
    Market data only (exchange-based).
    CoinGecko total_volume is exchange trading volume (rolling 24h).
    """
    r = requests.get(
        COINGECKO_URL,
        params={
            "localization": "false",
            "tickers": "false",
            "market_data": "true",
            "community_data": "false",
            "developer_data": "false",
            "sparkline": "false",
        },
        timeout=20
    )
    r.raise_for_status()
    j = r.json()["market_data"]

    return {
        "price": j["current_price"]["usd"],
        "supply": j["circulating_supply"],
        "exchange_volume_24h": j["total_volume"]["usd"],
    }

def get_blockchain_chart_latest(chart_name: str, timespan: str = "30days"):
    """
    Pull last point from Blockchain.com Charts API (free).
    """
    r = requests.get(
        BLOCKCHAIN_CHART.format(chart=chart_name),
        params={"format": "json", "timespan": timespan, "rollingAverage": "1days"},
        timeout=20
    )
    r.raise_for_status()
    j = r.json()
    values = j.get("values", [])
    if not values:
        raise RuntimeError(f"No values returned for chart {chart_name}")
    return values[-1]["y"]

def get_btc_onchain_data():
    """
    On-chain fundamentals (NOT exchange trading volume).
    """
    tx_value_usd = get_blockchain_chart_latest("estimated-transaction-volume-usd", "60days")
    tx_count = get_blockchain_chart_latest("n-transactions", "60days")
    return {
        "tx_value_usd": float(tx_value_usd),
        "tx_count": float(tx_count),
    }

def update_btc_price_cache():
    """
    Appends current BTC price to local cache with headers.
    """
    _ensure_cache_header()
    url = "https://api.coingecko.com/api/v3/simple/price"
    r = requests.get(url, params={"ids": "bitcoin", "vs_currencies": "usd"}, timeout=15)
    r.raise_for_status()

    price = float(r.json()["bitcoin"]["usd"])
    timestamp = int(datetime.utcnow().timestamp())

    with open(CACHE_PATH, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, price])

    return price

def get_btc_realized_price_proxy(window_days=1460):
    """
    Realized price proxy using rolling mean of cached prices.
    """
    _ensure_cache_header()

    cutoff = int(datetime.utcnow().timestamp()) - window_days * 86400
    prices = []

    with open(CACHE_PATH, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if int(row["timestamp"]) >= cutoff:
                prices.append(float(row["price"]))

    if len(prices) < 12:
        raise RuntimeError("Not enough cached data to compute realized price proxy.")

    return mean(prices)
