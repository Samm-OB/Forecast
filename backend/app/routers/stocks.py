from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from database import get_db, Stock, DailyPrice
from schemas import StockOut, PriceOut

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/", response_model=List[StockOut])
def list_stocks(db: Session = Depends(get_db)):
    return db.query(Stock).filter_by(is_active=True).all()


@router.get("/{ticker}", response_model=StockOut)
def get_stock(ticker: str, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter_by(ticker=ticker.upper()).first()
    if not stock:
        raise HTTPException(404, f"Stock '{ticker}' not found")
    return stock


@router.get("/{ticker}/prices", response_model=List[PriceOut])
def get_prices(ticker: str, limit: int = 90, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter_by(ticker=ticker.upper()).first()
    if not stock:
        raise HTTPException(404, f"Stock '{ticker}' not found")

    rows = (
        db.query(DailyPrice)
        .filter_by(stock_id=stock.id)
        .order_by(DailyPrice.date.desc())
        .limit(limit)
        .all()
    )
    return list(reversed(rows))