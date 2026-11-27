"""
Model Runner Service
- Trains all 3 models on available data
- Generates 15-day forecasts per stock per model
- Evaluates and stores performance metrics when actuals arrive
"""

import logging
from datetime import date, timedelta
from typing import List

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import Stock, DailyPrice, Prediction, ModelMetric
from models.garch_model import GARCHModel
from models.arima_garch_model import ARIMAGARCHModel
from models.lstm_gnn_model import LSTMGNNModel
from services.data_fetcher import load_prices_df
from config import settings, ALL_TICKERS

log = logging.getLogger(__name__)


# ── Metric helpers ─────────────────────────────────────────────────────────────

def _mae(y_true, y_pred): return float(np.mean(np.abs(np.array(y_true) - np.array(y_pred))))
def _rmse(y_true, y_pred): return float(np.sqrt(np.mean((np.array(y_true) - np.array(y_pred))**2)))
def _mape(y_true, y_pred):
    y_true, y_pred = np.array(y_true, dtype=float), np.array(y_pred, dtype=float)
    mask = y_true != 0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)


# ── Upsert predictions ─────────────────────────────────────────────────────────

def _upsert_predictions(db: Session, stock_id: int, model_type: str,
                        forecast_date: date, fc_df: pd.DataFrame) -> None:
    rows = []
    for _, row in fc_df.iterrows():
        rows.append({
            "stock_id": stock_id,
            "model_type": model_type,
            "forecast_date": forecast_date,
            "target_date": row["target_date"],
            "predicted_close": float(row["predicted_close"]) if row.get("predicted_close") is not None else None,
            "predicted_volatility": float(row["predicted_volatility"]) if row.get("predicted_volatility") is not None else None,
            "lower_bound": float(row["lower_bound"]) if row.get("lower_bound") is not None else None,
            "upper_bound": float(row["upper_bound"]) if row.get("upper_bound") is not None else None,
            "actual_close": None,
        })

    stmt = pg_insert(Prediction).values(rows)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_prediction",
        set_={
            "predicted_close": stmt.excluded.predicted_close,
            "predicted_volatility": stmt.excluded.predicted_volatility,
            "lower_bound": stmt.excluded.lower_bound,
            "upper_bound": stmt.excluded.upper_bound,
        }
    )
    db.execute(stmt)
    db.commit()


# ── GARCH + ARIMA-GARCH per stock ─────────────────────────────────────────────

def run_garch_and_arima(db: Session) -> dict:
    """Train and predict GARCH & ARIMA-GARCH for each stock independently."""
    today = date.today()
    stocks = db.query(Stock).filter_by(is_active=True).all()
    summary = {}

    for stock in stocks:
        prices_df = load_prices_df(db, stock.id, min_rows=80)
        if prices_df.empty:
            log.warning("Skipping %s – insufficient data", stock.ticker)
            continue

        # GARCH
        try:
            garch = GARCHModel(stock.ticker)
            garch.fit(prices_df)
            fc = garch.predict(settings.forecast_horizon)
            _upsert_predictions(db, stock.id, GARCHModel.MODEL_TYPE, today, fc)
            garch.save()
            log.info("[%s] GARCH forecast stored.", stock.ticker)
        except Exception as e:
            log.error("[%s] GARCH failed: %s", stock.ticker, e)

        # ARIMA-GARCH
        try:
            ag = ARIMAGARCHModel(stock.ticker)
            ag.fit(prices_df)
            fc = ag.predict(settings.forecast_horizon)
            _upsert_predictions(db, stock.id, ARIMAGARCHModel.MODEL_TYPE, today, fc)
            ag.save()
            log.info("[%s] ARIMA-GARCH forecast stored.", stock.ticker)
        except Exception as e:
            log.error("[%s] ARIMA-GARCH failed: %s", stock.ticker, e)

        summary[stock.ticker] = "done"

    return summary


# ── LSTM-GNN (multi-stock joint) ───────────────────────────────────────────────

def run_lstm_gnn(db: Session, epochs: int = 20) -> dict:
    """Train LSTM-GNN on all stocks jointly, then forecast each."""
    today = date.today()
    stocks = db.query(Stock).filter_by(is_active=True).all()

    prices_by_ticker = {}
    for stock in stocks:
        df = load_prices_df(db, stock.id, min_rows=60)
        if not df.empty:
            prices_by_ticker[stock.ticker] = df

    if len(prices_by_ticker) < 2:
        log.warning("[LSTM-GNN] Not enough stocks with data to train.")
        return {}

    model = LSTMGNNModel(
        tickers=list(prices_by_ticker.keys()),
        seq_len=settings.sequence_window,
        forecast_horizon=settings.forecast_horizon,
    )

    try:
        model.fit(prices_by_ticker, epochs=epochs)
        forecasts = model.predict_all(prices_by_ticker)
        model.save()
    except Exception as e:
        log.error("[LSTM-GNN] Training/prediction failed: %s", e)
        return {"error": str(e)}

    for ticker, fc_df in forecasts.items():
        stock = db.query(Stock).filter_by(ticker=ticker).first()
        if stock:
            _upsert_predictions(db, stock.id, LSTMGNNModel.MODEL_TYPE, today, fc_df)
            log.info("[LSTM-GNN] %s forecast stored.", ticker)

    return {t: "done" for t in forecasts}


def _trading_horizons(db: Session, stock_id: int, model_type: str) -> dict:
    """Map prediction id -> 1-based rank of its target_date within its forecast run."""
    rows = (
        db.query(Prediction.id, Prediction.forecast_date, Prediction.target_date)
        .filter_by(stock_id=stock_id, model_type=model_type)
        .order_by(Prediction.forecast_date, Prediction.target_date)
        .all()
    )
    out, run, rank = {}, None, 0
    for pid, fdate, _ in rows:
        rank = rank + 1 if fdate == run else 1
        run = fdate
        out[pid] = rank
    return out


# ── Evaluate matured forecasts ─────────────────────────────────────────────────

def evaluate_matured_forecasts(db: Session) -> dict:
    """
    For predictions whose target_date ≤ today and actual_close is NULL,
    fill in actual prices from daily_prices, then compute metrics.
    """
    today = date.today()

    # 1. Fill actuals
    pending = (
        db.query(Prediction)
        .filter(Prediction.target_date <= today)
        .filter(Prediction.actual_close.is_(None))
        .all()
    )

    filled = 0
    for pred in pending:
        actual_row = (
            db.query(DailyPrice)
            .filter_by(stock_id=pred.stock_id, date=pred.target_date)
            .first()
        )
        if actual_row and actual_row.close is not None:
            pred.actual_close = actual_row.close
            filled += 1

    db.commit()
    log.info("Filled actuals for %d predictions.", filled)

    # 2. Compute metrics per (stock, model_type). Replace any rows already
    #    written today so re-running the evaluation doesn't duplicate them.
    db.query(ModelMetric).filter(ModelMetric.as_of_date == today).delete(synchronize_session=False)
    stocks = db.query(Stock).filter_by(is_active=True).all()
    for stock in stocks:
        for model_type in ("garch", "arima_garch", "lstm_gnn"):
            preds = (
                db.query(Prediction)
                .filter_by(stock_id=stock.id, model_type=model_type)
                .filter(Prediction.actual_close.isnot(None))
                .filter(Prediction.predicted_close.isnot(None))
                .all()
            )
            if len(preds) < 3:
                continue

            # Horizon = position of the target among that run's trading-day
            # targets (1 = first forecast day). Calendar-day differences are
            # wrong here: targets skip weekends and the first target can fall
            # on the run date itself.
            horizon_of = _trading_horizons(db, stock.id, model_type)

            # Per-horizon metrics
            for horizon in range(1, settings.forecast_horizon + 1):
                horizon_preds = [p for p in preds if horizon_of.get(p.id) == horizon]
                if len(horizon_preds) < 2:
                    continue
                ht = [float(p.actual_close) for p in horizon_preds]
                hp = [float(p.predicted_close) for p in horizon_preds]

                metric = ModelMetric(
                    stock_id=stock.id,
                    model_type=model_type,
                    as_of_date=today,
                    horizon=horizon,
                    mae=_mae(ht, hp),
                    rmse=_rmse(ht, hp),
                    mape=_mape(ht, hp),
                    num_samples=len(ht),
                )
                db.add(metric)

    db.commit()
    log.info("Metrics computed for all stocks.")
    return {"filled_actuals": filled}