// forecasting\frontends\src\pages\MetricsPage.jsx
import { useState, useEffect } from 'react';
import { fetchMetricsSummary, fetchMetrics, fetchStocks } from '../services/Api';
import MetricsChart from '../components/MetricsChart';
import StockSelector from '../components/StockSelector';
import { StatCard, Spinner, EmptyState, SectionHeading, ModelTag, MODEL_COLORS } from '../components/UI';

export default function MetricsPage() {
  const [stocks,  setStocks]  = useState([]);
  const [ticker,  setTicker]  = useState('AAPL');
  const [summary, setSummary] = useState([]);
  const [detail,  setDetail]  = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchStocks().then(setStocks).catch(() => {});
    fetchMetricsSummary().then(setSummary).catch(() => {});
  }, []);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    fetchMetrics(ticker)
      .then(d => setDetail(d.metrics || []))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [ticker]);

  // Per-horizon data: for each model, average MAPE at each horizon
  const horizonData = {};
  detail.forEach(m => {
    if (m.horizon == null) return;
    if (!horizonData[m.model_type]) horizonData[m.model_type] = {};
    if (!horizonData[m.model_type][m.horizon]) {
      horizonData[m.model_type][m.horizon] = { sum: 0, count: 0 };
    }
    horizonData[m.model_type][m.horizon].sum   += parseFloat(m.mape || 0);
    horizonData[m.model_type][m.horizon].count += 1;
  });

  const horizons = Array.from(new Set(detail.map(m => m.horizon).filter(Boolean))).sort((a, b) => a - b);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl text-white/90">Metrics</h1>
          <p className="text-sm text-white/25 font-mono mt-1">MAE · RMSE · MAPE across all models and stocks</p>
        </div>
        <StockSelector stocks={stocks} selected={ticker} onChange={setTicker} />
      </div>

      {/* All-stocks summary bar charts */}
      <div>
        <SectionHeading sub="Average error across all stocks">Global Performance Summary</SectionHeading>
        {summary.length === 0 ? (
          <EmptyState message="No metrics yet. Metrics are computed after forecast target dates pass." />
        ) : (
          <MetricsChart summary={summary} />
        )}
      </div>

      {/* Per-stock detail */}
      {loading ? (
        <div className="flex justify-center py-12"><Spinner size={28} /></div>
      ) : detail.length > 0 ? (
        <div>
          <SectionHeading sub={`${ticker} — metrics per model per horizon`}>Stock Detail</SectionHeading>

          {/* Horizon MAPE grid */}
          <StatCard className="overflow-hidden mb-4">
            <div className="px-5 py-3 border-b border-white/[0.07]">
              <span className="text-xs font-mono text-white/25 uppercase tracking-widest">
                MAPE (%) by forecast horizon (days ahead)
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="border-b border-white/[0.07]">
                    <th className="px-5 py-3 text-left text-white/20 uppercase tracking-widest">Model</th>
                    {horizons.map(h => (
                      <th key={h} className="px-3 py-3 text-center text-white/20">+{h}d</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {['garch', 'arima_garch', 'lstm_gnn'].map(m => (
                    <tr key={m} className="border-b border-white/[0.04] hover:bg-white/[0.02]">
                      <td className="px-5 py-3"><ModelTag model={m} /></td>
                      {horizons.map(h => {
                        const bucket = horizonData[m]?.[h];
                        const val = bucket ? bucket.sum / bucket.count : null;
                        return (
                          <td key={h} className="px-3 py-3 text-center">
                            {val != null ? (
                              <span style={{
                                color: val < 2 ? '#00ff87' : val < 5 ? '#4da6ff' : val < 10 ? '#ffcc44' : '#ff6b35'
                              }}>
                                {val.toFixed(2)}%
                              </span>
                            ) : (
                              <span className="text-white/15">—</span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </StatCard>

          {/* Summary per model */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {['garch', 'arima_garch', 'lstm_gnn'].map(m => {
              const rows = detail.filter(d => d.model_type === m);
              if (!rows.length) return null;
              const avgMae  = rows.reduce((s, r) => s + parseFloat(r.mae  || 0), 0) / rows.length;
              const avgRmse = rows.reduce((s, r) => s + parseFloat(r.rmse || 0), 0) / rows.length;
              const avgMape = rows.reduce((s, r) => s + parseFloat(r.mape || 0), 0) / rows.length;
              return (
                <StatCard key={m} className="p-5">
                  <div className="flex items-center justify-between mb-4">
                    <ModelTag model={m} />
                    <span className="text-[10px] font-mono text-white/20">{rows.length} evals</span>
                  </div>
                  <div className="space-y-2">
                    {[['MAE', avgMae], ['RMSE', avgRmse], ['MAPE', avgMape]].map(([k, v]) => (
                      <div key={k} className="flex justify-between items-center">
                        <span className="text-[10px] font-mono text-white/25 uppercase tracking-widest">{k}</span>
                        <span className="font-mono text-sm" style={{ color: MODEL_COLORS[m] }}>
                          {v.toFixed(4)}{k === 'MAPE' ? '%' : ''}
                        </span>
                      </div>
                    ))}
                  </div>
                </StatCard>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}