# FinForecast — Multi-Model Financial Forecasting System

> GARCH · ARIMA-GARCH · LSTM-GNN | Nigerian & International Stocks | 15-Day Forecasts | React Dashboard

---

## Architecture

```
finforecast/
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI application
│   │   ├── config.py             # Settings (tickers, horizon, etc.)
│   │   ├── database.py           # SQLAlchemy ORM + session
│   │   ├── schemas.py            # Pydantic response models
│   │   ├── models/
│   │   │   ├── garch_model.py        # GARCH(1,1) standalone
│   │   │   ├── arima_garch_model.py  # ARIMA-GARCH hybrid
│   │   │   └── lstm_gnn_model.py     # LSTM + GNN hybrid
│   │   ├── services/
│   │   │   ├── data_fetcher.py   # yfinance + NGX CSV ingestion
│   │   │   └── model_runner.py   # Train / predict / evaluate pipeline
│   │   ├── routers/
│   │   │   ├── stocks.py         # GET /api/stocks
│   │   │   ├── forecasts.py      # GET /api/forecasts, POST upload
│   │   │   └── metrics.py        # GET /api/metrics
│   │   └── tasks/
│   │       ├── celery_app.py     # Celery + Beat schedule
│   │       └── scheduled_tasks.py
│   ├── alembic/                  # DB migrations
│   └── requirements.txt   (+ app/backtest.py: walk-forward vs naive baseline)
├── frontends/
│   └── src/
│       ├── App.jsx               # Router shell
│       ├── pages/
│       │   ├── Dashboard.jsx     # Live stats + chart
│       │   ├── ForecastsPage.jsx # Full 15-day table
│       │   ├── ComparePage.jsx   # Actual vs predicted
│       │   ├── MetricsPage.jsx   # MAE/RMSE/MAPE grids
│       │   └── SettingsPage.jsx  # Stock list + CSV upload
│       ├── components/
│       │   ├── Sidebar.jsx
│       │   ├── StockSelector.jsx
│       │   ├── ForecastChart.jsx # Recharts composed chart
│       │   ├── ForecastTable.jsx
│       │   ├── MetricsChart.jsx
│       │   └── UI.jsx            # Card, Badge, Spinner, etc.
│       └── services/api.js
├── docker-compose.yml
└── ngx_sample.csv                # Sample NGX upload file
```

---

## Models

### 1. GARCH(1,1) — Benchmark Volatility Model
- Fits `arch_model(log_returns * 100, vol='GARCH', p=1, q=1)`
- Forecasts conditional variance 15 days ahead
- Price forecast: `last_close × exp(μ × t)` with GARCH 95% CI bands
- Artifact saved: `artifacts/garch_{TICKER}.pkl`

### 2. ARIMA-GARCH — Hybrid Mean + Volatility
- **Step 1**: Grid-search ARIMA(p, 0, q) order by AIC (p,q ∈ 0–3)
- **Step 2**: Extract ARIMA residuals → fit GARCH(1,1) on residuals
- **Forecast**: ARIMA mean returns + GARCH volatility → price path + CI
- Artifact saved: `artifacts/arima_garch_{TICKER}.pkl`

### 3. Graph-Attention + Transformer ("lstm_gnn")
Legacy name kept for API/DB compatibility; there is **no LSTM** in it.
- Graph attention over all stocks at each timestep, then a Transformer encoder over the 30-day window.
- Scale-free features (log return, RSI, MACD/close, volume change, 20d vol, close/MA5-1), scaler fit on training rows only.
- Predicts **cumulative log returns** (Normal NLL) -> price = last_close * exp(r). Volatility head predicts |daily return|.
- Chronological validation with a 15-day gap (no overlap leakage); best weights restored; dropout off at inference.

**Honest caveat:** daily prices are close to a random walk. GARCH models give a (useful) volatility band but a roughly flat price path. Run `python backtest.py` to see whether any model beats the "no change" baseline before trusting a forecast.

---

## Daily Pipeline (Celery Beat)

| Time (UTC) | Task                    | Description                                         |
|-----------|-------------------------|-----------------------------------------------------|
| 06:00     | `fetch_prices`          | yfinance pull for all tickers, upsert to Postgres   |
| 07:00     | `run_statistical`       | GARCH + ARIMA-GARCH: fit + 15-day forecast per stock|
| 08:00     | `run_lstm_gnn`          | LSTM-GNN: joint training + forecast all stocks      |
| 09:00     | `evaluate_forecasts`    | Fill actuals, compute MAE/RMSE/MAPE, store metrics  |

---

## Quick Start

### Docker (from repo root)
```bash
docker compose up --build        # postgres, redis, api (:8000), celery worker + beat
cd frontends && npm install && npm run dev   # UI on http://localhost:5173
```
Then open http://localhost:8000/api/pipeline/run to fetch prices and train/forecast.

### Local (Windows/macOS/Linux, Python 3.11)
```bash
docker compose up postgres redis
cd backend && python -m venv venv && venv/Scripts/activate && pip install -r requirements.txt
cd app && cp ../../.env.example .env      # matches docker-compose: finuser/finpass on localhost:5433
uvicorn main:app --reload --port 8000
celery -A tasks.celery_app worker --loglevel=info -P solo   # second terminal
```
Set `VITE_API_URL` in `frontends/.env` if the API is not on localhost:8000.

### Evaluate honestly
```bash
cd backend/app && python backtest.py [--lstm]
```

### Tests (offline, simulated data)
```bash
cd backend/app && python -m pytest tests -q
```
Checks that GARCH / ARIMA-GARCH forecast on a trading-day index and that the
15-day 95% band actually covers ~95% of outcomes.

### View forecasts

Open http://localhost:5173 → Dashboard (Vite dev server)

---

## Stock Universe

### International (Yahoo Finance)
| Ticker | Name            |
|--------|-----------------|
| AAPL   | Apple Inc.      |
| MSFT   | Microsoft       |
| GOOGL  | Alphabet        |
| AMZN   | Amazon          |
| NVDA   | NVIDIA          |

### Nigerian (NGX — Yahoo Finance .LA suffix or CSV upload)
| Ticker          | Name              |
|-----------------|-------------------|
| DANGCEM.LA      | Dangote Cement    |
| MTNN.LA         | MTN Nigeria       |
| ZENITHBANK.LA   | Zenith Bank       |
| GTCO.LA         | Guaranty Trust    |
| ACCESSCORP.LA   | Access Corporation|

### Adding NGX data via CSV

If Yahoo Finance doesn't have NGX data, upload `ngx_sample.csv` via:
- UI: Settings → NGX Data Upload → Upload CSV
- API: `POST /api/forecasts/upload-ngx-csv`

CSV format:
```
date,ticker,open,high,low,close,volume
2024-01-02,DANGCEM.LA,425.00,432.50,421.00,428.90,1250000
```

---

## API Reference

```
GET  /api/stocks/                          List all active stocks
GET  /api/stocks/{ticker}                  Stock metadata
GET  /api/stocks/{ticker}/prices?limit=90  Historical OHLCV

GET  /api/forecasts/{ticker}               Latest 15-day forecasts (all models)
GET  /api/forecasts/{ticker}?forecast_date=YYYY-MM-DD  Specific forecast date
GET  /api/forecasts/{ticker}/history       Resolved predictions with actuals
POST /api/forecasts/upload-ngx-csv         Upload NGX CSV data
POST /api/forecasts/trigger                Trigger full pipeline

GET  /api/metrics/{ticker}                 Per-stock metrics history
GET  /api/metrics/summary/all              Aggregated metrics all stocks

GET  /api/pipeline/run                     Trigger full pipeline immediately
GET  /health                               Health check
```

---

## Environment Variables

Create `backend/.env` to override defaults:

```env
DATABASE_URL=postgresql://finuser:finpass@postgres:5432/finforecast
REDIS_URL=redis://redis:6379/0
ARTIFACTS_DIR=/app/artifacts
```

---

## Customising the Stock List

Edit `backend/app/config.py`:

```python
international_tickers: List[str] = ["AAPL", "MSFT", "TSLA", "META"]
ngx_tickers: List[str] = ["DANGCEM.LA", "GTCO.LA"]
```

Restart the backend service after changes.

---

## Retraining Behaviour

- **GARCH / ARIMA-GARCH**: Full refit daily on all available history. Fast (< 30s per stock).
- **LSTM-GNN**: Full retrain daily. Can take 5–15 minutes depending on hardware.
  - To retrain weekly instead, change the beat schedule in `tasks/celery_app.py`:
    ```python
    "schedule": crontab(hour=8, minute=0, day_of_week=1),  # Mondays only
    ```
  - The model is saved to `artifacts/lstm_gnn.weights.h5` + `lstm_gnn_meta.pkl` and can be reloaded with `LSTMGNNModel(...).load()`;
    the daily task currently always retrains.

---

## Metric Evaluation

Metrics are computed automatically by `evaluate_matured_forecasts()` once the `target_date` of a prediction has passed and the actual close price is available.

Stored per `(stock, model_type, horizon, as_of_date)`:

| Metric | Formula                              |
|--------|--------------------------------------|
| MAE    | mean(|actual − predicted|)           |
| RMSE   | √mean((actual − predicted)²)         |
| MAPE   | mean(|actual − predicted| / actual) × 100 |

Horizon MAPE grid in the Metrics page shows accuracy degradation over the 15-day window for each model.

---

## Tech Stack

| Component     | Technology                                    |
|---------------|-----------------------------------------------|
| API           | FastAPI 0.111 + Uvicorn                       |
| Task Queue    | Celery 5.4 + Redis                            |
| Scheduler     | Celery Beat (crontab)                         |
| Database      | PostgreSQL 15 + SQLAlchemy 2 + Alembic        |
| Statistical   | statsmodels (ARIMA) + arch (GARCH)            |
| Deep Learning | TensorFlow / Keras 3 (graph-attention + Transformer) |
| Data          | yfinance + pandas                             |
| Frontend      | React 18 + TailwindCSS + Recharts + Axios     |
| Deployment    | Docker Compose                                |