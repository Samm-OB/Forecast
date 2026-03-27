"""
Manual Fix Script - Populate comparison data immediately
This will:
1. Fetch latest prices
2. Fill in actual_close for matured predictions
3. Compute metrics

Run this if you want to see comparison data immediately.
"""

import logging
from datetime import date
from database import SessionLocal

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)


def manual_fix():
    db = SessionLocal()
    
    print("\n" + "=" * 80)
    print("MANUAL FIX - Populating Comparison Data")
    print("=" * 80 + "\n")
    
    # Step 1: Fetch latest prices
    print("Step 1: Fetching latest market prices...")
    try:
        from services.data_fetcher import refresh_all_prices
        price_result = refresh_all_prices(db)
        print(f"✓ Prices updated: {price_result}")
    except Exception as e:
        print(f"✗ Price fetch failed: {e}")
        return
    
    # Step 2: Evaluate matured forecasts
    print("\nStep 2: Evaluating matured forecasts...")
    try:
        from services.model_runner import evaluate_matured_forecasts
        eval_result = evaluate_matured_forecasts(db)
        print(f"✓ Evaluation complete: {eval_result}")
    except Exception as e:
        print(f"✗ Evaluation failed: {e}")
        return
    
    # Step 3: Verify results
    print("\nStep 3: Verifying comparison data...")
    from database import Prediction, Stock
    
    for ticker in ['AAPL', 'MSFT', 'DANGCEM.LA', 'MTNN.LA']:
        stock = db.query(Stock).filter_by(ticker=ticker).first()
        if stock:
            count = db.query(Prediction).filter_by(
                stock_id=stock.id
            ).filter(
                Prediction.actual_close.isnot(None)
            ).count()
            
            if count > 0:
                print(f"  ✓ {ticker}: {count} predictions with actuals")
            else:
                print(f"  ○ {ticker}: No actuals yet (predictions may be too recent)")
    
    db.close()
    
    print("\n" + "=" * 80)
    print("COMPLETE - Refresh your comparison page to see data")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    manual_fix()