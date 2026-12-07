# Modo central + workers

OnDressMe puede correr de dos formas. **El modo local (por defecto) no cambió**: todo en una computadora.

| Modo | Qué pasa | Cómo se elige |
|---|---|---|
| **local** | La página habla con el servidor 3D de la misma computadora (`/sam3d` → `:8000`). | `ONDRESSME_MODE=local` o sin definir. |
| **central** | La página habla con un **coordinador** que reparte la generación de avatar y de ropa entre otras computadoras (**workers**) de la misma cuenta de Tailscale. | `ONDRESSME_MODE=central` en la API de datos y en `npm run dev`. |

> Este diseño reemplaza, para estos dos trabajos, el esquema de 4 computadoras con Redis de
> `docs/architecture.md`. Ese esquema era asíncrono (crear `job_id` y consultarlo) y la página de hoy
> habla con el servidor 3D de forma síncrona (manda foto, recibe GLB). El coordinador respeta ese contrato:
> la página no cambia. No se usa Redis: bastan HTTP y la base MySQL que ya existe. La colorimetría
> (`backend/`, `:8001`) no se toca.

## Roles y qué arranca cada uno

```
Celular / navegador ──HTTPS──▶ Cloudflare ──▶ [FRONTEND]  :5173  (npm run dev + cloudflared)
                                                  │ proxy de Vite
                              ┌───────────────────┴──────────────────┐
                              │ /data                      /sam3d    │   (/color → colorimetría :8001)
                              ▼                               ▼      │
        [CENTRAL]  API de datos :8002  ◀── contiene ──  coordinador /coordinator
                       │  MySQL :3307 (Docker) + almacenamiento/        │ HTTP por Tailscale
                       ▼                                                ▼
                   admin (ventana)                         [WORKER] servidor 3D :8000  (uno por computadora)
                                                            SAM 3D Body + Blender, GPU CUDA
```

| Rol | Computadora | Arranca | Puertos |
|---|---|---|---|
| **Frontend + túnel** | la que sirve la página y corre `cloudflared` | `npm run dev` (con `ONDRESSME_MODE=central` y `ONDRESSME_DATA_API=http://<IP central>:8002`) y `cloudflared` | 5173 |
| **Central** | la que administra las IP | MySQL (Docker), API de datos con `ONDRESSME_MODE=central`. Opcional: su propio servidor 3D como respaldo | 3307 (solo local), 8002 (IP Tailscale), 8000 (respaldo local) |
| **Worker** (tantos como quieras) | cualquiera con GPU CUDA | solo el servidor 3D en modo worker (`python run_server.py`) | 8000 (solo la IP Tailscale) |

Frontend y central pueden ser la misma computadora. La central y un worker también (el servidor 3D local
de la central es el respaldo).

Colorimetría (`:8001`) sigue donde la tengas hoy; el proxy de Vite la usa igual.

## Flujo de un trabajo

1. La página pide `POST /sam3d/generate-3d` (o ajustar el maniquí, o crear una prenda desde fotos).
2. El proxy de Vite lo manda a `/coordinator/...` de la API de datos (central).
3. El coordinador elige worker: entre los **vivos y activos**, el de **menor carga**
   (`max(trabajos que la central le mandó, trabajos que él reporta) / trabajos que acepta`). Si empatan,
   el que menos lleva y luego el que lleva más tiempo sin recibir uno.
4. Manda la petición tal cual (mismo cuerpo multipart) con la cabecera `X-Worker-Token`, y devuelve a la página
   la respuesta del worker (GLB y cabeceras `X-Avatar-Id`, `X-Body-Shape`, …). Los archivos viajan dentro
   de esa misma conexión HTTP; no hay carpetas compartidas.
5. Si el trabajo crea un maniquí, la central recuerda **en qué worker vive** ese `avatar_id` y, en segundo plano,
   baja su **estado** (`GET /avatar/{id}/state`, el NPZ del cuerpo) y las medidas. Los trabajos siguientes del
   mismo maniquí (ropa, ajustes) van a ese mismo worker.
6. La página sigue guardando todo (GLB, estado, prendas) en el dispositivo y en la base, como siempre.

### Cuando algo falla

| Situación | Qué hace la central |
|---|---|
| El worker no contesta, se corta o rechaza el token | Lo marca **caído**, y reintenta el trabajo en otro worker (hasta 3 intentos). |
| El worker contesta 502/503/504 (p. ej. Blender falló) | Reintenta en otro **sin** marcarlo caído. Si todos fallan así, la página recibe ese error. |
| El worker con el cuerpo cae y el trabajo es de ropa/ajuste | Reconstruye el cuerpo en otro worker con `POST /restore-avatar` (mismo `avatar_id`, con el estado guardado) y sigue allí. |
| La central no tiene el estado del cuerpo (se reinició antes de guardarlo) | Pregunta a los workers quién lo tiene (`/worker/has-avatar/{id}`); si nadie, responde 404 y la página restaura el maniquí por su cuenta, como cuando se reinicia el servidor 3D hoy. |
| No hay workers vivos | Trabaja el servidor 3D de la propia central (`LOCAL_3D_URL`, si existe). |
| Tampoco hay servidor local | 503 con mensaje claro. |
| Un worker vuelve | La comprobación periódica (cada `WORKER_CHECK_SECONDS`, 10 s) lo marca vivo y vuelve a recibir trabajos. |

Un trabajo que ya estaba corriendo en un worker que se apaga a medias se **repite** completo en otro.
La ropa guardada en la biblioteca del worker caído (`backend-sam3d/storage/wardrobe/`) no se copia: en el
nuevo worker se vuelve a coser si hace falta (la prenda final ya la guarda la página en la base).

## Seguridad

- **Tailscale es la red.** Los workers escuchan solo en su IP `100.x` (o `127.0.0.1`), nunca en `0.0.0.0`:
  el servidor 3D en modo worker **se niega a arrancar** con `WORKER_BIND_IP=0.0.0.0` o sin token.
- **Token interno compartido** (`WORKER_TOKEN`): todo lo que llega a un worker debe traer `X-Worker-Token`
  (comparación en tiempo constante); sin él, 401. Vive en `base de datos/.env` (central) y `backend-sam3d/.env`
  (workers), ambos fuera de git. Genéralo con `python -c "import secrets; print(secrets.token_hex(24))"`.
- **Solo la central habla con los workers.** La página nunca los ve; `/coordinator/worker/*` no se reenvía.
- **Cuenta admin** (`ADMIN_USERNAME`/`ADMIN_PASSWORD` en `base de datos/.env`): se siembra al arrancar la API y
  solo se guarda su **hash Argon2**. Si cambias `ADMIN_PASSWORD` y reinicias la API, se actualiza el hash y
  se cierran sus sesiones. No es cuenta personal ni de tienda: sin maniquí, clóset ni perfil
  (`/auth/me` PATCH, `/avatar`, etc. le responden 403); su ventana solo administra workers.
- **Endpoints de administración** (`/admin/workers/*`) solo para admin (401 sin sesión, 403 para otras cuentas).
- Solo se aceptan IP del rango Tailscale (`100.64.0.0/10`) o de esta misma computadora; no se puede
  apuntar al coordinador a destinos arbitrarios.
- Pendiente conocido: `/sam3d` (y por tanto `/coordinator`) no pide sesión, igual que antes; con el túnel
  público cualquiera con el enlace puede pedir trabajos 3D.

## Configuración

`base de datos/.env` (central): `ONDRESSME_MODE`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `WORKER_TOKEN`,
`LOCAL_3D_URL`, `WORKER_CHECK_SECONDS` (ver `.env.example`).

`backend-sam3d/.env` (worker; ver `.env.example`): `ONDRESSME_MODE=worker`, `WORKER_TOKEN`,
`WORKER_BIND_IP` (IP de Tailscale), `WORKER_PORT`, `WORKER_MAX_JOBS`.

Frontend (variables de entorno al correr `npm run dev`): `ONDRESSME_MODE=central`, `ONDRESSME_DATA_API`.

## API

| Endpoint | Quién | Qué |
|---|---|---|
| `GET /admin/workers` | admin | Lista + `alive`/`total` + estado de la propia central |
| `POST /admin/workers` `{host, port, label}` | admin | Agrega y comprueba al momento |
| `PATCH /admin/workers/{id}` `{active}` | admin | Pausar / reanudar |
| `DELETE /admin/workers/{id}` | admin | Quitar |
| `POST /admin/workers/check`, `/{id}/check` | admin | Comprobar ya |
| `/coordinator/{ruta del servidor 3D}` | página (vía `/sam3d`) | Solo en modo central |
| `GET /worker/health` | central → worker | `{active, max, gpu, host}` |
| `GET /worker/has-avatar/{id}` | central → worker | `{found}` |

Tabla `worker` (`mysql/init/04-workers-admin.sql`): `host`, `port`, `label`, `active`, `status`
(`online`/`offline`/`unknown`), `last_seen_at`, `last_checked_at`, `load_active`, `load_max`, `gpu_name`,
`last_error`. La carga en vivo sale de la memoria del coordinador; la tabla guarda lo último comprobado.

## Respaldo de la base entre computadoras

La base (MySQL) y los archivos (`almacenamiento/`) viven **en la central**; de ahí sale y llega todo. Uno de
los workers hace de **computadora de respaldo**: tiene su propio MySQL en Docker y su carpeta `almacenamiento/`,
montados igual que en la central (pasos 3 de `docs/instalacion.md`). Con un comando, una copia **reescribe
por completo** la otra (base y archivos), en cualquier sentido; así nunca hay dos bases mezcladas.

En **las dos** computadoras (central y worker de respaldo):

1. Mismo `WORKER_TOKEN` en `base de datos/.env`.
2. En `.env`: `BACKUP_BIND_IP` = su IP de Tailscale, `BACKUP_PORT` (8003) y `BACKUP_HOST` = la IP de la **otra**.
3. Arrancar el agente: `.\.venv\Scripts\python -m respaldo.servidor` (desde `base de datos`).

Comandos (se corren desde `base de datos`; la «otra» es `BACKUP_HOST` o `--host <IP>`):

```powershell
.\.venv\Scripts\python -m respaldo estado    # ¿responde el agente de la otra?
.\.venv\Scripts\python -m respaldo enviar    # mi base y mis archivos REESCRIBEN los de la otra
.\.venv\Scripts\python -m respaldo traer     # los de la otra REESCRIBEN los míos
```

Central → respaldo: `enviar` desde la central. Respaldo → central: `traer` desde la central (o `enviar` desde
el worker). Pide escribir `SOBRESCRIBIR` (`--yes` lo omite). Antes de reescribir, la computadora destino guarda lo
que tenía en `respaldos/anterior/` (volcado SQL + sus archivos; solo la última vez, por si fue la copia equivocada).

- La copia es un `.tar` con `dump.sql` (mysqldump consistente) y `almacenamiento/`; viaja por HTTP sobre Tailscale
  con el token, y el agente rechaza rutas peligrosas dentro del archivo.
- **Apaga la API de datos de la computadora que se va a reescribir** antes de correr el comando y vuélvela a
  encender después (las sesiones y todo lo demás vienen en la copia; el admin se vuelve a sembrar desde su `.env`).
- Una computadora de respaldo puede convertirse en central: apunta el proxy/túnel a ella y arranca su API.
- No es una réplica en vivo: es una copia cuando tú lo ordenas.

## Pruebas

```powershell
cd "base de datos"
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest tests -q
```

Cubren la elección por carga, el reintento, el worker caído, la reconstrucción del cuerpo en otro worker,
el servidor local de respaldo, el token y la carga del modo worker. Usan `tests/fake_worker.py`, un worker
**simulado** (mismo contrato, sin GPU ni Blender) con el middleware real de `worker_mode.py`.
La copia entre computadoras se prueba con dos MySQL temporales (ver arriba): `tests/test_respaldo.py` solo cubre la seguridad del archivo.
