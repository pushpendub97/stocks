import os
import sqlite3
import csv
import json
import datetime
import requests
from typing import List, Dict, Any, Tuple

# Configuration
DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "data"))
CSV_DIR = os.path.join(DATA_DIR, "CSV")
DB_PATH = os.path.join(DATA_DIR, "stock_data.db")
SCREENER_CACHE_PATH = os.path.join(DATA_DIR, "screener_cache.json")

# Nasdaq API Configuration
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.nasdaq.com",
    "Referer": "https://www.nasdaq.com/"
}

def init_folders():
    """Ensure data directories exist."""
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(CSV_DIR, exist_ok=True)

def init_db():
    """Initialize the SQLite database with required tables."""
    init_folders()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create table for historical stock prices
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stock_prices (
            symbol TEXT,
            date TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume INTEGER,
            PRIMARY KEY (symbol, date)
        )
    """)
    
    # Create index for query performance
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_stock_prices_symbol_date 
        ON stock_prices (symbol, date DESC)
    """)
    
    # Create table for metadata of downloaded stocks
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS downloaded_stocks (
            symbol TEXT PRIMARY KEY,
            name TEXT,
            last_downloaded TEXT,
            record_count INTEGER
        )
    """)
    
    conn.commit()
    conn.close()
    
    # Automatically sync pre-existing CSV files into database on startup
    import_preexisting_csvs()

def import_preexisting_csvs():
    """Scan CSV_DIR for CSV files and import them into SQLite if they aren't already imported."""
    if not os.path.exists(CSV_DIR):
        return
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get currently imported symbols
    try:
        cursor.execute("SELECT symbol FROM downloaded_stocks")
        imported_symbols = {row[0] for row in cursor.fetchall()}
    except sqlite3.OperationalError:
        conn.close()
        return
    
    csv_files = [f for f in os.listdir(CSV_DIR) if f.endswith(".csv")]
    imported_any = False
    
    for filename in csv_files:
        symbol = os.path.splitext(filename)[0].upper()
        if symbol in imported_symbols:
            continue
            
        csv_path = os.path.join(CSV_DIR, filename)
        print(f"Discovered pre-existing CSV for {symbol}. Importing into database...")
        try:
            records = []
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    date_val = row.get("Date") or row.get("date")
                    if not date_val:
                        continue
                    
                    records.append({
                        "symbol": symbol,
                        "date": parse_date(date_val),
                        "open": parse_price(row.get("Open") or row.get("open")),
                        "high": parse_price(row.get("High") or row.get("high")),
                        "low": parse_price(row.get("Low") or row.get("low")),
                        "close": parse_price(row.get("Close") or row.get("close")),
                        "volume": parse_volume(row.get("Volume") or row.get("volume"))
                    })
                    
            if records:
                # Insert records
                cursor.executemany("""
                    INSERT OR REPLACE INTO stock_prices (symbol, date, open, high, low, close, volume)
                    VALUES (:symbol, :date, :open, :high, :low, :close, :volume)
                """, records)
                
                # Get name
                stock_name = f"{symbol} Common Stock"
                try:
                    screener_stocks = get_screener_stocks()
                    for s in screener_stocks:
                        if s.get("symbol", "").upper() == symbol:
                            stock_name = s.get("name", stock_name)
                            break
                except Exception:
                    pass
                
                # Insert metadata
                file_mod_time = datetime.datetime.fromtimestamp(os.path.getmtime(csv_path))
                cursor.execute("""
                    INSERT OR REPLACE INTO downloaded_stocks (symbol, name, last_downloaded, record_count)
                    VALUES (?, ?, ?, ?)
                """, (symbol, stock_name, file_mod_time.strftime("%Y-%m-%d %H:%M:%S"), len(records)))
                
                imported_any = True
                print(f"Imported {len(records)} records for {symbol} from CSV.")
        except Exception as e:
            print(f"Failed to import pre-existing CSV {filename}: {e}")
            
    if imported_any:
        conn.commit()
    conn.close()

def update_screener_cache() -> List[Dict[str, Any]]:
    """Fetch the list of all available tickers from Nasdaq Stock Screener and cache it."""
    init_folders()
    url = "https://api.nasdaq.com/api/screener/stocks"
    params = {
        "tableonly": "true",
        "limit": "10000"
    }
    
    print("Updating Nasdaq stock screener cache...")
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        # Get raw stock records
        stocks_data = data.get("data", {})
        table = stocks_data.get("table", {})
        rows = table.get("rows", [])
        
        if not rows:
            print("Warning: Screener returned empty rows.")
            # If we already have a cache, load it instead of saving empty
            if os.path.exists(SCREENER_CACHE_PATH):
                with open(SCREENER_CACHE_PATH, "r") as f:
                    return json.load(f)
            return []
            
        # Clean screener data format slightly (e.g. remove html url)
        cleaned_stocks = []
        for row in rows:
            symbol = row.get("symbol", "").strip()
            name = row.get("name", "").strip()
            lastsale = row.get("lastsale", "").replace("$", "").replace(",", "").strip()
            marketCap = row.get("marketCap", "").strip()
            
            cleaned_stocks.append({
                "symbol": symbol,
                "name": name,
                "lastsale": lastsale,
                "marketCap": marketCap
            })
            
        with open(SCREENER_CACHE_PATH, "w") as f:
            json.dump(cleaned_stocks, f, indent=2)
            
        print(f"Screener cache updated with {len(cleaned_stocks)} tickers.")
        return cleaned_stocks
    except Exception as e:
        print(f"Error fetching screener data: {e}")
        if os.path.exists(SCREENER_CACHE_PATH):
            print("Loading cached screener data from file.")
            with open(SCREENER_CACHE_PATH, "r") as f:
                return json.load(f)
        return []

def get_screener_stocks() -> List[Dict[str, Any]]:
    """Return the list of all stocks from cached screener data, or fetch it if not present."""
    if os.path.exists(SCREENER_CACHE_PATH):
        try:
            with open(SCREENER_CACHE_PATH, "r") as f:
                return json.load(f)
        except Exception:
            return update_screener_cache()
    else:
        return update_screener_cache()

def parse_price(val: Any) -> float:
    """Parse stock price string, strip '$' and commas, return float."""
    if val is None or val == "" or val == "NA":
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return float(str(val).replace("$", "").replace(",", "").strip())
    except ValueError:
        return 0.0

def parse_volume(val: Any) -> int:
    """Parse volume string, strip commas, return integer."""
    if val is None or val == "" or val == "NA":
        return 0
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(val)
    try:
        return int(str(val).replace(",", "").strip())
    except ValueError:
        return 0

def parse_date(date_str: str) -> str:
    """Convert Nasdaq MM/DD/YYYY format to YYYY-MM-DD."""
    try:
        dt = datetime.datetime.strptime(date_str.strip(), "%m/%d/%Y")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        # Check if it is already in YYYY-MM-DD
        try:
            datetime.datetime.strptime(date_str.strip(), "%Y-%m-%d")
            return date_str.strip()
        except ValueError:
            return date_str.strip()

def download_historical_data(symbol: str, years: int = 10) -> Tuple[bool, str, List[Dict[str, Any]]]:
    """
    Download historical quotes for a given symbol from Nasdaq API,
    clean it, and save to both SQLite database and CSV.
    """
    symbol = symbol.upper().strip()
    init_db()
    
    # Helper to adjust weekend to Friday (Nasdaq API fails if dates fall on weekend)
    def adjust_date_to_weekday(dt: datetime.datetime) -> datetime.datetime:
        wd = dt.weekday()
        if wd == 5:  # Saturday
            return dt - datetime.timedelta(days=1)
        elif wd == 6:  # Sunday
            return dt - datetime.timedelta(days=2)
        return dt

    # Calculate dates
    today_adjusted = adjust_date_to_weekday(datetime.datetime.now())
    start_date_adjusted = adjust_date_to_weekday(today_adjusted - datetime.timedelta(days=years * 365))
    
    fromdate = start_date_adjusted.strftime("%Y-%m-%d")
    todate = today_adjusted.strftime("%Y-%m-%d")
    
    url = f"https://api.nasdaq.com/api/quote/{symbol}/historical"
    params = {
        "assetclass": "stocks",
        "fromdate": fromdate,
        "todate": todate,
        "limit": "9999"  # Fetch all historical rows in a single request
    }
    
    print(f"Downloading historical data for {symbol} (range: {fromdate} to {todate})...")
    
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=20)
        if response.status_code != 200:
            return False, f"HTTP Error {response.status_code}: {response.text[:100]}", []
            
        json_data = response.json()
        
        # Check if the API returned an error
        status = json_data.get("status", {})
        if status and status.get("rCode") != 200:
            return False, status.get("bCodeMessage", "Nasdaq API returned error status"), []
            
        data = json_data.get("data", {})
        if not data:
            return False, "No data field in response", []
            
        trades_table = data.get("tradesTable", {})
        rows = trades_table.get("rows", [])
        
        if not rows:
            return False, f"No historical records found for symbol '{symbol}'. Check if the symbol is valid.", []
            
        # Parse and clean records
        cleaned_records = []
        for r in rows:
            # Nasdaq API returns columns: date, close, volume, open, high, low
            date_raw = r.get("date")
            if not date_raw:
                continue
                
            db_date = parse_date(date_raw)
            close_price = parse_price(r.get("close"))
            volume = parse_volume(r.get("volume"))
            open_price = parse_price(r.get("open"))
            high_price = parse_price(r.get("high"))
            low_price = parse_price(r.get("low"))
            
            # Skip records that don't have valid values
            if close_price == 0.0 and volume == 0:
                continue
                
            cleaned_records.append({
                "symbol": symbol,
                "date": db_date,
                "open": open_price,
                "high": high_price,
                "low": low_price,
                "close": close_price,
                "volume": volume
            })
            
        if not cleaned_records:
            return False, "All returned records were empty or invalid", []
            
        # Sort chronologically (oldest to newest) for CSV and storage consistency
        cleaned_records.sort(key=lambda x: x["date"])
        
        # Write to SQLite Database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Insert or replace stock prices
        cursor.executemany("""
            INSERT OR REPLACE INTO stock_prices (symbol, date, open, high, low, close, volume)
            VALUES (:symbol, :date, :open, :high, :low, :close, :volume)
        """, cleaned_records)
        
        # Lookup stock name from cached screener if possible
        stock_name = f"{symbol} Common Stock"
        screener_stocks = get_screener_stocks()
        for s in screener_stocks:
            if s.get("symbol", "").upper() == symbol:
                stock_name = s.get("name", stock_name)
                break
                
        # Update metadata table
        cursor.execute("""
            INSERT OR REPLACE INTO downloaded_stocks (symbol, name, last_downloaded, record_count)
            VALUES (?, ?, ?, ?)
        """, (symbol, stock_name, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), len(cleaned_records)))
        
        conn.commit()
        conn.close()
        
        # Write to CSV file
        csv_path = os.path.join(CSV_DIR, f"{symbol}.csv")
        with open(csv_path, "w", newline="") as csvfile:
            fieldnames = ["Date", "Open", "High", "Low", "Close", "Volume"]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for r in cleaned_records:
                writer.writerow({
                    "Date": r["date"],
                    "Open": r["open"],
                    "High": r["high"],
                    "Low": r["low"],
                    "Close": r["close"],
                    "Volume": r["volume"]
                })
                
        print(f"Successfully saved {len(cleaned_records)} records for {symbol} to SQLite database and CSV file.")
        return True, f"Downloaded {len(cleaned_records)} records.", cleaned_records
        
    except Exception as e:
        print(f"Exception downloading data for {symbol}: {e}")
        return False, str(e), []

def get_downloaded_list() -> List[Dict[str, Any]]:
    """Return a list of metadata for all downloaded stocks in the database."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT symbol, name, last_downloaded, record_count 
        FROM downloaded_stocks 
        ORDER BY symbol ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_stock_data_from_db(symbol: str) -> List[Dict[str, Any]]:
    """Return historical stock prices for a symbol stored in the database."""
    symbol = symbol.upper().strip()
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT date, open, high, low, close, volume 
        FROM stock_prices 
        WHERE symbol = ? 
        ORDER BY date ASC
    """, (symbol,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

if __name__ == "__main__":
    # Test execution
    init_db()
    update_screener_cache()
    success, msg, data = download_historical_data("AAPL")
    print(f"Test Result for AAPL: Success={success}, Message={msg}, Records={len(data)}")
