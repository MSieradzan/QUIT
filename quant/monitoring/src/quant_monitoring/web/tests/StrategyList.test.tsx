import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StrategyList } from '../src/components/StrategyList'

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

describe('StrategyList', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows a loading state before the first response resolves', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<StrategyList />)
    expect(screen.getByText(/loading strategies/i)).toBeInTheDocument()
  })

  it('renders an empty state for an empty list', async () => {
    mockFetchOnce([])
    render(<StrategyList />)
    await waitFor(() => expect(screen.getByText(/no strategies registered/i)).toBeInTheDocument())
  })

  it('renders seeded strategy rows', async () => {
    mockFetchOnce([
      { id: 'ma-vol-eurusd', version: '1.0.0', enabled: true, stage: 'paper' },
    ])
    render(<StrategyList />)
    await waitFor(() => expect(screen.getByText('ma-vol-eurusd')).toBeInTheDocument())
    expect(screen.getByText('paper')).toBeInTheDocument()
    expect(screen.getByText('yes')).toBeInTheDocument()
  })

  it('renders an error state when the fetch fails', async () => {
    mockFetchOnce(null, { ok: false, status: 500 })
    render(<StrategyList />)
    await waitFor(() =>
      expect(screen.getByText(/failed to load strategies/i)).toBeInTheDocument(),
    )
  })
})
