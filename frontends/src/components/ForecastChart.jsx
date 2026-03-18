// import { useMemo, useState } from 'react';
// import {
//   ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid,
//   Tooltip, Legend, ResponsiveContainer, ReferenceLine
// } from 'recharts';
// import { format, parseISO } from 'date-fns';
// import { MODEL_COLORS, ModelTag, Card } from './UI';

// const MODEL_LABELS = {
//   garch:       'GARCH',
//   arima_garch: 'ARIMA-GARCH',
//   lstm_gnn:    'LSTM-GNN',
// };

// export default function ForecastChart({ prices, forecasts }) {
//   const [activeModels, setActiveModels] = useState(
//     new Set(['garch', 'arima_garch', 'lstm_gnn'])
//   );

//   const toggleModel = (m) => {
//     setActiveModels(prev => {
//       const next = new Set(prev);
//       if (next.has(m)) next.delete(m); else next.add(m);
//       return next;
//     });
//   };

//   const data = useMemo(() => {
//     const map = {};

//     // Historical prices
//     (prices || []).forEach(p => {
//       const k = p.date;
//       map[k] = { ...map[k], date: k, actual: parseFloat(p.close) };
//     });

//     // Forecast entries per model
//     Object.entries(forecasts || {}).forEach(([model, preds]) => {
//       preds.forEach(p => {
//         const k = p.target_date;
//         map[k] = {
//           ...map[k],
//           date: k,
//           [`${model}_pred`]:  parseFloat(p.predicted_close),
//           [`${model}_lower`]: p.lower_bound ? parseFloat(p.lower_bound) : null,
//           [`${model}_upper`]: p.upper_bound ? parseFloat(p.upper_bound) : null,
//           isForecast: true,
//         };
//       });
//     });

//     return Object.values(map).sort((a, b) => a.date.localeCompare(b.date));
//   }, [prices, forecasts]);

//   // Divider date (last historical)
//   const dividerDate = useMemo(() => {
//     const hist = data.filter(d => d.actual != null);
//     return hist.length > 0 ? hist[hist.length - 1].date : null;
//   }, [data]);

//   const formatTick = (v) => {
//     try { return format(parseISO(v), 'MMM d'); } catch { return v; }
//   };

//   const CustomTooltip = ({ active, payload, label }) => {
//     if (!active || !payload?.length) return null;
//     const isFc = data.find(d => d.date === label)?.isForecast;
//     return (
//       <div className="bg-[#141424] border border-white/10 rounded-xl p-3 text-xs font-mono shadow-xl min-w-[160px]">
//         <div className="text-white/40 mb-2">
//           {label} {isFc && <span className="text-[#00ff87]/60 ml-1">forecast</span>}
//         </div>
//         {payload.map(p => (
//           <div key={p.dataKey} className="flex justify-between gap-4 mb-0.5" style={{ color: p.color }}>
//             <span className="opacity-80">{p.name}</span>
//             <span className="font-semibold">{typeof p.value === 'number' ? p.value.toFixed(2) : '—'}</span>
//           </div>
//         ))}
//       </div>
//     );
//   };

//   const models = Object.keys(forecasts || {});

//   return (
//     <Card className="p-6">
//       {/* Model toggles */}
//       <div className="flex flex-wrap items-center gap-2 mb-6">
//         <span className="text-xs font-mono text-white/20 mr-1 uppercase tracking-widest">Models:</span>
//         {['garch', 'arima_garch', 'lstm_gnn'].map(m => (
//           <button
//             key={m}
//             onClick={() => toggleModel(m)}
//             className={`flex items-center gap-1.5 px-3 py-1 rounded-lg border text-xs font-mono transition-all
//               ${activeModels.has(m)
//                 ? 'border-transparent bg-white/10 text-white/80'
//                 : 'border-white/10 text-white/20 opacity-40'}`}
//             style={{ borderColor: activeModels.has(m) ? MODEL_COLORS[m] + '44' : undefined }}
//           >
//             <span className="w-1.5 h-1.5 rounded-full" style={{ background: MODEL_COLORS[m] }} />
//             {MODEL_LABELS[m]}
//           </button>
//         ))}
//       </div>

//       <ResponsiveContainer width="100%" height={340}>
//         <ComposedChart data={data} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
//           <CartesianGrid stroke="rgba(255,255,255,0.04)" vertical={false} />
//           <XAxis
//             dataKey="date"
//             tickFormatter={formatTick}
//             tick={{ fill: 'rgba(255,255,255,0.2)', fontSize: 10, fontFamily: 'JetBrains Mono' }}
//             axisLine={false}
//             tickLine={false}
//             interval="preserveStartEnd"
//           />
//           <YAxis
//             tick={{ fill: 'rgba(255,255,255,0.2)', fontSize: 10, fontFamily: 'JetBrains Mono' }}
//             axisLine={false}
//             tickLine={false}
//             width={60}
//             tickFormatter={v => v.toFixed(0)}
//           />
//           <Tooltip content={<CustomTooltip />} />

//           {dividerDate && (
//             <ReferenceLine x={dividerDate} stroke="rgba(255,255,255,0.15)" strokeDasharray="4 4" label={{ value: 'Today', fill: 'rgba(255,255,255,0.3)', fontSize: 10, fontFamily: 'JetBrains Mono' }} />
//           )}

//           {/* Actual price */}
//           <Line
//             dataKey="actual"
//             name="Actual"
//             stroke={MODEL_COLORS.actual}
//             strokeWidth={1.5}
//             dot={false}
//             connectNulls
//           />

//           {/* Per-model forecast lines + CI bands */}
//           {models.map(m => activeModels.has(m) && (
//             <>
//               <Area
//                 key={`${m}-band`}
//                 dataKey={`${m}_upper`}
//                 name={null}
//                 stroke="none"
//                 fill={MODEL_COLORS[m]}
//                 fillOpacity={0.06}
//                 legendType="none"
//                 connectNulls
//               />
//               <Area
//                 key={`${m}-band-lower`}
//                 dataKey={`${m}_lower`}
//                 name={null}
//                 stroke="none"
//                 fill={MODEL_COLORS.bg || 'transparent'}
//                 fillOpacity={1}
//                 legendType="none"
//                 connectNulls
//               />
//               <Line
//                 key={`${m}-line`}
//                 dataKey={`${m}_pred`}
//                 name={MODEL_LABELS[m]}
//                 stroke={MODEL_COLORS[m]}
//                 strokeWidth={2}
//                 strokeDasharray="5 3"
//                 dot={{ r: 3, fill: MODEL_COLORS[m], strokeWidth: 0 }}
//                 activeDot={{ r: 5 }}
//                 connectNulls
//               />
//             </>
//           ))}
//         </ComposedChart>
//       </ResponsiveContainer>
//     </Card>
//   );
// }


import { useMemo, useState } from 'react';
import {
  ComposedChart, Line, Area, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine
} from 'recharts';
import { format, parseISO } from 'date-fns';
import { MODEL_COLORS } from './UI';

const LABELS = { garch: 'GARCH', arima_garch: 'ARIMA-GARCH', lstm_gnn: 'LSTM-GNN' };

export default function ForecastChart({ prices, forecasts }) {
  const [activeModels, setActive] = useState(new Set(['garch', 'arima_garch', 'lstm_gnn']));

  const toggle = m => setActive(prev => {
    const n = new Set(prev);
    n.has(m) ? n.delete(m) : n.add(m);
    return n;
  });

  const data = useMemo(() => {
    const map = {};
    (prices || []).forEach(p => { map[p.date] = { date: p.date, actual: parseFloat(p.close) }; });
    Object.entries(forecasts || {}).forEach(([model, preds]) => {
      preds.forEach(p => {
        map[p.target_date] = {
          ...map[p.target_date], date: p.target_date,
          [`${model}_pred`]:  parseFloat(p.predicted_close),
          [`${model}_lower`]: p.lower_bound  ? parseFloat(p.lower_bound)  : null,
          [`${model}_upper`]: p.upper_bound  ? parseFloat(p.upper_bound)  : null,
          isForecast: true,
        };
      });
    });
    return Object.values(map).sort((a, b) => a.date.localeCompare(b.date));
  }, [prices, forecasts]);

  const dividerDate = useMemo(() => {
    const h = data.filter(d => d.actual != null);
    return h.length ? h.at(-1).date : null;
  }, [data]);

  const models = Object.keys(forecasts || {});

  const Tip = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null;
    const isFc = data.find(d => d.date === label)?.isForecast;
    return (
      <div style={{
        background: '#16161f', border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: 12, padding: '10px 14px', minWidth: 155,
        boxShadow: '0 16px 40px rgba(0,0,0,0.5)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
          {isFc && <span style={{ width: 5, height: 5, borderRadius: '50%', background: '#FFF100', flexShrink: 0 }} />}
          <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10, color: 'var(--faint)' }}>
            {label}{isFc ? ' · forecast' : ''}
          </span>
        </div>
        {payload
          .filter(p => p.value != null && !p.dataKey.includes('_lower') && !p.dataKey.includes('_upper'))
          .map(p => (
            <div key={p.dataKey} style={{ display: 'flex', justifyContent: 'space-between', gap: 20, marginBottom: 3 }}>
              <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10.5, color: p.color, opacity: 0.75 }}>{p.name}</span>
              <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10.5, fontWeight: 500, color: p.color }}>
                {typeof p.value === 'number' ? p.value.toFixed(2) : '—'}
              </span>
            </div>
          ))}
      </div>
    );
  };

  return (
    <div style={{ position: 'relative' }}>
      {/* Purple orb glow behind chart — the Clyde signature */}
      <div style={{
        position: 'absolute',
        top: '50%', left: '55%',
        transform: 'translate(-50%, -50%)',
        width: '70%', height: '80%',
        background: `radial-gradient(ellipse at center,
          rgba(179,71,234,0.18) 0%,
          rgba(217,70,200,0.10) 35%,
          rgba(100,20,160,0.04) 65%,
          transparent 100%)`,
        pointerEvents: 'none',
        zIndex: 0,
        borderRadius: '50%',
      }} />

      <div className="card" style={{ padding: '28px 24px', position: 'relative', zIndex: 1 }}>
        {/* Model toggles */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 24, flexWrap: 'wrap' }}>
          <span className="eyebrow" style={{ marginRight: 4 }}>Models</span>
          {['garch', 'arima_garch', 'lstm_gnn'].map(m => {
            const on = activeModels.has(m);
            return (
              <button key={m} onClick={() => toggle(m)}
                style={{
                  display: 'flex', alignItems: 'center', gap: 6,
                  padding: '5px 14px', borderRadius: 999,
                  border: `1px solid ${on ? MODEL_COLORS[m] + '40' : 'rgba(255,255,255,0.08)'}`,
                  background: on ? MODEL_COLORS[m] + '12' : 'transparent',
                  color: on ? 'rgba(245,245,250,0.75)' : 'rgba(245,245,250,0.2)',
                  fontSize: '0.65rem', fontFamily: "'JetBrains Mono', monospace",
                  cursor: 'pointer', letterSpacing: '0.1em', textTransform: 'uppercase',
                  transition: 'all 0.18s',
                  opacity: on ? 1 : 0.5,
                }}
              >
                <span style={{ width: 6, height: 6, borderRadius: 1, background: MODEL_COLORS[m], transform: 'rotate(45deg)', flexShrink: 0 }} />
                {LABELS[m]}
              </button>
            );
          })}
          <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 18, height: 1, background: 'rgba(245,245,250,0.25)', display: 'inline-block' }} />
            <span className="eyebrow">Actual</span>
          </div>
        </div>

        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart data={data} margin={{ top: 4, right: 6, bottom: 0, left: -8 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.04)" vertical={false} />
            <XAxis dataKey="date"
              tickFormatter={v => { try { return format(parseISO(v), 'MMM d'); } catch { return v; } }}
              tick={{ fill: 'rgba(245,245,250,0.2)', fontSize: 9.5, fontFamily: 'JetBrains Mono' }}
              axisLine={false} tickLine={false} interval="preserveStartEnd"
            />
            <YAxis
              tick={{ fill: 'rgba(245,245,250,0.2)', fontSize: 9.5, fontFamily: 'JetBrains Mono' }}
              axisLine={false} tickLine={false} width={52}
              tickFormatter={v => v.toFixed(0)}
            />
            <Tooltip content={<Tip />} />

            {dividerDate && (
              <ReferenceLine x={dividerDate}
                stroke="rgba(255,241,0,0.2)"
                strokeDasharray="3 5"
                label={{ value: 'today', fill: 'rgba(255,241,0,0.35)', fontSize: 9, fontFamily: 'JetBrains Mono', dy: -10 }}
              />
            )}

            <Line dataKey="actual" name="Actual"
              stroke={MODEL_COLORS.actual} strokeWidth={1.5}
              dot={false} connectNulls
            />

            {models.map(m => activeModels.has(m) && [
              <Area key={`${m}-up`} dataKey={`${m}_upper`}
                stroke="none" fill={MODEL_COLORS[m]} fillOpacity={0.06}
                legendType="none" connectNulls
              />,
              <Area key={`${m}-lo`} dataKey={`${m}_lower`}
                stroke="none" fill="#0a0a0f" fillOpacity={1}
                legendType="none" connectNulls
              />,
              <Line key={`${m}-ln`} dataKey={`${m}_pred`} name={LABELS[m]}
                stroke={MODEL_COLORS[m]}
                strokeWidth={m === 'arima_garch' ? 2.5 : 1.8}
                strokeDasharray="5 3"
                dot={{ r: 2.5, fill: MODEL_COLORS[m], strokeWidth: 0 }}
                activeDot={{ r: 5, fill: '#0a0a0f', stroke: MODEL_COLORS[m], strokeWidth: 1.5 }}
                connectNulls
              />,
            ])}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}