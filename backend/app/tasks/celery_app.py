from celery import Celery
from celery.schedules import crontab
import logging
import sys
import os

# Make sure the app/ directory is on the path when running from inside it
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings

log = logging.getLogger(__name__)

app = Celery(
    "finforecast",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["tasks.scheduled_tasks"],   # no "app." prefix
)

app.conf.timezone = "UTC"

app.conf.beat_schedule = {
    "fetch-prices-daily": {
        "task": "tasks.scheduled_tasks.task_fetch_prices",
        "schedule": crontab(hour=6, minute=0),
    },
    "run-statistical-models-daily": {
        "task": "tasks.scheduled_tasks.task_run_statistical",
        "schedule": crontab(hour=7, minute=0),
    },
    "run-lstm-gnn-daily": {
        "task": "tasks.scheduled_tasks.task_run_lstm_gnn",
        "schedule": crontab(hour=8, minute=0),
    },
    "evaluate-forecasts-daily": {
        "task": "tasks.scheduled_tasks.task_evaluate_forecasts",
        "schedule": crontab(hour=9, minute=0),
    },
}

app.conf.task_serializer = "json"
app.conf.result_serializer = "json"
app.conf.accept_content = ["json"]