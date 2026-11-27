import { useApp } from '../context/appContext';
import { formatPrice, pad2 } from '../theme';
import { Delta } from './UI';

/** Steven-style numbered index: "01. AAPL — Apple Inc. ........ ▲ +1.20%" */
export default function StockIndex() {
  const { stocks, quotes, ticker, setTicker } = useApp();
  if (!stocks.length) return null;

  return (
    <ol className="m-0 list-none p-0">
      {stocks.map((s, i) => {
        const q = quotes[s.ticker];
        const active = s.ticker === ticker;
        return (
          <li key={s.ticker}>
            <button type="button" onClick={() => { setTicker(s.ticker); window.scrollTo({ top: 0, behavior: 'smooth' }); }}
              aria-current={active ? 'true' : undefined}
              className={`group grid w-full grid-cols-[2.5rem_1fr_auto] items-baseline gap-3 border-b border-ink/15 py-4 text-left sm:grid-cols-[3rem_9rem_1fr_8rem_7rem]
                ${active ? 'text-ink' : 'text-ink/75 hover:text-ink'}`}>
              <span className="mono text-xs text-ink/50">{pad2(i + 1)}.</span>
              <span className={`font-display text-2xl uppercase leading-none ${active ? 'underline decoration-2 underline-offset-4' : ''}`}>
                {s.ticker.replace('.LA', '')}
              </span>
              <span className="hidden truncate text-sm sm:block">
                <span className="link-u group-hover:[background-size:100%_1px]">{s.name}</span>
                <span className="ml-2 text-xs text-ink/45">{s.exchange}</span>
              </span>
              <span className="mono hidden text-right text-sm sm:block">{formatPrice(q?.last, s.exchange)}</span>
              <Delta value={q?.change} className="text-right text-sm" />
            </button>
          </li>
        );
      })}
    </ol>
  );
}
