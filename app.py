import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import downloader

app = FastAPI(title="Nasdaq Stock Price Dataset Manager")

# CORS middleware for development flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure folders and DB are initialized
downloader.init_folders()
downloader.init_db()

@app.get("/")
def get_index():
    # Return index.html from static folder
    index_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(index_path)

@app.get("/api/tickers")
def get_tickers(q: str = ""):
    """Search Nasdaq screener for available tickers."""
    stocks = downloader.get_screener_stocks()
    if not q:
        # Return top 100 by default (screener is already sorted roughly by market cap/importance)
        return stocks[:100]
    
    q = q.upper().strip()
    results = []
    for s in stocks:
        symbol = s.get("symbol", "").upper()
        name = s.get("name", "").upper()
        if q in symbol or q in name:
            results.append(s)
            
    # Limit results to 200 to keep responses lightweight
    return results[:200]

@app.get("/api/downloaded")
def get_downloaded():
    """List tickers that have historical data stored locally."""
    return downloader.get_downloaded_list()

@app.get("/api/stock/{symbol}")
def get_stock_data(symbol: str):
    """Retrieve local historical data for a specific ticker."""
    data = downloader.get_stock_data_from_db(symbol)
    if not data:
        raise HTTPException(status_code=404, detail=f"No data found for symbol {symbol}. Please download it first.")
    return data

@app.post("/api/download/{symbol}")
def download_stock(symbol: str):
    """Trigger a fresh download of 10-year historical data for a ticker from Nasdaq."""
    success, msg, data = downloader.download_historical_data(symbol)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"status": "success", "message": msg, "count": len(data)}

@app.get("/api/export/{symbol}")
def export_csv(symbol: str):
    """Serve the CSV file for download."""
    symbol = symbol.upper().strip()
    csv_path = os.path.join(downloader.CSV_DIR, f"{symbol}.csv")
    if not os.path.exists(csv_path):
        # Try downloading it if not present
        success, msg, _ = downloader.download_historical_data(symbol)
        if not success or not os.path.exists(csv_path):
            raise HTTPException(status_code=404, detail=f"CSV file not found and could not be downloaded for symbol {symbol}")
            
    return FileResponse(
        csv_path, 
        media_type="text/csv", 
        filename=f"{symbol}_historical.csv"
    )

@app.post("/api/screener/refresh")
def refresh_screener():
    """Fetch updated lists of tickers from Nasdaq."""
    try:
        stocks = downloader.update_screener_cache()
        return {"status": "success", "count": len(stocks)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class ClientError(BaseModel):
    message: str
    stack: str = ""

@app.post("/api/log_error")
def log_client_error(err: ClientError):
    print(f"\n!!! CLIENT JAVASCRIPT ERROR !!!\nMessage: {err.message}\nStack: {err.stack}\n", flush=True)
    return {"status": "ok"}

# Mount static files folder
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
