import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchBackendStatus, fetchDatabaseStatus } from './health'

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

const text = (body: string, status = 200): Response =>
  new Response(body, { status })

let fetchMock: ReturnType<typeof vi.fn>

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function requestInfo(): { url: string; method: string; signal: unknown } {
  const [input, init] = fetchMock.mock.calls[0] as [
    unknown,
    RequestInit | undefined,
  ]
  const url = input instanceof Request ? input.url : String(input)
  const method =
    init?.method ?? (input instanceof Request ? input.method : 'GET')
  return { url, method: method.toUpperCase(), signal: init?.signal }
}

describe('fetchBackendStatus', () => {
  it('requests /api/health with a relative URL and GET', async () => {
    fetchMock.mockResolvedValue(json({ status: 'ok' }))
    await fetchBackendStatus()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const { url, method } = requestInfo()
    expect(url).toBe('/api/health')
    expect(method).toBe('GET')
  })

  it('resolves to ok for 200 {"status":"ok"}', async () => {
    fetchMock.mockResolvedValue(json({ status: 'ok' }))
    await expect(fetchBackendStatus()).resolves.toBe('ok')
  })

  it.each([500, 502, 503, 404])(
    'resolves to unreachable for HTTP %i',
    async (status) => {
      fetchMock.mockResolvedValue(json({ status: 'ok' }, status))
      await expect(fetchBackendStatus()).resolves.toBe('unreachable')
    },
  )

  it('resolves to unreachable for 200 with {"status":"down"}', async () => {
    fetchMock.mockResolvedValue(json({ status: 'down' }))
    await expect(fetchBackendStatus()).resolves.toBe('unreachable')
  })

  it('resolves to unreachable for 200 with non-JSON body', async () => {
    fetchMock.mockResolvedValue(text('<html>not json</html>'))
    await expect(fetchBackendStatus()).resolves.toBe('unreachable')
  })

  it.each([[null], [[]], ['ok'], [{}]])(
    'resolves to unreachable for 200 with unexpected JSON %j',
    async (body) => {
      fetchMock.mockResolvedValue(json(body))
      await expect(fetchBackendStatus()).resolves.toBe('unreachable')
    },
  )

  it('resolves to unreachable for an empty 200 body', async () => {
    fetchMock.mockResolvedValue(text(''))
    await expect(fetchBackendStatus()).resolves.toBe('unreachable')
  })

  it('resolves to unreachable (never rejects) when fetch rejects', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    await expect(fetchBackendStatus()).resolves.toBe('unreachable')
  })

  it('resolves to unreachable when fetch is aborted', async () => {
    fetchMock.mockRejectedValue(new DOMException('Aborted', 'AbortError'))
    await expect(
      fetchBackendStatus(new AbortController().signal),
    ).resolves.toBe('unreachable')
  })

  it('passes the given AbortSignal to fetch', async () => {
    fetchMock.mockResolvedValue(json({ status: 'ok' }))
    const controller = new AbortController()
    await fetchBackendStatus(controller.signal)
    expect(requestInfo().signal).toBe(controller.signal)
  })

  it('works without a signal', async () => {
    fetchMock.mockResolvedValue(json({ status: 'ok' }))
    await expect(fetchBackendStatus()).resolves.toBe('ok')
    expect(requestInfo().signal).toBeUndefined()
  })
})

describe('fetchDatabaseStatus', () => {
  it('requests /api/health/db with a relative URL and GET', async () => {
    fetchMock.mockResolvedValue(json({ database: 'ok' }))
    await fetchDatabaseStatus()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const { url, method } = requestInfo()
    expect(url).toBe('/api/health/db')
    expect(method).toBe('GET')
  })

  it('resolves to ok for 200 {"database":"ok"}', async () => {
    fetchMock.mockResolvedValue(json({ database: 'ok' }))
    await expect(fetchDatabaseStatus()).resolves.toBe('ok')
  })

  it('resolves to unavailable for 503 {"database":"unavailable"}', async () => {
    fetchMock.mockResolvedValue(json({ database: 'unavailable' }, 503))
    await expect(fetchDatabaseStatus()).resolves.toBe('unavailable')
  })

  it.each([500, 502, 404, 504])(
    'resolves to unknown for HTTP %i',
    async (status) => {
      fetchMock.mockResolvedValue(json({ database: 'unavailable' }, status))
      await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
    },
  )

  it('resolves to unknown for 200 with {"database":"unavailable"}', async () => {
    fetchMock.mockResolvedValue(json({ database: 'unavailable' }, 200))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it('resolves to unknown for 200 with an unexpected body', async () => {
    fetchMock.mockResolvedValue(json({ database: 'weird' }))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it('resolves to unknown for 503 with {"database":"ok"}', async () => {
    fetchMock.mockResolvedValue(json({ database: 'ok' }, 503))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it('resolves to unknown for 503 with an unexpected body', async () => {
    fetchMock.mockResolvedValue(json({ detail: 'oops' }, 503))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it('resolves to unknown for 200 with non-JSON body', async () => {
    fetchMock.mockResolvedValue(text('<html>nope</html>'))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it('resolves to unknown for 503 with non-JSON body', async () => {
    fetchMock.mockResolvedValue(text('Service Unavailable', 503))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it.each([[null], [[]], ['ok'], [{}]])(
    'resolves to unknown for 200 with unexpected JSON %j',
    async (body) => {
      fetchMock.mockResolvedValue(json(body))
      await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
    },
  )

  it('resolves to unknown (never rejects) when fetch rejects', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    await expect(fetchDatabaseStatus()).resolves.toBe('unknown')
  })

  it('resolves to unknown when fetch is aborted', async () => {
    fetchMock.mockRejectedValue(new DOMException('Aborted', 'AbortError'))
    await expect(
      fetchDatabaseStatus(new AbortController().signal),
    ).resolves.toBe('unknown')
  })

  it('passes the given AbortSignal to fetch', async () => {
    fetchMock.mockResolvedValue(json({ database: 'ok' }))
    const controller = new AbortController()
    await fetchDatabaseStatus(controller.signal)
    expect(requestInfo().signal).toBe(controller.signal)
  })

  it('works without a signal', async () => {
    fetchMock.mockResolvedValue(json({ database: 'ok' }))
    await expect(fetchDatabaseStatus()).resolves.toBe('ok')
    expect(requestInfo().signal).toBeUndefined()
  })
})
