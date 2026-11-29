import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
  server: {
    // Forward API calls to the FastAPI dev server so the browser sees one origin.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
