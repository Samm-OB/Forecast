// // forecasting\frontends\src\components\UI.jsx
// // ── Shared UI primitives ───────────────────────────────────────────────────────

// export function Card({ children, className = '', glow = false }) {
//   return (
//     <div className={`rounded-2xl border bg-[#0d0d1a] ${glow ? 'border-[#00ff87]/20 shadow-[0_0_30px_rgba(0,255,135,0.05)]' : 'border-white/[0.07]'} ${className}`}>
//       {children}
//     </div>
//   );
// }

// export function Badge({ label, color = 'acid' }) {
//   const colors = {
//     acid:  'bg-[#00ff87]/10 text-[#00ff87] border-[#00ff87]/20',
//     ember: 'bg-[#ff6b35]/10 text-[#ff6b35] border-[#ff6b35]/20',
//     blue:  'bg-blue-500/10  text-blue-400  border-blue-500/20',
//     muted: 'bg-white/5     text-white/40   border-white/10',
//   };
//   return (
//     <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold border tracking-widest uppercase ${colors[color]}`}>
//       {label}
//     </span>
//   );
// }

// export function Spinner({ size = 20 }) {
//   return (
//     <svg width={size} height={size} viewBox="0 0 20 20" className="animate-spin" fill="none">
//       <circle cx="10" cy="10" r="8" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />
//       <path d="M10 2 A8 8 0 0 1 18 10" stroke="#00ff87" strokeWidth="2" strokeLinecap="round" />
//     </svg>
//   );
// }

// export function StatCard({ label, value, sub, color = '#00ff87', delay = 0 }) {
//   return (
//     <div
//       className="rounded-2xl border border-white/[0.07] bg-[#0d0d1a] p-5 flex flex-col gap-1 animate-fade-up"
//       style={{ animationDelay: `${delay}ms` }}
//     >
//       <span className="text-[11px] font-mono text-white/30 uppercase tracking-widest">{label}</span>
//       <span className="text-2xl font-display" style={{ color }}>{value}</span>
//       {sub && <span className="text-xs text-white/30 font-mono">{sub}</span>}
//     </div>
//   );
// }

// export function ModelTag({ model }) {
//   const cfg = {
//     garch:      { label: 'GARCH',       color: 'ember' },
//     arima_garch:{ label: 'ARIMA-GARCH', color: 'acid' },
//     lstm_gnn:   { label: 'LSTM-GNN',    color: 'blue' },
//   };
//   const c = cfg[model] || { label: model, color: 'muted' };
//   return <Badge label={c.label} color={c.color} />;
// }

// export function SectionTitle({ children, sub }) {
//   return (
//     <div className="mb-6">
//       <h2 className="font-display text-2xl text-white/90">{children}</h2>
//       {sub && <p className="text-sm text-white/30 font-mono mt-1">{sub}</p>}
//     </div>
//   );
// }

// export function EmptyState({ message = 'No data available yet' }) {
//   return (
//     <div className="flex flex-col items-center justify-center py-20 text-center">
//       <div className="text-5xl mb-4 opacity-20">◌</div>
//       <p className="text-white/30 font-mono text-sm">{message}</p>
//     </div>
//   );
// }

// export const MODEL_COLORS = {
//   garch:       '#ff6b35',
//   arima_garch: '#00ff87',
//   lstm_gnn:    '#4da6ff',
//   actual:      'rgba(255,255,255,0.5)',
//   price:       '#9999cf',
// };




// // forecasting\frontends\src\components\UI.jsx
// // ── Shared UI primitives (Clyde‑inspired) ─────────────────────────────────────

// export function Card({ children, className = '', glow = false }) {
//   return (
//     <div
//       className={`
//         rounded-xl border bg-[#0d0d1a] p-5
//         ${glow
//           ? 'border-[#00ff87]/20 shadow-[0_0_30px_rgba(0,255,135,0.05)]'
//           : 'border-white/5'
//         }
//         ${className}
//       `}
//     >
//       {children}
//     </div>
//   );
// }

// export function Badge({ label, color = 'acid' }) {
//   const colors = {
//     acid:  'bg-[#00ff87]/10 text-[#00ff87] border-[#00ff87]/20',
//     ember: 'bg-[#ff6b35]/10 text-[#ff6b35] border-[#ff6b35]/20',
//     blue:  'bg-blue-500/10  text-blue-400  border-blue-500/20',
//     muted: 'bg-white/5      text-white/40  border-white/10',
//   };
//   return (
//     <span
//       className={`
//         inline-flex items-center px-2.5 py-1
//         rounded-full text-[0.65rem] font-mono font-semibold
//         border tracking-widest uppercase
//         ${colors[color]}
//       `}
//     >
//       {label}
//     </span>
//   );
// }

// export function Spinner({ size = 20 }) {
//   return (
//     <svg width={size} height={size} viewBox="0 0 20 20" className="animate-spin" fill="none">
//       <circle cx="10" cy="10" r="8" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />
//       <path d="M10 2 A8 8 0 0 1 18 10" stroke="#00ff87" strokeWidth="2" strokeLinecap="round" />
//     </svg>
//   );
// }

// export function StatCard({ label, value, sub, color = '#00ff87', delay = 0 }) {
//   return (
//     <div
//       className="rounded-xl border border-white/5 bg-[#0d0d1a] p-5 flex flex-col gap-1 animate-fade-up"
//       style={{ animationDelay: `${delay}ms` }}
//     >
//       <span className="p-eyebrow">{label}</span>
//       <span className="font-display text-2xl" style={{ color }}>{value}</span>
//       {sub && <span className="text-xs font-mono text-white/30">{sub}</span>}
//     </div>
//   );
// }

// export function ModelTag({ model }) {
//   const cfg = {
//     garch:      { label: 'GARCH',       color: 'ember' },
//     arima_garch: { label: 'ARIMA-GARCH', color: 'acid' },
//     lstm_gnn:   { label: 'LSTM-GNN',    color: 'blue' },
//   };
//   const c = cfg[model] || { label: model, color: 'muted' };
//   return <Badge label={c.label} color={c.color} />;
// }

// export function SectionTitle({ children, sub }) {
//   return (
//     <div className="mb-6">
//       <h2 className="font-display text-2xl text-white/90">{children}</h2>
//       {sub && <p className="p-eyebrow mt-1">{sub}</p>}
//     </div>
//   );
// }

// export function EmptyState({ message = 'No data available yet' }) {
//   return (
//     <div className="flex flex-col items-center justify-center py-20 text-center">
//       <div className="text-5xl mb-4 opacity-20 font-mono">◌</div>
//       <p className="p-eyebrow">{message}</p>
//     </div>
//   );
// }

// export const MODEL_COLORS = {
//   garch:       '#ff6b35',
//   arima_garch: '#00ff87',
//   lstm_gnn:    '#4da6ff',
//   actual:      'rgba(255,255,255,0.5)',
//   price:       '#9999cf',
// };




// // forecasting\frontends\src\components\UI.jsx

// export function Card({ children, className = '', glow = false }) {
//   return (
//     <div
//       className={`
//         rounded-xl border bg-[#0d0d1a] p-5
//         ${glow
//           ? 'border-[#00ff87]/20 shadow-[0_0_30px_rgba(0,255,135,0.05)]'
//           : 'border-white/5'
//         }
//         ${className}
//       `}
//     >
//       {children}
//     </div>
//   );
// }

// export function Badge({ label, color = 'acid' }) {
//   const colors = {
//     acid:  'bg-[#00ff87]/10 text-[#00ff87] border-[#00ff87]/20',
//     ember: 'bg-[#ff6b35]/10 text-[#ff6b35] border-[#ff6b35]/20',
//     blue:  'bg-blue-500/10  text-blue-400  border-blue-500/20',
//     muted: 'bg-white/5      text-white/40  border-white/10',
//   };
//   return (
//     <span
//       className={`
//         inline-flex items-center px-2.5 py-1
//         rounded-full text-[0.65rem] font-mono font-semibold
//         border tracking-widest uppercase
//         ${colors[color]}
//       `}
//     >
//       {label}
//     </span>
//   );
// }

// export function Spinner({ size = 20 }) {
//   return (
//     <svg width={size} height={size} viewBox="0 0 20 20" className="animate-spin" fill="none">
//       <circle cx="10" cy="10" r="8" stroke="rgba(255,255,255,0.1)" strokeWidth="2" />
//       <path d="M10 2 A8 8 0 0 1 18 10" stroke="#00ff87" strokeWidth="2" strokeLinecap="round" />
//     </svg>
//   );
// }

// export function StatCard({ label, value, sub, color = '#00ff87', delay = 0 }) {
//   return (
//     <div
//       className="rounded-xl border border-white/5 bg-[#0d0d1a] p-5 flex flex-col gap-1 animate-fade-up"
//       style={{ animationDelay: `${delay}ms` }}
//     >
//       <span className="p-eyebrow">{label}</span>
//       <span className="font-display text-2xl" style={{ color }}>{value}</span>
//       {sub && <span className="text-xs font-mono text-white/30">{sub}</span>}
//     </div>
//   );
// }

// export function ModelTag({ model }) {
//   const cfg = {
//     garch:      { label: 'GARCH',       color: 'ember' },
//     arima_garch: { label: 'ARIMA-GARCH', color: 'acid' },
//     lstm_gnn:   { label: 'LSTM-GNN',    color: 'blue' },
//   };
//   const c = cfg[model] || { label: model, color: 'muted' };
//   return <Badge label={c.label} color={c.color} />;
// }

// export function SectionTitle({ children, sub }) {
//   return (
//     <div className="mb-6">
//       <h2 className="font-display text-2xl text-white/90">{children}</h2>
//       {sub && <p className="p-eyebrow mt-1">{sub}</p>}
//     </div>
//   );
// }

// export function EmptyState({ message = 'No data available yet' }) {
//   return (
//     <div className="flex flex-col items-center justify-center py-20 text-center">
//       <div className="text-5xl mb-4 opacity-20 font-mono">◌</div>
//       <p className="p-eyebrow">{message}</p>
//     </div>
//   );
// }

// export const MODEL_COLORS = {
//   garch:       '#ff6b35',
//   arima_garch: '#00ff87',
//   lstm_gnn:    '#4da6ff',
//   actual:      'rgba(255,255,255,0.5)',
//   price:       '#9999cf',
// };




// Clyde-faithful UI primitives
// Black bg · DM Serif Display · purple orb glow · #FFF100 yellow · book weight

export const YELLOW  = '#FFF100';
export const PURPLE  = '#b347ea';
export const MAGENTA = '#d946c8';

export const MODEL_COLORS = {
  garch:       '#ff6b35',
  arima_garch: '#FFF100',
  lstm_gnn:    '#b347ea',
  actual:      'rgba(245,245,250,0.4)',
};

// ── Stat card — dark surface with yellow value ─────────────────────────
export function StatCard({ label, value, sub, color = YELLOW, delay = 0 }) {
  return (
    <div
      className="card p-6 flex flex-col gap-2 anim-fade-up"
      style={{ animationDelay: `${delay}ms` }}
    >
      <span className="eyebrow">{label}</span>
      <span className="display-md" style={{ color }}>{value}</span>
      {sub && <span className="text-xs font-mono" style={{ color: 'var(--faint)' }}>{sub}</span>}
    </div>
  );
}

// ── Badge ─────────────────────────────────────────────────────────────
export function Badge({ label, color = 'yellow' }) {
  const map = {
    yellow:  { bg: 'rgba(255,241,0,0.1)',    text: '#FFF100',  border: 'rgba(255,241,0,0.2)'   },
    ember:   { bg: 'rgba(255,107,53,0.1)',   text: '#ff6b35',  border: 'rgba(255,107,53,0.2)'  },
    purple:  { bg: 'rgba(179,71,234,0.1)',   text: '#c970f5',  border: 'rgba(179,71,234,0.2)'  },
    muted:   { bg: 'rgba(255,255,255,0.05)', text: 'var(--faint)', border: 'var(--border)'     },
  };
  const c = map[color] || map.muted;
  return (
    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[0.6rem] font-mono font-medium uppercase tracking-widest"
      style={{ background: c.bg, color: c.text, border: `1px solid ${c.border}` }}>
      {label}
    </span>
  );
}

// ── ModelTag ──────────────────────────────────────────────────────────
export function ModelTag({ model }) {
  const map = {
    garch:       { label: 'GARCH',       color: 'ember'  },
    arima_garch: { label: 'ARIMA-GARCH', color: 'yellow' },
    lstm_gnn:    { label: 'LSTM-GNN',    color: 'purple' },
  };
  const m = map[model] || { label: model, color: 'muted' };
  return <Badge label={m.label} color={m.color} />;
}

// ── Spinner ───────────────────────────────────────────────────────────
export function Spinner({ size = 22 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 22 22" className="animate-spin" fill="none">
      <circle cx="11" cy="11" r="9" stroke="rgba(255,255,255,0.07)" strokeWidth="2"/>
      <path d="M11 2 A9 9 0 0 1 20 11" stroke={YELLOW} strokeWidth="2" strokeLinecap="round"/>
    </svg>
  );
}

// ── Empty state ───────────────────────────────────────────────────────
export function EmptyState({ message = 'No data yet' }) {
  return (
    <div className="flex flex-col items-center justify-center py-24 gap-5">
      <div style={{
        width: 48, height: 48, borderRadius: '50%',
        border: `1px solid ${PURPLE}33`,
        background: `radial-gradient(ellipse at center, ${PURPLE}18 0%, transparent 70%)`,
      }} />
      <span className="eyebrow" style={{ letterSpacing: '0.15em' }}>{message}</span>
    </div>
  );
}

// ── Section heading — Clyde editorial style ───────────────────────────
export function SectionHeading({ eyebrow, title, sub }) {
  return (
    <div className="mb-8">
      {eyebrow && <p className="eyebrow mb-3">{eyebrow}</p>}
      <h2 className="display-lg" style={{ color: 'var(--text)' }}>{title}</h2>
      {sub && <p className="book text-sm mt-2">{sub}</p>}
    </div>
  );
}

// ── Pipeline status banner ─────────────────────────────────────────────
export function StatusBanner({ message, type = 'ok' }) {
  const colors = {
    ok:  { bg: 'rgba(255,241,0,0.05)',  border: 'rgba(255,241,0,0.15)',  text: 'rgba(255,241,0,0.8)' },
    err: { bg: 'rgba(255,107,53,0.05)', border: 'rgba(255,107,53,0.15)', text: 'rgba(255,107,53,0.8)' },
    dim: { bg: 'rgba(255,255,255,0.03)', border: 'var(--border)',         text: 'var(--faint)' },
  };
  const c = colors[type];
  return (
    <div className="flex items-center gap-3 px-5 py-3 rounded-2xl text-xs font-mono anim-fade-up"
      style={{ background: c.bg, border: `1px solid ${c.border}`, color: c.text }}>
      <span style={{ width: 6, height: 6, borderRadius: '50%', background: c.text, flexShrink: 0 }} />
      {message}
    </div>
  );
}