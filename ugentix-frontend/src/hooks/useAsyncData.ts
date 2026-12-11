import { useCallback, useEffect, useState } from 'react';

interface AsyncState<T> { data: T | null; error: unknown; loading: boolean }

/** Loads data from a service call. `reload` runs it again. Ignores results of stale calls. */
export function useAsyncData<T>(load: () => Promise<T>, deps: unknown[]) {
  const [state, setState] = useState<AsyncState<T>>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(load, deps);

  useEffect(() => {
    let active = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    run().then(
      (data) => { if (active) setState({ data, error: null, loading: false }); },
      (error) => { if (active) setState({ data: null, error, loading: false }); },
    );
    return () => { active = false; };
  }, [run, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}
