import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import App from './App'

describe('App shell', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: unknown) =>
        Promise.resolve(
          String(input) === '/api/health/db'
            ? new Response(JSON.stringify({ database: 'ok' }), { status: 200 })
            : String(input) === '/api/documents'
              ? new Response(JSON.stringify([]), { status: 200 })
              : new Response(JSON.stringify({ status: 'ok' }), { status: 200 }),
        ),
      ),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows the service status indicator inside the banner landmark', async () => {
    render(<App />)

    const banner = screen.getByRole('banner')

    expect(within(banner).getByLabelText('Service status')).toBeInTheDocument()
    expect(await screen.findByText('Database: ok')).toBeInTheDocument()
  })

  it('shows the app name as a level-1 heading inside the banner landmark', () => {
    render(<App />)

    const banner = screen.getByRole('banner')

    expect(
      within(banner).getByRole('heading', { level: 1, name: 'Knowledge Q&A' }),
    ).toBeInTheDocument()
  })

  it('renders the Documents section inside the main landmark', async () => {
    render(<App />)

    const main = screen.getByRole('main')

    expect(
      within(main).getByRole('heading', { level: 2, name: 'Documents' }),
    ).toBeInTheDocument()
    expect(
      await within(main).findByText('No documents yet.'),
    ).toBeInTheDocument()
  })

  it('requests the document list once on mount', async () => {
    render(<App />)
    await screen.findByText('No documents yet.')

    const fetchMock = vi.mocked(fetch)
    const listCalls = fetchMock.mock.calls.filter(
      ([input]) => String(input) === '/api/documents',
    )

    expect(listCalls).toHaveLength(1)
  })

  it('shows no starter heading', () => {
    render(<App />)

    expect(
      screen.queryByRole('heading', { name: 'Get started' }),
    ).not.toBeInTheDocument()
  })

  it('shows only the Upload button while the document list is empty', async () => {
    render(<App />)
    await screen.findByText('No documents yet.')

    const buttons = screen.queryAllByRole('button')
    expect(buttons).toHaveLength(1)
    expect(buttons[0]).toHaveAccessibleName(/upload/i)
  })

  it('shows no links', () => {
    render(<App />)

    expect(screen.queryAllByRole('link')).toHaveLength(0)
  })
})
