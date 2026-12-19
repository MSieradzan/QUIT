import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { OrdersTable } from '../src/components/OrdersTable'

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

describe('OrdersTable', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders an empty state', async () => {
    mockFetchOnce([])
    render(<OrdersTable />)
    await waitFor(() => expect(screen.getByText(/no orders match/i)).toBeInTheDocument())
  })

  it('renders seeded orders with their fills', async () => {
    mockFetchOnce([
      {
        order_id: 'order-a',
        strategy_id: 'ma-vol-eurusd',
        instrument_id: 'EUR/USD',
        side: 'buy',
        requested_qty: '1000',
        status: 'filled',
        broker_order_id: null,
        created_at: '2026-12-19T10:00:00Z',
        updated_at: '2026-12-19T10:00:00Z',
        fills: [
          {
            fill_id: 'f1',
            order_id: 'order-a',
            broker_fill_id: null,
            qty: '1000',
            price: '1.1',
            fill_time: '2026-12-19T10:00:00Z',
          },
        ],
      },
    ])
    render(<OrdersTable />)
    await waitFor(() => expect(screen.getByText('order-a')).toBeInTheDocument())
    expect(screen.getByText('filled')).toBeInTheDocument()
    expect(screen.getByText(/1000 @ 1.1/)).toBeInTheDocument()
  })

  it('renders an error state when the fetch fails', async () => {
    mockFetchOnce(null, { ok: false, status: 500 })
    render(<OrdersTable />)
    await waitFor(() => expect(screen.getByText(/failed to load orders/i)).toBeInTheDocument())
  })
})
