import { describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import App from './App'

describe('App shell', () => {
  it('shows the app name as a level-1 heading inside the banner landmark', () => {
    render(<App />)

    const banner = screen.getByRole('banner')

    expect(
      within(banner).getByRole('heading', { level: 1, name: 'Knowledge Q&A' }),
    ).toBeInTheDocument()
  })

  it('renders an empty main landmark', () => {
    render(<App />)

    expect(screen.getByRole('main')).toBeEmptyDOMElement()
  })

  it('shows no starter heading', () => {
    render(<App />)

    expect(
      screen.queryByRole('heading', { name: 'Get started' }),
    ).not.toBeInTheDocument()
  })

  it('shows no buttons', () => {
    render(<App />)

    expect(screen.queryAllByRole('button')).toHaveLength(0)
  })

  it('shows no links', () => {
    render(<App />)

    expect(screen.queryAllByRole('link')).toHaveLength(0)
  })
})
