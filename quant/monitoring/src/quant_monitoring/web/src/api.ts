// Typed fetch wrappers for WP16's 6 frozen routes (design.md §3.7) only — no write
// paths, no routes beyond this table. Calls are relative (`/api/...`); the Vite dev
// server proxies `/api` to the FastAPI backend (vite.config.ts), and a production
// deployment is expected to serve the built dashboard behind the same reverse proxy
// path, so quant_monitoring.api's main.py never needs a CORS change for this.

import type {
  InstrumentPositionsOut,
  LiveEvaluationMetricsOut,
  OrderOut,
  PositionOut,
  RiskEventOut,
  StrategyOut,
} from './types'

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`)
  if (!response.ok) {
    throw new Error(`${path} failed: ${response.status} ${response.statusText}`)
  }
  return (await response.json()) as T
}

// `GET /strategies/{id}/metrics` 404s when no live_evaluation_metrics row exists yet
// (routes.py) - that's a legitimate "nothing computed yet" state, not a fetch error.
async function getJsonOr404Null<T>(path: string): Promise<T | null> {
  const response = await fetch(`/api${path}`)
  if (response.status === 404) return null
  if (!response.ok) {
    throw new Error(`${path} failed: ${response.status} ${response.statusText}`)
  }
  return (await response.json()) as T
}

export function fetchStrategies(): Promise<StrategyOut[]> {
  return getJson('/strategies')
}

export function fetchStrategyPositions(strategyId: string): Promise<PositionOut[]> {
  return getJson(`/strategies/${encodeURIComponent(strategyId)}/positions`)
}

export function fetchStrategyMetrics(
  strategyId: string,
): Promise<LiveEvaluationMetricsOut | null> {
  return getJsonOr404Null(`/strategies/${encodeURIComponent(strategyId)}/metrics`)
}

export function fetchPositions(): Promise<InstrumentPositionsOut[]> {
  return getJson('/positions')
}

export function fetchRiskEvents(): Promise<RiskEventOut[]> {
  return getJson('/risk/events')
}

export interface OrdersFilter {
  strategyId?: string
  status?: string
}

export function fetchOrders(filter: OrdersFilter = {}): Promise<OrderOut[]> {
  const params = new URLSearchParams()
  if (filter.strategyId) params.set('strategy_id', filter.strategyId)
  if (filter.status) params.set('status', filter.status)
  const query = params.toString()
  return getJson(`/orders${query ? `?${query}` : ''}`)
}
