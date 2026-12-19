import { useCallback, useState } from 'react'
import { fetchOrders } from '../api'
import { usePolling } from '../hooks/usePolling'

export function OrdersTable() {
  const [strategyId, setStrategyId] = useState('')
  const [status, setStatus] = useState('')

  const fetcher = useCallback(
    () => fetchOrders({ strategyId: strategyId || undefined, status: status || undefined }),
    [strategyId, status],
  )
  const { data, loading, error } = usePolling(fetcher)

  return (
    <div>
      <div className="mb-2 flex gap-2 text-sm">
        <input
          className="border border-gray-300 px-2 py-1"
          placeholder="Filter by strategy id"
          value={strategyId}
          onChange={(e) => setStrategyId(e.target.value)}
        />
        <input
          className="border border-gray-300 px-2 py-1"
          placeholder="Filter by status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        />
      </div>
      {loading && data === null && <p className="text-sm text-gray-500">Loading orders…</p>}
      {error && <p className="text-sm text-red-600">Failed to load orders: {error}</p>}
      {data !== null && data.length === 0 && (
        <p className="text-sm text-gray-500">No orders match.</p>
      )}
      {data !== null && data.length > 0 && (
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-200 text-left text-gray-500">
              <th className="py-2 pr-4">Order</th>
              <th className="py-2 pr-4">Strategy</th>
              <th className="py-2 pr-4">Instrument</th>
              <th className="py-2 pr-4">Side</th>
              <th className="py-2 pr-4">Qty</th>
              <th className="py-2 pr-4">Status</th>
              <th className="py-2 pr-4">Fills</th>
            </tr>
          </thead>
          <tbody>
            {data.map((order) => (
              <tr key={order.order_id} className="border-b border-gray-100 align-top">
                <td className="py-2 pr-4 font-mono">{order.order_id}</td>
                <td className="py-2 pr-4 font-mono">{order.strategy_id}</td>
                <td className="py-2 pr-4 font-mono">{order.instrument_id}</td>
                <td className="py-2 pr-4">{order.side}</td>
                <td className="py-2 pr-4">{order.requested_qty}</td>
                <td className="py-2 pr-4">{order.status}</td>
                <td className="py-2 pr-4">
                  {order.fills.length === 0 ? (
                    <span className="text-gray-400">none</span>
                  ) : (
                    <ul>
                      {order.fills.map((fill) => (
                        <li key={fill.fill_id}>
                          {fill.qty} @ {fill.price} ({fill.fill_time})
                        </li>
                      ))}
                    </ul>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
