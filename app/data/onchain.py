# app/data/onchain.py
import requests
from app.data.history import (
    fetch_blockchain_est_tx_value,
    fetch_coinmetrics_active_addresses,
)


COINMETRICS_URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"

def get_active_addresses(days=30):
    """
    Returns average active addresses over the past N days.
    Free Coin Metrics community endpoint.
    """
    r = requests.get(
        COINMETRICS_URL,
        params={
            "assets": "btc",
            "metrics": "AdrActCnt",
            "frequency": "1d",
            "page_size": days
        },
        timeout=20
    )
    r.raise_for_status()
    data = r.json()["data"]

    values = [float(d["AdrActCnt"]) for d in data if d["AdrActCnt"]]
    if not values:
        raise RuntimeError("No active address data returned")

    return sum(values) / len(values)
def get_btc_onchain_data():
    """
    Returns latest on-chain fundamentals needed for live valuation.
    """
    tx_df = fetch_blockchain_est_tx_value(days=2)
    aa_df = fetch_coinmetrics_active_addresses(days=2)

    tx_value = tx_df.iloc[-1]["tx_value_usd"]
    active_addresses = aa_df.iloc[-1]["active_addresses"]

    return {
        "tx_value_usd": float(tx_value),
        "active_addresses": float(active_addresses),
    }
