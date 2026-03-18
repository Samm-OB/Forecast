// import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
// import { MODEL_COLORS, Card } from './UI';

// const METRIC_LABELS = { mae: 'MAE', rmse: 'RMSE', mape: 'MAPE (%)' };

// export default function MetricsChart({ summary }) {
//   if (!summary?.length) return null;

//   // Group by model, compute average MAE/RMSE/MAPE per ticker
//   const byModel = {};
//   summary.forEach(row => {
//     if (!byModel[row.model_type]) byModel[row.model_type] = [];
//     byModel[row.model_type].push({
//       ticker: row.ticker,
//       mae:    row.avg_mae,
//       rmse:   row.avg_rmse,
//       mape:   row.avg_mape,
//     });
//   });

//   const chartData = Object.entries(byModel).map(([model, rows]) => ({
//     model,
//     avg_mae:  rows.reduce((s, r) => s + r.mae, 0) / rows.length,
//     avg_rmse: rows.reduce((s, r) => s + r.rmse, 0) / rows.length,
//     avg_mape: rows.reduce((s, r) => s + r.mape, 0) / rows.length,
//   }));

//   const models = ['garch', 'arima_garch', 'lstm_gnn'];
//   const labels = { garch: 'GARCH', arima_garch: 'ARIMA-GARCH', lstm_gnn: 'LSTM-GNN' };

//   const CustomTooltip = ({ active, payload, label }) => {
//     if (!active || !payload?.length) return null;
//     return (
//       <div className="bg-[#141424] border border-white/10 rounded-xl p-3 text-xs font-mono shadow-xl">
//         <div className="text-white/40 mb-2">{labels[label] || label}</div>
//         {payload.map(p => (
//           <div key={p.dataKey} className="flex justify-between gap-4" style={{ color: p.fill }}>
//             <span>{METRIC_LABELS[p.dataKey.replace('avg_', '')] || p.name}</span>
//             <span className="font-semibold">{p.value?.toFixed(4)}</span>
//           </div>
//         ))}
//       </div>
//     );
//   };

//   return (
//     <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
//       {['mae', 'rmse', 'mape'].map(metric => (
//         <Card key={metric} className="p-5">
//           <div className="text-xs font-mono text-white/30 uppercase tracking-widest mb-4">
//             {METRIC_LABELS[metric]} — Model Avg
//           </div>
//           <ResponsiveContainer width="100%" height={160}>
//             <BarChart data={chartData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
//               <CartesianGrid stroke="rgba(255,255,255,0.04)" vertical={false} />
//               <XAxis
//                 dataKey="model"
//                 tickFormatter={m => labels[m]?.split('-')[0] || m}
//                 tick={{ fill: 'rgba(255,255,255,0.2)', fontSize: 9, fontFamily: 'JetBrains Mono' }}
//                 axisLine={false} tickLine={false}
//               />
//               <YAxis
//                 tick={{ fill: 'rgba(255,255,255,0.2)', fontSize: 9, fontFamily: 'JetBrains Mono' }}
//                 axisLine={false} tickLine={false}
//               />
//               <Tooltip content={<CustomTooltip />} />
//               <Bar dataKey={`avg_${metric}`} radius={[4, 4, 0, 0]} maxBarSize={40}>
//                 {chartData.map(entry => (
//                   <Cell key={entry.model} fill={MODEL_COLORS[entry.model] || '#666'} fillOpacity={0.85} />
//                 ))}
//               </Bar>
//             </BarChart>
//           </ResponsiveContainer>
//         </Card>
//       ))}
//     </div>
//   );
// }

import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { MODEL_COLORS } from './UI';

const METRIC_LABELS = { mae: 'MAE', rmse: 'RMSE', mape: 'MAPE (%)' };
const MODEL_DISPLAY  = { garch: 'GARCH', arima_garch: 'ARIMA-GARCH', lstm_gnn: 'LSTM-GNN' };

export default function MetricsChart({ summary }) {
  if (!summary?.length) return null;

  const byModel = {};
  summary.forEach(r => {
    if (!byModel[r.model_type]) byModel[r.model_type] = [];
    byModel[r.model_type].push(r);
  });

  const chartData = Object.entries(byModel).map(([m, rows]) => ({
    model:    m,
    avg_mae:  rows.reduce((s, r) => s + r.avg_mae,  0) / rows.length,
    avg_rmse: rows.reduce((s, r) => s + r.avg_rmse, 0) / rows.length,
    avg_mape: rows.reduce((s, r) => s + r.avg_mape, 0) / rows.length,
  }));

  const Tip = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null;
    return (
      <div style={{ background: '#16161f', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 10, padding: '10px 14px' }}>
        <div style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: 10, color: 'var(--faint)', marginBottom: 6 }}>
          {MODEL_DISPLAY[label] || label}
        </div>
        {payload.map(p => (
          <div key={p.dataKey} style={{ display: 'flex', justifyContent: 'space-between', gap: 16, fontFamily: "'JetBrains Mono', monospace", fontSize: 10.5 }}>
            <span style={{ color: p.fill, opacity: 0.75 }}>{METRIC_LABELS[p.dataKey.replace('avg_','')]}</span>
            <span style={{ color: p.fill, fontWeight: 500 }}>{p.value?.toFixed(4)}</span>
          </div>
        ))}
      </div>
    );
  };

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
      {['mae', 'rmse', 'mape'].map(metric => (
        <div key={metric} className="card" style={{ padding: '20px 16px' }}>
          <p className="eyebrow" style={{ marginBottom: 16 }}>
            {METRIC_LABELS[metric]} — model avg
          </p>
          <ResponsiveContainer width="100%" height={150}>
            <BarChart data={chartData} margin={{ top: 4, right: 4, left: -22, bottom: 0 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.04)" vertical={false} />
              <XAxis dataKey="model"
                tickFormatter={m => MODEL_DISPLAY[m]?.split('-')[0] || m}
                tick={{ fill: 'rgba(245,245,250,0.2)', fontSize: 9, fontFamily: 'JetBrains Mono' }}
                axisLine={false} tickLine={false}
              />
              <YAxis
                tick={{ fill: 'rgba(245,245,250,0.2)', fontSize: 9, fontFamily: 'JetBrains Mono' }}
                axisLine={false} tickLine={false}
              />
              <Tooltip content={<Tip />} />
              <Bar dataKey={`avg_${metric}`} radius={[4, 4, 0, 0]} maxBarSize={36}>
                {chartData.map(e => (
                  <Cell key={e.model} fill={MODEL_COLORS[e.model] || '#666'} fillOpacity={0.8} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ))}
    </div>
  );
}