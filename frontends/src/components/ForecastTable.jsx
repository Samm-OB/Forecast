import { StatCard, MODEL_COLORS } from './UI';

const MODEL_LABELS = {
  garch:       'GARCH',
  arima_garch: 'ARIMA-GARCH',
  lstm_gnn:    'LSTM-GNN',
};

export default function ForecastTable({ forecasts, lastClose }) {
  const models = Object.keys(forecasts || {});
  if (!models.length) return null;

  // Build rows indexed by target_date
  const dateMap = {};
  models.forEach(m => {
    (forecasts[m] || []).forEach(p => {
      if (!dateMap[p.target_date]) dateMap[p.target_date] = {};
      dateMap[p.target_date][m] = p;
    });
  });

  const dates = Object.keys(dateMap).sort();

  return (
    <StatCard className="overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-xs font-mono">
          <thead>
            <tr className="border-b border-white/[0.07]">
              <th className="px-5 py-3 text-left text-white/20 uppercase tracking-widest font-semibold">Date</th>
              {models.map(m => (
                <th key={m} className="px-4 py-3 text-right" style={{ color: MODEL_COLORS[m] + 'bb' }}>
                  {MODEL_LABELS[m]}
                </th>
              ))}
              {models.includes('garch') && (
                <th className="px-4 py-3 text-right text-white/20 uppercase tracking-widest font-semibold">Volatility</th>
              )}
            </tr>
          </thead>
          <tbody>
            {dates.map((d, i) => (
              <tr key={d} className={`border-b border-white/[0.04] hover:bg-white/[0.02] transition-colors`}>
                <td className="px-5 py-2.5 text-white/50">{d}</td>
                {models.map(m => {
                  const p = dateMap[d]?.[m];
                  const pred = p?.predicted_close ? parseFloat(p.predicted_close) : null;
                  const change = pred && lastClose ? ((pred - lastClose) / lastClose) * 100 : null;
                  return (
                    <td key={m} className="px-4 py-2.5 text-right">
                      {pred != null ? (
                        <span className="flex flex-col items-end gap-0.5">
                          <span style={{ color: MODEL_COLORS[m] }}>{pred.toFixed(2)}</span>
                          {change != null && (
                            <span className={`text-[9px] ${change >= 0 ? 'text-[#00ff87]/60' : 'text-[#ff6b35]/60'}`}>
                              {change >= 0 ? '+' : ''}{change.toFixed(1)}%
                            </span>
                          )}
                        </span>
                      ) : <span className="text-white/15">—</span>}
                    </td>
                  );
                })}
                {models.includes('garch') && (
                  <td className="px-4 py-2.5 text-right text-white/30">
                    {dateMap[d]?.garch?.predicted_volatility
                      ? (parseFloat(dateMap[d].garch.predicted_volatility) * 100).toFixed(3) + '%'
                      : '—'}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </StatCard>
  );
}