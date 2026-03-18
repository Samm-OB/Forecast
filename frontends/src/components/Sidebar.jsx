// // Sidebar.jsx
// import { NavLink } from 'react-router-dom';

// const links = [
//   { to: '/',          icon: '◈', label: 'Dashboard' },
//   { to: '/forecasts', icon: '⟁', label: 'Forecasts' },
//   { to: '/compare',   icon: '⊞', label: 'Compare' },
//   { to: '/metrics',   icon: '▦', label: 'Metrics' },
//   { to: '/settings',  icon: '⚙', label: 'Settings' },
// ];

// export default function Sidebar() {
//   return (
//     <aside className="fixed left-0 top-0 h-full w-[72px] bg-[#07070f] border-r border-white/[0.06] flex flex-col items-center py-8 z-50">
//       {/* Logo – inspired by Clyde’s inline SVG logo */}
//       <div className="mb-10 flex flex-col items-center">
//         <div className="w-10 h-10 rounded-xl bg-[#00ff87]/10 border border-[#00ff87]/20 flex items-center justify-center">
//           <span className="text-[#00ff87] text-xl font-display">F</span>
//         </div>
//       </div>

//       <nav className="flex flex-col gap-2 flex-1">
//         {links.map(({ to, icon, label }) => (
//           <NavLink
//             key={to}
//             to={to}
//             end={to === '/'}
//             className={({ isActive }) =>
//               `group relative w-12 h-12 flex items-center justify-center rounded-xl transition-all duration-200
//               ${isActive
//                 ? 'bg-[#00ff87]/10 text-[#00ff87]'
//                 : 'text-white/20 hover:text-white/60 hover:bg-white/5'}`
//             }
//           >
//             {({ isActive }) => (
//               <>
//                 <span className={`text-lg transition-all ${isActive ? 'scale-110' : 'group-hover:scale-105'}`}>
//                   {icon}
//                 </span>
//                 {/* Clyde‑like tooltip */}
//                 <span className="absolute left-14 px-3 py-1.5 bg-[#141424] border border-white/10 rounded-lg text-xs font-mono text-white/80 whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-50">
//                   {label}
//                 </span>
//                 {isActive && (
//                   <span className="absolute right-0 w-0.5 h-6 bg-[#00ff87] rounded-full" />
//                 )}
//               </>
//             )}
//           </NavLink>
//         ))}
//       </nav>

//       {/* Status indicator – mimics Clyde’s “API Online” dot */}
//       <div className="mt-auto">
//         <div className="w-2 h-2 rounded-full bg-[#00ff87] animate-pulse-slow" title="API Online" />
//       </div>
//     </aside>
//   );
// }



// import { NavLink } from 'react-router-dom';

// const links = [
//   { to: '/',          icon: '◈', label: 'Dashboard' },
//   { to: '/forecasts', icon: '⟁', label: 'Forecasts' },
//   { to: '/compare',   icon: '⊞', label: 'Compare' },
//   { to: '/metrics',   icon: '▦', label: 'Metrics' },
//   { to: '/settings',  icon: '⚙', label: 'Settings' },
// ];

// export default function Sidebar() {
//   return (
//     <aside className="fixed left-0 top-0 h-full w-[72px] bg-[#07070f] border-r border-white/[0.06] flex flex-col items-center py-8 z-50">
//       {/* Logo */}
//       <div className="mb-10 flex flex-col items-center">
//         <div className="w-10 h-10 rounded-xl bg-[#00ff87]/10 border border-[#00ff87]/20 flex items-center justify-center">
//           <span className="text-[#00ff87] text-xl font-display">F</span>
//         </div>
//       </div>

//       <nav className="flex flex-col gap-2 flex-1">
//         {links.map(({ to, icon, label }) => (
//           <NavLink
//             key={to}
//             to={to}
//             end={to === '/'}
//             className={({ isActive }) =>
//               `group relative w-12 h-12 flex items-center justify-center rounded-xl transition-all duration-200
//               ${isActive
//                 ? 'bg-[#00ff87]/10 text-[#00ff87]'
//                 : 'text-white/20 hover:text-white/60 hover:bg-white/5'}`
//             }
//           >
//             {({ isActive }) => (
//               <>
//                 <span className={`text-lg transition-all ${isActive ? 'scale-110' : 'group-hover:scale-105'}`}>
//                   {icon}
//                 </span>
//                 {/* Tooltip */}
//                 <span className="absolute left-14 px-3 py-1.5 bg-[#141424] border border-white/10 rounded-lg text-xs font-mono text-white/80 whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-50">
//                   {label}
//                 </span>
//                 {isActive && (
//                   <span className="absolute right-0 w-0.5 h-6 bg-[#00ff87] rounded-full" />
//                 )}
//               </>
//             )}
//           </NavLink>
//         ))}
//       </nav>

//       {/* Bottom indicator */}
//       <div className="mt-auto">
//         <div className="w-2 h-2 rounded-full bg-[#00ff87] animate-pulse-slow" title="API Online" />
//       </div>
//     </aside>
//   );
// }



import { NavLink } from 'react-router-dom';
import { Diamond } from './UI';

const links = [
  { to: '/',          icon: '◈', label: 'Dashboard' },
  { to: '/forecasts', icon: '⟁', label: 'Forecasts' },
  { to: '/compare',   icon: '⊞', label: 'Compare'   },
  { to: '/metrics',   icon: '▦', label: 'Metrics'   },
  { to: '/settings',  icon: '⚙', label: 'Settings'  },
];

export default function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 h-full w-[72px] bg-[#08080e] border-r border-white/[0.05] flex flex-col items-center py-7 z-50">

      {/* Logo — Clyde-style diamond stack */}
      <div className="mb-9 flex flex-col items-center">
        <div className="w-10 h-10 flex items-center justify-center relative">
          {/* Three overlapping diamonds like Clyde's logo geometry */}
          <div className="absolute w-4 h-4 bg-[#FFF100] opacity-90 rounded-sm" style={{ transform: 'rotate(45deg) translate(-3px,-3px)' }} />
          <div className="absolute w-4 h-4 bg-[#FFF100] opacity-50 rounded-sm" style={{ transform: 'rotate(45deg) translate(3px,3px)' }} />
          <span className="relative z-10 font-display text-[#08080e] text-sm font-bold leading-none" style={{ textShadow: 'none' }}>F</span>
        </div>
      </div>

      {/* Nav items */}
      <nav className="flex flex-col gap-1.5 flex-1 w-full px-2">
        {links.map(({ to, icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) => `
              group relative flex items-center justify-center w-full h-11
              rounded-lg transition-all duration-200
              ${isActive
                ? 'bg-[#FFF100]/10 text-[#FFF100]'
                : 'text-white/20 hover:text-white/55 hover:bg-white/[0.04]'}
            `}
          >
            {({ isActive }) => (
              <>
                <span className={`text-base transition-transform duration-200 ${isActive ? 'scale-110' : 'group-hover:scale-105'}`}>
                  {icon}
                </span>

                {/* Active indicator — Clyde right-edge accent line */}
                {isActive && (
                  <span className="absolute right-0 w-[2px] h-5 bg-[#FFF100] rounded-full opacity-80" />
                )}

                {/* Tooltip */}
                <div className="absolute left-[calc(100%+8px)] px-3 py-1.5 bg-[#141422] border border-white/[0.08] rounded-lg shadow-xl opacity-0 group-hover:opacity-100 pointer-events-none transition-all duration-150 z-50 flex items-center gap-2 whitespace-nowrap">
                  <Diamond size={5} opacity={0.5} />
                  <span className="text-[0.68rem] font-mono text-white/70 tracking-wide">{label}</span>
                </div>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Bottom status dot */}
      <div className="mt-auto mb-1">
        <div
          className="w-2 h-2 bg-[#FFF100] animate-pulse-slow rounded-full"
          title="System Online"
        />
      </div>
    </aside>
  );
}