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

## Project status (English)

> From 2026-12-03 English is the team's default language. Database names and new documents are in English; older documents are still in Spanish.

| Document | Contents |
|---|---|
| [`docs/especificacion-funcional-tecnica.md`](docs/especificacion-funcional-tecnica.md) | Audit of every branch, gaps and roadmap (Spanish) |
| [`docs/data-dictionary.md`](docs/data-dictionary.md) | Every table and column, decisions and open questions |
| [`docs/database.md`](docs/database.md) | How to run MySQL with Docker on Linux and Windows |
| [`docs/aviso-privacidad.md`](docs/aviso-privacidad.md) | Privacy notice draft (Spanish, for Mexican users) |

### Done
- [x] Job contract (`shared/contracts/job.schema.json`) aligned with the backend; workers report status through the internal API
- [x] Backend starts again with MediaPipe ≥ 0.10.30; colorimetry in two steps with 12 seasonal variants
- [x] Data dictionary agreed in most areas (draft 5)
- [x] MySQL 8.4 in Docker with separate users for migrations and the API
- [x] SQLAlchemy + Alembic configured in `backend/` (no tables yet)

### In progress
- [ ] Database: first tables (`account`, `person`, `store`); remaining open questions in `data-dictionary.md` section 11
- [ ] Frontend changes listed in section 9 of `data-dictionary.md`

### Next
- [ ] Merge the 3D work (`Crear_Ropa_3D_Prueba`) into this monorepo as queue workers
- [ ] Real sign-in, private file storage and the compliance checklist in `data-dictionary.md`
- [ ] Shared database on `desktop-vs5lm9k` with daily backups

### One-time step after pulling (2026-12-03)
The MySQL migration user was renamed to `ondressme_migrator`. If you already created MySQL on your computer, it has no data yet, so recreate it:

```bash
docker compose -f infra/docker-compose.yml rm -sf mysql
docker volume rm infra_mysql-data
# in infra/.env rename MYSQL_MIGRA_PASSWORD to MYSQL_MIGRATOR_PASSWORD BEFORE starting it
docker compose -f infra/docker-compose.yml up -d --wait mysql
```
