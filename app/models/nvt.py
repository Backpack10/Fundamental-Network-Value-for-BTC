# app/models/nvt.py
def nvt_valuation(tx_value_usd: float, target_nvt: float) -> float:
    if tx_value_usd <= 0:
        raise ValueError("tx_value_usd must be positive")
    if target_nvt is None or target_nvt <= 0:
        raise ValueError("target_nvt must be positive")
    return float(target_nvt) * float(tx_value_usd)
