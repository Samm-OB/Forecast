import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { useApp } from '../context/appContext';
import { MODELS, MODEL_LABELS, rgba } from '../theme';
import { Card } from './UI';

const MONO = '"JetBrains Mono", monospace';
const METRICS = [
  ['mape', 'MAPE', '%'],
  ['mae',  'MAE',  ''],
  ['rmse', 'RMSE', ''],
];

function BarTip({ active, payload, unit }) {
  if (!active || !payload?.length) return null;
  const p = payload[0];
  return (
    <div className="card px-3 py-2 text-xs shadow-xl" style={{ fontFamily: MONO }}>
      {MODEL_LABELS[p.payload.model]}: {p.value.toFixed(3)}{unit}
    </div>
  );
}

/** Average error per model across all stocks (one small chart per metric). */
export default function MetricsChart({ summary }) {
  const { palette } = useApp();
  if (!summary?.length) return null;

  const data = MODELS.map(model => {
    const rows = summary.filter(r => r.model_type === model);
    if (!rows.length) return null;
    const avg = k => rows.reduce((s, r) => s + r[`avg_${k}`], 0) / rows.length;
    return { model, mape: avg('mape'), mae: avg('mae'), rmse: avg('rmse') };
  }).filter(Boolean);

  const tick = { fill: rgba(palette.ink, 0.55), fontSize: 10, fontFamily: MONO };

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      {METRICS.map(([key, label, unit]) => (
        <Card key={key} className="p-5">
          <p className="label mb-4">{label} — average across stocks</p>
          <ResponsiveContainer width="100%" height={170}>
            <BarChart data={data} margin={{ top: 4, right: 4, left: -18, bottom: 0 }}>
              <CartesianGrid stroke={rgba(palette.ink, 0.08)} vertical={false} />
              <XAxis dataKey="model" tickFormatter={m => MODEL_LABELS[m].split('-')[0]} tick={tick} axisLine={false} tickLine={false} />
              <YAxis tick={tick} axisLine={false} tickLine={false} />
              <Tooltip content={<BarTip unit={unit} />} cursor={{ fill: rgba(palette.ink, 0.05) }} />
              <Bar dataKey={key} radius={[2, 2, 0, 0]} maxBarSize={38}>
                {data.map(d => <Cell key={d.model} fill={palette.models[d.model]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
      ))}
    </div>
  );
}
