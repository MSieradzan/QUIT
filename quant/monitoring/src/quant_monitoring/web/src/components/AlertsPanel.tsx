import { useCallback } from 'react'
import { fetchRiskEvents } from '../api'
import { usePolling } from '../hooks/usePolling'

// "Alerts" reads WP16's GET /risk/events - the only queryable alert/event data the
// read-only API exposes (design.md §3.7); risk_events includes both automatic halts
// (e.g. drawdown breach) and manual ones from `quant-control halt` (design.md §3.8).
export function AlertsPanel() {
  const fetcher = useCallback(() => fetchRiskEvents(), [])
  const { data, loading, error } = usePolling(fetcher)

  if (loading && data === null) {
    return <p className="text-sm text-gray-500">Loading alerts…</p>
  }
  if (error) {
    return <p className="text-sm text-red-600">Failed to load alerts: {error}</p>
  }
  const events = data ?? []
  if (events.length === 0) {
    return <p className="text-sm text-gray-500">No risk events recorded.</p>
  }

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-gray-200 text-left text-gray-500">
          <th className="py-2 pr-4">Scope</th>
          <th className="py-2 pr-4">Reason</th>
          <th className="py-2 pr-4">Action</th>
          <th className="py-2 pr-4">Triggered</th>
          <th className="py-2 pr-4">Status</th>
        </tr>
      </thead>
      <tbody>
        {events.map((event) => (
          <tr
            key={event.id}
            className={`border-b border-gray-100 ${event.cleared_at === null ? 'bg-amber-50' : ''}`}
          >
            <td className="py-2 pr-4">{event.scope}</td>
            <td className="py-2 pr-4">{event.reason}</td>
            <td className="py-2 pr-4">{event.action}</td>
            <td className="py-2 pr-4">{event.triggered_at}</td>
            <td className="py-2 pr-4">
              {event.cleared_at === null ? (
                <span className="font-semibold text-amber-700">OPEN</span>
              ) : (
                <span className="text-gray-500">cleared {event.cleared_at}</span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
