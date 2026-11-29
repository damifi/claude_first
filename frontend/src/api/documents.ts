export type Document = {
  id: number
  filename: string
  contentType: string
  sizeBytes: number
  uploadedAt: string
}

export class ApiError extends Error {
  readonly status: number
  readonly detail: string | undefined

  constructor(status: number, detail?: string) {
    super(detail ?? `Request failed with status ${status}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function toDocument(raw: unknown): Document | null {
  if (typeof raw !== 'object' || raw === null) return null
  const r = raw as Record<string, unknown>
  if (
    typeof r.id !== 'number' ||
    typeof r.filename !== 'string' ||
    typeof r.content_type !== 'string' ||
    typeof r.size_bytes !== 'number' ||
    typeof r.uploaded_at !== 'string'
  ) {
    return null
  }
  return {
    id: r.id,
    filename: r.filename,
    contentType: r.content_type,
    sizeBytes: r.size_bytes,
    uploadedAt: r.uploaded_at,
  }
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return undefined
  }
}

async function send(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init)
  } catch {
    throw new ApiError(0)
  }
}

async function errorFrom(response: Response): Promise<ApiError> {
  const body = await readJson(response)
  const detail =
    typeof body === 'object' && body !== null
      ? (body as Record<string, unknown>).detail
      : undefined
  return new ApiError(
    response.status,
    typeof detail === 'string' ? detail : undefined,
  )
}

async function documentFrom(response: Response): Promise<Document> {
  const doc = toDocument(await readJson(response))
  if (!doc) throw new ApiError(response.status)
  return doc
}

export async function listDocuments(signal?: AbortSignal): Promise<Document[]> {
  const response = await send('/api/documents', { method: 'GET', signal })
  if (!response.ok) throw await errorFrom(response)
  const body = await readJson(response)
  if (!Array.isArray(body)) throw new ApiError(response.status)
  return body.map((item) => {
    const doc = toDocument(item)
    if (!doc) throw new ApiError(response.status)
    return doc
  })
}

export async function uploadDocument(file: File): Promise<Document> {
  const form = new FormData()
  form.append('file', file)
  const response = await send('/api/documents', { method: 'POST', body: form })
  if (!response.ok) throw await errorFrom(response)
  return documentFrom(response)
}

export async function deleteDocument(id: number): Promise<void> {
  const response = await send(`/api/documents/${id}`, { method: 'DELETE' })
  if (response.ok || response.status === 404) return
  throw await errorFrom(response)
}
