import { format, parseISO } from 'date-fns';
import { useApp } from '../context/appContext';
import { MODELS, MODEL_LABELS, formatPct, pad2 } from '../theme';
import { Card } from './UI';

/** Day-by-day forecast for every model: price, change vs last close, 95% band. */
export default function ForecastTable({ forecasts, lastClose }) {
  const { palette } = useApp();
  const models = MODELS.filter(m => forecasts?.[m]?.length);
  if (!models.length) return null;

  const byDate = {};
  models.forEach(m => forecasts[m].forEach(p => { (byDate[p.target_date] ??= {})[m] = p; }));
  const dates = Object.keys(byDate).sort();

  return (
    <Card className="overflow-x-auto">
      <table className="table min-w-[720px]">
        <thead>
          <tr>
            <th style={{ width: 56 }}>Day</th>
            <th>Date</th>
            {models.map(m => (
              <th key={m} className="!text-right">
                <span className="mr-2 inline-block h-2 w-2 rounded-full" style={{ background: palette.models[m] }} />
                {MODEL_LABELS[m]}
              </th>
            ))}
            {forecasts.garch && <th className="!text-right">GARCH vol / day</th>}
          </tr>
        </thead>
        <tbody>
          {dates.map((d, i) => (
            <tr key={d}>
              <td className="mono text-ink/50">{pad2(i + 1)}</td>
              <td className="mono">{format(parseISO(d), 'EEE d MMM')}</td>
              {models.map(m => {
                const p = byDate[d][m];
                const pred = p?.predicted_close != null ? parseFloat(p.predicted_close) : null;
                const change = pred != null && lastClose ? (pred - lastClose) / lastClose * 100 : null;
                return (
                  <td key={m} className="num">
                    {pred == null ? <span className="text-ink/30">—</span> : (
                      <div className="flex flex-col items-end leading-tight">
                        <span>
                          {pred.toFixed(2)}{' '}
                          <span className={change >= 0 ? 'text-gain' : 'text-accent'}>{formatPct(change, 1)}</span>
                        </span>
                        {p.lower_bound != null && (
                          <span className="text-[11px] text-ink/45">
                            {parseFloat(p.lower_bound).toFixed(2)} – {parseFloat(p.upper_bound).toFixed(2)}
                          </span>
                        )}
                      </div>
                    )}
                  </td>
                );
              })}
              {forecasts.garch && (
                <td className="num text-ink/60">
                  {byDate[d].garch?.predicted_volatility != null
                    ? `${(parseFloat(byDate[d].garch.predicted_volatility) * 100).toFixed(2)}%` : '—'}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
