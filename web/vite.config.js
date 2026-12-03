import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// base:'./' 让产物可直接部署到 GitHub Pages 子路径
export default defineConfig({
  plugins: [react()],
  base: './',
  build: { outDir: 'dist', chunkSizeWarningLimit: 1500 },
  server: { port: 5173, host: '127.0.0.1' },
})
