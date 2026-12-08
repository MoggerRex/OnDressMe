import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import devCompression from './vite-compress.js'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  // Modo central (ONDRESSME_MODE=central): /sam3d ya no va al servidor 3D de esta computadora, sino al
  // coordinador de la API de datos, que reparte los trabajos entre los workers (docs/modo-central-workers.md).
  const centralMode = (env.ONDRESSME_MODE || 'local').toLowerCase() === 'central'
  const dataApi = env.ONDRESSME_DATA_API || 'http://127.0.0.1:8002'

  // https://vite.dev/config/
  return {
    plugins: [
      react(),
      tailwindcss(),
      devCompression(), // brotli/gzip en el servidor de desarrollo: ~29 MB -> ~5 MB por el túnel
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
          target: centralMode ? dataApi : 'http://127.0.0.1:8000',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/sam3d/, centralMode ? '/coordinator' : ''),
        },
        // API de datos (base de datos/api): cuentas, maniquí y clóset de cada usuario.
        '/data': {
          target: dataApi, // otra API de datos (la central): ONDRESSME_DATA_API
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
  }
})