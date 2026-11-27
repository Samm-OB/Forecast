"""
Data Fetcher Service
- Fetches OHLCV data from Yahoo Finance (international + NGX .LA tickers)
- Upserts into daily_prices table
- CSV fallback for NGX stocks
"""

import io
import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

import numpy as np
import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import Stock, DailyPrice, SessionLocal
from config import settings, ALL_TICKERS

log = logging.getLogger(__name__)


# ── Stock seeding ──────────────────────────────────────────────────────────────

STOCK_META = {
    "AAPL":         ("Apple Inc.",               "NASDAQ"),
    "MSFT":         ("Microsoft Corp.",          "NASDAQ"),
    "GOOGL":        ("Alphabet Inc.",            "NASDAQ"),
    "AMZN":         ("Amazon.com Inc.",          "NASDAQ"),
    "NVDA":         ("NVIDIA Corp.",             "NASDAQ"),
    "DANGCEM.LA":   ("Dangote Cement",           "NGX"),
    "MTNN.LA":      ("MTN Nigeria",              "NGX"),
    "ZENITHBANK.LA":("Zenith Bank",              "NGX"),
    "GTCO.LA":      ("Guaranty Trust",           "NGX"),
    "ACCESSCORP.LA":("Access Corporation",       "NGX"),
}


def seed_stocks(db: Session) -> None:
    """Ensure all configured tickers exist in the stocks table."""
    for ticker in ALL_TICKERS:
        existing = db.query(Stock).filter_by(ticker=ticker).first()
        if not existing:
            name, exchange = STOCK_META.get(ticker, (ticker, "UNKNOWN"))
            db.add(Stock(ticker=ticker, name=name, exchange=exchange))
    db.commit()
    log.info("Stock seeding complete. %d tickers configured.", len(ALL_TICKERS))


# ── Yahoo Finance fetch ────────────────────────────────────────────────────────

def fetch_yfinance(ticker: str, start: Optional[date] = None, period: str = "15y") -> pd.DataFrame:
    """Download OHLCV from Yahoo Finance. Returns DataFrame indexed by Date."""
    try:
        if start:
            df = yf.download(ticker, start=start.isoformat(), auto_adjust=True, progress=False)
        else:
            df = yf.download(ticker, period=period, auto_adjust=True, progress=False)

        if df.empty:
            log.warning("No data returned for %s", ticker)
            return pd.DataFrame()

        # Flatten MultiIndex columns if present
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0] for col in df.columns]

        df.index = pd.to_datetime(df.index).date
        df.index.name = "date"
        return df[["Open", "High", "Low", "Close", "Volume"]].rename(
            columns={"Open": "open", "High": "high", "Low": "low",
                     "Close": "close", "Volume": "volume"}
        )
    except Exception as exc:
        log.error("Yahoo Finance error for %s: %s", ticker, exc)
        return pd.DataFrame()


# ── Upsert helper ──────────────────────────────────────────────────────────────

def upsert_prices(db: Session, stock_id: int, df: pd.DataFrame) -> int:
    """Upsert rows from DataFrame into daily_prices. Returns count inserted/updated."""
    if df.empty:
        return 0

    rows = []
    for dt, row in df.iterrows():
        rows.append({
            "stock_id": stock_id,
            "date": dt,
            "open": float(row["open"]) if pd.notna(row.get("open")) else None,
            "high": float(row["high"]) if pd.notna(row.get("high")) else None,
            "low": float(row["low"]) if pd.notna(row.get("low")) else None,
            "close": float(row["close"]) if pd.notna(row.get("close")) else None,
            "volume": int(row["volume"]) if pd.notna(row.get("volume")) else None,
            "adjusted_close": float(row["close"]) if pd.notna(row.get("close")) else None,
        })

    stmt = pg_insert(DailyPrice).values(rows)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_stock_date",
        set_={
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "volume": stmt.excluded.volume,
            "adjusted_close": stmt.excluded.adjusted_close,
        }
    )
    db.execute(stmt)
    db.commit()
    return len(rows)


# ── Main refresh function ──────────────────────────────────────────────────────

def refresh_all_prices(db: Session, lookback_days: int = 100) -> dict:
    """Fetch and store prices for all configured tickers."""
    seed_stocks(db)
    summary = {}

    for ticker in ALL_TICKERS:
        stock = db.query(Stock).filter_by(ticker=ticker).first()
        if not stock:
            continue

        # Find most recent stored date to avoid re-fetching everything
        from sqlalchemy import func as sqlfunc
        latest = db.query(sqlfunc.max(DailyPrice.date)).filter_by(stock_id=stock.id).scalar()
        start = (latest + timedelta(days=1)) if latest else None

        df = fetch_yfinance(ticker, start=start)
        count = upsert_prices(db, stock.id, df)
        summary[ticker] = count
        log.info("Upserted %d rows for %s", count, ticker)

    return summary


# ── NGX CSV ingestion ──────────────────────────────────────────────────────────

def ingest_ngx_csv(db: Session, file_bytes: bytes, filename: str) -> dict:
    """
    Ingest a CSV file with columns: date, ticker, open, high, low, close, volume
    Handles NGX stocks that can't be fetched via yfinance.
    """
    try:
        df = pd.read_csv(io.BytesIO(file_bytes), parse_dates=["date"])
    except Exception as e:
        raise ValueError(f"Could not parse CSV: {e}")

    required = {"date", "ticker", "close"}
    if not required.issubset(df.columns):
        raise ValueError(f"CSV must contain columns: {required}")

    df["date"] = pd.to_datetime(df["date"]).dt.date
    summary = {}

    for ticker, group in df.groupby("ticker"):
        stock = db.query(Stock).filter_by(ticker=str(ticker)).first()
        if not stock:
            name, exchange = STOCK_META.get(str(ticker), (str(ticker), "NGX"))
            stock = Stock(ticker=str(ticker), name=name, exchange=exchange)
            db.add(stock)
            db.commit()
            db.refresh(stock)

        group = group.set_index("date")
        count = upsert_prices(db, stock.id, group)
        summary[ticker] = count

    return summary


# ── Utility: load prices as DataFrame ─────────────────────────────────────────

def load_prices_df(db: Session, stock_id: int, min_rows: int = 60) -> pd.DataFrame:
    """Load stored prices for a stock into a clean DataFrame."""
    rows = (
        db.query(DailyPrice)
        .filter_by(stock_id=stock_id)
        .order_by(DailyPrice.date)
        .all()
    )
    if len(rows) < min_rows:
        return pd.DataFrame()

    def _f(v):
        return float(v) if v is not None else np.nan

    df = pd.DataFrame([{
        "date": r.date,
        "open": _f(r.open),
        "high": _f(r.high),
        "low": _f(r.low),
        "close": _f(r.close),
        "volume": int(r.volume or 0),
    } for r in rows]).set_index("date")
    # A missing (or zero) close would make log returns -inf; drop those days.
    df = df[df["close"] > 0]
    if len(df) < min_rows:
        return pd.DataFrame()
    return df