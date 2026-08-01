import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/health': 'http://127.0.0.1:8000',
      '/reviews': 'http://127.0.0.1:8000',
      '/repositories': 'http://127.0.0.1:8000',
      '/evaluations': 'http://127.0.0.1:8000',
    },
  },
})
