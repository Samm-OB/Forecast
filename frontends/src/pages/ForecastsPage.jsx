// forecasting\frontends\src\pages\ForecastsPage.jsx
import { useState, useEffect } from 'react';
import { fetchStocks, fetchPrices, fetchForecasts } from '../services/Api';
import StockSelector from '../components/StockSelector';
import ForecastChart from '../components/ForecastChart';
import ForecastTable from '../components/ForecastTable';
import { SectionHeading, Spinner, EmptyState } from '../components/UI';

export default function ForecastsPage() {
  const [stocks,    setStocks]    = useState([]);
  const [ticker,    setTicker]    = useState('AAPL');
  const [prices,    setPrices]    = useState([]);
  const [forecasts, setForecasts] = useState({});
  const [loading,   setLoading]   = useState(false);

  useEffect(() => { fetchStocks().then(setStocks).catch(() => {}); }, []);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    Promise.all([fetchPrices(ticker, 30), fetchForecasts(ticker)])
      .then(([p, f]) => { setPrices(p); setForecasts(f.forecasts || {}); })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [ticker]);

  const lastClose = prices.length > 0 ? parseFloat(prices[prices.length - 1]?.close) : null;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl text-white/90">Forecasts</h1>
          <p className="text-sm text-white/25 font-mono mt-1">15-day ahead predictions per model</p>
        </div>
        <StockSelector stocks={stocks} selected={ticker} onChange={setTicker} />
      </div>

      {loading ? (
        <div className="flex justify-center py-20"><Spinner size={32} /></div>
      ) : Object.keys(forecasts).length === 0 ? (
        <EmptyState message="No forecasts found. Ensure the pipeline has run at least once." />
      ) : (
        <>
          <ForecastChart prices={prices} forecasts={forecasts} />

          <div>
            <SectionHeading sub="Predicted close prices with 95% confidence intervals">
              Forecast Table — {ticker}
            </SectionHeading>
            <ForecastTable forecasts={forecasts} lastClose={lastClose} />
          </div>
        </>
      )}
    </div>
  );
}