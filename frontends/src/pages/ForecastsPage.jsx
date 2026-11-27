import { fetchPrices, fetchForecasts } from '../services/Api';
import useFetch from '../hooks/useFetch';
import { useApp } from '../context/appContext';
import { formatPrice } from '../theme';
import ForecastChart from '../components/ForecastChart';
import ForecastTable from '../components/ForecastTable';
import StockSelector from '../components/StockSelector';
import { EmptyState, Loading, PageHeader, SectionHeading } from '../components/UI';

const EMPTY = { prices: [], forecasts: {} };
const loadTicker = t => Promise.all([fetchPrices(t, 30), fetchForecasts(t)])
  .then(([prices, f]) => ({ prices, forecasts: f.forecasts || {} }));

export default function ForecastsPage() {
  const { ticker, stock } = useApp();
  const { data: { prices, forecasts }, loading } = useFetch(ticker, loadTicker, EMPTY);
  const lastClose = prices.length ? parseFloat(prices.at(-1).close) : null;
  const madeOn = Object.values(forecasts)[0]?.[0]?.forecast_date;

  return (
    <div>
      <PageHeader index="02" sub="15-day ahead predictions per model" title="Forecasts" right={<StockSelector />} />

      {loading ? <Loading /> : Object.keys(forecasts).length === 0 ? (
        <EmptyState message={`No forecasts for ${ticker} yet. Run the pipeline from the dashboard or Settings.`} />
      ) : (
        <>
          <ForecastChart prices={prices} forecasts={forecasts} />
          <hr className="divider" />
          <SectionHeading index="02.1" eyebrow={madeOn ? `Forecast made ${madeOn}` : 'Forecast'}
            title={`Day by day — ${ticker.replace('.LA', '')}`}
            sub={`Predicted close, change vs last close (${formatPrice(lastClose, stock?.exchange)}), and the 95% band underneath.`} />
          <ForecastTable forecasts={forecasts} lastClose={lastClose} />
        </>
      )}
    </div>
  );
}
