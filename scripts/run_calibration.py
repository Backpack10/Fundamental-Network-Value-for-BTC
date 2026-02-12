# scripts/run_calibration.py
from app.data.history import load_history
from app.calibration.walkforward import walk_forward_calibrate

def main():
    df = load_history(days=3650)  # ~10y
    res = walk_forward_calibrate(df)
    print(res.tail(10)[["date","price","fair_price","mispricing_ratio","valuation_band","regime","w_nvt","w_network","w_mvrv"]])

    res.to_csv("calibration_output.csv", index=False)
    print("\nSaved -> calibration_output.csv")

if __name__ == "__main__":
    main()
