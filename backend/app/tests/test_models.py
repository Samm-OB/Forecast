"""
Offline model tests on simulated GARCH(1,1) prices (no network, no database).

Run from backend/app:  python -m pytest tests -q
"""
import numpy as np
import pandas as pd
import pytest

from models.garch_model import GARCHModel, price_path_with_band
from models.arima_garch_model import ARIMAGARCHModel

H = 15
pytestmark = pytest.mark.filterwarnings("ignore")  # statsmodels convergence chatter


def simulate_prices(n: int, seed: int) -> pd.DataFrame:
    """GARCH(1,1) log returns -> prices, indexed by trading-day `date` objects
    (the same index type load_prices_df produces)."""
    rng = np.random.default_rng(seed)
    omega, alpha, beta, mu = 2e-6, 0.08, 0.90, 3e-4
    var = omega / (1 - alpha - beta)
    r = np.empty(n)
    for t in range(n):
        r[t] = mu + np.sqrt(var) * rng.standard_normal()
        var = omega + alpha * (r[t] - mu) ** 2 + beta * var
    close = 100 * np.exp(np.cumsum(r))
    dates = pd.bdate_range("2015-01-01", periods=n).date
    return pd.DataFrame({"close": close}, index=pd.Index(dates, name="date"))


def test_band_widens_with_horizon():
    prices, lo, hi = price_path_with_band(100.0, np.zeros(H), np.full(H, 0.02))
    width = np.array(hi) - np.array(lo)
    assert np.all(np.diff(width) > 0)
    # h-step sd must be sqrt(h) * daily sd for constant vol
    assert np.log(hi[-1] / prices[-1]) == pytest.approx(1.96 * 0.02 * np.sqrt(H))


@pytest.mark.parametrize("cls", [GARCHModel, ARIMAGARCHModel])
def test_predict_runs_on_trading_day_index(cls):
    """Regression: ARIMA-GARCH raised 'No supported index is available'
    on statsmodels 0.15 when fitted on a date index without a frequency."""
    df = simulate_prices(400, seed=1)
    m = cls("SIM")
    m.fit(df)
    fc = m.predict(H)
    assert len(fc) == H
    assert fc[["predicted_close", "lower_bound", "upper_bound"]].notna().all().all()
    assert (fc["lower_bound"] < fc["predicted_close"]).all()
    assert (fc["predicted_close"] < fc["upper_bound"]).all()
    assert fc["target_date"].iloc[0] > df.index[-1]


@pytest.mark.parametrize("cls", [GARCHModel, ARIMAGARCHModel])
def test_95pct_band_coverage_at_15_days(cls):
    """On data that really is GARCH, the 15-day 95% band should hold ~95%
    of outcomes. The old (non-cumulative) band covered only ~50%."""
    hits = []
    for seed in range(20):
        df = simulate_prices(400 + H, seed=100 + seed)
        train, actual = df.iloc[:-H], float(df["close"].iloc[-1])
        m = cls("SIM")
        m.fit(train)
        fc = m.predict(H)
        hits.append(fc["lower_bound"].iloc[-1] <= actual <= fc["upper_bound"].iloc[-1])
    assert np.mean(hits) >= 0.80  # 20 draws at p=0.95: 0.80 is ~3 sd below
