// // forecasting\frontends\src\pages\Dashboard.jsx
// import { useState, useEffect } from 'react';
// import { fetchStocks, fetchPrices, fetchForecasts, fetchMetricsSummary, triggerPipeline } from '../services/Api';
// import StockSelector from '../components/StockSelector';
// import ForecastChart from '../components/ForecastChart';
// import { StatCard, Spinner, EmptyState, SectionTitle, Card, ModelTag } from '../components/UI';

// export default function Dashboard() {
//   const [stocks,    setStocks]    = useState([]);
//   const [ticker,    setTicker]    = useState('AAPL');
//   const [prices,    setPrices]    = useState([]);
//   const [forecasts, setForecasts] = useState({});
//   const [summary,   setSummary]   = useState([]);
//   const [loading,   setLoading]   = useState(false);
//   const [pipelineMsg, setPipelineMsg] = useState('');

//   // Load stocks list once
//   useEffect(() => { fetchStocks().then(setStocks).catch(() => {}); }, []);
//   useEffect(() => { fetchMetricsSummary().then(setSummary).catch(() => {}); }, []);

//   // Load data for selected ticker
//   useEffect(() => {
//     if (!ticker) return;
//     setLoading(true);
//     Promise.all([
//       fetchPrices(ticker, 60),
//       fetchForecasts(ticker),
//     ]).then(([p, f]) => {
//       setPrices(p);
//       setForecasts(f.forecasts || {});
//     }).catch(console.error)
//     .finally(() => setLoading(false));
//   }, [ticker]);

//   const lastClose = prices.length > 0 ? parseFloat(prices[prices.length - 1]?.close) : null;
//   const prev      = prices.length > 1  ? parseFloat(prices[prices.length - 2]?.close) : null;
//   const change    = lastClose && prev ? ((lastClose - prev) / prev * 100) : null;

//   const stockInfo = stocks.find(s => s.ticker === ticker);

//   const handleTrigger = async () => {
//     setPipelineMsg('Queuing pipeline…');
//     try {
//       await triggerPipeline();
//       setPipelineMsg('Pipeline queued ✓');
//     } catch { setPipelineMsg('Failed to queue pipeline.'); }
//     setTimeout(() => setPipelineMsg(''), 4000);
//   };

//   // Latest MAE per model for this ticker
//   const tickerSummary = summary.filter(s => s.ticker === ticker);

  
//   return (
//     <div className="space-y-10">
//       {/* Header */}
//       <div className="flex flex-wrap items-start justify-between gap-4">
//         <div>
//           <h1 className="h2-alt">Dashboard</h1>
//           <p className="p-eyebrow mt-2">
//             {new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
//           </p>
//         </div>
//         <div className="flex items-center gap-3">
//           <StockSelector stocks={stocks} selected={ticker} onChange={setTicker} />
//           <button
//             onClick={handleTrigger}
//             className="px-5 py-2.5 rounded-xl bg-[#00ff87]/10 border border-[#00ff87]/20 text-[#00ff87] text-xs font-mono hover:bg-[#00ff87]/20 transition-all whitespace-nowrap box-shadow"
//           >
//             ▶ Run Pipeline
//           </button>
//         </div>
//       </div>

//       {pipelineMsg && (
//         <div className="px-4 py-2 bg-[#00ff87]/5 border border-[#00ff87]/20 rounded-xl text-[#00ff87] text-xs font-mono animate-fade-up">
//           {pipelineMsg}
//         </div>
//       )}

//       {/* Stats row */}
//       <div className="grid grid-cols-2 md:grid-cols-4 gap-5">
//         <StatCard
//           label="Last Close"
//           value={lastClose != null ? `$${lastClose.toFixed(2)}` : '—'}
//           sub={stockInfo?.name}
//           color="#e8e8f8"
//           delay={0}
//         />
//         <StatCard
//           label="Day Change"
//           value={change != null ? `${change >= 0 ? '+' : ''}${change.toFixed(2)}%` : '—'}
//           sub="vs previous close"
//           color={change >= 0 ? '#00ff87' : '#ff6b35'}
//           delay={60}
//         />
//         <StatCard
//           label="Forecast Days"
//           value={Object.values(forecasts)[0]?.length || '—'}
//           sub="days ahead predicted"
//           color="#4da6ff"
//           delay={120}
//         />
//         <StatCard
//           label="Models Active"
//           value={Object.keys(forecasts).length}
//           sub="GARCH · ARIMA-GARCH · LSTM-GNN"
//           color="#9999cf"
//           delay={180}
//         />
//       </div>

//       {/* Chart */}
//       <div>
//         <SectionTitle sub={`${ticker} — historical + 15‑day forecast`}>
//           Price Forecast
//         </SectionTitle>
//         {loading ? (
//           <div className="flex justify-center py-20"><Spinner size={32} /></div>
//         ) : prices.length === 0 ? (
//           <EmptyState message="No price data available. Run the pipeline to fetch data." />
//         ) : (
//           <ForecastChart prices={prices} forecasts={forecasts} />
//         )}
//       </div>

//       {/* Model accuracy summary */}
//       {tickerSummary.length > 0 && (
//         <div>
//           <SectionTitle sub="Latest evaluated error metrics">Model Performance</SectionTitle>
//           <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
//             {tickerSummary.map((row, i) => (
//               <Card key={row.model_type} className="p-5 animate-fade-up box-shadow" style={{ animationDelay: `${i * 60}ms` }}>
//                 <div className="flex items-center justify-between mb-4">
//                   <ModelTag model={row.model_type} />
//                   <span className="p-eyebrow">{row.num_evaluations} evals</span>
//                 </div>
//                 <div className="grid grid-cols-3 gap-2">
//                   {[['MAE', row.avg_mae], ['RMSE', row.avg_rmse], ['MAPE', row.avg_mape]].map(([k, v]) => (
//                     <div key={k} className="text-center">
//                       <div className="p-eyebrow mb-1">{k}</div>
//                       <div className="text-sm font-mono text-white/70">{v?.toFixed(3)}</div>
//                     </div>
//                   ))}
//                 </div>
//               </Card>
//             ))}
//           </div>
//         </div>
//       )}
//     </div>
//   );
// }



// import { useState, useEffect } from 'react';
// import { fetchStocks, fetchPrices, fetchForecasts, fetchMetricsSummary, triggerPipeline } from '../services/Api';
// import StockSelector from '../components/StockSelector';
// import ForecastChart from '../components/ForecastChart';
// import {
//   StatCard, Spinner, EmptyState, SectionTitle, Card,
//   ModelTag, Diamond, PipelineStatus, MODEL_COLORS
// } from '../components/UI';

// export default function Dashboard() {
//   const [stocks,      setStocks]      = useState([]);
//   const [ticker,      setTicker]      = useState('AAPL');
//   const [prices,      setPrices]      = useState([]);
//   const [forecasts,   setForecasts]   = useState({});
//   const [summary,     setSummary]     = useState([]);
//   const [loading,     setLoading]     = useState(false);
//   const [pipelineMsg, setPipelineMsg] = useState('');
//   const [pipeType,    setPipeType]    = useState('success');

//   useEffect(() => { fetchStocks().then(setStocks).catch(() => {}); }, []);
//   useEffect(() => { fetchMetricsSummary().then(setSummary).catch(() => {}); }, []);

//   useEffect(() => {
//     if (!ticker) return;
//     setLoading(true);
//     Promise.all([fetchPrices(ticker, 60), fetchForecasts(ticker)])
//       .then(([p, f]) => { setPrices(p); setForecasts(f.forecasts || {}); })
//       .catch(console.error)
//       .finally(() => setLoading(false));
//   }, [ticker]);

//   const lastClose = prices.length > 0 ? parseFloat(prices.at(-1)?.close) : null;
//   const prev      = prices.length > 1 ? parseFloat(prices.at(-2)?.close) : null;
//   const change    = lastClose && prev ? ((lastClose - prev) / prev * 100) : null;
//   const stockInfo = stocks.find(s => s.ticker === ticker);
//   const tickerSummary = summary.filter(s => s.ticker === ticker);

//   const handleTrigger = async () => {
//     setPipelineMsg('Queuing pipeline…');
//     setPipeType('info');
//     try {
//       await triggerPipeline();
//       setPipelineMsg('Pipeline queued successfully');
//       setPipeType('success');
//     } catch {
//       setPipelineMsg('Failed to queue pipeline');
//       setPipeType('error');
//     }
//     setTimeout(() => setPipelineMsg(''), 5000);
//   };

//   return (
//     <div className="space-y-10">

//       {/* ── Page header — Clyde editorial style ─────────────────────────── */}
//       <div className="flex flex-wrap items-start justify-between gap-5">
//         <div>
//           {/* Clyde eyebrow above the display heading */}
//           <p className="p-eyebrow mb-2">
//             {new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
//           </p>
//           <h1 className="h2-alt">Dashboard</h1>
//         </div>

//         <div className="flex items-center gap-3 mt-2">
//           <StockSelector stocks={stocks} selected={ticker} onChange={setTicker} />
//           <button
//             onClick={handleTrigger}
//             className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#FFF100]/10 border border-[#FFF100]/20 text-[#FFF100]/80 text-[0.7rem] font-mono font-medium hover:bg-[#FFF100]/15 transition-all whitespace-nowrap uppercase tracking-widest"
//           >
//             <Diamond size={6} opacity={0.7} />
//             Run Pipeline
//           </button>
//         </div>
//       </div>

//       {pipelineMsg && <PipelineStatus message={pipelineMsg} type={pipeType} />}

//       {/* ── Stats row ────────────────────────────────────────────────────── */}
//       <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
//         <StatCard
//           label="Last Close"
//           value={lastClose != null ? `$${lastClose.toFixed(2)}` : '—'}
//           sub={stockInfo?.name}
//           color="#f0f0f8"
//           delay={0}
//         />
//         <StatCard
//           label="Day Change"
//           value={change != null ? `${change >= 0 ? '+' : ''}${change.toFixed(2)}%` : '—'}
//           sub="vs previous close"
//           color={change == null ? '#FFF100' : change >= 0 ? '#FFF100' : '#ff6b35'}
//           delay={70}
//         />
//         <StatCard
//           label="Forecast Days"
//           value={Object.values(forecasts)[0]?.length ?? '—'}
//           sub="days ahead predicted"
//           color="#5b9cf6"
//           delay={140}
//         />
//         <StatCard
//           label="Models Active"
//           value={Object.keys(forecasts).length || '—'}
//           sub="GARCH · ARIMA-GARCH · LSTM-GNN"
//           color="rgba(240,240,248,0.4)"
//           delay={210}
//         />
//       </div>

//       {/* ── Forecast chart ───────────────────────────────────────────────── */}
//       <div>
//         <SectionTitle sub={`${ticker} — historical prices + 15-day ahead forecast`}>
//           Price Forecast
//         </SectionTitle>

//         {loading ? (
//           <div className="flex justify-center py-20"><Spinner size={32} /></div>
//         ) : prices.length === 0 ? (
//           <EmptyState message="No price data — run the pipeline to fetch." />
//         ) : (
//           <ForecastChart prices={prices} forecasts={forecasts} />
//         )}
//       </div>

//       {/* ── Model accuracy cards ─────────────────────────────────────────── */}
//       {tickerSummary.length > 0 && (
//         <div>
//           <SectionTitle sub="Latest computed error metrics">Model Performance</SectionTitle>

//           <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
//             {tickerSummary.map((row, i) => (
//               <Card
//                 key={row.model_type}
//                 className="p-5 animate-fade-up"
//                 accent={row.model_type === 'arima_garch'}
//                 style={{ animationDelay: `${i * 70}ms` }}
//               >
//                 <div className="flex items-center justify-between mb-5">
//                   <ModelTag model={row.model_type} />
//                   <span className="p-eyebrow">{row.num_evaluations} evals</span>
//                 </div>

//                 <div className="grid grid-cols-3 gap-3">
//                   {[['MAE', row.avg_mae], ['RMSE', row.avg_rmse], ['MAPE', row.avg_mape]].map(([k, v]) => (
//                     <div key={k} className="text-center">
//                       <div className="p-eyebrow mb-1.5">{k}</div>
//                       <div
//                         className="text-sm font-mono font-medium"
//                         style={{ color: MODEL_COLORS[row.model_type] }}
//                       >
//                         {v?.toFixed(3)}
//                       </div>
//                     </div>
//                   ))}
//                 </div>

//                 {/* Clyde-style divider */}
//                 <div className="mt-4 pt-3 border-t border-white/[0.05] flex items-center justify-center gap-2">
//                   <div className="flex-1 h-px bg-white/[0.04]" />
//                   <Diamond size={4} opacity={0.3} color={MODEL_COLORS[row.model_type]} />
//                   <div className="flex-1 h-px bg-white/[0.04]" />
//                 </div>
//               </Card>
//             ))}
//           </div>
//         </div>
//       )}
//     </div>
//   );
// }



import { useState, useEffect } from 'react';
import { fetchStocks, fetchPrices, fetchForecasts, fetchMetricsSummary, triggerPipeline } from '../services/Api';
import StockSelector from '../components/StockSelector';
import ForecastChart from '../components/ForecastChart';
import { StatCard, Spinner, EmptyState, ModelTag, StatusBanner, MODEL_COLORS, PURPLE, YELLOW } from '../components/UI';

export default function Dashboard() {
  const [stocks,    setStocks]    = useState([]);
  const [ticker,    setTicker]    = useState('AAPL');
  const [prices,    setPrices]    = useState([]);
  const [forecasts, setForecasts] = useState({});
  const [summary,   setSummary]   = useState([]);
  const [loading,   setLoading]   = useState(false);
  const [status,    setStatus]    = useState(null);

  useEffect(() => { fetchStocks().then(setStocks).catch(() => {}); }, []);
  useEffect(() => { fetchMetricsSummary().then(setSummary).catch(() => {}); }, []);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    Promise.all([fetchPrices(ticker, 60), fetchForecasts(ticker)])
      .then(([p, f]) => { setPrices(p); setForecasts(f.forecasts || {}); })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [ticker]);

  const lastClose = prices.length > 0 ? parseFloat(prices.at(-1)?.close) : null;
  const prev      = prices.length > 1 ? parseFloat(prices.at(-2)?.close) : null;
  const change    = lastClose && prev ? ((lastClose - prev) / prev * 100) : null;
  const stockInfo = stocks.find(s => s.ticker === ticker);
  const tickerMetrics = summary.filter(s => s.ticker === ticker);

  const handleRun = async () => {
    setStatus({ msg: 'Queuing pipeline…', type: 'dim' });
    try {
      await triggerPipeline();
      setStatus({ msg: 'Pipeline queued — models will train and forecast shortly', type: 'ok' });
    } catch {
      setStatus({ msg: 'Failed to queue pipeline', type: 'err' });
    }
    setTimeout(() => setStatus(null), 6000);
  };

  return (
    <div>
      {/* ── HERO — the Clyde full-bleed section ──────────────────────────── */}
      <section style={{ position: 'relative', minHeight: '55vh', display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', paddingBottom: 48, overflow: 'hidden' }}>

        {/* Purple/magenta radial orb — exact Clyde glow */}
        <div style={{
          position: 'absolute',
          top: '50%', right: '-5%',
          transform: 'translateY(-50%)',
          width: '65vw', height: '65vw',
          maxWidth: 700, maxHeight: 700,
          borderRadius: '50%',
          background: `radial-gradient(ellipse at 40% 45%,
            rgba(217,70,200,0.28) 0%,
            rgba(179,71,234,0.18) 25%,
            rgba(130,30,200,0.08) 55%,
            transparent 75%)`,
          pointerEvents: 'none',
        }} />

        {/* Second glow layer — inner sphere ring */}
        <div style={{
          position: 'absolute',
          top: '50%', right: '8%',
          transform: 'translateY(-50%)',
          width: '42vw', height: '42vw',
          maxWidth: 460, maxHeight: 460,
          borderRadius: '50%',
          border: '1px solid rgba(179,71,234,0.15)',
          background: `radial-gradient(ellipse at 35% 35%,
            rgba(217,70,200,0.1) 0%,
            transparent 65%)`,
          pointerEvents: 'none',
        }} />

        {/* Left column — eyebrow + body copy + CTA */}
        <div style={{ position: 'relative', zIndex: 2, maxWidth: 400, paddingLeft: 0 }}>
          <p className="eyebrow" style={{ marginBottom: 20 }}>
            {new Date().toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}
          </p>

          <p className="book" style={{ fontSize: '0.95rem', lineHeight: 1.7, marginBottom: 28, maxWidth: 340 }}>
            Multi-model forecasting across {stocks.length || 10} stocks.
            GARCH · ARIMA-GARCH · LSTM-GNN predict
            {' '}<span style={{ color: YELLOW, fontWeight: 400 }}>15 days ahead</span>,
            then self-evaluate against actuals.
          </p>

          <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <StockSelector stocks={stocks} selected={ticker} onChange={setTicker} />
            <button className="btn-demo" onClick={handleRun}>
              Run Pipeline
            </button>
          </div>
        </div>

        {/* Big bleed headline — Clyde "customer journey" style */}
        <div style={{
          position: 'absolute',
          bottom: -8, left: -4,
          zIndex: 1, pointerEvents: 'none',
          overflow: 'hidden', width: '100%',
        }}>
          <h1 className="display-hero" style={{
            color: 'rgba(245,245,250,0.06)',
            whiteSpace: 'nowrap',
            userSelect: 'none',
            lineHeight: 1,
          }}>
            {ticker} forecast
          </h1>
        </div>
      </section>

      {status && (
        <div style={{ marginBottom: 24 }}>
          <StatusBanner message={status.msg} type={status.type} />
        </div>
      )}

      {/* ── Stats row ──────────────────────────────────────────────────────── */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 16, marginBottom: 40 }}>
        <StatCard label="Last Close"    value={lastClose != null ? `$${lastClose.toFixed(2)}` : '—'}  sub={stockInfo?.name}                       color="var(--text)" delay={0}   />
        <StatCard label="Day Change"    value={change != null ? `${change >= 0 ? '+' : ''}${change.toFixed(2)}%` : '—'} sub="vs previous close"   color={!change ? YELLOW : change >= 0 ? YELLOW : '#ff6b35'} delay={60}  />
        <StatCard label="Forecast Days" value={Object.values(forecasts)[0]?.length ?? '—'}             sub="days ahead"                            color={PURPLE}      delay={120} />
        <StatCard label="Models"        value={Object.keys(forecasts).length || '—'}                   sub="GARCH · ARIMA-GARCH · LSTM-GNN"        color="var(--faint)" delay={180} />
      </div>

      {/* ── Forecast chart ─────────────────────────────────────────────────── */}
      <div style={{ marginBottom: 48 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
          <div>
            <p className="eyebrow" style={{ marginBottom: 6 }}>Price Forecast</p>
            <h2 className="display-md">{ticker} — 15-day outlook</h2>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 6, height: 6, borderRadius: '50%', background: YELLOW }} className="pulse-yellow" />
            <span className="eyebrow" style={{ color: 'rgba(255,241,0,0.5)' }}>Live</span>
          </div>
        </div>

        {loading ? (
          <div style={{ display: 'flex', justifyContent: 'center', padding: '80px 0' }}><Spinner size={32} /></div>
        ) : prices.length === 0 ? (
          <EmptyState message="No price data — run the pipeline to fetch data." />
        ) : (
          <ForecastChart prices={prices} forecasts={forecasts} />
        )}
      </div>

      {/* ── Model performance ──────────────────────────────────────────────── */}
      {tickerMetrics.length > 0 && (
        <div>
          <p className="eyebrow" style={{ marginBottom: 6 }}>Model Performance</p>
          <h2 className="display-md" style={{ marginBottom: 28 }}>Error metrics — {ticker}</h2>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
            {tickerMetrics.map((row, i) => (
              <div key={row.model_type} className="card anim-fade-up"
                style={{
                  padding: '24px',
                  animationDelay: `${i * 70}ms`,
                  borderLeft: row.model_type === 'arima_garch' ? `2px solid ${YELLOW}40` : undefined,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
                  <ModelTag model={row.model_type} />
                  <span className="eyebrow">{row.num_evaluations} evals</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 12 }}>
                  {[['MAE', row.avg_mae], ['RMSE', row.avg_rmse], ['MAPE', row.avg_mape]].map(([k, v]) => (
                    <div key={k} style={{ textAlign: 'center' }}>
                      <p className="eyebrow" style={{ marginBottom: 6 }}>{k}</p>
                      <span style={{
                        fontFamily: "'JetBrains Mono', monospace",
                        fontSize: '0.9rem', fontWeight: 500,
                        color: MODEL_COLORS[row.model_type],
                      }}>
                        {v?.toFixed(3)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}