import os
import sqlite3
import json
import shutil

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATIC_DIR = os.path.join(BASE_DIR, "static")
STATIC_DATA_DIR = os.path.join(STATIC_DIR, "data")
STATIC_STOCKS_DIR = os.path.join(STATIC_DATA_DIR, "stocks")
STATIC_CSV_DIR = os.path.join(STATIC_DATA_DIR, "CSV")

DB_PATH = os.path.join(DATA_DIR, "stock_data.db")
SCREENER_CACHE_PATH = os.path.join(DATA_DIR, "screener_cache.json")

def export_data():
    print("Creating static data directories...")
    os.makedirs(STATIC_DATA_DIR, exist_ok=True)
    os.makedirs(STATIC_STOCKS_DIR, exist_ok=True)
    os.makedirs(STATIC_CSV_DIR, exist_ok=True)

    if not os.path.exists(DB_PATH):
        print(f"Error: Database {DB_PATH} not found.")
        return

    # Connect to database
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 1. Fetch and export downloaded list
    print("Exporting downloaded stock list...")
    cursor.execute("""
        SELECT symbol, name, last_downloaded, record_count 
        FROM downloaded_stocks 
        ORDER BY symbol ASC
    """)
    downloaded_stocks = [dict(row) for row in cursor.fetchall()]
    
    with open(os.path.join(STATIC_DATA_DIR, "downloaded.json"), "w") as f:
        json.dump(downloaded_stocks, f, indent=2)

    # 2. Export individual stock data
    for stock in downloaded_stocks:
        symbol = stock["symbol"]
        print(f"Exporting stock data for {symbol}...")
        
        cursor.execute("""
            SELECT date, open, high, low, close, volume 
            FROM stock_prices 
            WHERE symbol = ? 
            ORDER BY date ASC
        """, (symbol,))
        
        prices = [dict(row) for row in cursor.fetchall()]
        
        # Save JSON
        with open(os.path.join(STATIC_STOCKS_DIR, f"{symbol}.json"), "w") as f:
            json.dump(prices, f, indent=2)
            
        # Copy CSV
        src_csv = os.path.join(DATA_DIR, "CSV", f"{symbol}.csv")
        dst_csv = os.path.join(STATIC_CSV_DIR, f"{symbol}.csv")
        if os.path.exists(src_csv):
            shutil.copy2(src_csv, dst_csv)
            print(f"  Copied CSV for {symbol}")
        else:
            print(f"  Warning: CSV for {symbol} not found at {src_csv}")

    conn.close()

    # 3. Copy screener_cache.json
    if os.path.exists(SCREENER_CACHE_PATH):
        print("Copying screener cache...")
        shutil.copy2(SCREENER_CACHE_PATH, os.path.join(STATIC_DATA_DIR, "screener_cache.json"))
    else:
        print("Warning: screener_cache.json not found.")

    print("Static data export complete!")

if __name__ == "__main__":
    export_data()
