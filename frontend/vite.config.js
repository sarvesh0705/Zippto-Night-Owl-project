import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: Object.fromEntries(
      [
        '/kpis', '/trends', '/drilldown', '/economics', '/experiment', '/answers',
        '/options', '/health', '/agent', '/rag', '/report'
      ]
        .map((path) => [path, { target: 'http://127.0.0.1:8000', changeOrigin: true }])
    )
  }
})
