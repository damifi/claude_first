import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StrictMode } from 'react'
import { act, render, screen, within } from '@testing-library/react'
import StatusIndicator from './StatusIndicator'

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

type Outcome = Response | Error | Promise<Response>

const never = (): Promise<Response> => new Promise(() => {})

function deferred(): {
  promise: Promise<Response>
  resolve: (r: Response) => void
} {
  let resolve!: (r: Response) => void
  const promise = new Promise<Response>((res) => {
    resolve = res
  })
  return { promise, resolve }
}

let fetchMock: ReturnType<typeof vi.fn>
let consoleError: ReturnType<typeof vi.spyOn>

function urlOf(input: unknown): string {
  return input instanceof Request ? input.url : String(input)
}

function respondWith(backend: Outcome, db: Outcome): void {
  fetchMock.mockImplementation((input: unknown) => {
    const outcome = urlOf(input) === '/api/health/db' ? db : backend
    return outcome instanceof Error
      ? Promise.reject(outcome)
      : Promise.resolve(outcome)
  })
}

function callsTo(url: string): unknown[][] {
  return fetchMock.mock.calls.filter(([input]) => urlOf(input) === url)
}

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
  consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})
})

afterEach(() => {
  expect(consoleError).not.toHaveBeenCalled()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('StatusIndicator', () => {
  it('renders an element named "Service status" with a backend and a database line', () => {
    respondWith(never(), never())
    render(<StatusIndicator />)

    const region = screen.getByLabelText('Service status')
    expect(within(region).getByText(/^Backend:/)).toBeInTheDocument()
    expect(within(region).getByText(/^Database:/)).toBeInTheDocument()
  })

  it('shows "checking…" (U+2026) for both lines while requests are pending', () => {
    respondWith(never(), never())
    render(<StatusIndicator />)

    expect(screen.getByText('Backend: checking…')).toBeInTheDocument()
    expect(screen.getByText('Database: checking…')).toBeInTheDocument()
  })

  it('shows "Backend: ok" for 200 {"status":"ok"}', async () => {
    respondWith(json({ status: 'ok' }), never())
    render(<StatusIndicator />)

    expect(await screen.findByText('Backend: ok')).toBeInTheDocument()
  })

  it.each([500, 502, 404])(
    'shows "Backend: unreachable" for HTTP %i',
    async (status) => {
      respondWith(json({ status: 'ok' }, status), never())
      render(<StatusIndicator />)

      expect(
        await screen.findByText('Backend: unreachable'),
      ).toBeInTheDocument()
    },
  )

  it('shows "Backend: unreachable" on a network error', async () => {
    respondWith(new TypeError('Failed to fetch'), never())
    render(<StatusIndicator />)

    expect(await screen.findByText('Backend: unreachable')).toBeInTheDocument()
  })

  it('shows "Database: ok" for 200 {"database":"ok"}', async () => {
    respondWith(never(), json({ database: 'ok' }))
    render(<StatusIndicator />)

    expect(await screen.findByText('Database: ok')).toBeInTheDocument()
  })

  it('shows "Database: unavailable" for 503 {"database":"unavailable"}', async () => {
    respondWith(never(), json({ database: 'unavailable' }, 503))
    render(<StatusIndicator />)

    expect(await screen.findByText('Database: unavailable')).toBeInTheDocument()
  })

  it('shows "Database: unknown" for HTTP 502', async () => {
    respondWith(never(), json({ detail: 'bad gateway' }, 502))
    render(<StatusIndicator />)

    expect(await screen.findByText('Database: unknown')).toBeInTheDocument()
  })

  it('shows "Database: unknown" on a network error', async () => {
    respondWith(never(), new TypeError('Failed to fetch'))
    render(<StatusIndicator />)

    expect(await screen.findByText('Database: unknown')).toBeInTheDocument()
  })

  it('shows backend unreachable and database unknown when everything fails', async () => {
    respondWith(new TypeError('down'), new TypeError('down'))
    render(<StatusIndicator />)

    expect(await screen.findByText('Backend: unreachable')).toBeInTheDocument()
    expect(await screen.findByText('Database: unknown')).toBeInTheDocument()
  })

  it('shows both ok when both endpoints are healthy', async () => {
    respondWith(json({ status: 'ok' }), json({ database: 'ok' }))
    render(<StatusIndicator />)

    expect(await screen.findByText('Backend: ok')).toBeInTheDocument()
    expect(await screen.findByText('Database: ok')).toBeInTheDocument()
  })

  it('updates the backend line while the database request is still pending', async () => {
    const db = deferred()
    respondWith(json({ status: 'ok' }), db.promise)
    render(<StatusIndicator />)

    expect(await screen.findByText('Backend: ok')).toBeInTheDocument()
    expect(screen.getByText('Database: checking…')).toBeInTheDocument()

    db.resolve(json({ database: 'unavailable' }, 503))
    expect(await screen.findByText('Database: unavailable')).toBeInTheDocument()
    expect(screen.getByText('Backend: ok')).toBeInTheDocument()
  })

  it('updates the database line while the backend request is still pending', async () => {
    const backend = deferred()
    respondWith(backend.promise, json({ database: 'ok' }))
    render(<StatusIndicator />)

    expect(await screen.findByText('Database: ok')).toBeInTheDocument()
    expect(screen.getByText('Backend: checking…')).toBeInTheDocument()

    backend.resolve(json({ status: 'ok' }))
    expect(await screen.findByText('Backend: ok')).toBeInTheDocument()
  })

  it('starts both requests on mount without waiting for one to finish', () => {
    respondWith(never(), never())
    render(<StatusIndicator />)

    expect(callsTo('/api/health')).toHaveLength(1)
    expect(callsTo('/api/health/db')).toHaveLength(1)
  })

  it('requests each endpoint exactly once per mount, with no polling', async () => {
    vi.useFakeTimers()
    try {
      respondWith(json({ status: 'ok' }), json({ database: 'ok' }))
      render(<StatusIndicator />)
      await vi.advanceTimersByTimeAsync(120_000)

      expect(callsTo('/api/health')).toHaveLength(1)
      expect(callsTo('/api/health/db')).toHaveLength(1)
      expect(fetchMock).toHaveBeenCalledTimes(2)
    } finally {
      vi.useRealTimers()
    }
  })

  it('does not refetch on re-render', async () => {
    respondWith(json({ status: 'ok' }), json({ database: 'ok' }))
    const { rerender } = render(<StatusIndicator />)
    await screen.findByText('Backend: ok')
    rerender(<StatusIndicator />)

    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('aborts the AbortSignal passed to fetch for both requests on unmount', () => {
    respondWith(never(), never())
    const { unmount } = render(<StatusIndicator />)

    const signals = fetchMock.mock.calls.map(
      ([, init]) => (init as RequestInit | undefined)?.signal,
    )
    expect(signals).toHaveLength(2)
    for (const signal of signals) {
      expect(signal).toBeInstanceOf(AbortSignal)
      expect(signal?.aborted).toBe(false)
    }

    unmount()

    for (const signal of signals) {
      expect(signal?.aborted).toBe(true)
    }
  })

  it('does not abort the requests while still mounted', async () => {
    respondWith(json({ status: 'ok' }), json({ database: 'ok' }))
    render(<StatusIndicator />)
    await screen.findByText('Database: ok')

    expect(fetchMock).toHaveBeenCalledTimes(2)
    for (const [, init] of fetchMock.mock.calls) {
      expect((init as RequestInit).signal?.aborted).toBe(false)
    }
  })

  it('ignores late results of an aborted request (StrictMode double mount) instead of overwriting the live ones', async () => {
    const pending: {
      url: string
      signal: AbortSignal
      d: ReturnType<typeof deferred>
    }[] = []
    fetchMock.mockImplementation((input: unknown, init?: RequestInit) => {
      const d = deferred()
      pending.push({ url: urlOf(input), signal: init!.signal!, d })
      return d.promise
    })
    render(
      <StrictMode>
        <StatusIndicator />
      </StrictMode>,
    )

    const stale = pending.filter((p) => p.signal.aborted)
    const live = pending.filter((p) => !p.signal.aborted)
    expect(stale).toHaveLength(2)
    expect(live).toHaveLength(2)

    for (const p of live) {
      p.d.resolve(
        json(
          p.url === '/api/health/db' ? { database: 'ok' } : { status: 'ok' },
        ),
      )
    }
    expect(await screen.findByText('Backend: ok')).toBeInTheDocument()
    expect(await screen.findByText('Database: ok')).toBeInTheDocument()

    // the aborted requests settle late, like a real fetch rejecting with AbortError
    await act(async () => {
      for (const p of stale) {
        p.d.resolve(json({}, 500))
      }
      await new Promise((r) => setTimeout(r, 0))
    })

    expect(screen.getByText('Backend: ok')).toBeInTheDocument()
    expect(screen.getByText('Database: ok')).toBeInTheDocument()
  })
})
