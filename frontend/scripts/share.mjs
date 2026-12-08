// npm run share: la versión compilada de la página, lista para compartir por un túnel.
// Compila, la sirve en 127.0.0.1:4173 (mismo proxy /data, /sam3d, /color que el modo dev) y vuelve a compilar
// sola cuando cambias el código. Pesa ~0.4 MB comprimida (el modo dev, ~5 MB) y no usa la caché de Vite,
// así que `--force` no la afecta.
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const cwd = fileURLToPath(new URL('..', import.meta.url));
const vite = fileURLToPath(new URL('../node_modules/vite/bin/vite.js', import.meta.url));
const run = (...args) => spawn(process.execPath, [vite, ...args], { cwd, stdio: 'inherit' });

// 1) Compilación inicial (si falla, no se sirve nada a medias).
const first = run('build');
first.on('exit', (code) => {
  if (code !== 0) process.exit(code ?? 1);
  // 2) Servidor + recompilación automática al guardar cambios.
  const watcher = run('build', '--watch', '--emptyOutDir', 'false');
  const server = run('preview', '--host', '127.0.0.1', '--port', '4173', '--strictPort');
  const stop = () => { watcher.kill(); server.kill(); };
  server.on('exit', (c) => { stop(); process.exit(c ?? 0); });
  watcher.on('exit', (c) => { stop(); process.exit(c ?? 0); });
  process.on('SIGINT', () => { stop(); process.exit(0); });
  process.on('SIGTERM', () => { stop(); process.exit(0); });
});
