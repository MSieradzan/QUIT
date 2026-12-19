import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StrategyPositions } from '../src/components/StrategyPositions'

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

describe('StrategyPositions', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders an empty state when there are no open positions', async () => {
    mockFetchOnce([])
    render(<StrategyPositions strategyId="ma-vol-eurusd" />)
    await waitFor(() => expect(screen.getByText(/no open positions/i)).toBeInTheDocument())
  })

  it('renders seeded position rows', async () => {
    mockFetchOnce([
      {
        strategy_id: 'ma-vol-eurusd',
        instrument_id: 'EUR/USD',
        net_qty: '5000',
        avg_price: '1.10000',
        updated_at: '2026-12-19T10:00:00Z',
      },
    ])
    render(<StrategyPositions strategyId="ma-vol-eurusd" />)
    await waitFor(() => expect(screen.getByText('EUR/USD')).toBeInTheDocument())
    expect(screen.getByText('5000')).toBeInTheDocument()
    expect(screen.getByText('1.10000')).toBeInTheDocument()
  })

  it('renders an error state when the fetch fails', async () => {
    mockFetchOnce(null, { ok: false, status: 500 })
    render(<StrategyPositions strategyId="ma-vol-eurusd" />)
    await waitFor(() =>
      expect(screen.getByText(/failed to load positions/i)).toBeInTheDocument(),
    )
  })
})
