# backtest/run_backtest.py
import pandas as pd
import numpy as np

from app.models.nvt import nvt_valuation
from app.models.network import network_effects_valuation
from app.models.mvrv import synthetic_mvrv_valuation
from app.models.production import production_cost_valuation
from app.regime import detect_regime
from app.aggregator import aggregate_value
from app.live_params import pick_weights_for_regime

# -------------------------
# Load data
# -------------------------
df = pd.read_csv(
    "backtest/btc_fundamental_history.csv",
    parse_dates=["date"]
).sort_values("date").reset_index(drop=True)

# -------------------------
# Frozen calibration params
# -------------------------
NVT_TARGET = 132.24
MET_SCALE = 4.28e5
MET_EXP = 1.001
ENERGY_COST = 0.06
ASIC_EFFICIENCY = 25

results = []

for i in range(48, len(df) - 24):

    row = df.iloc[i]

    price = row["price"]
    supply = row["supply"]

    realized_price = df.loc[:i, "price"].rolling(48).mean().iloc[-1]
    mvrv_ratio = price / realized_price

    # production (slow secular proxy)
    hashrate_th_s = 200e6 + i * 5e6

    production_cap = production_cost_valuation(
        hashrate_th_s=hashrate_th_s,
        energy_cost_kwh=ENERGY_COST,
        efficiency_j_per_th=ASIC_EFFICIENCY,
    )

    valuations = {
        "nvt": nvt_valuation(row["tx_value_usd"], target_nvt=NVT_TARGET),
        "network": network_effects_valuation(
            row["active_addresses"],
            scale=MET_SCALE,
            exponent=MET_EXP,
        ),
        "mvrv": synthetic_mvrv_valuation(price, supply, realized_price),
        "production": production_cap,
    }

    regime = detect_regime(mvrv_ratio)
    weights = pick_weights_for_regime(regime, calibrated_weights={})
    
    fair_cap = aggregate_value(valuations, weights)
    fair_price = fair_cap / supply

    # --- Bubble compression ---
    BUBBLE_MVRV = 3.5
    ALPHA = 0.7

    compression = 1 / (1 + np.exp(ALPHA * (mvrv_ratio - BUBBLE_MVRV)))
    fair_price *= compression

    mispricing = (price - fair_price) / fair_price



    ret_12m = df.iloc[i + 12]["price"] / price - 1
    ret_24m = df.iloc[i + 24]["price"] / price - 1

    results.append({
        "date": row["date"],
        "price": price,
        "fair_price": fair_price,
        "mispricing": mispricing,
        "regime": regime,
        "ret_12m": ret_12m,
        "ret_24m": ret_24m,
    })

out = pd.DataFrame(results)
out.to_csv("backtest/results.csv", index=False)
print("Backtest complete → backtest/results.csv")
