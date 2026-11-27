import { BrowserRouter, Routes, Route, Link, useLocation } from 'react-router-dom';
import { useEffect } from 'react';
import AppProvider from './context/AppProvider';
import Topnav from './components/Topnav';
import { PAGES } from './theme';
import Dashboard from './pages/Dashboard';
import ForecastsPage from './pages/ForecastsPage';
import ComparePage from './pages/ComparePage';
import MetricsPage from './pages/MetricsPage';
import SettingsPage from './pages/SettingsPage';

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}

function Footer() {
  return (
    <footer className="mt-32 border-t-2 border-ink">
      <div className="mx-auto max-w-[1320px] px-4 py-14 sm:px-8">
        <div className="grid gap-10 md:grid-cols-[1fr_auto_auto]">
          <p className="max-w-sm text-sm text-ink/70">
            Forecasts are statistical estimates, not investment advice. Run <span className="mono">python backtest.py</span> to
            check whether a model beats a "no change" guess before trusting it.
          </p>
          <ul className="m-0 list-none p-0">
            {PAGES.map(p => <li key={p.to}><Link to={p.to} className="link-u text-sm">{p.label}</Link></li>)}
          </ul>
          <ul className="m-0 list-none p-0 text-sm text-ink/70">
            <li>GARCH(1,1)</li><li>ARIMA-GARCH</li><li>GNN-Transformer</li>
          </ul>
        </div>
        <p className="display-xl mt-16 select-none leading-none text-ink/10" style={{ fontSize: 'min(13.5rem, 15vw)' }} aria-hidden>FinForecast</p>
      </div>
    </footer>
  );
}

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <ScrollToTop />
        <Topnav />
        <main className="mx-auto max-w-[1320px] px-4 pb-8 pt-10 sm:px-8">
          <Routes>
            <Route path="/"          element={<Dashboard />} />
            <Route path="/forecasts" element={<ForecastsPage />} />
            <Route path="/compare"   element={<ComparePage />} />
            <Route path="/metrics"   element={<MetricsPage />} />
            <Route path="/settings"  element={<SettingsPage />} />
          </Routes>
        </main>
        <Footer />
      </BrowserRouter>
    </AppProvider>
  );
}
