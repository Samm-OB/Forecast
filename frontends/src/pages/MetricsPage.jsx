import { useEffect, useState } from 'react';
import { fetchMetricsSummary, fetchMetrics } from '../services/Api';
import useFetch from '../hooks/useFetch';
import { useApp } from '../context/appContext';
import { MODELS } from '../theme';
import MetricsChart from '../components/MetricsChart';
import StockSelector from '../components/StockSelector';
import { Card, EmptyState, Loading, ModelPill, PageHeader, SectionHeading } from '../components/UI';

const NONE = [];
const loadDetail = t => fetchMetrics(t).then(d => d.metrics || []);

/** Shade a MAPE cell: darker ink = bigger error (works in both themes). */
const cellStyle = (v, max) => ({ background: `rgb(var(--ink) / ${0.04 + 0.32 * Math.min(1, v / max)})` });

export default function MetricsPage() {
  const { ticker } = useApp();
  const [summary, setSummary] = useState([]);
  useEffect(() => { fetchMetricsSummary().then(setSummary).catch(() => {}); }, []);
  const { data: detail, loading } = useFetch(ticker, loadDetail, NONE);

  // Average MAPE per (model, horizon) across all evaluation dates.
  const grid = {};
  detail.forEach(m => {
    if (m.horizon == null || m.mape == null) return;
    const cell = ((grid[m.model_type] ??= {})[m.horizon] ??= { sum: 0, n: 0 });
    cell.sum += parseFloat(m.mape); cell.n += 1;
  });
  const horizons = [...new Set(detail.map(m => m.horizon).filter(Boolean))].sort((a, b) => a - b);
  const maxMape = Math.max(1, ...Object.values(grid).flatMap(h => Object.values(h).map(c => c.sum / c.n)));

  return (
    <div>
      <PageHeader index="04" sub="MAE · RMSE · MAPE across models and stocks" title="Metrics" right={<StockSelector />} />

      <SectionHeading index="04.1" eyebrow="All stocks" title="Global summary" sub="Average error per model across the whole universe." />
      {summary.length === 0
        ? <EmptyState message="No metrics yet. They are computed daily once forecast target dates pass." />
        : <MetricsChart summary={summary} />}

      <hr className="divider" />

      <SectionHeading index="04.2" eyebrow={ticker} title="Error by horizon"
        sub="MAPE (%) for forecasts N trading days ahead. Errors should grow with the horizon; darker = larger error." />
      {loading ? <Loading /> : horizons.length === 0 ? (
        <p className="border-t border-ink/20 pt-4 text-sm text-ink/60">No per-horizon metrics for {ticker} yet.</p>
      ) : (
        <>
          <Card className="mb-10 overflow-x-auto">
            <table className="table min-w-[720px]">
              <thead>
                <tr>
                  <th>Model</th>
                  {horizons.map(h => <th key={h} className="!text-center">+{h}d</th>)}
                </tr>
              </thead>
              <tbody>
                {MODELS.map(m => (
                  <tr key={m}>
                    <td><ModelPill model={m} /></td>
                    {horizons.map(h => {
                      const c = grid[m]?.[h];
                      const v = c ? c.sum / c.n : null;
                      return (
                        <td key={h} className="mono text-center text-xs" style={v != null ? cellStyle(v, maxMape) : undefined}>
                          {v != null ? v.toFixed(2) : <span className="text-ink/30">—</span>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <div className="grid grid-cols-1 gap-8 md:grid-cols-3">
            {MODELS.map(m => {
              const rows = detail.filter(d => d.model_type === m);
              if (!rows.length) return null;
              const avg = k => rows.reduce((s, r) => s + parseFloat(r[k] || 0), 0) / rows.length;
              return (
                <div key={m} className="border-t-2 border-ink pt-5">
                  <div className="mb-5 flex items-center justify-between">
                    <ModelPill model={m} />
                    <span className="label">{rows.length} rows</span>
                  </div>
                  {[['MAE', avg('mae').toFixed(3)], ['RMSE', avg('rmse').toFixed(3)], ['MAPE', `${avg('mape').toFixed(2)}%`]].map(([k, v]) => (
                    <div key={k} className="flex items-baseline justify-between border-b border-ink/10 py-2">
                      <span className="label">{k}</span><span className="mono">{v}</span>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
