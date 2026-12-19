import { useEffect, useState } from 'react'

export interface PollingState<T> {
  data: T | null
  loading: boolean
  error: string | null
}

const DEFAULT_INTERVAL_MS = 5000

// Fetches immediately, then re-fetches every `intervalMs` on a timer. Callers memoize
// `fetcher` with useCallback (e.g. `useCallback(() => fetchX(id), [id])`) so its identity -
// and therefore this poll's restart-with-fresh-loading-state behavior - only changes when
// a real input (like a selected strategy id) changes, not on every render.
export function usePolling<T>(
  fetcher: () => Promise<T>,
  intervalMs: number = DEFAULT_INTERVAL_MS,
): PollingState<T> {
  const [state, setState] = useState<PollingState<T>>({
    data: null,
    loading: true,
    error: null,
  })

  useEffect(() => {
    let cancelled = false
    // Intentional: reset to a fresh loading state whenever `fetcher`/`intervalMs` change
    // (e.g. a different strategy id selected), not a cascading-render mistake.
    // oxlint-disable-next-line react/set-state-in-effect
    setState({ data: null, loading: true, error: null })

    const run = () => {
      fetcher()
        .then((data) => {
          if (!cancelled) setState({ data, loading: false, error: null })
        })
        .catch((err: unknown) => {
          if (!cancelled) {
            setState((prev) => ({
              data: prev.data,
              loading: false,
              error: err instanceof Error ? err.message : String(err),
            }))
          }
        })
    }

    run()
    const id = setInterval(run, intervalMs)
    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [fetcher, intervalMs])

  return state
}
