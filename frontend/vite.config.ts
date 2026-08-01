import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const apiTarget = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env?.VITE_API_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/health': apiTarget,
      '/reviews': apiTarget,
      '/repositories': apiTarget,
      '/evaluations': apiTarget,
    },
  },
})
