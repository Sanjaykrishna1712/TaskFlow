import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api/v1/auth': process.env.AUTH_SERVICE_URL ?? 'http://127.0.0.1:5001',
      '/api/v1/tasks': process.env.TODO_SERVICE_URL ?? 'http://127.0.0.1:5002',
    },
  },
})
