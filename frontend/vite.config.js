// vite.config.js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      // semua endpoint backend
      '/start-session': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/result':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/hook':          { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/admin/text-config': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/debug':         { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/static':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/health':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
})

