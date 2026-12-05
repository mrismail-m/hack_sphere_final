import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    proxy: Object.fromEntries(
      ['/api', '/sim/session', '/sim/inbound', '/sim/events', '/sim/documents', '/webhook', '/health'].map((prefix) => [
        prefix,
        'http://127.0.0.1:8000',
      ]),
    ),
  },
})
