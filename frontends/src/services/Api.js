import axios from 'axios';

// const BASE = process.env.REACT_APP_API_URL || 'http://localhost:8000';
const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';


const api = axios.create({ baseURL: BASE, timeout: 30000 });

// ── Stocks ─────────────────────────────────────────────────────────────────────
export const fetchStocks = () =>
  api.get('/api/stocks/').then(r => r.data);

export const fetchPrices = (ticker, limit = 90) =>
  api.get(`/api/stocks/${ticker}/prices`, { params: { limit } }).then(r => r.data);

// ── Forecasts ──────────────────────────────────────────────────────────────────
export const fetchForecasts = (ticker, forecastDate) =>
  api.get(`/api/forecasts/${ticker}`, {
    params: forecastDate ? { forecast_date: forecastDate } : {}
  }).then(r => r.data);

export const fetchForecastHistory = (ticker, modelType, limit = 60) =>
  api.get(`/api/forecasts/${ticker}/history`, {
    params: { model_type: modelType, limit }
  }).then(r => r.data);

// ── Metrics ────────────────────────────────────────────────────────────────────
export const fetchMetrics = (ticker, modelType, horizon) =>
  api.get(`/api/metrics/${ticker}`, {
    params: { model_type: modelType, horizon }
  }).then(r => r.data);

export const fetchMetricsSummary = () =>
  api.get('/api/metrics/summary/all').then(r => r.data);

// ── Pipeline ───────────────────────────────────────────────────────────────────
export const triggerPipeline = () =>
  api.get('/api/pipeline/run').then(r => r.data);

export const uploadNGXCsv = (formData) =>
  api.post('/api/forecasts/upload-ngx-csv', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  }).then(r => r.data);