import pandas as pd
import matplotlib.pyplot as plt


REGIME_COLOR = {
    "capitulation": 0.15,
    "accumulation": 0.30,
    "expansion": 0.45,
    "mania": 0.60,
}

def load_df(path="calibration_output.csv"):
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df

def _shade_regimes(ax, df):
    # group contiguous regimes and shade background
    start = df["date"].iloc[0]
    current = df["regime"].iloc[0]
    for i in range(1, len(df)):
        if df["regime"].iloc[i] != current:
            end = df["date"].iloc[i]
            ax.axvspan(start, end, alpha=REGIME_COLOR.get(current, 0.2))
            start = end
            current = df["regime"].iloc[i]
    ax.axvspan(start, df["date"].iloc[-1], alpha=REGIME_COLOR.get(current, 0.2))

def plot_spot_fair_with_regimes(df):
    fig, ax = plt.subplots()
    _shade_regimes(ax, df)

    ax.plot(df["date"], df["price"], label="Spot")
    ax.plot(df["date"], df["fair_price"], label="Fair")
    ax.set_yscale("log")
    ax.set_title("BTC Spot vs Fair (log) with Regime Shading")
    ax.legend()
    fig.tight_layout()
    plt.show()

def plot_mispricing_bands(df):
    fig, ax = plt.subplots()
    ax.plot(df["date"], df["mispricing_ratio"], label="Spot/Fair")

    if "cheap_thresh" in df.columns:
        ax.plot(df["date"], df["cheap_thresh"], label="Cheap threshold")
    if "expensive_thresh" in df.columns:
        ax.plot(df["date"], df["expensive_thresh"], label="Expensive threshold")

    # highlight cheap/expensive points if labels exist
    if "valuation_band" in df.columns:
        cheap = df[df["valuation_band"] == "cheap"]
        exp = df[df["valuation_band"] == "expensive"]
        ax.scatter(cheap["date"], cheap["mispricing_ratio"], label="Cheap", s=10)
        ax.scatter(exp["date"], exp["mispricing_ratio"], label="Expensive", s=10)

    ax.set_title("Mispricing Ratio + Rolling Percentile Bands")
    ax.legend()
    fig.tight_layout()
    plt.show()

def plot_param_drift(df):
    if "nvt_target" in df.columns:
        plt.figure()
        plt.plot(df["date"], df["nvt_target"], label="NVT target")
        plt.title("Walk-forward NVT Target")
        plt.legend()
        plt.tight_layout()
        plt.show()

    if "met_exponent" in df.columns:
        plt.figure()
        plt.plot(df["date"], df["met_exponent"], label="Metcalfe exponent")
        plt.title("Walk-forward Metcalfe Exponent")
        plt.legend()
        plt.tight_layout()
        plt.show()

def plot_weights(df):
    cols = [c for c in ["w_nvt", "w_network", "w_mvrv", "w_production"] if c in df.columns]
    if not cols:
        print("No weight columns found.")
        return
    plt.figure()
    for c in cols:
        plt.plot(df["date"], df[c], label=c)
    plt.title("Confidence-weighted Weights Over Time")
    plt.legend()
    plt.tight_layout()
    plt.show()

def main():
    df = load_df()
    print("Rows:", len(df), "Range:", df["date"].min().date(), "→", df["date"].max().date())
    print("Latest:", df.iloc[-1][["regime","valuation_band","price","fair_price","mispricing_ratio"]].to_dict())

    plot_spot_fair_with_regimes(df)
    plot_mispricing_bands(df)
    plot_param_drift(df)
    plot_weights(df)

if __name__ == "__main__":
    main()
