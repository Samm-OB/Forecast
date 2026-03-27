"""
Complete Diagnostic & Fix Script
Identifies all issues preventing comparison data from showing and provides fixes.
"""

import logging
from datetime import date, timedelta
from database import SessionLocal, Stock, DailyPrice, Prediction

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)


def diagnose_all_issues():
    db = SessionLocal()
    today = date.today()
    
    print("\n" + "=" * 80)
    print("COMPLETE DIAGNOSTIC - Why Comparison Page Shows No Data")
    print("=" * 80)
    
    # Issue 1: Check predictions
    print("\n📊 ISSUE 1: PREDICTION TARGET DATES")
    print("-" * 80)
    
    total_preds = db.query(Prediction).count()
    print(f"Total predictions in database: {total_preds}")
    
    if total_preds > 0:
        # Check earliest and latest target dates
        from sqlalchemy import func as sqlfunc
        earliest = db.query(sqlfunc.min(Prediction.target_date)).scalar()
        latest = db.query(sqlfunc.max(Prediction.target_date)).scalar()
        
        print(f"Prediction target dates span: {earliest} to {latest}")
        print(f"Today's date: {today}")
        
        # Check if any are in the past
        past_preds = db.query(Prediction).filter(
            Prediction.target_date <= today
        ).count()
        
        future_preds = db.query(Prediction).filter(
            Prediction.target_date > today
        ).count()
        
        print(f"\nPredictions with target_date <= today: {past_preds}")
        print(f"Predictions with target_date > today: {future_preds}")
        
        if past_preds == 0:
            print("\n❌ ROOT CAUSE: ALL predictions have future target dates!")
            print("   The comparison page only shows predictions where target_date <= today.")
            print("   Since all your predictions are for future dates, there's nothing to compare.")
            print("\n   SOLUTION: Run backfill_predictions.py to create historical predictions.")
        else:
            # Check if actuals are filled
            with_actuals = db.query(Prediction).filter(
                Prediction.target_date <= today,
                Prediction.actual_close.isnot(None)
            ).count()
            
            without_actuals = db.query(Prediction).filter(
                Prediction.target_date <= today,
                Prediction.actual_close.is_(None)
            ).count()
            
            print(f"\nPast predictions WITH actuals filled: {with_actuals}")
            print(f"Past predictions WITHOUT actuals filled: {without_actuals}")
            
            if without_actuals > 0:
                print("\n⚠ Some past predictions don't have actuals filled.")
                print("   Checking if price data exists...")
                
                # Sample check
                sample = db.query(Prediction).filter(
                    Prediction.target_date <= today,
                    Prediction.actual_close.is_(None)
                ).first()
                
                if sample:
                    stock = db.query(Stock).get(sample.stock_id)
                    price = db.query(DailyPrice).filter_by(
                        stock_id=sample.stock_id,
                        date=sample.target_date
                    ).first()
                    
                    print(f"\n   Sample: {stock.ticker} target_date={sample.target_date}")
                    if price:
                        print(f"   ✓ Price data EXISTS (${price.close})")
                        print("   → Run: python manual_fix.py to fill actuals")
                    else:
                        print(f"   ✗ Price data MISSING")
                        print("   → Run: task_fetch_prices to get latest data")
    else:
        print("\n❌ ROOT CAUSE: NO predictions in database at all!")
        print("   Models haven't created any forecasts yet.")
        print("\n   SOLUTION: Run the pipeline to create predictions:")
        print("   curl http://localhost:8000/api/pipeline/run")
    
    # Issue 2: LSTM-GNN Model
    print("\n\n🤖 ISSUE 2: LSTM-GNN MODEL FAILURE")
    print("-" * 80)
    print("Error: Layer GraphAttention does not have a `compute_output_shape` method")
    print("\n❌ ROOT CAUSE: Missing required method for TimeDistributed wrapper")
    print("\n   SOLUTION: Add compute_output_shape() method to GraphAttention class:")
    print("""
   def compute_output_shape(self, input_shape):
       return (input_shape[0], input_shape[1], self.units)
    """)
    print("   See: lstm_gnn_model_fixed.py for complete fix")
    
    # Issue 3: Yahoo Finance Date Error
    print("\n\n📅 ISSUE 3: YAHOO FINANCE DATE ERRORS")
    print("-" * 80)
    print("Error: 'start date cannot be after end date'")
    print("\n⚠ This happens when:")
    print("   1. Latest price in DB is from today")
    print("   2. Code calculates start = latest + 1 day = tomorrow")
    print("   3. Yahoo Finance rejects future dates")
    print("\n   This is NOT causing the comparison issue, just a minor fetch error.")
    print("   It auto-resolves when market opens tomorrow.")
    
    # Summary
    print("\n\n" + "=" * 80)
    print("SUMMARY & ACTION PLAN")
    print("=" * 80)
    
    with_actuals = db.query(Prediction).filter(
        Prediction.actual_close.isnot(None)
    ).count()
    
    if with_actuals == 0:
        print("\n🎯 TO FIX COMPARISON PAGE (QUICK):")
        print("   1. Run: python backfill_predictions.py")
        print("      (Creates historical predictions with actuals)")
        print("\n   2. Refresh comparison page - data will appear")
    else:
        print(f"\n✅ You have {with_actuals} predictions with actuals")
        print("   Comparison page should work. If not, check:")
        print("   - Stock ticker matches between frontend/backend")
        print("   - Model type matches (garch, arima_garch, lstm_gnn)")
        print("   - Frontend API call is correct")
    
    print("\n🎯 TO FIX LSTM-GNN MODEL:")
    print("   1. Replace GraphAttention class with fixed version")
    print("   2. See: lstm_gnn_model_fixed.py")
    
    print("\n🎯 FOR LONG-TERM SOLUTION:")
    print("   1. Replace scheduled_tasks.py with scheduled_tasks_fixed.py")
    print("      (Fixes task orchestration race condition)")
    print("\n   2. Set up daily scheduled tasks:")
    print("      - 4:30 PM: Fetch prices")
    print("      - 6:00 PM: Train models")
    print("      - 7:00 PM: Evaluate forecasts")
    
    print("\n" + "=" * 80 + "\n")
    
    db.close()


if __name__ == "__main__":
    diagnose_all_issues()