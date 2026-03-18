from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from database import get_db, Stock, ModelMetric
from schemas import MetricOut, MetricsResponse

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("/{ticker}", response_model=MetricsResponse)
def get_metrics(
    ticker: str,
    model_type: Optional[str] = Query(None),
    horizon: Optional[int] = Query(None),
    limit: int = Query(60),
    db: Session = Depends(get_db),
):
    stock = db.query(Stock).filter_by(ticker=ticker.upper()).first()
    if not stock:
        raise HTTPException(404, f"Stock '{ticker}' not found")

    q = (
        db.query(ModelMetric)
        .filter_by(stock_id=stock.id)
        .order_by(ModelMetric.as_of_date.desc())
    )
    if model_type:
        q = q.filter_by(model_type=model_type)
    if horizon:
        q = q.filter_by(horizon=horizon)

    rows = q.limit(limit).all()
    return MetricsResponse(
        ticker=ticker,
        metrics=[MetricOut.model_validate(r) for r in rows]
    )


@router.get("/summary/all")
def get_all_metrics_summary(db: Session = Depends(get_db)):
    """Aggregate latest MAE/RMSE/MAPE per stock + model."""
    from sqlalchemy import func

    stocks = db.query(Stock).filter_by(is_active=True).all()
    result = []

    for stock in stocks:
        for model_type in ("garch", "arima_garch", "lstm_gnn"):
            row = (
                db.query(
                    func.avg(ModelMetric.mae).label("avg_mae"),
                    func.avg(ModelMetric.rmse).label("avg_rmse"),
                    func.avg(ModelMetric.mape).label("avg_mape"),
                    func.count(ModelMetric.id).label("n"),
                )
                .filter_by(stock_id=stock.id, model_type=model_type)
                .first()
            )
            if row and row.n:
                result.append({
                    "ticker": stock.ticker,
                    "model_type": model_type,
                    "avg_mae": float(row.avg_mae or 0),
                    "avg_rmse": float(row.avg_rmse or 0),
                    "avg_mape": float(row.avg_mape or 0),
                    "num_evaluations": int(row.n),
                })

    return result