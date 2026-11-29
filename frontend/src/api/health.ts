export type BackendStatus = 'ok' | 'unreachable'
export type DatabaseStatus = 'ok' | 'unavailable' | 'unknown'

async function get(
  url: string,
  signal?: AbortSignal,
): Promise<{ status: number; body: unknown } | null> {
  try {
    const response = await fetch(url, { method: 'GET', signal })
    let body: unknown = null
    try {
      body = await response.json()
    } catch {
      // non-JSON body: leave as null
    }
    return { status: response.status, body }
  } catch {
    return null
  }
}

function field(body: unknown, key: string): unknown {
  return typeof body === 'object' && body !== null && !Array.isArray(body)
    ? (body as Record<string, unknown>)[key]
    : undefined
}

export async function fetchBackendStatus(
  signal?: AbortSignal,
): Promise<BackendStatus> {
  const result = await get('/api/health', signal)
  return result?.status === 200 && field(result.body, 'status') === 'ok'
    ? 'ok'
    : 'unreachable'
}

export async function fetchDatabaseStatus(
  signal?: AbortSignal,
): Promise<DatabaseStatus> {
  const result = await get('/api/health/db', signal)
  if (!result) return 'unknown'
  const database = field(result.body, 'database')
  if (result.status === 200 && database === 'ok') return 'ok'
  if (result.status === 503 && database === 'unavailable') return 'unavailable'
  return 'unknown'
}
