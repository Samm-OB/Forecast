// Shared constants and formatters (kept out of component files so React
// fast-refresh works). Chart colours live here because Recharts draws SVG
// attributes, which can't read CSS variables.

export const PAGES = [
  { to: '/',          label: 'Dashboard', note: 'Live outlook' },
  { to: '/forecasts', label: 'Forecasts', note: '15-day table' },
  { to: '/compare',   label: 'Compare',   note: 'Predicted vs actual' },
  { to: '/metrics',   label: 'Metrics',   note: 'Error by horizon' },
  { to: '/settings',  label: 'Settings',  note: 'Pipeline & data' },
];

export const MODELS = ['garch', 'arima_garch', 'lstm_gnn'];

export const MODEL_LABELS = {
  garch:       'GARCH',
  arima_garch: 'ARIMA-GARCH',
  lstm_gnn:    'GNN-Transformer',
};

/** Per-theme palettes. `ink`/`paper` are "r,g,b" strings for rgba(). */
export const PALETTES = {
  light: {
    ink: '11,30,37', paper: '244,225,218', panel: '#f9ede8',
    accent: '#c80000', gain: '#146e54',
    models: { garch: '#2f6f8f', arima_garch: '#b5651d', lstm_gnn: '#7a3f8c' },
  },
  dark: {
    ink: '244,244,244', paper: '10,10,10', panel: '#161616',
    accent: '#ff4848', gain: '#6ed2aa',
    models: { garch: '#7fb8d8', arima_garch: '#e7a75c', lstm_gnn: '#c79be0' },
  },
};

export const rgba = (rgb, a) => `rgba(${rgb},${a})`;

export function currencySymbol(exchange) {
  return exchange === 'NGX' ? '₦' : '$';
}

/** Price with the right currency symbol: NGX stocks trade in Naira. */
export function formatPrice(value, exchange) {
  if (value == null || Number.isNaN(value)) return '—';
  return `${currencySymbol(exchange)}${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function formatPct(value, digits = 2) {
  if (value == null || Number.isNaN(value)) return '—';
  return `${value >= 0 ? '+' : '−'}${Math.abs(value).toFixed(digits)}%`;
}

export const pad2 = n => String(n).padStart(2, '0');
