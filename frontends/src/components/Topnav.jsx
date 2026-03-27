import { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';

export default function TopNav() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  const pages = [
    { to: '/',          label: 'Dashboard' },
    { to: '/forecasts', label: 'Forecasts' },
    { to: '/compare',   label: 'Compare'   },
    { to: '/metrics',   label: 'Metrics'   },
  ];

  return (
    <>
      <header style={{
        position: 'fixed', top: 0, left: 0, right: 0, zIndex: 100,
        background: 'rgba(10,10,15,0.85)',
        backdropFilter: 'blur(18px)',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
        height: 58,
        display: 'flex', alignItems: 'center',
      }}>
        <div style={{
          maxWidth: 1280, width: '100%', margin: '0 auto',
          padding: '0 32px',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        }}>

          {/* Left nav */}
          <nav style={{ display: 'flex', gap: 6 }}>
            {pages.map(p => (
              <NavLink
                key={p.to}
                to={p.to}
                end={p.to === '/'}
                className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
                style={{ padding: '6px 12px', borderRadius: 8 }}
              >
                {p.label}
              </NavLink>
            ))}
          </nav>

          {/* Centre wordmark — Clyde style */}
          <div
            style={{
              position: 'absolute', left: '50%', transform: 'translateX(-50%)',
              display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer',
            }}
            onClick={() => navigate('/')}
          >
            {/* Logo: three stacked rotated squares like Clyde's diamond geometry */}
            <div style={{ position: 'relative', width: 22, height: 22 }}>
              <div style={{
                position: 'absolute', width: 11, height: 11,
                background: '#FFF100', borderRadius: 2,
                transform: 'rotate(45deg)', top: 0, left: 0, opacity: 0.9,
              }} />
              <div style={{
                position: 'absolute', width: 11, height: 11,
                background: '#FFF100', borderRadius: 2,
                transform: 'rotate(45deg)', top: 5, left: 5, opacity: 0.45,
              }} />
            </div>
            <span style={{
              fontFamily: "'DM Serif Display', serif",
              fontSize: '1.15rem',
              letterSpacing: '-0.02em',
              color: 'var(--text)',
            }}>
              FinForecast
            </span>
            <span style={{
              fontFamily: "'DM Sans', sans-serif",
              fontSize: '0.7rem',
              color: 'var(--faint)',
              fontWeight: 400,
              marginLeft: 2,
            }}>
              by Samuel.O
            </span>
          </div>

          {/* Right: Login + Settings pill */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <NavLink to="/settings" className="nav-link" style={{ padding: '6px 12px' }}>
              Settings
            </NavLink>
            <button
              className="btn-demo"
              style={{ padding: '8px 20px', fontSize: '0.8rem' }}
              onClick={() => fetch('/api/pipeline/run').catch(() => {})}
            >
              Run Pipeline
            </button>
          </div>
        </div>
      </header>
      {/* Spacer */}
      <div style={{ height: 58 }} />
    </>
  );
}