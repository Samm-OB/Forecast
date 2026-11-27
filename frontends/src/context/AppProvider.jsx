import { useEffect, useMemo, useState } from 'react';
import { AppContext } from './appContext';
import { fetchStocks, fetchPrices } from '../services/Api';
import { PALETTES } from '../theme';
import { runSymbiote } from '../effects/symbiote';

function readStored(key, fallback) {
  try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; }
}
function writeStored(key, value) {
  try { localStorage.setItem(key, value); } catch { /* storage unavailable */ }
}

/** Last two closes per ticker -> { last, change% }. Failures are skipped. */
function loadQuotes(tickers) {
  return Promise.all(tickers.map(t =>
    fetchPrices(t, 2)
      .then(rows => {
        const last = rows.length ? parseFloat(rows.at(-1).close) : null;
        const prev = rows.length > 1 ? parseFloat(rows.at(-2).close) : null;
        return [t, { last, change: last != null && prev ? (last - prev) / prev * 100 : null }];
      })
      .catch(() => [t, null]),
  )).then(Object.fromEntries);
}

export default function AppProvider({ children }) {
  const [stocks, setStocks] = useState([]);
  const [quotes, setQuotes] = useState({});
  const [chosen, setChosen] = useState(() => readStored('ff-ticker', 'AAPL'));
  const [theme, setTheme] = useState(() =>
    document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light');

  useEffect(() => {
    let cancelled = false;
    fetchStocks()
      .then(list => {
        if (cancelled) return;
        setStocks(list);
        return loadQuotes(list.map(s => s.ticker)).then(q => { if (!cancelled) setQuotes(q); });
      })
      .catch(err => console.error('Could not load stocks', err));
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    writeStored('ff-theme', theme);
  }, [theme]);

  // Fall back to the first listed stock if the saved ticker no longer exists.
  const ticker = stocks.length && !stocks.some(s => s.ticker === chosen) ? stocks[0].ticker : chosen;

  /**
   * Switch theme. Pass the clicked element to run the symbiote transition
   * from it; without one (or without WebGL2 / with reduced motion) it's instant.
   * `theme-swapping` disables CSS colour transitions from the swap until the
   * goo has retracted, so the revealed page is already in its final colours.
   */
  async function setThemeAnimated(target, originEl) {
    if (target === theme) return;
    const root = document.documentElement;
    const apply = () => {
      root.classList.add('theme-swapping');
      root.setAttribute('data-theme', target); // synchronous: page is ready under the goo
      setTheme(target);
    };
    const rect = originEl?.getBoundingClientRect();
    const ran = rect ? await runSymbiote({
      x: rect.left + rect.width / 2,
      y: rect.top + rect.height / 2,
      body: PALETTES[target].paper,
      edge: PALETTES[target].ink,
    }, apply) : false;
    if (!ran) apply();
    requestAnimationFrame(() => root.classList.remove('theme-swapping'));
  }

  const value = useMemo(() => ({
    stocks,
    quotes,
    ticker,
    stock: stocks.find(s => s.ticker === ticker),
    setTicker: t => { setChosen(t); writeStored('ff-ticker', t); },
    theme,
    setThemeAnimated,
    toggleTheme: originEl => setThemeAnimated(theme === 'dark' ? 'light' : 'dark', originEl),
    palette: PALETTES[theme],
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [stocks, quotes, ticker, theme]);

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
