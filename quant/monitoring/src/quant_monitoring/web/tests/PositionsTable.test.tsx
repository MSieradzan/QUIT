import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PositionsTable } from '../src/components/PositionsTable'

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

describe('PositionsTable', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders an empty state', async () => {
    mockFetchOnce([])
    render(<PositionsTable />)
    await waitFor(() =>
      expect(screen.getByText(/no positions on either side/i)).toBeInTheDocument(),
    )
  })

  it('renders strategy and broker positions side by side, including the no-broker-row case', async () => {
    mockFetchOnce([
      {
        instrument_id: 'EUR/USD',
        strategy_positions: [
          {
            strategy_id: 'ma-vol-eurusd',
            instrument_id: 'EUR/USD',
            net_qty: '5000',
            avg_price: '1.1',
            updated_at: '2026-12-19T10:00:00Z',
          },
        ],
        broker_position: { instrument_id: 'EUR/USD', net_qty: '4800', as_of: '2026-12-19T10:00:00Z' },
      },
      {
        instrument_id: 'BTC/USDT',
        strategy_positions: [],
        broker_position: null,
      },
    ])
    render(<PositionsTable />)
    await waitFor(() => expect(screen.getByText('EUR/USD')).toBeInTheDocument())
    expect(screen.getByText(/ma-vol-eurusd: 5000 @ 1.1/)).toBeInTheDocument()
    expect(screen.getByText('4800')).toBeInTheDocument()
    expect(screen.getByText('BTC/USDT')).toBeInTheDocument()
  })

  it('renders an error state when the fetch fails', async () => {
    mockFetchOnce(null, { ok: false, status: 500 })
    render(<PositionsTable />)
    await waitFor(() =>
      expect(screen.getByText(/failed to load positions/i)).toBeInTheDocument(),
    )
  })
})
