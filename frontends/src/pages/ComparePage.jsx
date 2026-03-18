// forecasting\frontends\src\pages\ComparePage.jsx
import { useState, useEffect } from 'react';
import {
  ComposedChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend
} from 'recharts';
import { fetchStocks, fetchForecastHistory } from '../services/Api';
import StockSelector from '../components/StockSelector';
import { StatCard, Spinner, EmptyState, SectionHeading, ModelTag, MODEL_COLORS } from '../components/UI';

const MODEL_OPTIONS = [
  { value: 'garch',        label: 'GARCH' },
  { value: 'arima_garch',  label: 'ARIMA-GARCH' },
  { value: 'lstm_gnn',     label: 'LSTM-GNN' },
];

export default function ComparePage() {
  const [stocks,  setStocks]  = useState([]);
  const [ticker,  setTicker]  = useState('AAPL');
  const [model,   setModel]   = useState('arima_garch');
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => { fetchStocks().then(setStocks).catch(() => {}); }, []);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    fetchForecastHistory(ticker, model, 60)
      .then(setHistory)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [ticker, model]);

  // Chart data: actual vs predicted
  const chartData = history.map(h => ({
    date:      h.target_date,
    actual:    h.actual_close   ? parseFloat(h.actual_close)    : null,
    predicted: h.predicted_close ? parseFloat(h.predicted_close) : null,
    error:     h.actual_close && h.predicted_close
                 ? Math.abs(parseFloat(h.actual_close) - parseFloat(h.predicted_close))
                 : null,
  })).sort((a, b) => a.date.localeCompare(b.date));

  // Compute summary stats
  const withBoth = chartData.filter(d => d.actual != null && d.predicted != null);
  const mae  = withBoth.length ? withBoth.reduce((s, d) => s + d.error, 0) / withBoth.length : null;
  const rmse = withBoth.length ? Math.sqrt(withBoth.reduce((s, d) => s + d.error ** 2, 0) / withBoth.length) : null;
  const mape = withBoth.length
    ? withBoth.reduce((s, d) => s + Math.abs((d.actual - d.predicted) / d.actual), 0) / withBoth.length * 100
    : null;

  const CustomTooltip = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null;
    return (
      <div className="bg-[#141424] border border-white/10 rounded-xl p-3 text-xs font-mono shadow-xl">
        <div className="text-white/40 mb-2">{label}</div>
        {payload.map(p => (
          <div key={p.dataKey} className="flex justify-between gap-4 mb-0.5" style={{ color: p.color }}>
            <span className="opacity-80">{p.name}</span>
            <span className="font-semibold">{p.value?.toFixed(2) ?? '—'}</span>
          </div>
        ))}
        {withBoth.find(d => d.date === label)?.error != null && (
          <div className="flex justify-between gap-4 mt-1 border-t border-white/10 pt-1 text-white/30">
            <span>Error</span>
            <span>{withBoth.find(d => d.date === label).error.toFixed(2)}</span>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl text-white/90">Compare</h1>
          <p className="text-sm text-white/25 font-mono mt-1">Actual vs predicted — historical evaluation</p>
        </div>
        <div className="flex items-center gap-3">
          <StockSelector stocks={stocks} selected={ticker} onChange={setTicker} />
          <div className="flex gap-1 bg-[#0d0d1a] border border-white/[0.07] rounded-xl p-1">
            {MODEL_OPTIONS.map(m => (
              <button
                key={m.value}
                onClick={() => setModel(m.value)}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono transition-all
                  ${model === m.value ? 'text-white/90' : 'text-white/25 hover:text-white/50'}`}
                style={model === m.value ? { background: MODEL_COLORS[m.value] + '20', color: MODEL_COLORS[m.value] } : {}}
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Summary stats */}
      {withBoth.length > 0 && (
        <div className="grid grid-cols-3 gap-4">
          {[['MAE', mae], ['RMSE', rmse], ['MAPE (%)', mape]].map(([k, v], i) => (
            <StatCard key={k} className="p-5 animate-fade-up" style={{ animationDelay: `${i * 60}ms` }}>
              <div className="text-[10px] font-mono text-white/25 uppercase tracking-widest mb-2">{k}</div>
              <div className="flex items-end gap-2">
                <span className="font-display text-2xl" style={{ color: MODEL_COLORS[model] }}>
                  {v != null ? v.toFixed(3) : '—'}
                </span>
                <span className="text-xs text-white/25 font-mono mb-1">over {withBoth.length} pts</span>
              </div>
            </StatCard>
          ))}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-20"><Spinner size={32} /></div>
      ) : chartData.length === 0 ? (
        <EmptyState message="No historical predictions with actuals yet. Forecasts are evaluated as target dates pass." />
      ) : (
        <StatCard className="p-6">
          <div className="flex items-center gap-3 mb-6">
            <SectionHeading sub={`${ticker} — target dates with resolved actuals`}>
              Predicted vs Actual
            </SectionHeading>
            <div className="ml-auto">
              <ModelTag model={model} />
            </div>
          </div>
          <ResponsiveContainer width="100%" height={320}>
            <ComposedChart data={chartData} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.04)" vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fill: 'rgba(255,255,255,0.2)', fontSize: 10, fontFamily: 'JetBrains Mono' }}
                axisLine={false} tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                tick={{ fill: 'rgba(255,255,255,0.2)', fontSize: 10, fontFamily: 'JetBrains Mono' }}
                axisLine={false} tickLine={false} width={60}
                tickFormatter={v => v.toFixed(0)}
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend
                wrapperStyle={{ fontFamily: 'JetBrains Mono', fontSize: 10, paddingTop: 16 }}
              />
              <Line
                dataKey="actual"
                name="Actual"
                stroke="rgba(255,255,255,0.5)"
                strokeWidth={1.5}
                dot={{ r: 2 }}
                connectNulls
              />
              <Line
                dataKey="predicted"
                name="Predicted"
                stroke={MODEL_COLORS[model]}
                strokeWidth={2}
                strokeDasharray="4 2"
                dot={{ r: 2 }}
                connectNulls
              />
            </ComposedChart>
          </ResponsiveContainer>
        </StatCard>
      )}

      {/* Error table */}
      {withBoth.length > 0 && (
        <StatCard className="overflow-hidden">
          <div className="px-5 py-3 border-b border-white/[0.07]">
            <span className="text-xs font-mono text-white/25 uppercase tracking-widest">
              Detailed Error Log — last {withBoth.length} resolved predictions
            </span>
          </div>
          <div className="overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-xs font-mono">
              <thead className="sticky top-0 bg-[#0d0d1a]">
                <tr className="border-b border-white/[0.07]">
                  {['Target Date', 'Actual', 'Predicted', 'Abs Error', '% Error'].map(h => (
                    <th key={h} className="px-5 py-2.5 text-left text-white/20 uppercase tracking-widest">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {withBoth.slice().reverse().map(d => {
                  const pct = Math.abs((d.actual - d.predicted) / d.actual) * 100;
                  return (
                    <tr key={d.date} className="border-b border-white/[0.04] hover:bg-white/[0.02]">
                      <td className="px-5 py-2 text-white/50">{d.date}</td>
                      <td className="px-5 py-2 text-white/80">{d.actual.toFixed(2)}</td>
                      <td className="px-5 py-2" style={{ color: MODEL_COLORS[model] }}>{d.predicted.toFixed(2)}</td>
                      <td className={`px-5 py-2 ${d.error < mae ? 'text-[#00ff87]/70' : 'text-[#ff6b35]/70'}`}>
                        {d.error.toFixed(2)}
                      </td>
                      <td className={`px-5 py-2 ${pct < 3 ? 'text-[#00ff87]/70' : pct < 8 ? 'text-white/40' : 'text-[#ff6b35]/70'}`}>
                        {pct.toFixed(2)}%
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </StatCard>
      )}
    </div>
  );
}