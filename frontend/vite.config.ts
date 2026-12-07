import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Em desenvolvimento o navegador fala só com o Vite (/api/...), que repassa
    // para o backend. Assim não há chamada entre origens e o CORS não é necessário.
    proxy: {
      '/api': {
        // API_PROXY_TARGET permite apontar para outro backend (ex.: uma cópia de teste).
        target: process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
  },
})
