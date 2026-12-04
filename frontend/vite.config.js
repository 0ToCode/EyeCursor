import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { host: '127.0.0.1', port: 5173, strictPort: true },
  preview: { host: '127.0.0.1', port: 4173, strictPort: true },
  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (/recharts|d3-|victory-vendor|decimal\.js-light|es-toolkit|immer|redux|reselect/.test(id)) return 'charts'
          if (/react-router|react-dom|[\\/]react[\\/]|scheduler/.test(id)) return 'react'
          return undefined
        },
      },
    },
  },
  test: { environment: 'node', include: ['src/**/*.test.js'] },
})
