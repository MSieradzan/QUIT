import { useCallback } from 'react'
import { fetchStrategyMetrics } from '../api'
import { usePolling } from '../hooks/usePolling'

export function StrategyMetrics({ strategyId }: { strategyId: string }) {
  const fetcher = useCallback(() => fetchStrategyMetrics(strategyId), [strategyId])
  const { data, loading, error } = usePolling(fetcher)

  return (
    <div>
      <h3 className="mb-1 text-xs font-semibold uppercase text-gray-500">P&amp;L / metrics</h3>
      {loading && <p className="text-sm text-gray-500">Loading…</p>}
      {!loading && error && (
        <p className="text-sm text-red-600">Failed to load metrics: {error}</p>
      )}
      {!loading && !error && data === null && (
        <p className="text-sm text-gray-500">No live evaluation computed yet.</p>
      )}
      {!loading && !error && data && (
        <dl className="grid grid-cols-5 gap-4 text-sm">
          <Metric label="PnL" value={data.pnl} />
          <Metric label="Sharpe" value={data.sharpe} />
          <Metric label="Sortino" value={data.sortino} />
          <Metric label="Max drawdown" value={data.max_drawdown} />
          <Metric label="Win rate" value={data.win_rate} />
        </dl>
      )}
    </div>
  )
}

function Metric({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="text-gray-500">{label}</dt>
      <dd className="font-mono">{value ?? '—'}</dd>
    </div>
  )
}
