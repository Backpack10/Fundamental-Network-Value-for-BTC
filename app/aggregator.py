# app/aggregator.py
REGIME_WEIGHTS = {
    "capitulation": {"production": 0.35, "mvrv": 0.35, "nvt": 0.15, "network": 0.15},
    "accumulation": {"production": 0.25, "mvrv": 0.30, "nvt": 0.20, "network": 0.25},
    "expansion": {"nvt": 0.30, "network": 0.30, "mvrv": 0.25, "production": 0.15},
    "mania": {"nvt": 0.35, "network": 0.30, "mvrv": 0.25, "production": 0.10},
}

MAX_MODEL_WEIGHT = 0.40  # cap any single leg
MIN_MODEL_WEIGHT = 0.10  # optional floor when available

def _cap_weights(weights: dict) -> dict:
    capped = {}
    for k, w in weights.items():
        capped[k] = min(float(w), MAX_MODEL_WEIGHT)
    s = sum(capped.values())
    return {k: v / s for k, v in capped.items()} if s > 0 else capped

def bound_valuation(cap, spot_price, supply, low=0.3, high=3.0):
    """
    Bounds a valuation to a multiple of current price.
    Prevents pathological outputs.
    """
    price = cap / supply
    min_price = spot_price * low
    max_price = spot_price * high

    bounded_price = max(min(price, max_price), min_price)
    return bounded_price * supply

def aggregate_value(valuations: dict, weights: dict) -> float:
    clean = {k: float(v) for k, v in valuations.items() if v is not None and v > 0}
    w = {k: float(weights.get(k, 0.0)) for k in clean.keys()}

    s = sum(w.values())
    if s <= 0:
        raise RuntimeError("No valid weights for aggregation.")
    w = {k: v / s for k, v in w.items()}

    return sum(clean[k] * w[k] for k in clean.keys())

def bound_valuation(cap, spot_price, supply, low=0.3, high=3.0):
    """
    Bounds a valuation to a multiple of current price.
    Prevents pathological outputs.
    """
    price = cap / supply
    min_price = spot_price * low
    max_price = spot_price * high

    bounded_price = max(min(price, max_price), min_price)
    return bounded_price * supply

