// import { BrowserRouter, Routes, Route } from 'react-router-dom';
// // import Sidebar from '../../frontends/src/components/Sidebar';
// import Topnav from '../../frontends/src/components/Topnav';
// import Dashboard from '../../frontends/src/pages/Dashboard';
// // import ForecastsPage from '../../frontends/src/pages/ForecastsPage';
// // import ComparePage from '../../frontends/src/pages/ComparePage';
// // import MetricsPage from '../../frontends/src/pages/MetricsPage';
// // import SettingsPage from '../../frontends/src/pages/SettingsPage';

// export default function App() {
//   return (
//     <BrowserRouter>
//       {/* Full-height shell */}
//       <div className="min-h-screen flex" style={{
//         background: 'var(--bg)',
//         backgroundImage: 'linear-gradient(rgba(255,255,255,0.015) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.015) 1px, transparent 1px)',
//         backgroundSize: '48px 48px',
//       }}>
//         <Topnav />

//         {/* Main content */}
//         <main className="flex-1 ml-[68px] min-h-screen">
//           {/* Top bar */}
//           <div className="sticky top-0 z-40 h-14 border-b border-white/[0.06] bg-[#07070f]/80 backdrop-blur-xl flex items-center px-8 justify-between">
//             <div className="flex items-center gap-2">
//               <span className="text-[10px] font-mono text-white/20 uppercase tracking-[0.2em]">FinForecast</span>
//               <span className="text-white/10 text-xs">·</span>
//               <span className="text-[10px] font-mono text-white/15">v1.0</span>
//             </div>
//             <div className="flex items-center gap-3">
//               <span className="text-[10px] font-mono text-white/15">
//                 GARCH · ARIMA-GARCH · LSTM-GNN
//               </span>
//               <span className="flex items-center gap-1.5 text-[10px] font-mono text-[#00ff87]/50">
//                 <span className="w-1.5 h-1.5 rounded-full bg-[#00ff87] animate-pulse-slow" />
//                 LIVE
//               </span>
//             </div>
//           </div>

//           {/* Page content */}
//           <div className="px-8 py-8 max-w-6xl mx-auto">
//             <Routes>
//               <Route path="/"          element={<Dashboard />} />
//               {/* <Route path="/forecasts" element={<ForecastsPage />} /> */}
//               {/* <Route path="/compare"   element={<ComparePage />} />
//               <Route path="/metrics"   element={<MetricsPage />} />
//               <Route path="/settings"  element={<SettingsPage />} /> */}
//             </Routes>
//           </div>
//         </main>
//       </div>
//     </BrowserRouter>
//   );
// }




import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Topnav from './components/Topnav';
import Dashboard from './pages/Dashboard';
import ForecastsPage from './pages/ForecastsPage';
import ComparePage from './pages/ComparePage';
import MetricsPage from './pages/MetricsPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <BrowserRouter>
      <div style={{ minHeight: '100vh', background: 'var(--black)' }}>
        <Topnav />

        {/* Subtle full-page purple ambient — very faint, like Clyde's dark gradient */}
        <div style={{
          position: 'fixed', top: 0, right: 0,
          width: '50vw', height: '100vh',
          background: `radial-gradient(ellipse 60% 50% at 80% 20%,
            rgba(179,71,234,0.05) 0%,
            transparent 70%)`,
          pointerEvents: 'none',
          zIndex: 0,
        }} />

        <main style={{
          position: 'relative', zIndex: 1,
          maxWidth: 1200,
          margin: '0 auto',
          padding: '48px 48px 96px',
        }}>
          <Routes>
            <Route path="/"          element={<Dashboard />}    />
            <Route path="/forecasts" element={<ForecastsPage />} />
            <Route path="/compare"   element={<ComparePage />}   />
            <Route path="/metrics"   element={<MetricsPage />}   />
            <Route path="/settings"  element={<SettingsPage />}  />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}