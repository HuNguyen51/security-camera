import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Khi chạy `npm run dev`, mọi request /api được chuyển tới server Python (cổng 5000)
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: 'http://127.0.0.1:5000', changeOrigin: true } },
  },
})
