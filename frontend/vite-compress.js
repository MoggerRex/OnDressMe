// Comprime (brotli/gzip) lo que el servidor de desarrollo de Vite entrega: JS, CSS, HTML y JSON.
// Vite en dev no comprime, y por un túnel de Cloudflare ~29 MB sin comprimir son minutos de espera.
// Sin dependencias (node:zlib) y con caché en memoria: las dependencias pesadas se comprimen una sola vez.
import zlib from 'node:zlib';

const COMPRESSIBLE = /^(text\/|application\/(javascript|json|xml)|image\/svg)/;
const SKIP = /^\/(data|sam3d|color)(\/|$)/; // el proxy a las APIs no se toca
const cache = new Map(); // `${encoding}:${url}:${etag}` -> Buffer

export default function devCompression() {
  return {
    name: 'ondressme-dev-compression',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const accept = String(req.headers['accept-encoding'] || '');
        const encoding = /\bbr\b/.test(accept) ? 'br' : /\bgzip\b/.test(accept) ? 'gzip' : null;
        if (!encoding || req.method !== 'GET' || SKIP.test(req.url) || req.headers.upgrade) return next();

        const write = res.write.bind(res);
        const end = res.end.bind(res);
        const chunks = [];
        res.write = (chunk, enc, cb) => {
          if (chunk) chunks.push(Buffer.from(chunk, typeof enc === 'string' ? enc : undefined));
          (typeof enc === 'function' ? enc : cb)?.();
          return true;
        };
        res.end = (chunk, enc, cb) => {
          if (chunk && typeof chunk !== 'function') chunks.push(Buffer.from(chunk, typeof enc === 'string' ? enc : undefined));
          res.write = write;
          res.end = end;
          let body = Buffer.concat(chunks);
          const type = String(res.getHeader('content-type') || '');
          if (!res.headersSent && res.statusCode === 200 && !res.getHeader('content-encoding')
              && body.length > 1024 && COMPRESSIBLE.test(type)) {
            const key = `${encoding}:${req.url}:${res.getHeader('etag') || body.length}`;
            let packed = cache.get(key);
            if (!packed) {
              packed = encoding === 'br'
                ? zlib.brotliCompressSync(body, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 5 } })
                : zlib.gzipSync(body, { level: 6 });
              if (cache.size > 400) cache.clear();
              cache.set(key, packed);
            }
            body = packed;
            res.setHeader('Content-Encoding', encoding);
            res.setHeader('Vary', 'Accept-Encoding');
          }
          if (!res.headersSent) res.setHeader('Content-Length', body.length);
          return end(body, cb);
        };
        next();
      });
    },
  };
}
