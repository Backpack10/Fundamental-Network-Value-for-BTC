

# app/models/network.py
def network_effects_valuation(active_addresses: float, scale: float, exponent: float) -> float:
    if active_addresses <= 0:
        raise ValueError("active_addresses must be positive")
    if scale is None or scale <= 0 or exponent is None or exponent <= 0:
        raise ValueError("Invalid Metcalfe params")
    return float(scale) * (float(active_addresses) ** float(exponent))
