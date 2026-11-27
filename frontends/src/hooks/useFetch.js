import { useEffect, useState } from 'react';

/**
 * Load data for `key` with `fetcher(key)`.
 * State is only set from the promise callbacks, and `loading` is derived
 * (the last settled key differs from the requested one), so switching
 * tickers shows a spinner without a synchronous setState inside the effect.
 * Responses for a stale key are ignored.
 */
export default function useFetch(key, fetcher, initial) {
  const [state, setState] = useState({ key: undefined, data: initial, error: null });

  useEffect(() => {
    if (key == null) return undefined;
    let cancelled = false;
    Promise.resolve()
      .then(() => fetcher(key))
      .then(
        data  => { if (!cancelled) setState({ key, data, error: null }); },
        error => { if (!cancelled) setState({ key, data: initial, error }); },
      );
    return () => { cancelled = true; };
    // fetcher/initial are expected to be stable (module-level functions / constants)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const loading = key != null && state.key !== key;
  return { data: loading ? initial : state.data, loading, error: loading ? null : state.error };
}
