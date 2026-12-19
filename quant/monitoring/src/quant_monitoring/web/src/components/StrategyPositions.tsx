import { useCallback } from 'react'
import { fetchStrategyPositions } from '../api'
import { usePolling } from '../hooks/usePolling'

export function StrategyPositions({ strategyId }: { strategyId: string }) {
  const fetcher = useCallback(() => fetchStrategyPositions(strategyId), [strategyId])
  const { data, loading, error } = usePolling(fetcher)

  return (
    <div>
      <h3 className="mb-1 text-xs font-semibold uppercase text-gray-500">Positions</h3>
      {loading && data === null && <p className="text-sm text-gray-500">Loading…</p>}
      {error && <p className="text-sm text-red-600">Failed to load positions: {error}</p>}
      {data !== null && data.length === 0 && (
        <p className="text-sm text-gray-500">No open positions.</p>
      )}
      {data !== null && data.length > 0 && (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-gray-500">
              <th className="pr-4">Instrument</th>
              <th className="pr-4">Net qty</th>
              <th className="pr-4">Avg price</th>
              <th className="pr-4">Updated</th>
            </tr>
          </thead>
          <tbody>
            {data.map((position) => (
              <tr key={position.instrument_id}>
                <td className="pr-4 font-mono">{position.instrument_id}</td>
                <td className="pr-4">{position.net_qty}</td>
                <td className="pr-4">{position.avg_price}</td>
                <td className="pr-4">{position.updated_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
