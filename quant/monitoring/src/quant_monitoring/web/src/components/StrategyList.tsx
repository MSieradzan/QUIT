import { useCallback, useState } from 'react'
import { fetchStrategies } from '../api'
import { usePolling } from '../hooks/usePolling'
import type { StrategyOut } from '../types'
import { StrategyMetrics } from './StrategyMetrics'
import { StrategyPositions } from './StrategyPositions'

export function StrategyList() {
  const fetcher = useCallback(() => fetchStrategies(), [])
  const { data, loading, error } = usePolling(fetcher)
  const [expandedId, setExpandedId] = useState<string | null>(null)

  if (loading && data === null) {
    return <p className="text-sm text-gray-500">Loading strategies…</p>
  }
  if (error) {
    return <p className="text-sm text-red-600">Failed to load strategies: {error}</p>
  }
  const strategies = data ?? []
  if (strategies.length === 0) {
    return <p className="text-sm text-gray-500">No strategies registered.</p>
  }

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-gray-200 text-left text-gray-500">
          <th className="py-2 pr-4">ID</th>
          <th className="py-2 pr-4">Version</th>
          <th className="py-2 pr-4">Stage</th>
          <th className="py-2 pr-4">Enabled</th>
        </tr>
      </thead>
      <tbody>
        {strategies.map((strategy: StrategyOut) => (
          <StrategyRow
            key={strategy.id}
            strategy={strategy}
            expanded={expandedId === strategy.id}
            onToggle={() =>
              setExpandedId((current) => (current === strategy.id ? null : strategy.id))
            }
          />
        ))}
      </tbody>
    </table>
  )
}

function StrategyRow({
  strategy,
  expanded,
  onToggle,
}: {
  strategy: StrategyOut
  expanded: boolean
  onToggle: () => void
}) {
  return (
    <>
      <tr className="border-b border-gray-100">
        <td className="py-2 pr-4 font-mono">
          <button type="button" className="text-blue-700 underline" onClick={onToggle}>
            {strategy.id}
          </button>
        </td>
        <td className="py-2 pr-4">{strategy.version}</td>
        <td className="py-2 pr-4">{strategy.stage}</td>
        <td className="py-2 pr-4">{strategy.enabled ? 'yes' : 'no'}</td>
      </tr>
      {expanded && (
        <tr>
          <td colSpan={4} className="bg-gray-50 p-4">
            <div className="flex flex-col gap-4">
              <StrategyMetrics strategyId={strategy.id} />
              <StrategyPositions strategyId={strategy.id} />
            </div>
          </td>
        </tr>
      )}
    </>
  )
}
