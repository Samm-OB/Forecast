from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from database import get_db, Stock, Prediction
from schemas import PredictionOut, ForecastResponse, TaskResponse

router = APIRouter(prefix="/api/forecasts", tags=["forecasts"])


@router.get("/{ticker}", response_model=ForecastResponse)
def get_latest_forecasts(
    ticker: str,
    forecast_date: Optional[date] = None,
    db: Session = Depends(get_db)
):
    """
    Returns the latest 15-day forecasts from all 3 models for a given stock.
    If forecast_date is provided, return forecasts made on that specific date.
    """
    stock = db.query(Stock).filter_by(ticker=ticker.upper()).first()
    if not stock:
        raise HTTPException(404, f"Stock '{ticker}' not found")

    # Determine the forecast_date to use (latest available if not specified)
    if forecast_date is None:
        latest = (
            db.query(Prediction.forecast_date)
            .filter_by(stock_id=stock.id)
            .order_by(Prediction.forecast_date.desc())
            .first()
        )
        if latest is None:
            return ForecastResponse(ticker=ticker, forecasts={})
        forecast_date = latest[0]

    result: dict[str, List[PredictionOut]] = {}
    for model_type in ("garch", "arima_garch", "lstm_gnn"):
        preds = (
            db.query(Prediction)
            .filter_by(stock_id=stock.id, model_type=model_type, forecast_date=forecast_date)
            .order_by(Prediction.target_date)
            .all()
        )
        if preds:
            result[model_type] = [PredictionOut.model_validate(p) for p in preds]

    return ForecastResponse(ticker=ticker, forecasts=result)


@router.get("/{ticker}/history")
def get_forecast_history(
    ticker: str,
    model_type: Optional[str] = None,
    limit: int = 30,
    db: Session = Depends(get_db),
):
    """Returns all (forecast_date, target_date, predicted, actual) rows for comparison."""
    stock = db.query(Stock).filter_by(ticker=ticker.upper()).first()
    if not stock:
        raise HTTPException(404, f"Stock '{ticker}' not found")

    q = (
        db.query(Prediction)
        .filter_by(stock_id=stock.id)
        .filter(Prediction.actual_close.isnot(None))
        .order_by(Prediction.target_date.desc())
    )
    if model_type:
        q = q.filter_by(model_type=model_type)

    rows = q.limit(limit).all()
    return [PredictionOut.model_validate(r) for r in rows]


@router.post("/trigger", response_model=TaskResponse)
def trigger_pipeline(db: Session = Depends(get_db)):
    """Manually trigger the full data fetch + train + predict pipeline."""
    from app.tasks.scheduled_tasks import task_trigger_all
    task = task_trigger_all.delay()
    return TaskResponse(task_id=task.id, status="queued", message="Full pipeline triggered.")


@router.post("/upload-ngx-csv", response_model=TaskResponse)
async def upload_ngx_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload a CSV file with NGX price data."""
    from app.services.data_fetcher import ingest_ngx_csv

    content = await file.read()
    try:
        summary = ingest_ngx_csv(db, content, file.filename)
    except ValueError as e:
        raise HTTPException(400, str(e))

    return TaskResponse(
        task_id="csv_upload",
        status="success",
        message=f"Ingested data: {summary}"
    )