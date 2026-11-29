import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    // Unit/component tests only; Playwright E2E tests live in e2e/.
    include: ['src/**/*.test.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/test/**', 'src/vite-env.d.ts'],
      // text: console; coverage/coverage.txt: copied into the CI job summary.
      reporter: ['text', ['text', { file: 'coverage.txt' }]],
    },
  },
  server: {
    // Forward API calls to the FastAPI dev server so the browser sees one origin.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
