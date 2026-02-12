def synthetic_mvrv_valuation(price, supply, avg_price, target_mvrv=1.8):
    realized_cap = avg_price * supply
    return realized_cap * target_mvrv
