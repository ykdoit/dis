import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
const root = new URL('.', import.meta.url)
const entry = (file: string) => new URL(file, root).pathname

export default defineConfig({
  plugins: [vue()],
  build: {
    rollupOptions: {
      input: {
        h5: entry('index.html'),
        admin: entry('admin.html'),
        workspace: entry('workspace.html'),
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/files': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
})
