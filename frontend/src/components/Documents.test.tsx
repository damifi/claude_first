import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StrictMode } from 'react'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import Documents from './Documents'

type RawDoc = {
  id: number
  filename: string
  content_type: string
  size_bytes: number
  uploaded_at: string
}

const doc = (id: number, filename: string, size = 100): RawDoc => ({
  id,
  filename,
  content_type: 'text/markdown',
  size_bytes: size,
  uploaded_at: `2026-11-0${id}T10:30:00Z`,
})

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
let confirmMock: ReturnType<typeof vi.fn>
let consoleError: ReturnType<typeof vi.spyOn>

function callsTo(method: string): unknown[][] {
  return fetchMock.mock.calls.filter(
    ([, init]) =>
      ((init as RequestInit | undefined)?.method ?? 'GET') === method,
  )
}

function setup(handlers: {
  list?: () => Promise<Response>
  del?: () => Promise<Response>
}): void {
  fetchMock = vi.fn((_input: unknown, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    if (method === 'DELETE') {
      return (
        handlers.del ??
        (() => Promise.resolve(new Response(null, { status: 204 })))
      )()
    }
    return (handlers.list ?? (() => Promise.resolve(json([]))))()
  })
  vi.stubGlobal('fetch', fetchMock)
}

describe('Documents', () => {
  beforeEach(() => {
    confirmMock = vi.fn(() => true)
    vi.stubGlobal('confirm', confirmMock)
    consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    consoleError.mockRestore()
  })

  it('renders a section with an h2 "Documents"', async () => {
    setup({})
    render(<Documents />)

    expect(
      screen.getByRole('heading', { level: 2, name: 'Documents' }),
    ).toBeInTheDocument()
    await screen.findByText('No documents yet.')
  })

  it('shows "Loading documents…" while the list request is pending', () => {
    setup({ list: () => new Promise(() => {}) })
    render(<Documents />)

    expect(screen.getByText('Loading documents…')).toBeInTheDocument()
  })

  it('shows "No documents yet." for an empty result and hides the loading text', async () => {
    setup({ list: () => Promise.resolve(json([])) })
    render(<Documents />)

    expect(await screen.findByText('No documents yet.')).toBeInTheDocument()
    expect(screen.queryByText('Loading documents…')).not.toBeInTheDocument()
    expect(screen.queryAllByRole('listitem')).toHaveLength(0)
  })

  it('shows an alert "Could not load documents." when the list request fails', async () => {
    setup({ list: () => Promise.resolve(json({ detail: 'boom' }, 500)) })
    render(<Documents />)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not load documents.',
    )
    expect(screen.queryByText('Loading documents…')).not.toBeInTheDocument()
    expect(screen.queryByText('No documents yet.')).not.toBeInTheDocument()
    expect(screen.queryAllByRole('listitem')).toHaveLength(0)
  })

  it('shows the same alert when the network is down', async () => {
    setup({ list: () => Promise.reject(new TypeError('network')) })
    render(<Documents />)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not load documents.',
    )
  })

  it('lists each document with file name, size and locale-formatted upload time, in API order', async () => {
    setup({
      list: () =>
        Promise.resolve(
          json([doc(2, 'zeta.md', 1536), doc(1, 'alpha.txt', 512)]),
        ),
    })
    render(<Documents />)

    const items = await screen.findAllByRole('listitem')

    expect(items).toHaveLength(2)
    expect(within(items[0]).getByText(/zeta\.md/)).toBeInTheDocument()
    expect(items[0]).toHaveTextContent('1.5 KB')
    expect(items[0]).toHaveTextContent(
      new Date('2026-11-02T10:30:00Z').toLocaleString(),
    )
    expect(within(items[1]).getByText(/alpha\.txt/)).toBeInTheDocument()
    expect(items[1]).toHaveTextContent('512 B')
    expect(items[1]).toHaveTextContent(
      new Date('2026-11-01T10:30:00Z').toLocaleString(),
    )
  })

  it('shows a 1 MiB document as "1024.0 KB"', async () => {
    setup({ list: () => Promise.resolve(json([doc(1, 'big.txt', 1048576)])) })
    render(<Documents />)

    expect(await screen.findByRole('listitem')).toHaveTextContent('1024.0 KB')
  })

  it('gives each item a button named "Delete <filename>"', async () => {
    setup({
      list: () =>
        Promise.resolve(json([doc(1, 'notes.md'), doc(2, 'ünï côde.txt')])),
    })
    render(<Documents />)

    expect(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Delete ünï côde.txt' }),
    ).toBeInTheDocument()
  })

  it('asks for confirmation with the file name, then deletes and removes the item', async () => {
    const user = userEvent.setup()
    setup({
      list: () => Promise.resolve(json([doc(1, 'notes.md'), doc(2, 'b.md')])),
    })
    render(<Documents />)

    await user.click(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    )

    expect(confirmMock).toHaveBeenCalledWith('Delete notes.md?')
    await waitFor(() => {
      expect(screen.queryByText(/notes\.md/)).not.toBeInTheDocument()
    })
    expect(screen.getAllByRole('listitem')).toHaveLength(1)
    expect(screen.getByText(/b\.md/)).toBeInTheDocument()
    const deletes = callsTo('DELETE')
    expect(deletes).toHaveLength(1)
    expect(String(deletes[0][0])).toBe('/api/documents/1')
  })

  it('sends no request and keeps the item when the confirmation is cancelled', async () => {
    const user = userEvent.setup()
    confirmMock.mockReturnValue(false)
    setup({ list: () => Promise.resolve(json([doc(1, 'notes.md')])) })
    render(<Documents />)

    await user.click(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    )

    expect(confirmMock).toHaveBeenCalledTimes(1)
    expect(callsTo('DELETE')).toHaveLength(0)
    expect(screen.getByText(/notes\.md/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows an alert "Could not delete <filename>." and keeps the item when deleting fails', async () => {
    const user = userEvent.setup()
    setup({
      list: () => Promise.resolve(json([doc(1, 'notes.md')])),
      del: () => Promise.resolve(json({ detail: 'x' }, 500)),
    })
    render(<Documents />)

    await user.click(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not delete notes.md.',
    )
    expect(
      within(screen.getByRole('list')).getByText(/notes.md/),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Delete notes.md' }),
    ).toBeEnabled()
  })

  it('shows the delete alert when the network fails during delete', async () => {
    const user = userEvent.setup()
    setup({
      list: () => Promise.resolve(json([doc(1, 'notes.md')])),
      del: () => Promise.reject(new TypeError('network')),
    })
    render(<Documents />)

    await user.click(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Could not delete notes.md.',
    )
  })

  it("disables only that item's delete button while its request is in flight", async () => {
    const user = userEvent.setup()
    const pending = deferred<Response>()
    setup({
      list: () => Promise.resolve(json([doc(1, 'notes.md'), doc(2, 'b.md')])),
      del: () => pending.promise,
    })
    render(<Documents />)

    await user.click(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    )

    await waitFor(() => {
      expect(
        screen.getByRole('button', { name: 'Delete notes.md' }),
      ).toBeDisabled()
    })
    expect(screen.getByRole('button', { name: 'Delete b.md' })).toBeEnabled()

    pending.resolve(new Response(null, { status: 204 }))
    await waitFor(() => {
      expect(screen.queryByText(/notes\.md/)).not.toBeInTheDocument()
    })
  })

  it('treats an already-deleted document (404) as deleted', async () => {
    const user = userEvent.setup()
    setup({
      list: () => Promise.resolve(json([doc(1, 'notes.md')])),
      del: () => Promise.resolve(json({ detail: 'nf' }, 404)),
    })
    render(<Documents />)

    await user.click(
      await screen.findByRole('button', { name: 'Delete notes.md' }),
    )

    await waitFor(() => {
      expect(screen.queryByText(/notes\.md/)).not.toBeInTheDocument()
    })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('requests the list once per mount', async () => {
    setup({ list: () => Promise.resolve(json([doc(1, 'notes.md')])) })
    const { rerender } = render(<Documents />)
    await screen.findByText(/notes\.md/)
    rerender(<Documents />)

    expect(callsTo('GET')).toHaveLength(1)
  })

  it('aborts the pending list request on unmount without state updates or errors', async () => {
    const pending = deferred<Response>()
    setup({ list: () => pending.promise })
    const { unmount } = render(<Documents />)
    const signal = (fetchMock.mock.calls[0][1] as RequestInit)
      .signal as AbortSignal

    expect(signal.aborted).toBe(false)
    unmount()

    expect(signal.aborted).toBe(true)
    pending.resolve(json([doc(1, 'late.md')]))
    await new Promise((r) => setTimeout(r, 0))
    expect(consoleError).not.toHaveBeenCalled()
  })

  it('works under StrictMode and still ends with the list shown', async () => {
    setup({ list: () => Promise.resolve(json([doc(1, 'notes.md')])) })
    render(
      <StrictMode>
        <Documents />
      </StrictMode>,
    )

    expect(await screen.findByText(/notes\.md/)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('Documents upload', () => {
  let uploadFetch: ReturnType<typeof vi.fn>

  function setupUpload(
    existing: RawDoc[],
    post: () => Promise<Response>,
  ): void {
    uploadFetch = vi.fn((_input: unknown, init?: RequestInit) => {
      if ((init?.method ?? 'GET') === 'POST') return post()
      return Promise.resolve(json(existing))
    })
    vi.stubGlobal('fetch', uploadFetch)
  }

  async function pickAndUpload(name: string): Promise<void> {
    const user = userEvent.setup()
    await user.upload(
      screen.getByLabelText('Choose a file'),
      new File(['hi'], name, { type: 'text/plain' }),
    )
    await user.click(screen.getByRole('button', { name: 'Upload' }))
  }

  beforeEach(() => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => true),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the upload form inside the Documents section, above the list', async () => {
    setupUpload([doc(1, 'old.md')], () => Promise.resolve(json({}, 500)))
    render(<Documents />)

    const list = await screen.findByRole('list')
    const input = screen.getByLabelText('Choose a file')
    expect(
      input.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Upload' })).toBeInTheDocument()
  })

  it('shows the upload form even when the list is empty', async () => {
    setupUpload([], () => Promise.resolve(json({}, 500)))
    render(<Documents />)

    await screen.findByText('No documents yet.')
    expect(screen.getByLabelText('Choose a file')).toBeInTheDocument()
  })

  it('prepends the uploaded document as the first item without reloading the list', async () => {
    setupUpload([doc(1, 'old.md')], () =>
      Promise.resolve(json(doc(2, 'fresh.txt'), 201)),
    )
    render(<Documents />)
    await screen.findByText(/old\.md/)

    await pickAndUpload('fresh.txt')

    await waitFor(() => {
      expect(screen.getAllByRole('listitem')).toHaveLength(2)
    })
    const items = screen.getAllByRole('listitem')
    expect(within(items[0]).getByText(/fresh\.txt/)).toBeInTheDocument()
    expect(within(items[1]).getByText(/old\.md/)).toBeInTheDocument()
    const gets = uploadFetch.mock.calls.filter(
      ([, init]) =>
        ((init as RequestInit | undefined)?.method ?? 'GET') === 'GET',
    )
    expect(gets).toHaveLength(1)
  })

  it('replaces "No documents yet." with the new document after the first upload', async () => {
    setupUpload([], () => Promise.resolve(json(doc(1, 'first.md'), 201)))
    render(<Documents />)
    await screen.findByText('No documents yet.')

    await pickAndUpload('first.md')

    expect(await screen.findByRole('listitem')).toHaveTextContent('first.md')
    expect(screen.queryByText('No documents yet.')).not.toBeInTheDocument()
  })

  it('shows the backend detail and leaves the list unchanged when the upload fails', async () => {
    setupUpload([doc(1, 'old.md')], () =>
      Promise.resolve(
        json({ detail: 'Only .txt and .md files are supported' }, 415),
      ),
    )
    render(<Documents />)
    await screen.findByText(/old\.md/)

    await pickAndUpload('bad.txt')

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Only .txt and .md files are supported',
    )
    expect(screen.getAllByRole('listitem')).toHaveLength(1)
  })
  function setupPendingList(post: () => Promise<Response>): {
    list: ReturnType<typeof deferred<Response>>
  } {
    const list = deferred<Response>()
    uploadFetch = vi.fn((_input: unknown, init?: RequestInit) =>
      (init?.method ?? 'GET') === 'POST' ? post() : list.promise,
    )
    vi.stubGlobal('fetch', uploadFetch)
    return { list }
  }

  it('keeps a document uploaded while the first list load is pending, as first item', async () => {
    const { list } = setupPendingList(() =>
      Promise.resolve(json(doc(2, 'fresh.txt'), 201)),
    )
    render(<Documents />)

    await pickAndUpload('fresh.txt')
    await screen.findByText(/fresh\.txt/)
    list.resolve(json([doc(1, 'old.md')]))

    await waitFor(() => {
      expect(screen.getAllByRole('listitem')).toHaveLength(2)
    })
    const items = screen.getAllByRole('listitem')
    expect(within(items[0]).getByText(/fresh\.txt/)).toBeInTheDocument()
    expect(within(items[1]).getByText(/old\.md/)).toBeInTheDocument()
  })

  it('does not duplicate an uploaded document that the late list response already contains', async () => {
    const { list } = setupPendingList(() =>
      Promise.resolve(json(doc(2, 'fresh.txt'), 201)),
    )
    render(<Documents />)

    await pickAndUpload('fresh.txt')
    await screen.findByText(/fresh\.txt/)
    list.resolve(json([doc(2, 'fresh.txt'), doc(1, 'old.md')]))

    await screen.findByText(/old\.md/)
    const items = screen.getAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(within(items[0]).getByText(/fresh\.txt/)).toBeInTheDocument()
  })

  it('shows an uploaded document even though the initial list load failed', async () => {
    uploadFetch = vi.fn((_input: unknown, init?: RequestInit) =>
      (init?.method ?? 'GET') === 'POST'
        ? Promise.resolve(json(doc(2, 'fresh.txt'), 201))
        : Promise.resolve(json({ detail: 'boom' }, 500)),
    )
    vi.stubGlobal('fetch', uploadFetch)
    render(<Documents />)
    await screen.findByText('Could not load documents.')

    await pickAndUpload('fresh.txt')

    const item = await screen.findByRole('listitem')
    expect(item).toHaveTextContent('fresh.txt')
    // The load error must stay visible: the list is not the complete list.
    expect(screen.getByText('Could not load documents.')).toBeInTheDocument()
    expect(
      screen
        .getAllByRole('alert')
        .some((a) => a.textContent?.includes('Could not load documents.')),
    ).toBe(true)
  })
})
