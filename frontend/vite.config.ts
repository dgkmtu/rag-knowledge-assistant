import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],

  server: {
    host: '0.0.0.0',

    proxy: {
      '/api/management': {
        target: 'http://management-api:8000',
        changeOrigin: true,
        rewrite: (path) =>
          path.replace(/^\/api\/management/, ''),
      },

      '/api/search': {
        target: 'http://search-api:8000',
        changeOrigin: true,
        rewrite: (path) =>
          path.replace(/^\/api\/search/, ''),
      },

      '/api/generation': {
        target: 'http://generation-api:8000',
        changeOrigin: true,
        rewrite: (path) =>
          path.replace(/^\/api\/generation/, ''),
      },
    },
  }
})
