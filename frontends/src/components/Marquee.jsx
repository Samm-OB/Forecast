import { useApp } from '../context/appContext';
import { formatPrice, formatPct } from '../theme';

/**
 * Leon-style scrolling strip of every stock's last close and day change.
 * Content is rendered twice so the -50% loop is seamless; the copy is
 * hidden from screen readers.
 */
export default function Marquee() {
  const { stocks, quotes, setTicker } = useApp();
  if (!stocks.length) return null;

  const items = stocks.map(s => {
    const q = quotes[s.ticker];
    const up = q?.change == null ? null : q.change >= 0;
    return (
      <button key={s.ticker} type="button" onClick={() => setTicker(s.ticker)}
        className="flex items-baseline gap-3 px-8 py-4 hover:opacity-70">
        <span className="font-display text-3xl uppercase leading-none sm:text-4xl">{s.ticker.replace('.LA', '')}</span>
        <span className="mono text-sm">{formatPrice(q?.last, s.exchange)}</span>
        <span className={`mono text-sm ${up == null ? 'text-ink/40' : up ? 'text-gain' : 'text-accent'}`}>
          {formatPct(q?.change)}
        </span>
        <span aria-hidden className="pl-6 text-ink/30">✦</span>
      </button>
    );
  });

  return (
    <div className="marquee" style={{ '--marquee-duration': `${Math.max(25, stocks.length * 5)}s` }}>
      <div className="marquee-track">
        <div className="flex">{items}</div>
        <div className="flex" aria-hidden inert>{items}</div>
      </div>
    </div>
  );
}
