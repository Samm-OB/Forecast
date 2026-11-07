# forecasting\backend\app\config.py
from pydantic_settings import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    database_url: str = "postgresql://finuser:finpass@localhost:5432/finforecast"
    redis_url: str = "redis://localhost:6379/0"
    artifacts_dir: str = "./artifacts"

    host: str = "0.0.0.0"
    port: int = 8000
    secret_key: str = "change-me"
    environment: str = "development"
    debug: bool = False
    cors_origins: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    international_tickers: List[str] = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA"]
    ngx_tickers: List[str] = [
        "DANGCEM.LA", "MTNN.LA", "ZENITHBANK.LA", "GTCO.LA", "ACCESSCORP.LA"
    ]

    sequence_window: int = 30
    forecast_horizon: int = 15

    model_config = {
        "env_file": os.path.join(os.path.dirname(__file__), ".env"),
        "extra": "ignore",
    }

settings = Settings()
ALL_TICKERS = settings.international_tickers + settings.ngx_tickers
