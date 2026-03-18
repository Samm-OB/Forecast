import { useState, useEffect, useRef } from 'react';
import { fetchStocks, triggerPipeline, uploadNGXCsv } from '../services/Api';
import { StatCard, Spinner, SectionHeading, Badge } from '../components/UI';

export default function SettingsPage() {
  const [stocks,    setStocks]    = useState([]);
  const [loading,   setLoading]   = useState(false);
  const [pipeMsg,   setPipeMsg]   = useState('');
  const [uploadMsg, setUploadMsg] = useState('');
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef(null);

  useEffect(() => {
    setLoading(true);
    fetchStocks().then(setStocks).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const handleRunPipeline = async () => {
    setPipeMsg('Queuing…');
    try {
      const r = await triggerPipeline();
      setPipeMsg(`✓ ${r.status} — task ${r.task_id?.slice(0, 8)}…`);
    } catch (e) {
      setPipeMsg('✗ Failed to queue pipeline');
    }
    setTimeout(() => setPipeMsg(''), 6000);
  };

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadMsg('Uploading…');
    const fd = new FormData();
    fd.append('file', file);
    try {
      const r = await uploadNGXCsv(fd);
      setUploadMsg(`✓ ${r.message}`);
    } catch (err) {
      setUploadMsg(`✗ ${err?.response?.data?.detail || 'Upload failed'}`);
    }
    setUploading(false);
    setTimeout(() => setUploadMsg(''), 8000);
  };

  const ngx    = stocks.filter(s => s.exchange === 'NGX');
  const intl   = stocks.filter(s => s.exchange !== 'NGX');

  return (
    <div className="space-y-10">
      <div>
        <h1 className="font-display text-3xl text-white/90">Settings</h1>
        <p className="text-sm text-white/25 font-mono mt-1">Pipeline controls · data management · stock list</p>
      </div>

      {/* Pipeline */}
      <div>
        <SectionHeading sub="Manually trigger the data fetch → train → forecast pipeline">
          Pipeline
        </SectionHeading>
        <StatCard className="p-6">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex-1 min-w-0">
              <p className="text-sm text-white/50 font-mono mb-1">
                The pipeline runs automatically every day via Celery Beat:
              </p>
              <div className="flex flex-wrap gap-2 mt-2">
                {[['06:00 UTC', 'Fetch prices'],
                  ['07:00 UTC', 'GARCH + ARIMA-GARCH'],
                  ['08:00 UTC', 'LSTM-GNN'],
                  ['09:00 UTC', 'Evaluate forecasts']].map(([t, l]) => (
                  <span key={t} className="px-3 py-1 rounded-lg bg-white/5 border border-white/[0.07] text-xs font-mono text-white/40">
                    <span className="text-[#00ff87]/60 mr-1">{t}</span>{l}
                  </span>
                ))}
              </div>
            </div>
            <button
              onClick={handleRunPipeline}
              className="px-5 py-2.5 rounded-xl bg-[#00ff87]/10 border border-[#00ff87]/20 text-[#00ff87] text-sm font-mono hover:bg-[#00ff87]/20 transition-all whitespace-nowrap"
            >
              ▶ Run Now
            </button>
          </div>
          {pipeMsg && (
            <div className="mt-4 px-4 py-2 bg-white/5 rounded-xl text-xs font-mono text-white/60 animate-fade-up">
              {pipeMsg}
            </div>
          )}
        </StatCard>
      </div>

      {/* NGX CSV Upload */}
      <div>
        <SectionHeading sub="Upload a CSV file for NGX stocks (date, ticker, open, high, low, close, volume)">
          NGX Data Upload
        </SectionHeading>
        <StatCard className="p-6">
          <div className="flex flex-wrap items-start gap-6">
            <div className="flex-1 min-w-64">
              <p className="text-sm text-white/40 font-mono mb-3">
                Required CSV columns:
              </p>
              <code className="text-xs text-[#00ff87]/80 bg-[#00ff87]/5 rounded-lg px-4 py-2 block font-mono border border-[#00ff87]/10">
                date, ticker, open, high, low, close, volume
              </code>
              <p className="text-xs text-white/20 font-mono mt-2">
                Dates: YYYY-MM-DD. One row per ticker per day.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <input
                ref={fileRef}
                type="file"
                accept=".csv"
                onChange={handleCsvUpload}
                className="hidden"
              />
              <button
                onClick={() => fileRef.current?.click()}
                disabled={uploading}
                className="px-5 py-2.5 rounded-xl bg-[#ff6b35]/10 border border-[#ff6b35]/20 text-[#ff6b35] text-sm font-mono hover:bg-[#ff6b35]/20 transition-all flex items-center gap-2 disabled:opacity-50"
              >
                {uploading ? <Spinner size={14} /> : '↑'}
                Upload CSV
              </button>
            </div>
          </div>
          {uploadMsg && (
            <div className="mt-4 px-4 py-2 bg-white/5 rounded-xl text-xs font-mono text-white/60 animate-fade-up">
              {uploadMsg}
            </div>
          )}
        </StatCard>
      </div>

      {/* Stock list */}
      <div>
        <SectionHeading sub={`${stocks.length} active stocks in the universe`}>Stock Universe</SectionHeading>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {[['International', intl, '#4da6ff'], ['NGX', ngx, '#ff6b35']].map(([label, list, color]) => (
            <StatCard key={label} className="overflow-hidden">
              <div className="px-5 py-3 border-b border-white/[0.07] flex items-center justify-between">
                <span className="text-xs font-mono uppercase tracking-widest" style={{ color }}>
                  {label}
                </span>
                <span className="text-xs font-mono text-white/20">{list.length} tickers</span>
              </div>
              {loading ? (
                <div className="flex justify-center py-8"><Spinner /></div>
              ) : (
                <div className="divide-y divide-white/[0.04]">
                  {list.map(s => (
                    <div key={s.ticker} className="px-5 py-3 flex items-center justify-between hover:bg-white/[0.02]">
                      <div>
                        <span className="font-mono text-sm text-white/80">{s.ticker}</span>
                        <span className="text-xs text-white/25 ml-2">{s.name}</span>
                      </div>
                      <Badge label={s.is_active ? 'active' : 'inactive'} color={s.is_active ? 'acid' : 'muted'} />
                    </div>
                  ))}
                  {list.length === 0 && (
                    <div className="px-5 py-4 text-xs text-white/20 font-mono">No stocks loaded</div>
                  )}
                </div>
              )}
            </StatCard>
          ))}
        </div>
      </div>
    </div>
  );
}