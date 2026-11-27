import { createContext, useContext } from 'react';

export const AppContext = createContext(null);

/** { stocks, ticker, setTicker, stock, quotes, theme, toggleTheme, palette } */
export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside <AppProvider>');
  return ctx;
}
