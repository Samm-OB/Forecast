// Shared UI primitives. Styling comes from the theme classes in index.css,
// so everything here works in both the light and dark theme.
import { MODEL_LABELS, formatPct } from '../theme';
import { useApp } from '../context/appContext';

export function Card({ children, className = '', style }) {
  return <div className={`card ${className}`} style={style}>{children}</div>;
}

/** Big number with a tiny label above it (Steven-style). */
export function Stat({ label, value, sub, tone, delay = 0 }) {
  const color = tone === 'gain' ? 'text-gain' : tone === 'loss' ? 'text-accent' : '';
  return (
    <div className="fade-up flex flex-col gap-2 border-t border-ink/20 pt-4" style={{ animationDelay: `${delay}ms` }}>
      <span className="label">{label}</span>
      <span className={`display-md ${color}`}>{value}</span>
      {sub && <span className="text-xs text-ink/55">{sub}</span>}
    </div>
  );
}

/** Coloured +x.xx% / −x.xx% with an arrow. */
export function Delta({ value, digits = 2, className = '' }) {
  if (value == null || Number.isNaN(value)) return <span className={`mono text-ink/40 ${className}`}>—</span>;
  const up = value >= 0;
  return (
    <span className={`mono ${up ? 'text-gain' : 'text-accent'} ${className}`}>
      {up ? '▲' : '▼'} {formatPct(value, digits)}
    </span>
  );
}

/** Model name pill with its chart colour. `on`/`onClick` make it a toggle. */
export function ModelPill({ model, on = true, onClick }) {
  const { palette } = useApp();
  const Tag = onClick ? 'button' : 'span';
  return (
    <Tag
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      aria-pressed={onClick ? on : undefined}
      className={`pill ${onClick ? '' : 'pill-static'} ${on ? '' : 'is-off'}`}
    >
      <span className="inline-block h-2 w-2 rounded-full" style={{ background: palette.models[model] }} />
      {MODEL_LABELS[model] ?? model}
    </Tag>
  );
}

export function Spinner({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 22 22" className="animate-spin" fill="none" role="status" aria-label="Loading">
      <circle cx="11" cy="11" r="9" stroke="currentColor" strokeOpacity="0.15" strokeWidth="2" />
      <path d="M11 2 A9 9 0 0 1 20 11" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function Loading() {
  return <div className="flex justify-center py-24 text-ink"><Spinner size={30} /></div>;
}

export function EmptyState({ message = 'No data yet', action }) {
  return (
    <div className="flex flex-col items-center justify-center gap-5 border border-dashed border-ink/25 py-20 px-6 text-center">
      <span className="display-md text-ink/25">Nothing here yet</span>
      <p className="max-w-md text-sm text-ink/60">{message}</p>
      {action}
    </div>
  );
}

/** Eyebrow index + big condensed title + optional sub line. */
export function SectionHeading({ index, eyebrow, title, sub, children, right }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        {(index || eyebrow) && (
          <p className="label mb-3">{index && <span className="mono mr-2">{index}</span>}{eyebrow}</p>
        )}
        <h2 className="display-lg">{title ?? children}</h2>
        {sub && <p className="mt-3 max-w-xl text-sm text-ink/60">{sub}</p>}
      </div>
      {right}
    </div>
  );
}

/** Page title block used at the top of each page. */
export function PageHeader({ index, title, sub, right }) {
  return (
    <header className="mb-14 flex flex-wrap items-end justify-between gap-6">
      <div>
        <p className="label mb-4"><span className="mono mr-2">{index}</span>{sub}</p>
        <h1 className="display-xl overflow-hidden"><span className="rise">{title}</span></h1>
      </div>
      {right}
    </header>
  );
}

export function StatusBanner({ message, type = 'ok' }) {
  const tone = type === 'err' ? 'border-accent text-accent' : 'border-ink/40 text-ink';
  return (
    <div role="status" className={`fade-up flex items-center gap-3 border px-5 py-3 text-xs mono ${tone}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {message}
    </div>
  );
}
