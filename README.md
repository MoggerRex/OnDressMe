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

### Hecho
- [x] Contrato de jobs (`shared/contracts/job.schema.json`) alineado con el backend; los workers reportan estado por la API interna
- [x] El backend arranca con MediaPipe ≥ 0.10.30; colorimetría en dos pasos con 12 variantes estacionales
- [x] Diccionario de datos acordado en la mayoría de las áreas
- [x] MySQL 8.4 en Docker con usuarios separados para migraciones y API
- [x] SQLAlchemy + Alembic en `backend/`; **las 29 tablas del diccionario creadas** en 8 migraciones, con catálogos llenos

### En curso
- [x] API de registro, inicio y cierre de sesión (`/api/auth/*`) con contraseñas Argon2id y cookie HttpOnly
- [ ] Conectar el frontend a `/api/auth` (proxy de Vite; detalles en `docs/base-datos.md` §5)
- [ ] Verificación de correo, recuperación de contraseña y límite de intentos
- [ ] API del clóset, outfits, colorimetría y marketplace sobre la base
- [ ] Preguntas abiertas en la sección 11 de `diccionario-datos.md`
- [ ] Cambios de frontend de la sección 9 de `diccionario-datos.md`

### Siguiente
- [ ] Integrar el trabajo 3D (`Crear_Ropa_3D_Prueba`) a este monorepo como workers de la cola
- [ ] Inicio de sesión real, almacenamiento privado de archivos y la lista de cumplimiento de `diccionario-datos.md`
- [ ] Base compartida en `desktop-vs5lm9k` con respaldos diarios

### Paso único después de hacer pull (2026-12-03)
El usuario de migraciones de MySQL ahora se llama `ondressme_migrator`. Si ya habías creado MySQL en tu computadora y no tiene datos, vuelve a crearlo:

```bash
docker compose -f infra/docker-compose.yml rm -sf mysql
docker volume rm infra_mysql-data
# en infra/.env renombra MYSQL_MIGRA_PASSWORD a MYSQL_MIGRATOR_PASSWORD ANTES de iniciarlo
docker compose -f infra/docker-compose.yml up -d --wait mysql
```
