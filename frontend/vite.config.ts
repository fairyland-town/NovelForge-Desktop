import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Tauri 需要固定端口，不要清屏
  clearScreen: false,
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  // Tauri 在 Windows 上使用 path 协议，需要此配置
  envPrefix: ['VITE_', 'TAURI_'],
})
