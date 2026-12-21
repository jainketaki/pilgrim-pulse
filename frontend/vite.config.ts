import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // In development, API calls are passed on to the local backend.
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
