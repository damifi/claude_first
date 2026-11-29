import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import UploadForm from './UploadForm'

const rawDoc = {
  id: 7,
  filename: 'notes.md',
  content_type: 'text/markdown',
  size_bytes: 12,
  uploaded_at: '2026-11-07T10:30:00Z',
}

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

function deferred<T>(): { promise: Promise<T>; resolve: (v: T) => void } {
  let resolve!: (v: T) => void
  const promise = new Promise<T>((res) => {
    resolve = res
  })
  return { promise, resolve }
}

let fetchMock: ReturnType<typeof vi.fn>

function stubFetch(handler: () => Promise<Response>): void {
  fetchMock = vi.fn(() => handler())
  vi.stubGlobal('fetch', fetchMock)
}

const file = (name = 'notes.md'): File =>
  new File(['hello world!'], name, { type: 'text/markdown' })

const input = (): HTMLInputElement =>
  screen.getByLabelText('Choose a file') as HTMLInputElement
const uploadButton = (): HTMLElement =>
  screen.getByRole('button', { name: /^Upload/ })

describe('UploadForm', () => {
  beforeEach(() => {
    stubFetch(() => Promise.resolve(json(rawDoc, 201)))
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders a file input labelled "Choose a file" accepting .txt and .md, and an "Upload" button', () => {
    render(<UploadForm onUploaded={() => {}} />)

    expect(input()).toHaveAttribute('type', 'file')
    expect(input()).toHaveAttribute('accept', '.txt,.md')
    expect(screen.getByRole('button', { name: 'Upload' })).toBeInTheDocument()
  })

  it('disables "Upload" while no file is chosen and enables it after choosing one', async () => {
    const user = userEvent.setup()
    render(<UploadForm onUploaded={() => {}} />)

    expect(uploadButton()).toBeDisabled()
    await user.upload(input(), file())
    expect(uploadButton()).toBeEnabled()
  })

  it('does not show an alert initially', () => {
    render(<UploadForm onUploaded={() => {}} />)

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('posts the chosen file to /api/documents and calls onUploaded with the returned document', async () => {
    const user = userEvent.setup()
    const onUploaded = vi.fn()
    render(<UploadForm onUploaded={onUploaded} />)

    await user.upload(input(), file())
    await user.click(uploadButton())

    await waitFor(() => expect(onUploaded).toHaveBeenCalledTimes(1))
    expect(onUploaded).toHaveBeenCalledWith({
      id: 7,
      filename: 'notes.md',
      contentType: 'text/markdown',
      sizeBytes: 12,
      uploadedAt: '2026-11-07T10:30:00Z',
    })
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/documents')
    expect(init.method).toBe('POST')
    expect((init.body as FormData).get('file')).toBeInstanceOf(File)
    expect(((init.body as FormData).get('file') as File).name).toBe('notes.md')
  })

  it('shows a disabled "Uploading…" button while the request is in flight, then resets', async () => {
    const user = userEvent.setup()
    const pending = deferred<Response>()
    stubFetch(() => pending.promise)
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())

    const busy = await screen.findByRole('button', { name: 'Uploading…' })
    expect(busy).toBeDisabled()

    pending.resolve(json(rawDoc, 201))
    expect(
      await screen.findByRole('button', { name: 'Upload' }),
    ).toBeInTheDocument()
  })

  it('does not send a second request when clicking while an upload is in flight', async () => {
    const user = userEvent.setup()
    const pending = deferred<Response>()
    stubFetch(() => pending.promise)
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())
    await screen.findByRole('button', { name: 'Uploading…' })
    await user.click(screen.getByRole('button', { name: 'Uploading…' }))

    expect(fetchMock).toHaveBeenCalledTimes(1)
    pending.resolve(json(rawDoc, 201))
    await screen.findByRole('button', { name: 'Upload' })
  })

  it('clears the file input after a successful upload and disables "Upload" again', async () => {
    const user = userEvent.setup()
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    expect(input().files).toHaveLength(1)
    await user.click(uploadButton())

    await waitFor(() => expect(input().files).toHaveLength(0))
    expect(input().value).toBe('')
    expect(uploadButton()).toBeDisabled()
  })

  it.each([
    [415, 'Only .txt and .md files are supported'],
    [413, 'File is too large'],
    [409, 'A document with this name already exists'],
    [422, 'File is empty'],
  ])(
    'shows the backend detail in an alert on a %i response',
    async (status, detail) => {
      const user = userEvent.setup()
      const onUploaded = vi.fn()
      stubFetch(() => Promise.resolve(json({ detail }, status)))
      render(<UploadForm onUploaded={onUploaded} />)

      await user.upload(input(), file())
      await user.click(uploadButton())

      const alert = await screen.findByRole('alert')
      expect(alert).toHaveTextContent(new RegExp(`^${detail}$`))
      expect(onUploaded).not.toHaveBeenCalled()
      expect(screen.getByRole('button', { name: 'Upload' })).toBeInTheDocument()
    },
  )

  it('keeps the chosen file after a failed upload so the user can retry', async () => {
    const user = userEvent.setup()
    stubFetch(() => Promise.resolve(json({ detail: 'nope' }, 409)))
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())
    await screen.findByRole('alert')

    expect(input().files).toHaveLength(1)
    expect(uploadButton()).toBeEnabled()
  })

  it('shows the generic message when the network fails', async () => {
    const user = userEvent.setup()
    stubFetch(() => Promise.reject(new TypeError('network')))
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /^Upload failed\. Please try again\.$/,
    )
  })

  it('shows the generic message for a 5xx without a detail (proxy error)', async () => {
    const user = userEvent.setup()
    stubFetch(() =>
      Promise.resolve(new Response('Bad Gateway', { status: 502 })),
    )
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /^Upload failed\. Please try again\.$/,
    )
  })

  it('shows the generic message when detail is a validation error list', async () => {
    const user = userEvent.setup()
    stubFetch(() =>
      Promise.resolve(
        json(
          { detail: [{ loc: ['body', 'file'], msg: 'Field required' }] },
          422,
        ),
      ),
    )
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /^Upload failed\. Please try again\.$/,
    )
  })

  it('shows the generic message when a 201 response body is not a document', async () => {
    const user = userEvent.setup()
    const onUploaded = vi.fn()
    stubFetch(() => Promise.resolve(json({ unexpected: true }, 201)))
    render(<UploadForm onUploaded={onUploaded} />)

    await user.upload(input(), file())
    await user.click(uploadButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /^Upload failed\. Please try again\.$/,
    )
    expect(onUploaded).not.toHaveBeenCalled()
  })

  it('removes the previous error message after a later successful upload', async () => {
    const user = userEvent.setup()
    const responses = [
      () =>
        Promise.resolve(
          json({ detail: 'Only .txt and .md files are supported' }, 415),
        ),
      () => Promise.resolve(json(rawDoc, 201)),
    ]
    fetchMock = vi.fn(() => responses.shift()!())
    vi.stubGlobal('fetch', fetchMock)
    render(<UploadForm onUploaded={() => {}} />)

    await user.upload(input(), file())
    await user.click(uploadButton())
    await screen.findByRole('alert')

    await user.click(uploadButton())

    await waitFor(() => {
      expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    })
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
