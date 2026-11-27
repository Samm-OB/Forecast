import { useMemo, useState } from 'react';
import {
  ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts';
import { format, parseISO } from 'date-fns';
import { useApp } from '../context/appContext';
import { MODELS, MODEL_LABELS, rgba } from '../theme';
import { ModelPill } from './UI';

const MONO = '"JetBrains Mono", monospace';
const fmtDate = v => { try { return format(parseISO(v), 'MMM d'); } catch { return v; } };

function ForecastTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const row = payload[0]?.payload ?? {};
  return (
    <div className="card px-4 py-3 shadow-xl" style={{ minWidth: 190 }}>
      <p className="label mb-2">{fmtDate(label)} {row.isForecast && '· forecast'}</p>
      {payload
        .filter(p => p.value != null && !String(p.dataKey).endsWith('_band'))
        .map(p => {
          const band = row[String(p.dataKey).replace('_pred', '_band')];
          return (
            <div key={p.dataKey} className="flex justify-between gap-5 text-xs" style={{ fontFamily: MONO }}>
              <span style={{ color: p.color }}>{p.name}</span>
              <span>
                {p.value.toFixed(2)}
                {band && row.isForecast && <span className="text-ink/50"> [{band[0].toFixed(2)}–{band[1].toFixed(2)}]</span>}
              </span>
            </div>
          );
        })}
    </div>
  );
}

export default function ForecastChart({ prices, forecasts, height = 380 }) {
  const { palette } = useApp();
  const [active, setActive] = useState(() => new Set(MODELS));
  const toggle = m => setActive(prev => {
    const next = new Set(prev);
    if (next.has(m)) next.delete(m); else next.add(m);
    return next;
  });

  const models = MODELS.filter(m => forecasts?.[m]?.length);

  const { data, lastDate } = useMemo(() => {
    const map = {};
    (prices || []).forEach(p => { map[p.date] = { date: p.date, actual: parseFloat(p.close) }; });
    const hist = Object.keys(map).sort();
    const lastDate = hist.at(-1) ?? null;
    const lastClose = lastDate ? map[lastDate].actual : null;

    Object.entries(forecasts || {}).forEach(([model, preds]) => {
      // Start each forecast line at the last actual close so it visibly
      // continues from "today" instead of floating.
      if (lastDate != null) {
        map[lastDate][`${model}_pred`] = lastClose;
        map[lastDate][`${model}_band`] = [lastClose, lastClose];
      }
      preds.forEach(p => {
        const lo = p.lower_bound != null ? parseFloat(p.lower_bound) : null;
        const hi = p.upper_bound != null ? parseFloat(p.upper_bound) : null;
        map[p.target_date] = {
          ...map[p.target_date],
          date: p.target_date,
          isForecast: true,
          [`${model}_pred`]: parseFloat(p.predicted_close),
          [`${model}_band`]: lo != null && hi != null ? [lo, hi] : null,
        };
      });
    });
    return { data: Object.values(map).sort((a, b) => a.date.localeCompare(b.date)), lastDate };
  }, [prices, forecasts]);

  const axisTick = { fill: rgba(palette.ink, 0.5), fontSize: 11, fontFamily: MONO };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center gap-2">
        {MODELS.map(m => (
          <ModelPill key={m} model={m} on={active.has(m) && models.includes(m)} onClick={() => toggle(m)} />
        ))}
        <span className="label ml-auto flex items-center gap-2">
          <span className="inline-block h-0.5 w-6" style={{ background: rgba(palette.ink, 0.9) }} /> Actual
          <span className="ml-3 inline-block h-3 w-6" style={{ background: rgba(palette.ink, 0.12) }} /> 95% band
        </span>
      </div>

      <div className="card p-3 sm:p-5">
        <ResponsiveContainer width="100%" height={height}>
          <ComposedChart data={data} margin={{ top: 16, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={rgba(palette.ink, 0.08)} vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={axisTick} axisLine={false} tickLine={false}
              interval="preserveStartEnd" minTickGap={28} />
            <YAxis tick={axisTick} axisLine={false} tickLine={false} width={56} domain={['auto', 'auto']}
              tickFormatter={v => v.toFixed(0)} />
            <Tooltip content={<ForecastTooltip />} cursor={{ stroke: rgba(palette.ink, 0.25) }} />

            {lastDate && (
              <ReferenceLine x={lastDate} stroke={rgba(palette.ink, 0.45)} strokeDasharray="2 4"
                label={{ value: 'LAST CLOSE', position: 'insideTopRight', fill: rgba(palette.ink, 0.55), fontSize: 10, fontFamily: MONO }} />
            )}

            {models.filter(m => active.has(m)).map(m => (
              <Area key={`${m}-band`} dataKey={`${m}_band`} stroke="none" fill={palette.models[m]}
                fillOpacity={0.13} legendType="none" connectNulls isAnimationActive={false} activeDot={false} />
            ))}

            <Line dataKey="actual" name="Actual" stroke={rgba(palette.ink, 0.9)} strokeWidth={1.75}
              dot={false} connectNulls isAnimationActive={false} />

            {models.filter(m => active.has(m)).map(m => (
              <Line key={`${m}-line`} dataKey={`${m}_pred`} name={MODEL_LABELS[m]} stroke={palette.models[m]}
                strokeWidth={2.25} strokeDasharray="6 4" dot={false}
                activeDot={{ r: 4, fill: palette.models[m], strokeWidth: 0 }} connectNulls isAnimationActive={false} />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
