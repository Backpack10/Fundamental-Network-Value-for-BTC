# app/live_params.py
import pandas as pd
from datetime import datetime, timezone

DEFAULT_PRIORS = {
    "capitulation": {"production": 0.35, "mvrv": 0.35, "nvt": 0.15, "network": 0.15},
    "accumulation": {"production": 0.25, "mvrv": 0.30, "nvt": 0.20, "network": 0.25},
    "expansion":    {"production": 0.15, "mvrv": 0.25, "nvt": 0.30, "network": 0.30},
    "mania":        {"production": 0.10, "mvrv": 0.25, "nvt": 0.35, "network": 0.30},
}

def load_latest_calibrated_params(path="calibration_output.csv", lookback_days=30):
    """
    Loads smoothed calibrated parameters using a rolling median
    over the last `lookback_days`.
    """
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    today = datetime.now(timezone.utc).date()
    df = df[df["date"].dt.date <= today]

    if df.empty:
        raise RuntimeError("No calibration data available.")

    # --- Select rolling window ---
    last_date = df.iloc[-1]["date"]
    window_start = last_date - pd.Timedelta(days=lookback_days)
    window = df[df["date"] >= window_start]

    # --- Smoothed scalar params ---
    nvt_target = window["nvt_target"].median()
    met_scale = window["met_scale"].median()
    met_exponent = window["met_exponent"].median()

    # --- Smoothed weights (if present) ---
    weights = {}
    for key, col in [
        ("nvt", "w_nvt"),
        ("network", "w_network"),
        ("mvrv", "w_mvrv"),
        ("production", "w_production"),
    ]:
        if col in window.columns:
            weights[key] = float(window[col].median())

    return {
        "latest_date": last_date.date().isoformat(),
        "nvt_target": float(nvt_target),
        "met_scale": float(met_scale),
        "met_exponent": float(met_exponent),
        "weights": weights,  # may still be empty → priors kick in
    }


def pick_weights_for_regime(regime: str, calibrated_weights: dict):
    """
    If calibration provided weights, use them (with minimum floors).
    Otherwise fall back to regime priors (with minimum floors).
    """
    MIN_W = 0.05  # 5% minimum per leg

    # --- Use calibrated weights if available ---
    if calibrated_weights:
        weights = calibrated_weights.copy()
    else:
        weights = DEFAULT_PRIORS.get(regime, DEFAULT_PRIORS["accumulation"]).copy()

    # --- Enforce minimum diversification ---
    for k in weights:
        weights[k] = max(weights[k], MIN_W)

    # --- Renormalize ---
    total = sum(weights.values())
    weights = {k: v / total for k, v in weights.items()}

    return weights

def load_historical_mispricing(path="calibration_output.csv"):
    """
    Reconstructs historical mispricing from calibration history.
    Requires spot price and fair price columns.
    """
    df = pd.read_csv(path)

    # Try common column names
    price_col = None
    fair_col = None

    for c in ["price", "spot_price"]:
        if c in df.columns:
            price_col = c
            break

    for c in ["fair_price", "fundamental_price"]:
        if c in df.columns:
            fair_col = c
            break

    if price_col is None or fair_col is None:
        raise RuntimeError(
            "Calibration file must contain price and fair_price columns "
            "to compute historical mispricing."
        )

    mispricing = (df[price_col] - df[fair_col]) / df[fair_col]
    return mispricing.dropna().values



