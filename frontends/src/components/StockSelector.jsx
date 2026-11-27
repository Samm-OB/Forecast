import { useEffect, useRef, useState } from 'react';
import { useApp } from '../context/appContext';
import { pad2 } from '../theme';

/** Compact picker for the shared ticker: a pill that opens a numbered, searchable list. */
export default function StockSelector() {
  const { stocks, ticker, setTicker, stock } = useApp();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const ref = useRef(null);

  useEffect(() => {
    const onDown = e => { if (!ref.current?.contains(e.target)) setOpen(false); };
    const onKey  = e => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey); };
  }, []);

  const q = search.toLowerCase();
  const filtered = stocks.filter(s => s.ticker.toLowerCase().includes(q) || (s.name || '').toLowerCase().includes(q));

  return (
    <div ref={ref} className="relative">
      <button type="button" onClick={() => setOpen(o => !o)} className="pill" aria-haspopup="listbox" aria-expanded={open}>
        <span className="text-ink/50">{stock?.exchange ?? '—'}</span>
        <span className="mono">{ticker}</span>
        <span aria-hidden className={`transition-transform ${open ? 'rotate-180' : ''}`}>↓</span>
      </button>

      {open && (
        <div className="card fade-up absolute right-0 z-40 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden shadow-xl" style={{ animationDuration: '0.25s' }}>
          <input
            autoFocus value={search} onChange={e => setSearch(e.target.value)}
            placeholder="Search ticker or name…"
            className="w-full border-b border-ink/15 bg-transparent px-4 py-3 text-sm text-ink outline-none placeholder:text-ink/40"
          />
          <ul role="listbox" className="m-0 max-h-72 list-none overflow-y-auto p-0">
            {filtered.length === 0 && <li className="px-4 py-4 text-center text-xs text-ink/50">No results</li>}
            {filtered.map(s => (
              <li key={s.ticker} role="option" aria-selected={s.ticker === ticker}>
                <button type="button" onClick={() => { setTicker(s.ticker); setOpen(false); setSearch(''); }}
                  className={`flex w-full items-baseline gap-3 px-4 py-2.5 text-left hover:bg-ink/5 ${s.ticker === ticker ? 'bg-ink/[0.07]' : ''}`}>
                  <span className="mono text-xs text-ink/45">{pad2(stocks.indexOf(s) + 1)}.</span>
                  <span className="mono text-sm font-medium">{s.ticker}</span>
                  <span className="truncate text-xs text-ink/55">{s.name}</span>
                  {s.ticker === ticker && <span className="ml-auto text-xs">●</span>}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
