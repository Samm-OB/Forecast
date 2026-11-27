import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { fetchPrices, fetchForecasts, fetchMetricsSummary, triggerPipeline } from '../services/Api';
import useFetch from '../hooks/useFetch';
import { useApp } from '../context/appContext';
import { MODELS, formatPrice, formatPct } from '../theme';
import ForecastChart from '../components/ForecastChart';
import Marquee from '../components/Marquee';
import StockIndex from '../components/StockIndex';
import StockSelector from '../components/StockSelector';
import { Delta, EmptyState, Loading, ModelPill, SectionHeading, Stat, StatusBanner } from '../components/UI';

const EMPTY = { prices: [], forecasts: {} };
const loadTicker = t => Promise.all([fetchPrices(t, 90), fetchForecasts(t)])
  .then(([prices, f]) => ({ prices, forecasts: f.forecasts || {} }));

/** Shrink the giant ticker for long symbols (Anton is ~0.48em per glyph). */
const heroSize = sym => {
  const n = Math.max(sym.length, 3);
  return `min(13.5rem, ${Math.floor(175 / n)}vw, ${Math.floor(2500 / n)}px)`;
};

/** Mean day-H change across models, and the widest 95% band at day H (both in %). */
function outlook(forecasts, lastClose) {
  const finals = MODELS.map(m => forecasts[m]?.at(-1)).filter(Boolean);
  if (!finals.length || !lastClose) return { change: null, band: null, days: null };
  const change = finals.reduce((s, p) => s + (parseFloat(p.predicted_close) / lastClose - 1) * 100, 0) / finals.length;
  const bands = finals.filter(p => p.lower_bound != null)
    .map(p => (parseFloat(p.upper_bound) - parseFloat(p.lower_bound)) / 2 / lastClose * 100);
  return { change, band: bands.length ? Math.max(...bands) : null, days: Math.max(...MODELS.map(m => forecasts[m]?.length ?? 0)) };
}

export default function Dashboard() {
  const { ticker, stock } = useApp();
  const [summary, setSummary] = useState([]);
  const [status, setStatus] = useState(null);

  useEffect(() => { fetchMetricsSummary().then(setSummary).catch(() => {}); }, []);
  const { data: { prices, forecasts }, loading } = useFetch(ticker, loadTicker, EMPTY);

  const lastClose = prices.length ? parseFloat(prices.at(-1).close) : null;
  const prev = prices.length > 1 ? parseFloat(prices.at(-2).close) : null;
  const dayChange = lastClose && prev ? (lastClose - prev) / prev * 100 : null;
  const view = outlook(forecasts, lastClose);
  const scores = summary.filter(s => s.ticker === ticker);
  const hasForecasts = Object.keys(forecasts).length > 0;

  const runPipeline = async () => {
    setStatus({ msg: 'Queuing pipeline…', type: 'ok' });
    try {
      await triggerPipeline();
      setStatus({ msg: 'Pipeline queued: prices → models → evaluation. Refresh in a few minutes.', type: 'ok' });
    } catch {
      setStatus({ msg: 'Could not reach the API to queue the pipeline.', type: 'err' });
    }
    setTimeout(() => setStatus(null), 7000);
  };

  return (
    <div>
      {/* ── Hero ───────────────────────────────────────────────────── */}
      <section className="pb-12 pt-4">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <p className="label">
            <span className="mono mr-2">01</span>
            {new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <StockSelector />
            <button type="button" className="btn" onClick={runPipeline}>Run pipeline →</button>
          </div>
        </div>

        <div className="grid items-end gap-10 lg:grid-cols-[1fr_auto]">
          <h1 key={ticker} className="display-xl overflow-hidden" style={{ fontSize: heroSize(ticker.replace('.LA', '')) }}>
            <span className="rise">{ticker.replace('.LA', '')}</span>
          </h1>
          <div className="fade-up flex flex-col gap-3 lg:pb-3 lg:text-right" style={{ animationDelay: '150ms' }}>
            <span className="text-sm text-ink/70">{stock?.name ?? '—'} · {stock?.exchange ?? ''}</span>
            <span className="display-lg">{formatPrice(lastClose, stock?.exchange)}</span>
            <Delta value={dayChange} className="text-base" />
          </div>
        </div>

        <p className="mt-10 max-w-xl text-base text-ink/75">
          Three models forecast the next {view.days ?? 15} trading days and are then scored against what
          actually happened. Treat the shaded 95% band as the real answer: daily prices are close to a random walk.
        </p>
      </section>

      {status && <div className="mb-8"><StatusBanner message={status.msg} type={status.type} /></div>}

      {/* Full-bleed marquee */}
      <div className="relative left-1/2 w-screen -translate-x-1/2">
        <Marquee />
      </div>

      {/* ── Key numbers ───────────────────────────────────────────── */}
      <section className="mt-14 grid grid-cols-2 gap-x-6 gap-y-10 lg:grid-cols-4">
        <Stat label="Last close" value={formatPrice(lastClose, stock?.exchange)} sub={prices.at(-1)?.date} />
        <Stat label="Day change" value={formatPct(dayChange)} tone={dayChange == null ? null : dayChange >= 0 ? 'gain' : 'loss'} sub="vs previous close" delay={60} />
        <Stat label={`${view.days ?? 15}-day view`} value={formatPct(view.change)} tone={view.change == null ? null : view.change >= 0 ? 'gain' : 'loss'} sub="mean of model forecasts" delay={120} />
        <Stat label="95% range" value={view.band != null ? `±${view.band.toFixed(1)}%` : '—'} sub={`widest model band at day ${view.days ?? 15}`} delay={180} />
      </section>

      <hr className="divider" />

      {/* ── Outlook chart ─────────────────────────────────────────── */}
      <section>
        <SectionHeading index="02" eyebrow="Price forecast" title={`${ticker.replace('.LA', '')} outlook`}
          right={<Link to="/forecasts" className="link-u label !text-ink">Full table →</Link>} />
        {loading ? <Loading /> : prices.length === 0 ? (
          <EmptyState message="No price data for this stock yet. Run the pipeline to fetch prices and train the models."
            action={<button type="button" className="btn" onClick={runPipeline}>Run pipeline</button>} />
        ) : (
          <>
            <ForecastChart prices={prices.slice(-60)} forecasts={forecasts} />
            {!hasForecasts && <p className="mt-4 text-sm text-ink/60">Prices are in, but no forecasts yet for {ticker}.</p>}
          </>
        )}
      </section>

      <hr className="divider" />

      {/* ── Scorecard ─────────────────────────────────────────────── */}
      <section>
        <SectionHeading index="03" eyebrow="Model scorecard" title="How wrong were they?"
          sub="Average error on forecasts whose target date has passed."
          right={<Link to="/metrics" className="link-u label !text-ink">All metrics →</Link>} />
        {scores.length === 0 ? (
          <p className="border-t border-ink/20 pt-4 text-sm text-ink/60">
            No scored forecasts for {ticker} yet. Scores appear once target dates pass and actual prices arrive.
          </p>
        ) : (
          <div className="border-t-2 border-ink">
            {MODELS.map(m => scores.find(s => s.model_type === m)).filter(Boolean).map(row => (
              <div key={row.model_type} className="grid grid-cols-2 items-center gap-4 border-b border-ink/15 py-5 sm:grid-cols-[1fr_repeat(4,8rem)]">
                <div className="col-span-2 sm:col-span-1"><ModelPill model={row.model_type} /></div>
                {[['MAPE', `${row.avg_mape.toFixed(2)}%`], ['MAE', row.avg_mae.toFixed(2)], ['RMSE', row.avg_rmse.toFixed(2)], ['Evals', row.num_evaluations]].map(([k, v]) => (
                  <div key={k} className="sm:text-right">
                    <p className="label">{k}</p>
                    <p className="mono text-lg">{v}</p>
                  </div>
                ))}
              </div>
            ))}
          </div>
        )}
      </section>

      <hr className="divider" />

      {/* ── Stock index ───────────────────────────────────────────── */}
      <section>
        <SectionHeading index="04" eyebrow="Universe" title="Stock index" sub="Pick a stock to load its forecast." />
        <StockIndex />
      </section>
    </div>
  );
}
