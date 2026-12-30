import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // vite preview reproduce el proxy de producción contra la API local.
  preview: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  server: {
    port: 5174,
    strictPort: true,
  },
})
