import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],
  server: {
    // IPv4 explícito: con "localhost" Node puede escuchar solo en ::1 y cloudflared (que va a 127.0.0.1)
    // no encuentra la página. Para la red local: npm run dev -- --host
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    allowedHosts: ['.trycloudflare.com'],
    // Los backends se llaman por aquí: así un solo túnel (o la IP de la compu) sirve también desde el celular.
    proxy: {
      '/sam3d': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/sam3d/, ''),
      },
      // API de datos (base de datos/api): cuentas, maniquí y clóset de cada usuario.
      '/data': {
        target: process.env.ONDRESSME_DATA_API || 'http://127.0.0.1:8002', // otra API de datos: ONDRESSME_DATA_API
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/data/, ''),
      },
      '/color': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/color/, ''),
      },
    },
  },
})