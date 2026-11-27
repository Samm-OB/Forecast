import { useEffect, useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { useApp } from '../context/appContext';
import { PAGES, pad2 } from '../theme';
import ThemeToggle from './ThemeToggle';

/** "03 / 10" counter with arrows that step through the stock universe. */
function TickerCounter() {
  const { stocks, ticker, setTicker } = useApp();
  if (!stocks.length) return null;
  const i = Math.max(0, stocks.findIndex(s => s.ticker === ticker));
  const step = d => setTicker(stocks[(i + d + stocks.length) % stocks.length].ticker);
  return (
    <div className="hidden items-center gap-3 sm:flex">
      <button type="button" onClick={() => step(-1)} className="label hover:text-ink" aria-label="Previous stock">←</button>
      <span className="mono text-xs">
        <span className="font-medium">{ticker}</span>
        <span className="ml-2 text-ink/50">{pad2(i + 1)} / {pad2(stocks.length)}</span>
      </span>
      <button type="button" onClick={() => step(1)} className="label hover:text-ink" aria-label="Next stock">→</button>
    </div>
  );
}

export default function Topnav() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = e => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = ''; };
  }, [open]);

  return (
    <>
      <header className="sticky top-0 z-50 border-b border-ink/15 bg-paper/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1320px] items-center justify-between gap-4 px-4 sm:px-8">
          <Link to="/" className="font-display text-2xl uppercase leading-none tracking-tight text-ink no-underline">
            FinForecast
          </Link>

          <nav className="hidden items-center gap-7 lg:flex" aria-label="Main">
            {PAGES.map(p => (
              <NavLink key={p.to} to={p.to} end={p.to === '/'}
                className={({ isActive }) => `link-u label !text-ink ${isActive ? 'active' : ''}`}>
                {p.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-3 sm:gap-5">
            <TickerCounter />
            <ThemeToggle className="hidden sm:inline-flex" />
            <button type="button" className="pill is-on" onClick={() => setOpen(true)} aria-expanded={open} aria-controls="site-menu">
              Menu <span aria-hidden>≡</span>
            </button>
          </div>
        </div>
      </header>

      <div id="site-menu" className={`menu-overlay ${open ? 'open' : ''}`} aria-hidden={!open} role="dialog" aria-label="Site menu">
        <div className="mx-auto flex h-16 w-full max-w-[1320px] items-center justify-between px-4 sm:px-8">
          <span className="font-display text-2xl uppercase">FinForecast</span>
          <button type="button" className="pill" style={{ borderColor: 'currentColor' }} onClick={() => setOpen(false)} tabIndex={open ? 0 : -1}>
            Close ✕
          </button>
        </div>
        <nav className="mx-auto flex w-full max-w-[1320px] flex-1 flex-col justify-center gap-2 px-4 sm:px-8" aria-label="Menu">
          {PAGES.map((p, i) => (
            <NavLink key={p.to} to={p.to} end={p.to === '/'} onClick={() => setOpen(false)} tabIndex={open ? 0 : -1}
              className={({ isActive }) => `menu-link ${isActive ? 'active' : ''}`}>
              <span className="mono text-sm opacity-60" style={{ fontFamily: 'JetBrains Mono, monospace' }}>{pad2(i + 1)}</span>
              {p.label}
              <span className="hidden text-sm normal-case opacity-60 md:inline" style={{ fontFamily: 'Inter, sans-serif' }}>{p.note}</span>
            </NavLink>
          ))}
        </nav>
        <div className="mx-auto flex w-full max-w-[1320px] flex-wrap items-center justify-between gap-4 px-4 pb-8 text-xs opacity-70 sm:px-8">
          <span>GARCH · ARIMA-GARCH · GNN-Transformer — 15-day forecasts</span>
          <span>Esc to close</span>
        </div>
      </div>
    </>
  );
}
