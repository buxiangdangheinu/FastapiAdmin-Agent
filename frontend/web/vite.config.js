import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const backendUrl = process.env.AGENT_BACKEND_URL || 'http://127.0.0.1:8001'

export default defineConfig({
  base: '/chat/',
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    proxy: {
      '/api': backendUrl,
      '/rag': backendUrl,
      '/docs': backendUrl,
      '/openapi.json': backendUrl,
    },
  },
})
