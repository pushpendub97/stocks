# Nasdaq Stock Price Dataset Manager (Static Demo Mode)

This repository is optimized for one-click deployment to **GitHub Pages** as a serverless static portfolio site. It loads pre-downloaded stock data (daily historical pricing for the last 10 years) entirely client-side using TradingView's Lightweight Charts.

## 🚀 How to Deploy to GitHub Pages

A GitHub Actions workflow is pre-configured in this repository. To deploy:

1. **Push this code to GitHub**: Make sure this repository is pushed to your GitHub account under the default branch `main`.
2. **Workflow Trigger**: The push will trigger the workflow defined in `.github/workflows/deploy.yml` which extracts the contents of the `/static` folder and publishes them to a `gh-pages` branch.
3. **Configure Pages Settings**:
   - Go to your repository on GitHub.
   - Go to **Settings** ⚙️ -> **Pages**.
   - Under **Build and deployment**, set **Source** to **Deploy from a branch**.
   - Select the **`gh-pages`** branch and click **Save**.
4. **All Done!** Your dashboard will be live at `https://<your-username>.github.io/<repository-name>/`.

---

## 📈 Pre-Downloaded Stocks included in the Demo
The static site has pre-compiled historical data for the following companies:
* **AAPL** (Apple Inc.)
* **AMZN** (Amazon.com Inc.)
* **GOOGL** (Alphabet Inc.)
* **MSFT** (Microsoft Corp.)
* **NVDA** (NVIDIA Corp.)
* **TSLA** (Tesla Inc.)

---

## 🛠 How to Add More Stocks or Refresh Data

If you want to add more tickers or update the data to the current date:

1. **Download Ticker Data**:
   Run the Nasdaq downloader script to download new tickers into the local database and CSV files:
   ```bash
   python3 -c "import downloader; downloader.init_folders(); downloader.init_db(); downloader.download_historical_data('GOOG')"
   ```
2. **Export to Static Files**:
   Generate the static JSON and CSV assets from the database by running:
   ```bash
   python3 export_static_data.py
   ```
3. **Commit and Push**:
   Commit the new files under `static/data/` and push them to `main`. The GitHub action will automatically redeploy the updated static dashboard.

---

## 💻 Running Locally

To preview your static site locally without the Python backend:

1. Navigate to the `static/` directory.
2. Spin up any local web server (e.g., Python's built-in server):
   ```bash
   python3 -m http.server 8000
   ```
3. Open `http://localhost:8000` in your web browser.
