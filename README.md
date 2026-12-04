# On Dress Me

On Dress Me es una plataforma web para colorimetria facial, armario digital, avatar corporal 3D y recomendaciones de outfits. El repositorio conserva el frontend React existente y prepara la separacion en cuatro computadoras descrita en `docs/architecture.md`.

## Arquitectura

```text
Computadora B (frontend) --HTTP--> Computadora A (backend central)
                                      |
                                      +--Redis: avatar_jobs--> Computadora C (worker avatar)
                                      +--Redis: outfit_jobs--> Computadora D (worker outfits)
                                      |
                                      +--backend/storage: archivos persistentes
```

Tailscale se usa para la red privada entre equipos. La computadora central A es
`desktop-vs5lm9k` (Windows), actualmente en `100.82.214.123`; las direcciones
operativas se configuran mediante variables de entorno. Redis coordina trabajos
y estados, pero no almacena fotografias ni archivos 3D.

## Estructura

- `backend/`: API FastAPI, contratos, coordinacion de trabajos y almacenamiento central.
- `frontend/`: aplicacion React/Vite, Three.js y React Three Fiber existente.
- `workers/avatar/`: punto de entrada preparado para SAM 3D Body; no incluye el modelo.
- `workers/outfits/`: punto de entrada preparado para Ollama/Llama; no incluye el modelo.
- `shared/contracts/`: contratos JSON compartidos entre servicios.
- `infra/`: Redis y MySQL 8.4 (Docker) para desarrollo; no se publican a Internet.
- `docs/`: instrucciones por computadora y decisiones de arquitectura.

## Requisitos

- Python 3.11 o posterior para backend y workers.
- Node.js 20 o posterior para el frontend.
- Redis accesible solo por la red privada de Tailscale.
- Los modelos de IA, CUDA, PyTorch, SAM 3D Body y Llama se instalaran en una fase posterior.

## Ejecucion rapida

1. Levanta Redis en la computadora A: `docker compose -f infra/docker-compose.yml up -d redis`.
2. Configura y ejecuta el backend siguiendo [docs/computer-a-backend.md](docs/computer-a-backend.md).
3. Configura la URL del backend en `frontend/.env` y ejecuta [docs/computer-b-frontend.md](docs/computer-b-frontend.md).
4. Prepara los workers con [docs/computer-c-avatar.md](docs/computer-c-avatar.md) y [docs/computer-d-outfits.md](docs/computer-d-outfits.md).

Los workers fallan explicitamente los trabajos hasta que se integre el procesamiento real. No generan resultados simulados.

## Estado del proyecto

> Desde 2026-12-03: documentación en español; nombres de la base de datos (tablas, columnas, valores) en inglés.

| Documento | Contenido |
|---|---|
| [`docs/especificacion-funcional-tecnica.md`](docs/especificacion-funcional-tecnica.md) | Auditoría de las ramas, huecos y hoja de ruta |
| [`docs/diccionario-datos.md`](docs/diccionario-datos.md) | Cada tabla y columna, decisiones y preguntas abiertas |
| [`docs/base-datos.md`](docs/base-datos.md) | Cómo correr MySQL con Docker (Linux y Windows) y crear tablas con Alembic |
| [`docs/aviso-privacidad.md`](docs/aviso-privacidad.md) | Borrador del aviso de privacidad |
| [`docs/api.md`](docs/api.md) | **Cómo usar la API**: sesión, cada endpoint, reglas y ejemplos con `curl` (también en `/docs` con la API corriendo) |
| [`infra/README.md`](infra/README.md) | **Servidor central en Windows**: Docker, API, firewall, arranque automático y respaldos |

### Hecho
- [x] Contrato de jobs (`shared/contracts/job.schema.json`) alineado con el backend; los workers reportan estado por la API interna
- [x] El backend arranca con MediaPipe ≥ 0.10.30; colorimetría en dos pasos con 12 variantes estacionales
- [x] Diccionario de datos acordado en la mayoría de las áreas
- [x] MySQL 8.4 en Docker con usuarios separados para migraciones y API
- [x] SQLAlchemy + Alembic en `backend/`; **las 29 tablas del diccionario creadas** en 8 migraciones, con catálogos llenos

### En curso
- [x] API de registro, inicio y cierre de sesión (`/api/auth/*`) con contraseñas Argon2id y cookie HttpOnly
- [ ] Conectar el frontend a `/api/auth` (equipo de frontend; ver "Para el frontend" abajo)
- [x] Verificación de correo, cambio de correo y recuperación de contraseña (falta configurar SMTP para enviarlos de verdad)
- [x] **API completa** (91 endpoints, [`docs/api.md`](docs/api.md)): perfil, cuenta y cierre de cuenta con borrado de datos, consentimientos, colorimetría guardada, avatar, fotos de prendas, marketplace, amigos y planes
- [x] Imágenes privadas, limpiadas (sin EXIF) y servidas solo a quien corresponde; token de workers obligatorio; contraseña en Redis
- [x] API del clóset (`/api/catalog`, `/api/garments`) con la regla de borrado en outfits y publicaciones
- [x] API de outfits (`/api/outfits`) con captura privada servida solo al dueño
- [x] Límite de inicios de sesión fallidos (5 por correo cada 15 minutos)
- [x] Guía del servidor Windows y script de respaldo (`infra/README.md`, `infra/windows/backup-mysql.ps1`)
- [ ] Montar el servidor en `desktop-vs5lm9k` siguiendo la guía
- [ ] Workers GPU (avatar y prendas 3D) implementando el contrato de `docs/api.md`, sección 14
- [ ] Preguntas abiertas en la sección 11 de `diccionario-datos.md`
- [ ] Cambios de frontend de la sección 9 de `diccionario-datos.md`

### Siguiente
- [ ] Integrar el trabajo 3D (`Crear_Ropa_3D_Prueba`) a este monorepo como workers de la cola
- [ ] Lo que queda de la lista de cumplimiento de `diccionario-datos.md` (aviso de privacidad final, revisión legal)
- [ ] Base compartida en `desktop-vs5lm9k` con respaldos diarios

### Para el frontend: conectar el registro y el inicio de sesión

El backend ya tiene `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` y `/api/auth/me` (2026-12-03). El frontend sigue en modo demo (`src/services/auth.js` guarda cuentas en `sessionStorage`). Pasos:

**1. Proxy en `frontend/vite.config.js`.** La sesión viaja en una cookie `HttpOnly` que el navegador solo envía si el frontend y la API parecen el mismo sitio. Hoy el frontend llama a `http://100.82.214.123:8000` desde `localhost:5173`, que son sitios distintos, así que la cookie nunca llegaría. Con el proxy, el navegador solo habla con Vite y Vite reenvía `/api` al backend:

```js
import { defineConfig, loadEnv } from 'vite'
// ...los imports actuales

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      strictPort: true,
      allowedHosts: ['.trycloudflare.com'],
      proxy: {
        // Todo /api excepto /api/internal (solo para los workers; nunca debe salir por el túnel).
        '^/api/(?!internal)': { target: env.API_PROXY_TARGET || 'http://127.0.0.1:8000', changeOrigin: true },
      },
    },
  }
})
```

En `frontend/.env`: `API_PROXY_TARGET=http://<IP-del-backend>:8000` y **quitar** `VITE_API_BASE_URL`. Ventaja extra: con un solo túnel de Cloudflare (al puerto 5173) se publica todo.

**2. Rutas relativas.** En `src/services/api.js` y `colorimetryApi.js`, cambiar `import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'` por `import.meta.env.VITE_API_BASE_URL ?? ''`, para llamar a `/api/...` en el mismo origen.

**3. Reemplazar `src/services/auth.js`** por llamadas reales. La cookie la maneja el navegador; JavaScript no la ve ni la guarda.

```js
async function request(path, options = {}) {
  const response = await fetch(path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (response.status === 204) return null
  const body = await response.json()
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Check the highlighted fields.')
  return body
}

export const registerAccount = (data) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(data) })
export const login = (email, password) => request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })
export const logout = () => request('/api/auth/logout', { method: 'POST' })
// Al cargar la app: si responde 401 no hay sesión.
export const getCurrentAccount = () => request('/api/auth/me').catch(() => null)
```

**4. Campos del formulario de registro:**

| Campo | Cuenta personal | Tienda | Reglas |
|---|---|---|---|
| `type` | `"personal"` | `"store"` | |
| `email` | sí | sí | Se guarda en minúsculas |
| `password` | sí | sí | 8 a 128 caracteres |
| `phone` | opcional | opcional | Internacional: `+525512345678` (acepta espacios y guiones) |
| `accept_privacy_notice` | sí | sí | Casilla **sin marcar por defecto**; debe ser `true` |
| `username` | sí | — | 3 a 30: letras, números, `_` o `.` |
| `name` | sí | sí | Máximo 80 |
| `birth_date` | sí | — | `"2000-05-01"`; mínimo 18 años |
| `height_cm` | sí | — | 100 a 250, un decimal |
| `description` | — | opcional | Máximo 500 |

Una tienda que manda `birth_date` u otro campo de persona recibe `422`.

**5. Respuestas.** Éxito: `201` (registro) o `200` (login, `me`) con `{uuid, type, email, phone, email_verified, person: {uuid, username, name} | null, store: {uuid, name} | null}`. Errores: `409` correo o username ya registrado; `401` credenciales incorrectas o sin sesión; `422` datos inválidos (`detail` es una lista con el campo en `loc` y el motivo en `msg`).

### Para el frontend: clóset y outfits

Referencia completa de cada endpoint: [`docs/api.md`](docs/api.md). Resumen:

Requiere sesión (primero conectar el inicio de sesión, arriba). Todo con rutas relativas y `credentials: 'include'`.

- `GET /api/catalog`: tipos de prenda (`code`, `name`, `category`, `slot`, `has_3d`), tallas (`kind`, `code`), temporadas, estilos y ocasiones. Usar los `code` en los formularios y `name` para mostrar.
- `GET /api/garments?category=top&favorite=true&season=summer&style=minimal`: el filtro "Favoritas" del clóset es `favorite=true`.
- `POST /api/garments`:
  ```json
  {"name": "White tee", "garment_type": "tshirt", "fit": "regular", "size": {"kind": "clothing", "code": "M"},
   "brand": "Acme", "primary_color_hex": "#ffffff", "secondary_color_hex": null, "is_favorite": false,
   "seasons": ["summer"], "styles": ["minimal"]}
  ```
  Solo `name` y `garment_type` son obligatorios. `fit` es `tight` | `regular` | `loose` (reemplaza Relaxed/Classic/Tailored) y la talla va separada (reemplaza el campo libre "fit o talla").
- `PATCH /api/garments/{uuid}`: mandar solo lo que cambia, p. ej. `{"is_favorite": true}`; `null` borra marca, talla o colores.
- `DELETE /api/garments/{uuid}`: responde `{"outfits_updated", "outfits_deleted", "listings_withdrawn"}` para avisar al usuario qué más cambió.
- Errores: `401` sin sesión, `403` cuenta de tienda, `404` no existe o no es tuya, `422` dato inválido (`detail`).
- Fotos: `PUT /api/garments/{uuid}/photos` (multipart `front` y opcional `back`). Si devuelve `job_id`, consultar `GET /api/jobs/{job_id}` y luego volver a pedir la prenda: `front_url`, `back_url` y `model_url` traen las URLs para `<img>` y Three.js.
- **Outfits** (`/api/outfits`): varias prendas por outfit con `layer` (0 abajo). Reemplaza `pieces: {shirt, pants…}`. Después de guardar, subir la captura del maniquí con `PUT /api/outfits/{uuid}/image` (multipart `image`) y mostrarla con `<img src="/api/outfits/{uuid}/image">`; si `has_image` es `false`, generar otra.
- `login` puede responder `429` tras 5 intentos fallidos: mostrar "Intenta más tarde".

### Para el frontend: el resto de la app
Cada pantalla y su endpoint, con detalles en [`docs/api.md`](docs/api.md):

| Pantalla | Endpoints |
|---|---|
| Perfil y ajustes | `GET/PATCH /api/profile`, `PUT/DELETE /api/profile/photo` y `/banner`, `PATCH /api/account` (teléfono), `POST /api/account/password`, `POST /api/account/email`, `POST /api/account/sessions/revoke-others` |
| Cerrar cuenta | `DELETE /api/account` con `{"password"}`. Avisar que borra todo y no se puede deshacer |
| Páginas de enlaces de correo | `/verify-email`, `/confirm-email`, `/reset-password`: leer `token` de la URL y llamar a `POST /api/auth/verify-email`, `/confirm-email-change` o `/password-reset/confirm`. "Olvidé mi contraseña": `POST /api/auth/password-reset` |
| Colorimetría | Casilla **sin marcar** de consentimiento → `POST /api/consents {"purpose": "face_photo"}`; luego `/api/colorimetry/photo` y `PUT /api/colorimetry/me` (guarda). Al volver: `GET /api/colorimetry/me`. **Ya no guardar el resultado en `localStorage`** |
| Avatar | Casilla → `POST /api/consents {"purpose": "body_photo_avatar"}`; `POST /api/avatar` (foto) → `GET /api/jobs/{job_id}` cada 2–3 s → `GET /api/avatar` y cargar `model_url`. Ajustes: `PATCH /api/avatar` |
| Privacidad | `GET /api/consents`, `DELETE /api/consents/{purpose}` (borra la colorimetría o el avatar) |
| Marketplace | Feed `GET /api/listings` (público, con filtros); vender: `POST /api/listings` → `POST .../photos` → `PATCH {"status": "published"}`; `GET /api/listings/mine`; favoritos `PUT/DELETE /api/favorites/listings/{uuid}` |
| Tiendas | `GET /api/stores`, `GET /api/stores/{uuid}`, sus publicaciones con `GET /api/listings?store=<uuid>`, favoritas con `/api/favorites/stores` |
| Amigos | Buscar `GET /api/people?q=`, perfil `GET /api/people/{username}` (trae `relation`), `POST /api/friends/{username}`, `GET /api/friends/requests`, `.../accept`, `.../reject`, `DELETE /api/friends/{username}` |
| Planes | `GET/POST /api/plans`, `POST /api/plans/{uuid}/respond`, invitar `POST /api/plans/{uuid}/participants` |

Las imágenes se muestran con la URL que da la API (`photo_url`, `front_url`, `photos[i]`...) en `<img src>`: el navegador manda la cookie solo, por el proxy de Vite.

### Paso único después de hacer pull: contraseña de Redis (2026-12-03)
Redis ahora exige contraseña, porque los workers se conectan a él por Tailscale. `docker compose` no arranca hasta que la pongas:

1. Genera una: `python -c "import secrets; print(secrets.token_hex(24))"`.
2. En `infra/.env` agrega `REDIS_PASSWORD=<la contraseña>`.
3. En `backend/.env` (y en el `.env` de cada worker) cambia `REDIS_URL` a `redis://:<la contraseña>@<IP>:6379/0`. Fíjate en los dos puntos antes de la contraseña.
4. En `backend/.env` pon un `INTERNAL_WORKER_TOKEN` (otra contraseña generada igual). Ahora es obligatorio para los workers.
5. Recrea Redis: `docker compose -f infra/docker-compose.yml up -d --wait redis`.

### Paso único después de hacer pull (2026-12-03)
El usuario de migraciones de MySQL ahora se llama `ondressme_migrator`. Si ya habías creado MySQL en tu computadora y no tiene datos, vuelve a crearlo:

```bash
docker compose -f infra/docker-compose.yml rm -sf mysql
docker volume rm infra_mysql-data
# en infra/.env renombra MYSQL_MIGRA_PASSWORD a MYSQL_MIGRATOR_PASSWORD ANTES de iniciarlo
docker compose -f infra/docker-compose.yml up -d --wait mysql
```
