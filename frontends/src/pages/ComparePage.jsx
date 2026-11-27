import { useState } from 'react';
import { ComposedChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { fetchForecastHistory } from '../services/Api';
import useFetch from '../hooks/useFetch';
import { useApp } from '../context/appContext';
import { MODELS, MODEL_LABELS, rgba } from '../theme';
import StockSelector from '../components/StockSelector';
import { Card, EmptyState, Loading, ModelPill, PageHeader, SectionHeading, Stat } from '../components/UI';

const MONO = '"JetBrains Mono", monospace';
const NONE = [];
const loadHistory = key => { const [t, m] = key.split('|'); return fetchForecastHistory(t, m, 60); };

function CompareTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const error = payload[0]?.payload?.error;
  return (
    <div className="card px-4 py-3 text-xs shadow-xl" style={{ fontFamily: MONO, minWidth: 160 }}>
      <p className="label mb-2">{label}</p>
      {payload.map(p => (
        <div key={p.dataKey} className="flex justify-between gap-4">
          <span style={{ color: p.color }}>{p.name}</span><span>{p.value?.toFixed(2) ?? '—'}</span>
        </div>
      ))}
      {error != null && (
        <div className="mt-1 flex justify-between gap-4 border-t border-ink/15 pt-1 text-ink/60">
          <span>Error</span><span>{error.toFixed(2)}</span>
        </div>
      )}
    </div>
  );
}

export default function ComparePage() {
  const { ticker, palette } = useApp();
  const [model, setModel] = useState('arima_garch');
  const { data: history, loading } = useFetch(`${ticker}|${model}`, loadHistory, NONE);

  const rows = history
    .filter(h => h.actual_close != null && h.predicted_close != null)
    .map(h => {
      const actual = parseFloat(h.actual_close);
      const predicted = parseFloat(h.predicted_close);
      return { date: h.target_date, made: h.forecast_date, actual, predicted, error: Math.abs(actual - predicted) };
    })
    .sort((a, b) => a.date.localeCompare(b.date) || a.made.localeCompare(b.made));

  const n = rows.length;
  const mae = n ? rows.reduce((s, d) => s + d.error, 0) / n : null;
  const rmse = n ? Math.sqrt(rows.reduce((s, d) => s + d.error ** 2, 0) / n) : null;
  const mape = n ? rows.reduce((s, d) => s + d.error / d.actual, 0) / n * 100 : null;
  const tick = { fill: rgba(palette.ink, 0.5), fontSize: 11, fontFamily: MONO };

  return (
    <div>
      <PageHeader index="03" sub="Actual vs predicted, once target dates pass" title="Compare" right={<StockSelector />} />

      <div className="mb-10 flex flex-wrap gap-2" role="group" aria-label="Model">
        {MODELS.map(m => <ModelPill key={m} model={m} on={m === model} onClick={() => setModel(m)} />)}
      </div>

      {loading ? <Loading /> : n === 0 ? (
        <EmptyState message={`No resolved ${MODEL_LABELS[model]} forecasts for ${ticker} yet. Forecasts are scored as their target dates pass.`} />
      ) : (
        <>
          <section className="mb-14 grid grid-cols-2 gap-x-6 gap-y-10 lg:grid-cols-4">
            <Stat label="MAE" value={mae.toFixed(2)} sub="mean absolute error" />
            <Stat label="RMSE" value={rmse.toFixed(2)} sub="penalises big misses" delay={60} />
            <Stat label="MAPE" value={`${mape.toFixed(2)}%`} sub="mean % error" delay={120} />
            <Stat label="Points" value={n} sub="resolved predictions" delay={180} />
          </section>

          <Card className="p-3 sm:p-5">
            <ResponsiveContainer width="100%" height={340}>
              <ComposedChart data={rows} margin={{ top: 10, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid stroke={rgba(palette.ink, 0.08)} vertical={false} />
                <XAxis dataKey="date" tick={tick} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={28} />
                <YAxis tick={tick} axisLine={false} tickLine={false} width={56} domain={['auto', 'auto']} tickFormatter={v => v.toFixed(0)} />
                <Tooltip content={<CompareTooltip />} cursor={{ stroke: rgba(palette.ink, 0.25) }} />
                <Line dataKey="actual" name="Actual" stroke={rgba(palette.ink, 0.9)} strokeWidth={1.75} dot={{ r: 2 }} />
                <Line dataKey="predicted" name={MODEL_LABELS[model]} stroke={palette.models[model]} strokeWidth={2}
                  strokeDasharray="6 4" dot={{ r: 2 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </Card>

          <hr className="divider" />

          <SectionHeading index="03.1" eyebrow="Error log" title="Every resolved call" sub={`Last ${n} predictions with known outcomes. Red = worse than the average miss.`} />
          <Card className="max-h-[28rem] overflow-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>Target</th><th>Made</th><th className="!text-right">Actual</th>
                  <th className="!text-right">Predicted</th><th className="!text-right">Abs error</th><th className="!text-right">% error</th>
                </tr>
              </thead>
              <tbody>
                {rows.slice().reverse().map(d => (
                  <tr key={`${d.date}-${d.made}`}>
                    <td className="mono">{d.date}</td>
                    <td className="mono text-ink/55">{d.made}</td>
                    <td className="num">{d.actual.toFixed(2)}</td>
                    <td className="num">{d.predicted.toFixed(2)}</td>
                    <td className={`num ${d.error > mae ? 'text-accent' : ''}`}>{d.error.toFixed(2)}</td>
                    <td className="num">{(d.error / d.actual * 100).toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
