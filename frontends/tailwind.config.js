/** @type {import('tailwindcss').Config} */
// Colours are CSS variables holding "R G B" triplets (see src/index.css), so
// utilities like `text-ink/50` or `border-ink/10` follow the active theme.
const rgbVar = name => `rgb(var(${name}) / <alpha-value>)`;

export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        paper:  rgbVar('--paper'),
        panel:  rgbVar('--panel'),
        ink:    rgbVar('--ink'),
        accent: rgbVar('--accent'),
        gain:   rgbVar('--gain'),
      },
      fontFamily: {
        sans:    ['Inter', 'system-ui', 'sans-serif'],
        display: ['Anton', 'Impact', 'sans-serif'],
        mono:    ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
};
