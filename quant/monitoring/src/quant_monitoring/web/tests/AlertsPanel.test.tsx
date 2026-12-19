import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AlertsPanel } from '../src/components/AlertsPanel'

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

describe('AlertsPanel', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders an empty state', async () => {
    mockFetchOnce([])
    render(<AlertsPanel />)
    await waitFor(() =>
      expect(screen.getByText(/no risk events recorded/i)).toBeInTheDocument(),
    )
  })

  it('distinguishes open from cleared risk events', async () => {
    mockFetchOnce([
      {
        id: 'r1',
        scope: 'global',
        reason: 'drawdown_breach',
        action: 'halt_new_orders',
        triggered_at: '2026-12-19T10:00:00Z',
        cleared_at: null,
      },
      {
        id: 'r2',
        scope: 'strategy',
        reason: 'manual',
        action: 'halt_new_orders',
        triggered_at: '2026-12-19T09:00:00Z',
        cleared_at: '2026-12-19T09:30:00Z',
      },
    ])
    render(<AlertsPanel />)
    await waitFor(() => expect(screen.getByText('OPEN')).toBeInTheDocument())
    expect(screen.getByText(/cleared 2026-12-19T09:30:00Z/)).toBeInTheDocument()
  })

  it('renders an error state when the fetch fails', async () => {
    mockFetchOnce(null, { ok: false, status: 500 })
    render(<AlertsPanel />)
    await waitFor(() => expect(screen.getByText(/failed to load alerts/i)).toBeInTheDocument())
  })
})
