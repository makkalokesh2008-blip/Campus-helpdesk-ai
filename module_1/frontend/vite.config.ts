import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api/health': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: () => '/health',
      },
      '/api/auth': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/auth/, '/auth'),
      },
      '/api/v1/m1': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/tickets': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/admin': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/dashboard': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/circulars': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/block-notices': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/notifications': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/api/v1/m2': { target: 'http://127.0.0.1:8002', changeOrigin: true },
      '/api/v1/m3': { target: 'http://127.0.0.1:8003', changeOrigin: true },
      '/api/v1/m4': { target: 'http://127.0.0.1:8004', changeOrigin: true },
    },
  },
})
