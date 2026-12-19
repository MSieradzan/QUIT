import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StrategyMetrics } from '../src/components/StrategyMetrics'

function mockFetchOnce(body: unknown, init: { ok?: boolean; status?: number } = {}) {
  const { ok = true, status = 200 } = init
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok,
      status,
      statusText: ok ? 'OK' : 'Error',
      json: () => Promise.resolve(body),
    }),
  )
}

describe('StrategyMetrics', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders a "not computed yet" state on a 404 (no live_evaluation_metrics row)', async () => {
    mockFetchOnce(null, { ok: false, status: 404 })
    render(<StrategyMetrics strategyId="ma-vol-eurusd" />)
    await waitFor(() =>
      expect(screen.getByText(/no live evaluation computed yet/i)).toBeInTheDocument(),
    )
  })

  it('renders seeded metrics', async () => {
    mockFetchOnce({
      id: 'm1',
      strategy_id: 'ma-vol-eurusd',
      computed_at: '2026-12-19T10:00:00Z',
      window_start: '2026-12-19T09:00:00Z',
      window_end: '2026-12-19T10:00:00Z',
      pnl: '42',
      sharpe: '1.5',
      sortino: '1.2',
      max_drawdown: '3',
      win_rate: '0.75',
    })
    render(<StrategyMetrics strategyId="ma-vol-eurusd" />)
    await waitFor(() => expect(screen.getByText('42')).toBeInTheDocument())
    expect(screen.getByText('1.5')).toBeInTheDocument()
    expect(screen.getByText('0.75')).toBeInTheDocument()
  })

  it('renders an error state for a non-404 failure', async () => {
    mockFetchOnce(null, { ok: false, status: 500 })
    render(<StrategyMetrics strategyId="ma-vol-eurusd" />)
    await waitFor(() =>
      expect(screen.getByText(/failed to load metrics/i)).toBeInTheDocument(),
    )
  })
})
