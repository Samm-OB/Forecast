from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal


# ── Stock ──────────────────────────────────────────────────────────────────────

class StockOut(BaseModel):
    id: int
    ticker: str
    name: Optional[str]
    exchange: Optional[str]
    is_active: bool

    model_config = {"from_attributes": True}


# ── Prices ─────────────────────────────────────────────────────────────────────

class PriceOut(BaseModel):
    date: date
    open: Optional[Decimal]
    high: Optional[Decimal]
    low: Optional[Decimal]
    close: Optional[Decimal]
    volume: Optional[int]
    adjusted_close: Optional[Decimal]

    model_config = {"from_attributes": True}


# ── Predictions ────────────────────────────────────────────────────────────────

class PredictionOut(BaseModel):
    id: int
    model_type: str
    forecast_date: date
    target_date: date
    predicted_close: Optional[Decimal]
    predicted_volatility: Optional[Decimal]
    lower_bound: Optional[Decimal]
    upper_bound: Optional[Decimal]
    actual_close: Optional[Decimal]

    model_config = {"from_attributes": True}


class ForecastResponse(BaseModel):
    ticker: str
    forecasts: dict[str, List[PredictionOut]]   # keyed by model_type


# ── Metrics ────────────────────────────────────────────────────────────────────

class MetricOut(BaseModel):
    model_type: str
    as_of_date: date
    horizon: Optional[int]
    mae: Optional[Decimal]
    rmse: Optional[Decimal]
    mape: Optional[Decimal]
    num_samples: Optional[int]

    model_config = {"from_attributes": True}


class MetricsResponse(BaseModel):
    ticker: str
    metrics: List[MetricOut]


# ── Upload (NGX CSV) ───────────────────────────────────────────────────────────

class NGXRow(BaseModel):
    date: date
    ticker: str
    open: Optional[float]
    high: Optional[float]
    low: Optional[float]
    close: Optional[float]
    volume: Optional[int]


# ── Status ─────────────────────────────────────────────────────────────────────

class TaskResponse(BaseModel):
    task_id: str
    status: str
    message: str