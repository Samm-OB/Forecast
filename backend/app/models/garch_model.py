"""
GARCH(1,1) Standalone Model
- Forecasts conditional volatility
- Point price forecast via constant mean + cumulative returns
- Returns 15-day price forecast + confidence intervals
"""

import logging
import os
import pickle
from typing import Optional

import numpy as np
import pandas as pd
from arch import arch_model

log = logging.getLogger(__name__)

ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "./artifacts")


def price_path_with_band(last_price: float, mean_returns, daily_vols, z: float = 1.96):
    """
    Turn per-day log-return means and per-day volatilities into a price path
    with a z-sigma band. Uncertainty accumulates: the h-step cumulative log
    return has mean sum(mu_1..mu_h) and variance sum(sigma_1^2..sigma_h^2),
    so the band widens with the horizon.
    """
    cum_mean = np.cumsum(np.asarray(mean_returns, dtype=float))
    cum_sd = np.sqrt(np.cumsum(np.asarray(daily_vols, dtype=float) ** 2))
    prices = last_price * np.exp(cum_mean)
    lowers = last_price * np.exp(cum_mean - z * cum_sd)
    uppers = last_price * np.exp(cum_mean + z * cum_sd)
    return prices.tolist(), lowers.tolist(), uppers.tolist()


class GARCHModel:
    """GARCH(1,1) with constant mean for volatility-based price forecasting."""

    MODEL_TYPE = "garch"

    def __init__(self, ticker: str):
        self.ticker = ticker
        self.result = None
        self.last_price: Optional[float] = None
        self.log_returns: Optional[pd.Series] = None

    # ── Fit ────────────────────────────────────────────────────────────────────

    def fit(self, prices_df: pd.DataFrame) -> None:
        """
        prices_df: DataFrame with 'close' column indexed by date.
        Fits GARCH(1,1) on scaled log returns.
        """
        close = prices_df["close"].astype(float).dropna()
        if len(close) < 60:
            raise ValueError(f"[{self.ticker}] Need ≥ 60 rows, got {len(close)}")

        self.last_price = float(close.iloc[-1])
        log_returns = np.log(close / close.shift(1)).dropna() * 100  # scale to %
        self.log_returns = log_returns

        model = arch_model(log_returns, vol="GARCH", p=1, q=1, mean="Constant", dist="normal")
        self.result = model.fit(disp="off", show_warning=False)
        log.info("[%s] GARCH fit: omega=%.4f alpha=%.4f beta=%.4f",
                 self.ticker,
                 self.result.params["omega"],
                 self.result.params["alpha[1]"],
                 self.result.params["beta[1]"])

    # ── Predict ────────────────────────────────────────────────────────────────

    def predict(self, horizon: int = 15) -> pd.DataFrame:
        """
        Returns DataFrame with columns:
          target_date, predicted_close, predicted_volatility, lower_bound, upper_bound
        """
        if self.result is None:
            raise RuntimeError("Model not fitted. Call fit() first.")

        forecast = self.result.forecast(horizon=horizon, reindex=False)
        cond_var = forecast.variance.values[-1]          # shape (horizon,)
        cond_vol = np.sqrt(cond_var) / 100               # back-scale from %
        mean_ret = self.result.params["mu"] / 100

        prices, lowers, uppers = price_path_with_band(self.last_price, np.full(horizon, mean_ret), cond_vol)

        last_date = self.log_returns.index[-1]
        if isinstance(last_date, str):
            last_date = pd.to_datetime(last_date).date()

        dates = pd.bdate_range(start=pd.Timestamp(last_date) + pd.Timedelta(days=1),
                               periods=horizon).date

        return pd.DataFrame({
            "target_date": dates,
            "predicted_close": prices,
            "predicted_volatility": cond_vol.tolist(),
            "lower_bound": lowers,
            "upper_bound": uppers,
        })

    # ── Persistence ────────────────────────────────────────────────────────────

    def save(self) -> None:
        os.makedirs(ARTIFACTS_DIR, exist_ok=True)
        path = os.path.join(ARTIFACTS_DIR, f"garch_{self.ticker}.pkl")
        with open(path, "wb") as f:
            pickle.dump({"result": self.result,
                         "last_price": self.last_price,
                         "log_returns": self.log_returns}, f)

    def load(self) -> bool:
        path = os.path.join(ARTIFACTS_DIR, f"garch_{self.ticker}.pkl")
        if not os.path.exists(path):
            return False
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.result = data["result"]
        self.last_price = data["last_price"]
        self.log_returns = data["log_returns"]
        return True