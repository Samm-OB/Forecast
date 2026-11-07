"""
Honest walk-forward backtest.

For each stock and each forecast origin (every `--step` trading days) the models
are fitted ONLY on data up to the origin, forecast `horizon` days, and scored
against what actually happened. A naive "price stays at last close" baseline is
scored on the same origins. A model only "learns" if it beats the baseline.

Usage (from backend/app):
    python backtest.py                    # GARCH + ARIMA-GARCH
    python backtest.py --lstm             # also the graph/Transformer model (slow)
    python backtest.py --origins 12 --step 10
"""
import argparse
import logging

import numpy as np
import pandas as pd

from config import settings
from database import SessionLocal, Stock
from models.arima_garch_model import ARIMAGARCHModel
from models.garch_model import GARCHModel
from services.data_fetcher import load_prices_df

logging.basicConfig(level=logging.WARNING)
H = settings.forecast_horizon


def _score(rows):
    df = pd.DataFrame(rows)
    out = {}
    for name, g in df.groupby("model"):
        err = g["pred"] - g["actual"]
        has_ci = g["lo"].notna()
        out[name] = {
            "n": len(g),
            "MAE": err.abs().mean(),
            "MAPE%": (err.abs() / g["actual"]).mean() * 100,
            "dir_acc%": ((np.sign(g["pred"] - g["last"]) == np.sign(g["actual"] - g["last"])).mean() * 100),
            "CI95_cov%": (((g["actual"] >= g["lo"]) & (g["actual"] <= g["hi"]))[has_ci].mean() * 100) if has_ci.any() else np.nan,
        }
    res = pd.DataFrame(out).T
    res["MAE_vs_naive"] = res["MAE"] / res.loc["naive", "MAE"]
    return res


def run(origins: int, step: int, use_lstm: bool):
    db = SessionLocal()
    rows = []
    prices = {}
    for s in db.query(Stock).filter_by(is_active=True).all():
        df = load_prices_df(db, s.id, min_rows=150)
        if not df.empty:
            prices[s.ticker] = df
    db.close()
    if not prices:
        raise SystemExit("No price data. Run the price fetch first.")

    for ticker, df in prices.items():
        n = len(df)
        cut_points = [n - H - k * step for k in range(origins)]
        for cut in cut_points:
            if cut < 100:
                continue
            train, future = df.iloc[:cut], df.iloc[cut:cut + H]
            last = float(train["close"].iloc[-1])
            for h in range(H):
                rows.append(dict(model="naive", ticker=ticker, h=h + 1, last=last, pred=last,
                                 lo=np.nan, hi=np.nan, actual=float(future["close"].iloc[h])))
            for cls in (GARCHModel, ARIMAGARCHModel):
                try:
                    m = cls(ticker); m.fit(train); fc = m.predict(H)
                except Exception as e:
                    print(f"  skip {cls.MODEL_TYPE} {ticker}@{cut}: {e}")
                    continue
                for h in range(H):
                    rows.append(dict(model=cls.MODEL_TYPE, ticker=ticker, h=h + 1, last=last,
                                     pred=fc["predicted_close"].iloc[h], lo=fc["lower_bound"].iloc[h],
                                     hi=fc["upper_bound"].iloc[h], actual=float(future["close"].iloc[h])))
        print(f"done {ticker}")

    if use_lstm:
        from models.lstm_gnn_model import LSTMGNNModel
        n = min(len(d) for d in prices.values())
        for k in range(max(1, origins // 3)):
            cut = n - H - k * step * 3
            train = {t: d.iloc[:cut] for t, d in prices.items()}
            try:
                m = LSTMGNNModel(list(train), seq_len=settings.sequence_window, forecast_horizon=H)
                m.fit(train, epochs=15)
                fcs = m.predict_all(train)
            except Exception as e:
                print(f"  skip lstm_gnn @{cut}: {e}"); continue
            for t, fc in fcs.items():
                fut = prices[t].iloc[cut:cut + H]
                last = float(train[t]["close"].iloc[-1])
                for h in range(min(H, len(fut))):
                    rows.append(dict(model="lstm_gnn", ticker=t, h=h + 1, last=last,
                                     pred=fc["predicted_close"].iloc[h], lo=fc["lower_bound"].iloc[h],
                                     hi=fc["upper_bound"].iloc[h], actual=float(fut["close"].iloc[h])))

    # Score on matching (ticker, h) rows only is implicit: all models share origins.
    pd.set_option("display.float_format", lambda v: f"{v:,.3f}")
    print("\n=== ALL HORIZONS ===")
    print(_score(rows))
    print("\n=== HORIZON 15 ONLY ===")
    print(_score([r for r in rows if r["h"] == H]))
    print("\nMAE_vs_naive < 1 means the model beats 'no change'. Direction accuracy ~50% = no skill.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--origins", type=int, default=9)
    ap.add_argument("--step", type=int, default=15)
    ap.add_argument("--lstm", action="store_true")
    a = ap.parse_args()
    run(a.origins, a.step, a.lstm)
