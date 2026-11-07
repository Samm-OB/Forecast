# forecasting\backend\app\main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from database import create_tables
from routers import stocks, forecasts, metrics
from config import settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting up – creating DB tables if needed…")
    create_tables()

    # Seed stocks and do initial price fetch on first boot
    from database import SessionLocal
    from services.data_fetcher import seed_stocks
    db = SessionLocal()
    seed_stocks(db)
    db.close()
    log.info("Startup complete.")
    yield
    log.info("Shutting down.")


app = FastAPI(
    title="FinForecast API",
    description="Multi-model financial forecasting: GARCH, ARIMA-GARCH, LSTM-GNN",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(stocks.router)
app.include_router(forecasts.router)
app.include_router(metrics.router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "FinForecast"}


@app.get("/api/pipeline/run")
def run_pipeline_now():
    """Kick off the full pipeline immediately (for testing)."""
    from tasks.scheduled_tasks import task_trigger_all
    task = task_trigger_all.delay()
    return {"task_id": task.id, "status": "queued"}