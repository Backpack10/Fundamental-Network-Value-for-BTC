import pandas as pd
import requests
from datetime import datetime
import time

# Step 1: Fetch BTC-USD data from Yahoo Finance
print("Step 1: Downloading BTC-USD data from Yahoo Finance...")

# Set time period parameters for maximum history
# Bitcoin data on Yahoo starts around September 2014
start_date = datetime(2014, 9, 17)
end_date = datetime.now()

# Convert to Unix timestamps
period1 = int(time.mktime(start_date.timetuple()))
period2 = int(time.mktime(end_date.timetuple()))

# Construct Yahoo Finance download URL
ticker = "BTC-USD"
interval = "1mo"  # Monthly frequency
url = f"https://query1.finance.yahoo.com/v7/finance/download/{ticker}?period1={period1}&period2={period2}&interval={interval}&events=history&includeAdjustedClose=true"

print(f"Downloading from: {url}")

try:
    # Download the data
    response = requests.get(url)
    response.raise_for_status()

    # Save raw data temporarily
    with open('btc_raw_temp.csv', 'w') as f:
        f.write(response.text)

    # Step 2: Clean the file
    print("\nStep 2: Cleaning the data...")

    # Read the CSV
    df = pd.read_csv('btc_raw_temp.csv')

    # Keep only Date, Close, Volume columns
    df_clean = df[['Date', 'Close', 'Volume']].copy()

    # Rename columns to date, price, volume
    df_clean.columns = ['date', 'price', 'volume']

    # Save cleaned CSV
    output_file = 'btc_usd_monthly.csv'
    df_clean.to_csv(output_file, index=False)

    print(f"\n✓ Success!")
    print(f"Total records: {len(df_clean)}")
    print(f"Date range: {df_clean['date'].min()} to {df_clean['date'].max()}")
    print(f"\nOutput file: {output_file}")
    print(f"\nFirst 5 rows:")
    print(df_clean.head())
    print(f"\nLast 5 rows:")
    print(df_clean.tail())

    # Clean up temporary file
    import os
    os.remove('btc_raw_temp.csv')

except Exception as e:
    print(f"Error: {e}")
    print("\nTroubleshooting:")
    print("1. Make sure you have internet connection")
    print("2. Install required packages: pip install pandas requests")
    print("3. Yahoo Finance may require authentication - try accessing via browser first")