import { useCallback } from 'react'
import { fetchPositions } from '../api'
import { usePolling } from '../hooks/usePolling'

export function PositionsTable() {
  const fetcher = useCallback(() => fetchPositions(), [])
  const { data, loading, error } = usePolling(fetcher)

  if (loading && data === null) {
    return <p className="text-sm text-gray-500">Loading positions…</p>
  }
  if (error) {
    return <p className="text-sm text-red-600">Failed to load positions: {error}</p>
  }
  const rows = data ?? []
  if (rows.length === 0) {
    return <p className="text-sm text-gray-500">No positions on either side.</p>
  }

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-gray-200 text-left text-gray-500">
          <th className="py-2 pr-4">Instrument</th>
          <th className="py-2 pr-4">Strategy positions</th>
          <th className="py-2 pr-4">Broker net qty</th>
          <th className="py-2 pr-4">Broker as of</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.instrument_id} className="border-b border-gray-100 align-top">
            <td className="py-2 pr-4 font-mono">{row.instrument_id}</td>
            <td className="py-2 pr-4">
              {row.strategy_positions.length === 0 ? (
                <span className="text-gray-400">none</span>
              ) : (
                <ul>
                  {row.strategy_positions.map((position) => (
                    <li key={position.strategy_id}>
                      {position.strategy_id}: {position.net_qty} @ {position.avg_price}
                    </li>
                  ))}
                </ul>
              )}
            </td>
            <td className="py-2 pr-4">{row.broker_position?.net_qty ?? '—'}</td>
            <td className="py-2 pr-4">{row.broker_position?.as_of ?? '—'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
