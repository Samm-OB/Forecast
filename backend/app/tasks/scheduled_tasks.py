import logging
from tasks.celery_app import app
from database import SessionLocal
from celery import chain, group

log = logging.getLogger(__name__)


@app.task(name="tasks.scheduled_tasks.task_fetch_prices", bind=True, max_retries=3)
def task_fetch_prices(self):
    log.info("[Task] fetch_prices started")
    try:
        from services.data_fetcher import refresh_all_prices
        db = SessionLocal()
        result = refresh_all_prices(db)
        db.close()
        log.info("[Task] fetch_prices done: %s", result)
        return result
    except Exception as exc:
        log.error("[Task] fetch_prices failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)


@app.task(name="tasks.scheduled_tasks.task_run_statistical", bind=True, max_retries=2)
def task_run_statistical(self):
    log.info("[Task] run_statistical started")
    try:
        from services.model_runner import run_garch_and_arima
        db = SessionLocal()
        result = run_garch_and_arima(db)
        db.close()
        log.info("[Task] run_statistical done: %s", result)
        return result
    except Exception as exc:
        log.error("[Task] run_statistical failed: %s", exc)
        raise self.retry(exc=exc, countdown=600)


@app.task(name="tasks.scheduled_tasks.task_run_lstm_gnn", bind=True, max_retries=2)
def task_run_lstm_gnn(self):
    log.info("[Task] run_lstm_gnn started")
    try:
        from services.model_runner import run_lstm_gnn
        db = SessionLocal()
        result = run_lstm_gnn(db, epochs=15)
        db.close()
        log.info("[Task] run_lstm_gnn done: %s", result)
        return result
    except Exception as exc:
        log.error("[Task] run_lstm_gnn failed: %s", exc)
        raise self.retry(exc=exc, countdown=900)


@app.task(name="tasks.scheduled_tasks.task_evaluate_forecasts", bind=True)
def task_evaluate_forecasts(self):
    log.info("[Task] evaluate_forecasts started")
    try:
        from services.model_runner import evaluate_matured_forecasts
        db = SessionLocal()
        result = evaluate_matured_forecasts(db)
        db.close()
        log.info("[Task] evaluate_forecasts done: %s", result)
        return result
    except Exception as exc:
        log.error("[Task] evaluate_forecasts failed: %s", exc)
        return {"error": str(exc)}


@app.task(name="tasks.scheduled_tasks.task_trigger_all")
def task_trigger_all():
    """
    FIXED: Run tasks in proper sequence using Celery chains.
    1. Fetch prices first
    2. Then run models in parallel
    3. Finally evaluate forecasts after everything completes
    """
    # Create a workflow: fetch -> models (parallel) -> evaluate
    workflow = chain(
        task_fetch_prices.si(),  # .si() = immutable signature (doesn't pass result)
        group(
            task_run_statistical.si(),
            task_run_lstm_gnn.si()
        ),
        task_evaluate_forecasts.si()
    )
    
    result = workflow.apply_async()
    return {"status": "orchestrated pipeline started", "chain_id": result.id}


# Alternative: Simple sequential version if Celery chains don't work
@app.task(name="tasks.scheduled_tasks.task_trigger_all_sequential")
def task_trigger_all_sequential():
    """Run all tasks sequentially - guaranteed order but slower."""
    results = {}
    
    # 1. Fetch prices first
    results['fetch'] = task_fetch_prices()
    
    # 2. Run models
    results['garch_arima'] = task_run_statistical()
    results['lstm_gnn'] = task_run_lstm_gnn()
    
    # 3. Evaluate after models complete
    results['evaluate'] = task_evaluate_forecasts()
    
    return results