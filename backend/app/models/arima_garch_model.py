"""
ARIMA-GARCH Hybrid Model
- ARIMA(p,0,q) on log returns → captures mean dynamics
- GARCH(1,1) on ARIMA residuals → captures volatility clustering
- Combined forecast: ARIMA mean + GARCH confidence bands
"""

import logging
import os
import pickle
import warnings
from typing import Optional, Tuple

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from arch import arch_model

warnings.filterwarnings("ignore")
log = logging.getLogger(__name__)

ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "/app/artifacts")


def _best_arima_order(log_returns: pd.Series, max_p: int = 3, max_q: int = 3) -> Tuple[int, int, int]:
    """Grid search ARIMA(p, 0, q) orders by AIC."""
    best_aic = np.inf
    best_order = (1, 0, 0)

    for p in range(max_p + 1):
        for q in range(max_q + 1):
            if p == 0 and q == 0:
                continue
            try:
                m = ARIMA(log_returns, order=(p, 0, q)).fit(method_kwargs={"warn_convergence": False})
                if m.aic < best_aic:
                    best_aic = m.aic
                    best_order = (p, 0, q)
            except Exception:
                continue

    log.info("Best ARIMA order: %s  AIC=%.2f", best_order, best_aic)
    return best_order


class ARIMAGARCHModel:
    """
    Hybrid ARIMA-GARCH:
      1. Fit ARIMA on log returns to model the conditional mean.
      2. Fit GARCH(1,1) on ARIMA residuals to model conditional variance.
      3. Forecast via ARIMA mean + GARCH volatility → price path + CI.
    """

    MODEL_TYPE = "arima_garch"

    def __init__(self, ticker: str):
        self.ticker = ticker
        self.arima_result = None
        self.garch_result = None
        self.arima_order: Optional[Tuple] = None
        self.last_price: Optional[float] = None
        self.log_returns: Optional[pd.Series] = None

    # ── Fit ────────────────────────────────────────────────────────────────────

    def fit(self, prices_df: pd.DataFrame) -> None:
        close = prices_df["close"].astype(float).dropna()
        if len(close) < 80:
            raise ValueError(f"[{self.ticker}] Need ≥ 80 rows, got {len(close)}")

        self.last_price = float(close.iloc[-1])
        log_returns = np.log(close / close.shift(1)).dropna()
        self.log_returns = log_returns

        # Step 1: fit ARIMA
        self.arima_order = _best_arima_order(log_returns)
        self.arima_result = ARIMA(log_returns, order=self.arima_order).fit(
            method_kwargs={"warn_convergence": False}
        )

        # Step 2: extract residuals → fit GARCH
        residuals = self.arima_result.resid.dropna() * 100  # scale to %
        garch = arch_model(residuals, vol="GARCH", p=1, q=1, mean="Zero", dist="normal")
        self.garch_result = garch.fit(disp="off", show_warning=False)

        log.info(
            "[%s] ARIMA%s + GARCH(1,1) fit complete. GARCH alpha=%.4f beta=%.4f",
            self.ticker,
            self.arima_order,
            self.garch_result.params["alpha[1]"],
            self.garch_result.params["beta[1]"],
        )

    # ── Predict ────────────────────────────────────────────────────────────────

    def predict(self, horizon: int = 15) -> pd.DataFrame:
        if self.arima_result is None or self.garch_result is None:
            raise RuntimeError("Model not fitted. Call fit() first.")

        # ARIMA mean forecast
        arima_fc = self.arima_result.get_forecast(steps=horizon)
        mean_returns = arima_fc.predicted_mean.values  # log return per day

        # GARCH volatility forecast (on residuals, % scale)
        garch_fc = self.garch_result.forecast(horizon=horizon, reindex=False)
        cond_vol = np.sqrt(garch_fc.variance.values[-1]) / 100  # back to decimal

        # Convert to prices
        prices, lowers, uppers = [], [], []
        price = self.last_price
        for i in range(horizon):
            r = float(mean_returns[i])
            v = float(cond_vol[i])
            price_next = price * np.exp(r)
            lower = price * np.exp(r - 1.96 * v)
            upper = price * np.exp(r + 1.96 * v)
            prices.append(float(price_next))
            lowers.append(float(lower))
            uppers.append(float(upper))
            price = price_next

        last_date = self.log_returns.index[-1]
        if isinstance(last_date, str):
            last_date = pd.to_datetime(last_date).date()

        dates = pd.bdate_range(
            start=pd.Timestamp(last_date) + pd.Timedelta(days=1),
            periods=horizon
        ).date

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
        path = os.path.join(ARTIFACTS_DIR, f"arima_garch_{self.ticker}.pkl")
        with open(path, "wb") as f:
            pickle.dump({
                "arima_result": self.arima_result,
                "garch_result": self.garch_result,
                "arima_order": self.arima_order,
                "last_price": self.last_price,
                "log_returns": self.log_returns,
            }, f)

    def load(self) -> bool:
        path = os.path.join(ARTIFACTS_DIR, f"arima_garch_{self.ticker}.pkl")
        if not os.path.exists(path):
            return False
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.arima_result = data["arima_result"]
        self.garch_result = data["garch_result"]
        self.arima_order = data["arima_order"]
        self.last_price = data["last_price"]
        self.log_returns = data["log_returns"]
        return True