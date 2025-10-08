// vite.config.js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    proxy: {
      // semua endpoint backend
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: path => path.replace(/^\/api/, ''),
      },
      '/admin/text-config': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/debug':         { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/static':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/health':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/files':         { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/drive':         { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/photos':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
})


