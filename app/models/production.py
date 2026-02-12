# app/models/production.py
def production_cost_valuation(
    hashrate_th_s,
    energy_cost_kwh,
    efficiency_j_per_th,
):
    """
    Returns IMPLIED NETWORK MARKET CAP FLOOR (USD)
    based on miner energy economics.
    """

    # Power usage (Watts)
    watts = hashrate_th_s * efficiency_j_per_th

    # Annual energy consumption
    annual_energy_kwh = watts * 24 * 365 / 1000

    # Annual electricity cost (USD)
    annual_cost_usd = annual_energy_kwh * energy_cost_kwh

    # IMPORTANT:
    # Production is a NETWORK-level floor, not per-BTC
    return annual_cost_usd
