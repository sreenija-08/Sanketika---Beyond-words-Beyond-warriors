import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        // SANKETIKA_API_TARGET lets an isolated test copy (own backend + SQLite) run beside the real one; default unchanged
        target: process.env.SANKETIKA_API_TARGET || 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  }
})
