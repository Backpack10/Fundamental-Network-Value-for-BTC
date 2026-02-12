# app/calibration/walkforward.py
import math
import numpy as np
import pandas as pd

# ----- regime priors (starting point; confidence will adapt them) -----
REGIME_PRIORS = {
    "capitulation": {"production": 0.35, "mvrv": 0.35, "nvt": 0.15, "network": 0.15},
    "accumulation": {"production": 0.25, "mvrv": 0.30, "nvt": 0.20, "network": 0.25},
    "expansion":    {"production": 0.15, "mvrv": 0.25, "nvt": 0.30, "network": 0.30},
    "mania":        {"production": 0.10, "mvrv": 0.25, "nvt": 0.35, "network": 0.30},
}

def realized_price_proxy(prices: pd.Series, window=1460):
    # 4y rolling mean as “realized-ish” proxy (cheap, stable)
    return prices.rolling(window, min_periods=max(60, window//10)).mean()

def fit_metcalfe(train: pd.DataFrame):
    # log(mcap) = a + b log(active_addresses)
    x = train["active_addresses"].astype(float)
    y = train["mcap"].astype(float)
    m = train.dropna(subset=["active_addresses","mcap"])
    if len(m) < 120:
        return None

    lx = np.log(m["active_addresses"].values)
    ly = np.log(m["mcap"].values)

    b, a = np.polyfit(lx, ly, 1)  # ly ≈ a + b*lx
    scale = float(np.exp(a))
    exponent = float(b)
    return scale, exponent

def fit_nvt_target(train: pd.DataFrame):
    m = train.dropna(subset=["mcap","tx_value_usd"])
    if len(m) < 120:
        return None
    ratio = m["mcap"].astype(float) / m["tx_value_usd"].astype(float)
    ratio = ratio.replace([np.inf, -np.inf], np.nan).dropna()
    if len(ratio) < 120:
        return None
    return float(ratio.median())

def implied_caps_row(row, nvt_target, met_scale, met_exp, production_cap=None):
    # NVT leg
    nvt_cap = None
    if row["tx_value_usd"] and row["tx_value_usd"] > 0 and nvt_target:
        nvt_cap = float(nvt_target) * float(row["tx_value_usd"])

    # Network leg (Metcalfe)
    net_cap = None
    if row["active_addresses"] and row["active_addresses"] > 0 and met_scale and met_exp:
        net_cap = float(met_scale) * (float(row["active_addresses"]) ** float(met_exp))

    # MVRV-ish leg: market cap anchored to realized proxy
    # implied cap = mvrv_fair * realized_cap_proxy
    # realized_cap_proxy ≈ realized_price * supply, but we don't have supply history reliably free,
    # so we anchor to market cap via the realized ratio: implied_mcap ≈ mcap * (mvrv_fair / mvrv_now)
    mvrv_cap = None
    if row.get("mvrv_now") and row.get("mvrv_fair"):
        mvrv_cap = float(row["mcap"]) * float(row["mvrv_fair"]) / float(row["mvrv_now"])

    # Production leg (optional in history; you can add later with difficulty/hashrate history)
    prod_cap = production_cap

    return {
        "nvt_cap": nvt_cap,
        "network_cap": net_cap,
        "mvrv_cap": mvrv_cap,
        "production_cap": prod_cap,
    }

# -------- Hysteresis regime state machine --------
class RegimeStateMachine:
    def __init__(self, min_days=14):
        self.state = None
        self.days_in_state = 0
        self.min_days = min_days

        # Entry / exit thresholds on MVRV proxy
        self.enter = {
            "capitulation": 1.00,
            "accumulation": 1.70,
            "expansion":    2.70,
            "mania":        3.20,
        }
        self.exit = {
            # exit thresholds are "buffered" (hysteresis)
            "capitulation": 1.10,
            "accumulation": 1.60,
            "expansion":    2.50,
            "mania":        3.00,
        }

    def step(self, mvrv_now: float):
        if self.state is None:
            self.state = self._classify(mvrv_now)
            self.days_in_state = 1
            return self.state

        # enforce minimum time in regime
        if self.days_in_state < self.min_days:
            self.days_in_state += 1
            return self.state

        # allow switching only if mvrv crosses buffered exit/entry logic
        new = self._classify_hysteresis(mvrv_now)
        if new != self.state:
            self.state = new
            self.days_in_state = 1
        else:
            self.days_in_state += 1
        return self.state

    def _classify(self, m):
        if m < self.enter["capitulation"]:
            return "capitulation"
        elif m < self.enter["accumulation"]:
            return "accumulation"
        elif m < self.enter["expansion"]:
            return "expansion"
        else:
            return "mania"

    def _classify_hysteresis(self, m):
        s = self.state

        if s == "capitulation":
            return "accumulation" if m >= self.exit["capitulation"] else "capitulation"

        if s == "accumulation":
            if m < self.enter["capitulation"]:
                return "capitulation"
            return "expansion" if m >= self.enter["accumulation"] else "accumulation"

        if s == "expansion":
            if m < self.exit["accumulation"]:
                return "accumulation"
            return "mania" if m >= self.enter["expansion"] else "expansion"

        if s == "mania":
            return "expansion" if m < self.exit["mania"] else "mania"

        return self._classify(m)

def confidence_weights(priors: dict, leg_rmse: dict, gamma=2.0, eps=1e-6, cap=0.45):
    # confidence = 1/(rmse+eps)
    conf = {}
    for k, p in priors.items():
        rmse = leg_rmse.get(k, None)
        if rmse is None or not np.isfinite(rmse):
            conf[k] = 0.0
        else:
            conf[k] = (1.0 / (rmse + eps)) ** gamma

    w_raw = {k: priors[k] * conf.get(k, 0.0) for k in priors.keys()}
    s = sum(w_raw.values())
    if s <= 0:
        # fallback to priors
        w = priors.copy()
    else:
        w = {k: v / s for k, v in w_raw.items()}

    # cap single-leg dominance, then renormalize
    w = {k: min(v, cap) for k, v in w.items()}
    s2 = sum(w.values())
    w = {k: v / s2 for k, v in w.items()} if s2 > 0 else w
    return w

def walk_forward_calibrate(df: pd.DataFrame,
                           train_days=1460,
                           min_train=365,
                           err_window=180,
                           band_window=365,
                           cheap_p=0.20,
                           expensive_p=0.80):
    df = df.copy()
    df["realized_px"] = realized_price_proxy(df["price"])
    df["mvrv_now"] = df["price"] / df["realized_px"]

    # mvrv_fair: use rolling median of mvrv_now in train window (per day)
    # This keeps the mvrv leg anchored and avoids hardcoded constants.
    df["mvrv_fair"] = df["mvrv_now"].rolling(train_days, min_periods=min_train).median()

    sm = RegimeStateMachine(min_days=14)

    # storage
    out = []
    # rolling error buffers per leg
    err_hist = {k: [] for k in ["nvt","network","mvrv","production"]}

    for i in range(len(df)):
        row = df.iloc[i]
        date = row["date"]

        # must have realized proxy available to start regimes and mvrv leg
        if not np.isfinite(row["mvrv_now"]) or not np.isfinite(row["mvrv_fair"]):
            continue

        # training window
        start = max(0, i - train_days)
        train = df.iloc[start:i].dropna(subset=["mcap","tx_value_usd","active_addresses","mvrv_now","mvrv_fair"])

        if len(train) < min_train:
            continue

        nvt_target = fit_nvt_target(train)
        met = fit_metcalfe(train)
        if met is None or nvt_target is None:
            continue
        met_scale, met_exp = met

        # regime with hysteresis
        regime = sm.step(float(row["mvrv_now"]))
        priors = REGIME_PRIORS[regime]

        implied = implied_caps_row(
            row=row,
            nvt_target=nvt_target,
            met_scale=met_scale,
            met_exp=met_exp,
            production_cap=None
        )

        # compute trailing RMSE for confidence (log-space)
        leg_rmse = {}
        for leg, cap_key in [("nvt","nvt_cap"),("network","network_cap"),("mvrv","mvrv_cap"),("production","production_cap")]:
            series = err_hist[leg][-err_window:]
            leg_rmse[leg] = float(np.sqrt(np.mean(np.array(series)**2))) if len(series) >= 30 else None

        w = confidence_weights(priors, leg_rmse, gamma=2.0, cap=0.45)

        # aggregate (ignore missing legs and renormalize)
        legs = {
            "nvt": implied["nvt_cap"],
            "network": implied["network_cap"],
            "mvrv": implied["mvrv_cap"],
            "production": implied["production_cap"],
        }
        valid = {k: v for k, v in legs.items() if v is not None and np.isfinite(v) and v > 0}
        w2 = {k: w.get(k, 0.0) for k in valid.keys()}
        s = sum(w2.values())
        if s == 0:
            continue
        w2 = {k: v / s for k, v in w2.items()}

        fair_cap = sum(valid[k] * w2[k] for k in valid.keys())
        fair_price = fair_cap / (row["mcap"] / row["price"])  # supply proxy = mcap/price

        # update error history (log error vs realized mcap)
        for leg, cap in valid.items():
            e = float(np.log(row["mcap"]) - np.log(cap))
            err_hist[leg].append(e)

        mispricing_ratio = float(row["price"] / fair_price)

        out.append({
            "date": date,
            "price": float(row["price"]),
            "mcap": float(row["mcap"]),
            "tx_value_usd": float(row["tx_value_usd"]) if pd.notna(row["tx_value_usd"]) else np.nan,
            "active_addresses": float(row["active_addresses"]) if pd.notna(row["active_addresses"]) else np.nan,
            "mvrv_now": float(row["mvrv_now"]),
            "regime": regime,
            "nvt_target": float(nvt_target),
            "met_scale": float(met_scale),
            "met_exponent": float(met_exp),
            "w_nvt": float(w2.get("nvt", 0.0)),
            "w_network": float(w2.get("network", 0.0)),
            "w_mvrv": float(w2.get("mvrv", 0.0)),
            "w_production": float(w2.get("production", 0.0)),
            "fair_cap": float(fair_cap),
            "fair_price": float(fair_price),
            "mispricing_ratio": float(mispricing_ratio),
        })

    res = pd.DataFrame(out).sort_values("date").reset_index(drop=True)

    # percentile bands on mispricing ratio (rolling)
    res["cheap_thresh"] = res["mispricing_ratio"].rolling(band_window, min_periods=120).quantile(cheap_p)
    res["expensive_thresh"] = res["mispricing_ratio"].rolling(band_window, min_periods=120).quantile(expensive_p)

    def label(row):
        if pd.isna(row["cheap_thresh"]) or pd.isna(row["expensive_thresh"]):
            return None
        if row["mispricing_ratio"] < row["cheap_thresh"]:
            return "cheap"
        if row["mispricing_ratio"] > row["expensive_thresh"]:
            return "expensive"
        return "neutral"

    res["valuation_band"] = res.apply(label, axis=1)
    return res
