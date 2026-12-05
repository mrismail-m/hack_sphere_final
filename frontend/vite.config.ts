import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(
      ['/sim/session', '/sim/inbound', '/sim/events', '/sim/documents', '/api', '/health']
        .map(path => [path, 'http://127.0.0.1:8000']),
    ),
  },
})
