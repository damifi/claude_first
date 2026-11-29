import { describe, expect, it } from 'vitest'
import { formatSize } from './formatSize'

describe('formatSize', () => {
  it('shows bytes below 1 KB as "<n> B"', () => {
    expect(formatSize(512)).toBe('512 B')
    expect(formatSize(1023)).toBe('1023 B')
  })

  it('shows zero bytes as "0 B"', () => {
    expect(formatSize(0)).toBe('0 B')
  })

  it('shows 1 KB and above in KB with one decimal', () => {
    expect(formatSize(1024)).toBe('1.0 KB')
    expect(formatSize(1536)).toBe('1.5 KB')
  })

  it('does not switch to MB for large sizes', () => {
    expect(formatSize(1048576)).toBe('1024.0 KB')
  })
})
