# forecasting\backend\app\database.py
from sqlalchemy import create_engine, Column, Integer, String, Numeric, BigInteger, Date, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.sql import func
from config import settings

# SQLAlchemy 2.1 maps bare "postgresql://" to psycopg v3; we ship psycopg2-binary.
_db_url = settings.database_url
if _db_url.startswith("postgresql://"):
    _db_url = _db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
engine = create_engine(_db_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── ORM Models ─────────────────────────────────────────────────────────────────

class Stock(Base):
    __tablename__ = "stocks"
    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(100))
    exchange = Column(String(10))   # 'NGX' | 'NASDAQ' | 'NYSE' etc.
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    prices = relationship("DailyPrice", back_populates="stock", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="stock", cascade="all, delete-orphan")
    metrics = relationship("ModelMetric", back_populates="stock", cascade="all, delete-orphan")


class DailyPrice(Base):
    __tablename__ = "daily_prices"
    __table_args__ = (UniqueConstraint("stock_id", "date", name="uq_stock_date"),)

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    open = Column(Numeric(20, 6))
    high = Column(Numeric(20, 6))
    low = Column(Numeric(20, 6))
    close = Column(Numeric(20, 6))
    volume = Column(BigInteger)
    adjusted_close = Column(Numeric(20, 6))

    stock = relationship("Stock", back_populates="prices")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint("stock_id", "model_type", "forecast_date", "target_date",
                         name="uq_prediction"),
    )

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False, index=True)
    model_type = Column(String(20), nullable=False)  # 'garch' | 'arima_garch' | 'lstm_gnn'
    forecast_date = Column(Date, nullable=False)     # date prediction was made
    target_date = Column(Date, nullable=False)       # date being predicted
    predicted_close = Column(Numeric(20, 6))
    predicted_volatility = Column(Numeric(20, 8))    # optional – from GARCH/ARIMA-GARCH
    lower_bound = Column(Numeric(20, 6))             # 95% CI lower
    upper_bound = Column(Numeric(20, 6))             # 95% CI upper
    actual_close = Column(Numeric(20, 6))            # filled when target_date arrives
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    stock = relationship("Stock", back_populates="predictions")


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False, index=True)
    model_type = Column(String(20), nullable=False)
    as_of_date = Column(Date, nullable=False)
    horizon = Column(Integer)        # how many days ahead
    mae = Column(Numeric(20, 8))
    rmse = Column(Numeric(20, 8))
    mape = Column(Numeric(20, 8))
    num_samples = Column(Integer)

    stock = relationship("Stock", back_populates="metrics")


# ── Helpers ────────────────────────────────────────────────────────────────────

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    Base.metadata.create_all(bind=engine)