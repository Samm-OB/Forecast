import { useId, useRef } from 'react';
import { useApp } from '../context/appContext';

/**
 * Theme button with a gooey "symbiote" blob icon. On click the blob throws
 * out droplets that stretch away and get pulled back in (an SVG goo filter
 * merges them), and the page transition bursts out of this button.
 * Dark theme = solid blob; light theme = blob with a hollow core.
 */
const DROPS = [0, 72, 144, 216, 288];

export default function ThemeToggle({ className = '' }) {
  const { theme, toggleTheme } = useApp();
  const btn = useRef(null);
  const drops = useRef([]);
  const core = useRef(null);
  const filterId = `goo-${useId().replace(/:/g, '')}`;
  const next = theme === 'dark' ? 'light' : 'dark';

  const wobble = () => {
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    drops.current.forEach((el, i) => {
      if (!el?.animate) return;
      const a = (DROPS[i] + 18) * Math.PI / 180;
      const dx = Math.cos(a) * 8, dy = Math.sin(a) * 8;
      el.animate([
        { transform: 'translate(0,0) scale(1)' },
        { transform: `translate(${dx}px,${dy}px) scale(0.7)`, offset: 0.45 },
        { transform: `translate(${dx * 0.4}px,${dy * 0.4}px) scale(1.1)`, offset: 0.75 },
        { transform: 'translate(0,0) scale(1)' },
      ], { duration: 900, delay: i * 35, easing: 'cubic-bezier(.3,1.4,.5,1)' });
    });
    core.current?.animate?.([
      { transform: 'scale(1)' }, { transform: 'scale(0.7,1.25)', offset: 0.3 },
      { transform: 'scale(1.2,0.85)', offset: 0.6 }, { transform: 'scale(1)' },
    ], { duration: 900, easing: 'ease-in-out' });
  };

  return (
    <button
      ref={btn}
      type="button"
      className={`pill ${className}`}
      aria-label={`Switch to ${next} theme`}
      onClick={() => { wobble(); toggleTheme(btn.current); }}
    >
      <svg width="20" height="20" viewBox="-10 -10 20 20" aria-hidden className="overflow-visible">
        <defs>
          <filter id={filterId} x="-100%" y="-100%" width="300%" height="300%">
            <feGaussianBlur in="SourceGraphic" stdDeviation="1.4" result="blur" />
            <feColorMatrix in="blur" mode="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 20 -8" />
          </filter>
        </defs>
        <g filter={`url(#${filterId})`} fill="currentColor">
          <circle ref={core} r="5.5" style={{ transformOrigin: '0 0', transformBox: 'view-box' }} />
          {DROPS.map((deg, i) => {
            const a = deg * Math.PI / 180;
            return (
              <circle key={deg} ref={el => { drops.current[i] = el; }}
                cx={Math.cos(a) * 3.5} cy={Math.sin(a) * 3.5} r="2.2"
                style={{ transformBox: 'fill-box', transformOrigin: 'center' }} />
            );
          })}
        </g>
        {/* hollow core in light mode (drawn unfiltered, in the paper colour) */}
        <circle r="2.4" fill="rgb(var(--paper))"
          style={{ transition: 'transform .4s', transform: `scale(${theme === 'dark' ? 0 : 1})` }} />
      </svg>
      {theme === 'dark' ? 'Dark' : 'Light'}
    </button>
  );
}
