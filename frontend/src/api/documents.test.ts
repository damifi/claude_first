import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  deleteDocument,
  listDocuments,
  uploadDocument,
} from './documents'

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

const text = (body: string, status: number): Response =>
  new Response(body, { status })

const apiDoc = {
  id: 7,
  filename: 'notes.md',
  content_type: 'text/markdown',
  size_bytes: 1536,
  uploaded_at: '2026-11-29T10:15:00+00:00',
}

const doc = {
  id: 7,
  filename: 'notes.md',
  contentType: 'text/markdown',
  sizeBytes: 1536,
  uploadedAt: '2026-11-29T10:15:00+00:00',
}

let fetchMock: ReturnType<typeof vi.fn>

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function requestInfo(): {
  url: string
  method: string
  init: RequestInit | undefined
} {
  const [input, init] = fetchMock.mock.calls[0] as [
    unknown,
    RequestInit | undefined,
  ]
  const url = input instanceof Request ? input.url : String(input)
  const method =
    init?.method ?? (input instanceof Request ? input.method : 'GET')
  return { url, method: method.toUpperCase(), init }
}

async function rejection(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise
  } catch (error) {
    return error
  }
  throw new Error('expected promise to reject')
}

const file = (): File =>
  new File(['hello'], 'notes.md', { type: 'text/markdown' })

describe('listDocuments', () => {
  it('requests GET /api/documents with a relative URL', async () => {
    fetchMock.mockResolvedValue(json([]))
    await listDocuments()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const { url, method } = requestInfo()
    expect(url).toBe('/api/documents')
    expect(method).toBe('GET')
  })

  it('maps the snake_case body to camelCase Documents', async () => {
    fetchMock.mockResolvedValue(json([apiDoc]))
    await expect(listDocuments()).resolves.toEqual([doc])
  })

  it('resolves to an empty array for an empty list', async () => {
    fetchMock.mockResolvedValue(json([]))
    await expect(listDocuments()).resolves.toEqual([])
  })

  it('passes its AbortSignal to fetch', async () => {
    fetchMock.mockResolvedValue(json([]))
    const controller = new AbortController()
    await listDocuments(controller.signal)
    expect(requestInfo().init?.signal).toBe(controller.signal)
  })

  it('rejects with ApiError without detail when the 200 body is not an array', async () => {
    fetchMock.mockResolvedValue(json({ unexpected: true }))
    const error = await rejection(listDocuments())
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError without detail when an item has the wrong shape', async () => {
    fetchMock.mockResolvedValue(json([{ id: 'x', filename: 5 }]))
    const error = await rejection(listDocuments())
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError without detail when a 200 body is not JSON', async () => {
    fetchMock.mockResolvedValue(text('<html>oops</html>', 200))
    const error = await rejection(listDocuments())
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError carrying status and detail for a non-2xx JSON error', async () => {
    fetchMock.mockResolvedValue(json({ detail: 'Boom' }, 500))
    const error = await rejection(listDocuments())
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(500)
    expect((error as ApiError).detail).toBe('Boom')
  })

  it('rejects with ApiError without detail for a non-JSON error body', async () => {
    fetchMock.mockResolvedValue(text('Bad Gateway', 502))
    const error = await rejection(listDocuments())
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(502)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError without detail when fetch rejects', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const error = await rejection(listDocuments())
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })
})

describe('uploadDocument', () => {
  it('sends POST /api/documents with the file in the FormData field "file"', async () => {
    fetchMock.mockResolvedValue(json(apiDoc, 201))
    const f = file()
    await uploadDocument(f)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const { url, method, init } = requestInfo()
    expect(url).toBe('/api/documents')
    expect(method).toBe('POST')
    const body = init?.body
    expect(body).toBeInstanceOf(FormData)
    const sent = (body as FormData).get('file')
    expect(sent).toBeInstanceOf(File)
    expect((sent as File).name).toBe('notes.md')
    expect(await (sent as File).text()).toBe('hello')
  })

  it('does not set a Content-Type header manually', async () => {
    fetchMock.mockResolvedValue(json(apiDoc, 201))
    await uploadDocument(file())
    const headers = new Headers(requestInfo().init?.headers)
    expect(headers.has('Content-Type')).toBe(false)
  })

  it('resolves to the created Document (camelCase) for 201', async () => {
    fetchMock.mockResolvedValue(json(apiDoc, 201))
    await expect(uploadDocument(file())).resolves.toEqual(doc)
  })

  it('works with unicode file names', async () => {
    fetchMock.mockResolvedValue(
      json({ ...apiDoc, filename: 'Übung №1 日本語.txt' }, 201),
    )
    const f = new File(['x'], 'Übung №1 日本語.txt', { type: 'text/plain' })
    const result = await uploadDocument(f)
    expect(result.filename).toBe('Übung №1 日本語.txt')
    const body = requestInfo().init?.body
    expect(body).toBeInstanceOf(FormData)
    const sent = (body as FormData).get('file') as File
    expect(sent.name).toBe('Übung №1 日本語.txt')
  })

  it.each([
    [415, 'Only .txt and .md files are supported'],
    [413, 'File is larger than 1 MB'],
    [409, "This file has already been uploaded as 'a.txt'"],
    [422, 'File is empty'],
  ])(
    'rejects with ApiError exposing status %i and the backend detail',
    async (status, detail) => {
      fetchMock.mockResolvedValue(json({ detail }, status))
      const error = await rejection(uploadDocument(file()))
      expect(error).toBeInstanceOf(ApiError)
      expect((error as ApiError).status).toBe(status)
      expect((error as ApiError).detail).toBe(detail)
    },
  )

  it('leaves detail undefined for FastAPI list-shaped validation detail (422)', async () => {
    fetchMock.mockResolvedValue(
      json(
        {
          detail: [
            { type: 'missing', loc: ['body', 'file'], msg: 'Field required' },
          ],
        },
        422,
      ),
    )
    const error = await rejection(uploadDocument(file()))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(422)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('leaves detail undefined for a non-JSON error body (e.g. proxy 502)', async () => {
    fetchMock.mockResolvedValue(text('Bad Gateway', 502))
    const error = await rejection(uploadDocument(file()))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(502)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('leaves detail undefined when the JSON error body has no string detail', async () => {
    fetchMock.mockResolvedValue(json({ detail: 42 }, 500))
    const error = await rejection(uploadDocument(file()))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError without detail when fetch rejects', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const error = await rejection(uploadDocument(file()))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError without detail when the 201 body is unexpected', async () => {
    fetchMock.mockResolvedValue(json({ nope: 1 }, 201))
    const error = await rejection(uploadDocument(file()))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })
})

describe('deleteDocument', () => {
  it('sends DELETE /api/documents/<id>', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))
    await deleteDocument(42)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const { url, method } = requestInfo()
    expect(url).toBe('/api/documents/42')
    expect(method).toBe('DELETE')
  })

  it('resolves for 204', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))
    await expect(deleteDocument(42)).resolves.toBeUndefined()
  })

  it('resolves for 404 (already gone)', async () => {
    fetchMock.mockResolvedValue(json({ detail: 'Document not found' }, 404))
    await expect(deleteDocument(42)).resolves.toBeUndefined()
  })

  it('rejects with ApiError exposing status and detail for other errors', async () => {
    fetchMock.mockResolvedValue(json({ detail: 'Boom' }, 500))
    const error = await rejection(deleteDocument(42))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(500)
    expect((error as ApiError).detail).toBe('Boom')
  })

  it('leaves detail undefined for a non-JSON error body', async () => {
    fetchMock.mockResolvedValue(text('Bad Gateway', 502))
    const error = await rejection(deleteDocument(42))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(502)
    expect((error as ApiError).detail).toBeUndefined()
  })

  it('rejects with ApiError without detail when fetch rejects', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const error = await rejection(deleteDocument(42))
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).detail).toBeUndefined()
  })
})
