"""
Diagnostic Script - Check why comparison page shows no data
Run this to see what's in your database and identify the issue.
"""

from datetime import date, timedelta
from database import SessionLocal, Stock, DailyPrice, Prediction

def diagnose_comparison_issue():
    db = SessionLocal()
    today = date.today()
    
    print("=" * 80)
    print("FORECASTING COMPARISON DIAGNOSTIC")
    print("=" * 80)
    
    # 1. Check stocks
    stocks = db.query(Stock).filter_by(is_active=True).all()
    print(f"\n1. ACTIVE STOCKS: {len(stocks)}")
    for s in stocks[:5]:
        print(f"   - {s.ticker} ({s.name})")
    
    # 2. Check predictions
    print(f"\n2. PREDICTIONS IN DATABASE:")
    for model in ['garch', 'arima_garch', 'lstm_gnn']:
        total = db.query(Prediction).filter_by(model_type=model).count()
        with_actual = db.query(Prediction).filter_by(model_type=model).filter(
            Prediction.actual_close.isnot(None)
        ).count()
        print(f"   {model:15} - Total: {total:4}, With actuals: {with_actual:4}")
    
    # 3. Check for matured predictions (target_date passed but no actual)
    print(f"\n3. MATURED PREDICTIONS (target_date <= today, no actual filled):")
    matured = db.query(Prediction).filter(
        Prediction.target_date <= today,
        Prediction.actual_close.is_(None)
    ).count()
    print(f"   Found: {matured} predictions waiting to be evaluated")
    
    if matured > 0:
        # Show sample
        samples = db.query(Prediction).filter(
            Prediction.target_date <= today,
            Prediction.actual_close.is_(None)
        ).limit(5).all()
        print("\n   Sample matured predictions:")
        for p in samples:
            stock = db.query(Stock).get(p.stock_id)
            print(f"   - {stock.ticker} | {p.model_type:15} | target: {p.target_date} | forecast: {p.forecast_date}")
    
    # 4. Check if price data exists for those dates
    if matured > 0:
        print(f"\n4. CHECKING IF PRICE DATA EXISTS FOR MATURED PREDICTIONS:")
        sample_pred = db.query(Prediction).filter(
            Prediction.target_date <= today,
            Prediction.actual_close.is_(None)
        ).first()
        
        if sample_pred:
            stock = db.query(Stock).get(sample_pred.stock_id)
            price = db.query(DailyPrice).filter_by(
                stock_id=sample_pred.stock_id,
                date=sample_pred.target_date
            ).first()
            
            print(f"   Sample: {stock.ticker} on {sample_pred.target_date}")
            if price:
                print(f"   ✓ Price data EXISTS: ${price.close}")
            else:
                print(f"   ✗ Price data MISSING for this date")
                
                # Check what dates we DO have
                latest_price = db.query(DailyPrice).filter_by(
                    stock_id=sample_pred.stock_id
                ).order_by(DailyPrice.date.desc()).first()
                
                if latest_price:
                    print(f"   Latest price data: {latest_price.date}")
                    print(f"   Gap: {(sample_pred.target_date - latest_price.date).days} days")
                else:
                    print(f"   NO price data at all for {stock.ticker}")
    
    # 5. Check date ranges
    print(f"\n5. DATE RANGES:")
    print(f"   Today: {today}")
    
    earliest_pred = db.query(Prediction.target_date).order_by(
        Prediction.target_date
    ).first()
    latest_pred = db.query(Prediction.target_date).order_by(
        Prediction.target_date.desc()
    ).first()
    
    if earliest_pred and latest_pred:
        print(f"   Predictions span: {earliest_pred[0]} to {latest_pred[0]}")
        print(f"   Future predictions: {db.query(Prediction).filter(Prediction.target_date > today).count()}")
        print(f"   Past predictions: {db.query(Prediction).filter(Prediction.target_date <= today).count()}")
    
    # 6. What would the comparison page show?
    print(f"\n6. WHAT COMPARISON PAGE WOULD SHOW:")
    for ticker in ['AAPL', 'DANGCEM.LA']:
        stock = db.query(Stock).filter_by(ticker=ticker).first()
        if stock:
            for model in ['garch', 'arima_garch', 'lstm_gnn']:
                count = db.query(Prediction).filter_by(
                    stock_id=stock.id,
                    model_type=model
                ).filter(
                    Prediction.actual_close.isnot(None)
                ).count()
                print(f"   {ticker:12} | {model:15} → {count} points")
    
    # 7. Recommendations
    print(f"\n7. RECOMMENDATIONS:")
    if matured == 0:
        print("   ⚠ No predictions have matured yet (all target_dates are in the future)")
        print("   → Wait for predictions to mature, or create some with past target dates for testing")
    elif matured > 0:
        # Check if prices exist
        missing_prices = 0
        for pred in db.query(Prediction).filter(
            Prediction.target_date <= today,
            Prediction.actual_close.is_(None)
        ).limit(20):
            price = db.query(DailyPrice).filter_by(
                stock_id=pred.stock_id,
                date=pred.target_date
            ).first()
            if not price:
                missing_prices += 1
        
        if missing_prices > 0:
            print(f"   ⚠ {missing_prices} matured predictions missing price data")
            print("   → Run: task_fetch_prices to get latest market data")
        else:
            print(f"   ✓ Price data exists for matured predictions")
            print("   → Run: task_evaluate_forecasts to fill in actual_close values")
    
    print("\n" + "=" * 80)
    print("NEXT STEPS:")
    print("1. Run: curl http://localhost:8000/api/pipeline/run")
    print("2. Or manually in Python:")
    print("   from services.model_runner import evaluate_matured_forecasts")
    print("   from database import SessionLocal")
    print("   db = SessionLocal()")
    print("   result = evaluate_matured_forecasts(db)")
    print("   print(result)")
    print("=" * 80)
    
    db.close()

if __name__ == "__main__":
    diagnose_comparison_issue()