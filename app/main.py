# app/main.py
from app.analytics.percentiles import compute_percentile
from app.live_params import load_historical_mispricing

from datetime import datetime

from app.data.data import (
    get_btc_live_market_data,
    update_btc_price_cache,
    get_btc_realized_price_proxy,
)




from app.data.onchain import get_btc_onchain_data 
from app.data.mining import get_mining_data


from app.models.nvt import nvt_valuation
from app.models.network import network_effects_valuation
from app.models.production import production_cost_valuation
from app.models.mvrv import synthetic_mvrv_valuation

from app.regime import detect_regime
from app.aggregator import aggregate_value
from app.live_params import load_latest_calibrated_params, pick_weights_for_regime


def run_model():
    # --- Load calibrated parameters / weights ---
    calib = load_latest_calibrated_params("calibration_output.csv")
    nvt_target = calib["nvt_target"]
    met_scale = calib["met_scale"]
    met_exp = calib["met_exponent"]

    # --- Live data ---
    market = get_btc_live_market_data()
    onchain = get_btc_onchain_data()
    mining = get_mining_data()

    update_btc_price_cache()
    realized_price = get_btc_realized_price_proxy()

    price = market["price"]
    supply = market["supply"]

    # --- Production floor (security anchor) ---
    ENERGY_COST = 0.06
    ASIC_EFFICIENCY = 25
     
    

    
    production_cap = production_cost_valuation(
    hashrate_th_s=mining["hashrate_th_s"],
    energy_cost_kwh=ENERGY_COST,
    efficiency_j_per_th=ASIC_EFFICIENCY,
)


    # --- Network adoption ---
    active_addresses = onchain["active_addresses"]


    # --- Valuation legs (all return implied market cap USD) ---
    valuations = {
        "nvt": nvt_valuation(onchain["tx_value_usd"], target_nvt=nvt_target),
        "network": network_effects_valuation(active_addresses, scale=met_scale, exponent=met_exp),
        "mvrv": synthetic_mvrv_valuation(price, supply, realized_price),
        "production": production_cap,
    }

    # --- Regime ---
    mvrv_ratio = price / realized_price
    regime = detect_regime(mvrv_ratio)

    # --- Weights: calibrated confidence weights if available; else priors ---
    weights = pick_weights_for_regime(regime, calib["weights"])

    fair_cap = aggregate_value(valuations, weights)
    fair_price = fair_cap / supply

    # --- Historical valuation percentile ---
    mispricing = (price - fair_price) / fair_price

    hist_mispricing = load_historical_mispricing()
    mispricing_pct = compute_percentile(mispricing, hist_mispricing)

    if mispricing_pct is not None:
        if mispricing_pct <= 0.20:
            valuation_state = "CHEAP"
        elif mispricing_pct >= 0.80:
            valuation_state = "EXPENSIVE"
        else:
            valuation_state = "NEUTRAL"
    else:
        valuation_state = "UNKNOWN"

  
 



    # --- Output ---
    print("\n================ BTC LIVE MODEL (CALIBRATED) ================\n")
    print(f"Timestamp            : {datetime.utcnow()} UTC")
    print(f"Calibration date     : {calib['latest_date']}")
    print(f"Spot Price           : ${price:,.2f}")
    print(f"Supply               : {supply:,.0f} BTC")
    print(f"Realized Price Proxy : ${realized_price:,.2f}")
    print(f"MVRV                 : {mvrv_ratio:.2f}")
    print(f"Regime               : {regime.upper()}\n")

    print("--- Calibrated Params ---")
    print(f"NVT target           : {nvt_target:.2f}")
    print(f"Metcalfe scale       : {met_scale:.3e}")
    print(f"Metcalfe exponent    : {met_exp:.3f}\n")

    print("--- Weights ---")
    for k, v in weights.items():
        print(f"{k:<10}: {v:.2%}")

    print("\n--- Legs (Per BTC) ---")
    for name, cap in valuations.items():
        print(f"{name.upper():<12}: ${(cap / supply):,.2f}")

    print("\n--- Output ---")
    print(f"Fair Market Cap      : ${fair_cap:,.0f}")
    print(f"Fair Price           : ${fair_price:,.2f}")
    print(f"Mispricing           : {(price - fair_price) / fair_price:.2%}")
    print(f"Valuation Percentile : {mispricing_pct:.1%}")
    print(f"Valuation State      : {valuation_state}")

    print("\n=============================================================\n")


if __name__ == "__main__":
    run_model()
