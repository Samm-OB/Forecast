import { useState, useEffect, useRef } from 'react';

export default function StockSelector({ stocks, selected, onChange }) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const ref = useRef(null);

  useEffect(() => {
    const handler = (e) => { if (!ref.current?.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const filtered = stocks.filter(s =>
    s.ticker.toLowerCase().includes(search.toLowerCase()) ||
    (s.name || '').toLowerCase().includes(search.toLowerCase())
  );

  const selectedStock = stocks.find(s => s.ticker === selected);

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-3 px-4 py-2.5 bg-[#0d0d1a] border border-white/[0.07] rounded-xl hover:border-white/20 transition-all min-w-[200px] group"
      >
        <span className="flex-1 text-left">
          {selectedStock ? (
            <span className="flex items-center gap-2">
              <ExchangeBadge exchange={selectedStock.exchange} />
              <span className="font-mono text-sm text-white/90">{selectedStock.ticker}</span>
              <span className="text-xs text-white/30 truncate max-w-[100px]">{selectedStock.name}</span>
            </span>
          ) : (
            <span className="text-white/30 text-sm font-mono">Select stock…</span>
          )}
        </span>
        <span className={`text-white/20 text-xs transition-transform duration-200 ${open ? 'rotate-180' : ''}`}>▼</span>
      </button>

      {open && (
        <div className="absolute top-full mt-2 left-0 w-72 bg-[#0d0d1a] border border-white/[0.07] rounded-xl shadow-2xl z-50 overflow-hidden animate-fade-up">
          <div className="p-2 border-b border-white/[0.07]">
            <input
              autoFocus
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search ticker or name…"
              className="w-full bg-transparent text-sm font-mono text-white/70 placeholder-white/20 outline-none px-2 py-1"
            />
          </div>
          <div className="max-h-64 overflow-y-auto py-1">
            {filtered.length === 0 ? (
              <div className="px-4 py-3 text-white/20 text-xs font-mono text-center">No results</div>
            ) : (
              filtered.map(s => (
                <button
                  key={s.ticker}
                  onClick={() => { onChange(s.ticker); setOpen(false); setSearch(''); }}
                  className={`w-full flex items-center gap-3 px-4 py-2.5 hover:bg-white/5 transition-colors text-left
                    ${s.ticker === selected ? 'bg-[#00ff87]/5 text-[#00ff87]' : 'text-white/60'}`}
                >
                  <ExchangeBadge exchange={s.exchange} />
                  <div className="flex-1 min-w-0">
                    <div className="font-mono text-sm">{s.ticker}</div>
                    <div className="text-xs text-white/25 truncate">{s.name}</div>
                  </div>
                  {s.ticker === selected && <span className="text-[#00ff87] text-xs">✓</span>}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function ExchangeBadge({ exchange }) {
  const color = exchange === 'NGX' ? 'text-[#ff6b35] bg-[#ff6b35]/10' : 'text-[#4da6ff] bg-[#4da6ff]/10';
  return (
    <span className={`text-[9px] font-mono px-1.5 py-0.5 rounded font-semibold tracking-wider ${color}`}>
      {exchange || '?'}
    </span>
  );
}