import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/v1': {
        target: 'http://localhost:18800',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://localhost:18800',
        changeOrigin: true,
      },
      '/api/mcp': {
        target: 'http://localhost:18800',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      '/api/v1': {
        target: 'http://localhost:18800',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
