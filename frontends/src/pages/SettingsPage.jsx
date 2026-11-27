import { useRef, useState } from 'react';
import { triggerPipeline, uploadNGXCsv } from '../services/Api';
import { useApp } from '../context/appContext';
import { MODEL_LABELS, pad2 } from '../theme';
import { Card, PageHeader, SectionHeading, Spinner, StatusBanner } from '../components/UI';

const SCHEDULE = [
  ['06:00', 'Fetch prices', 'Yahoo Finance pull for every ticker'],
  ['07:00', `${MODEL_LABELS.garch} + ${MODEL_LABELS.arima_garch}`, 'Refit per stock, 15-day forecast'],
  ['08:00', MODEL_LABELS.lstm_gnn, 'Joint training across all stocks'],
  ['09:00', 'Evaluate', 'Fill actuals, compute MAE / RMSE / MAPE'],
];

export default function SettingsPage() {
  const { stocks, theme, setThemeAnimated } = useApp();
  const [pipeMsg, setPipeMsg] = useState(null);
  const [uploadMsg, setUploadMsg] = useState(null);
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef(null);

  const flash = (set, msg, ms = 7000) => { set(msg); setTimeout(() => set(null), ms); };

  const runPipeline = async () => {
    setPipeMsg({ msg: 'Queuing…', type: 'ok' });
    try {
      const r = await triggerPipeline();
      flash(setPipeMsg, { msg: `Queued — task ${r.task_id?.slice(0, 8)}…`, type: 'ok' });
    } catch {
      flash(setPipeMsg, { msg: 'Could not reach the API to queue the pipeline.', type: 'err' });
    }
  };

  const uploadCsv = async e => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const r = await uploadNGXCsv(fd);
      flash(setUploadMsg, { msg: r.message, type: 'ok' }, 10000);
    } catch (err) {
      flash(setUploadMsg, { msg: err?.response?.data?.detail || 'Upload failed', type: 'err' }, 10000);
    }
    setUploading(false);
    e.target.value = '';
  };

  const groups = [['International', stocks.filter(s => s.exchange !== 'NGX')], ['NGX — Lagos', stocks.filter(s => s.exchange === 'NGX')]];

  return (
    <div>
      <PageHeader index="05" sub="Pipeline controls · data · universe" title="Settings" />

      {/* Pipeline */}
      <SectionHeading index="05.1" eyebrow="Pipeline" title="Daily schedule" sub="Runs automatically via Celery Beat (times in UTC). You can also run it now."
        right={<button type="button" className="btn" onClick={runPipeline}>Run now →</button>} />
      <ol className="m-0 list-none border-t-2 border-ink p-0">
        {SCHEDULE.map(([time, what, detail], i) => (
          <li key={time} className="grid grid-cols-[2.5rem_4.5rem_1fr] items-baseline gap-3 border-b border-ink/15 py-4 sm:grid-cols-[3rem_6rem_18rem_1fr]">
            <span className="mono text-xs text-ink/50">{pad2(i + 1)}.</span>
            <span className="mono">{time}</span>
            <span className="font-medium">{what}</span>
            <span className="col-span-3 text-sm text-ink/60 sm:col-span-1">{detail}</span>
          </li>
        ))}
      </ol>
      {pipeMsg && <div className="mt-6"><StatusBanner message={pipeMsg.msg} type={pipeMsg.type} /></div>}

      <hr className="divider" />

      {/* NGX upload */}
      <SectionHeading index="05.2" eyebrow="Data" title="NGX CSV upload"
        sub="For Nigerian stocks Yahoo Finance doesn't cover. One row per ticker per day; dates as YYYY-MM-DD." />
      <Card className="flex flex-wrap items-center justify-between gap-6 p-6">
        <code className="mono text-sm">date, ticker, open, high, low, close, volume</code>
        <div>
          <input ref={fileRef} type="file" accept=".csv" onChange={uploadCsv} className="hidden" />
          <button type="button" className="btn btn-ghost" disabled={uploading} onClick={() => fileRef.current?.click()}>
            {uploading ? <Spinner size={14} /> : '↑'} Upload CSV
          </button>
        </div>
      </Card>
      {uploadMsg && <div className="mt-6"><StatusBanner message={uploadMsg.msg} type={uploadMsg.type} /></div>}

      <hr className="divider" />

      {/* Appearance */}
      <SectionHeading index="05.3" eyebrow="Appearance" title="Theme" sub="Light cream & teal, or dark monochrome. Saved in this browser." />
      <div className="flex gap-2">
        {['light', 'dark'].map(t => (
          <button key={t} type="button" className={`pill ${theme === t ? 'is-on' : ''}`} aria-pressed={theme === t}
            onClick={e => setThemeAnimated(t, e.currentTarget)}>
            {t}
          </button>
        ))}
      </div>

      <hr className="divider" />

      {/* Universe */}
      <SectionHeading index="05.4" eyebrow="Universe" title={`${stocks.length} stocks`} sub="Edit the list in backend/app/config.py and restart the API." />
      <div className="grid grid-cols-1 gap-10 md:grid-cols-2">
        {groups.map(([label, list]) => (
          <div key={label}>
            <div className="flex items-baseline justify-between border-b-2 border-ink pb-2">
              <span className="label !text-ink">{label}</span>
              <span className="label">{list.length} tickers</span>
            </div>
            {list.length === 0 && <p className="py-4 text-sm text-ink/55">None loaded.</p>}
            {list.map(s => (
              <div key={s.ticker} className="flex items-baseline justify-between gap-4 border-b border-ink/15 py-3">
                <span><span className="mono font-medium">{s.ticker}</span><span className="ml-3 text-sm text-ink/60">{s.name}</span></span>
                <span className={`label ${s.is_active ? '!text-gain' : ''}`}>{s.is_active ? 'Active' : 'Inactive'}</span>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
