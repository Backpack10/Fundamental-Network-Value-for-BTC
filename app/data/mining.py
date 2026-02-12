# app/data/mining.py
import requests

MEMPOOL_HASHRATE_URL = "https://mempool.space/api/v1/mining/hashrate/1y"

# BTC hashrate is typically hundreds of EH/s => hundreds of millions TH/s.
PLAUSIBLE_TH_S_MIN = 1e7   # 10 million TH/s
PLAUSIBLE_TH_S_MAX = 1e10  # 10 billion TH/s

def _choose_plausible_ths(raw_avg_hashrate: float) -> float:
    """
    Mempool's avgHashrate unit can be ambiguous across endpoints/versions.
    Try common interpretations and select the one that yields a plausible BTC TH/s range.
    """

    # Candidate interpretations:
    # - raw is H/s        => TH/s = raw / 1e12
    # - raw is kH/s       => TH/s = raw * 1e3 / 1e12 = raw / 1e9
    # - raw is MH/s       => TH/s = raw * 1e6 / 1e12 = raw / 1e6
    # - raw is GH/s       => TH/s = raw * 1e9 / 1e12 = raw / 1e3
    # - raw is TH/s       => TH/s = raw
    # - raw is PH/s       => TH/s = raw * 1e3
    # - raw is EH/s       => TH/s = raw * 1e6
    candidates = {
        "H/s":  raw_avg_hashrate / 1e12,
        "kH/s": raw_avg_hashrate / 1e9,
        "MH/s": raw_avg_hashrate / 1e6,
        "GH/s": raw_avg_hashrate / 1e3,
        "TH/s": raw_avg_hashrate,
        "PH/s": raw_avg_hashrate * 1e3,
        "EH/s": raw_avg_hashrate * 1e6,
    }

    # Pick the first candidate in plausible range
    for unit, ths in candidates.items():
        if PLAUSIBLE_TH_S_MIN <= ths <= PLAUSIBLE_TH_S_MAX:
            # Optional debug print:
            # print(f"[mining] Interpreting avgHashrate as {unit} -> {ths:.3e} TH/s")
            return float(ths)

    # If none match, choose the one closest to the plausible range (min distance in log-space)
    import math
    def logdist(x):
        if x <= 0:
            return float("inf")
        # distance to nearest boundary in log space
        if x < PLAUSIBLE_TH_S_MIN:
            return abs(math.log10(x) - math.log10(PLAUSIBLE_TH_S_MIN))
        if x > PLAUSIBLE_TH_S_MAX:
            return abs(math.log10(x) - math.log10(PLAUSIBLE_TH_S_MAX))
        return 0.0

    best_unit, best_ths = min(candidates.items(), key=lambda kv: logdist(kv[1]))
    # Optional debug print:
    # print(f"[mining] No candidate in range; using {best_unit} -> {best_ths:.3e} TH/s")
    return float(best_ths)

def get_mining_data():
    """
    Returns latest hashrate estimate normalized to TH/s.
    Free, no API key.
    """
    r = requests.get(MEMPOOL_HASHRATE_URL, timeout=20)
    r.raise_for_status()
    j = r.json()

    latest = j["hashrates"][-1]
    raw = float(latest["avgHashrate"])

    hashrate_th_s = _choose_plausible_ths(raw)

    return {"hashrate_th_s": hashrate_th_s}
