# Base de datos: puesta en marcha y operación

Qué se guarda: [`diccionario-datos.md`](diccionario-datos.md). Esta guía cubre cómo correr MySQL 8.4 con Docker y cómo crear tablas con Alembic.

## Cómo encajan las piezas

| Concepto | En este proyecto |
|---|---|
| **Imagen** | `mysql:8.4`: la "receta" de solo lectura, se descarga una vez de Docker Hub |
| **Contenedor** | `infra-mysql-1`: una copia en ejecución de la imagen, con su propio sistema de archivos Linux aislado |
| **Volumen** | `infra_mysql-data`: donde viven los datos. Sobrevive a borrar el contenedor; `down -v` lo borra |
| **Puerto** | `127.0.0.1:3307 → 3306`: el puerto 3307 de tu computadora llega al 3306 de MySQL dentro del contenedor |
| **Archivo compose** | `infra/docker-compose.yml`: los contenedores, escritos una vez, iguales en todas las computadoras |
| **`infra/.env`** | Contraseñas y ajustes de cada computadora. Git lo ignora; cada computadora tiene el suyo |
| **Script de inicio** | `infra/mysql/init/01-users.sh`: crea los usuarios solo la primera vez, cuando el volumen está vacío |

La imagen y el compose son iguales en todas partes; solo cambia `infra/.env`. El contenedor siempre corre Linux, incluso en Windows (Docker Desktop lo corre dentro de WSL 2), así que MySQL se comporta igual en las dos computadoras.

## 1. Desarrollo (Linux)

Desde la raíz del repositorio:

```bash
cp -n infra/.env.example infra/.env
openssl rand -hex 24      # córrelo tres veces, una por contraseña
nano infra/.env           # pega las tres contraseñas MYSQL_*; pon REDIS_BIND_IP=127.0.0.1
docker compose -f infra/docker-compose.yml up -d --wait mysql
docker compose -f infra/docker-compose.yml ps
```

Abrir una consola de MySQL (pide `MYSQL_MIGRATOR_PASSWORD`):

```bash
docker compose -f infra/docker-compose.yml exec mysql mysql -h127.0.0.1 -uondressme_migrator -p ondressme
```

| Usuario | Para qué |
|---|---|
| `root` | Solo emergencias y respaldos |
| `ondressme_migrator` | Alembic: crea y modifica tablas |
| `ondressme_app` | La API: lee y escribe filas; no puede borrar tablas |

| Acción | Comando (anteponer `docker compose -f infra/docker-compose.yml`) |
|---|---|
| Detener sin perder datos | `stop mysql` |
| Iniciar | `up -d mysql` |
| Ver errores | `logs mysql` |
| Borrar MySQL y sus datos (conserva Redis) | `rm -sf mysql` y luego `docker volume rm infra_mysql-data` |

**Cuidado:** `down -v` borra **todos** los datos, Redis incluido. Los usuarios se crean solo la primera vez: cambiar una contraseña en `.env` después no la cambia en MySQL.

Si `up --wait` nunca dice *Healthy*, corre `logs mysql`. El healthcheck inicia sesión como `ondressme_app`, así que falla cuando `01-users.sh` no creó los usuarios (casi siempre por una variable que falta en `infra/.env`). Corrige el `.env` y vuelve a crear el volumen.

## 2. Conectar el backend

`backend/.env` necesita dos URLs con las contraseñas de `infra/.env` (plantilla en `backend/.env.example`):

| Variable | Usuario | La usa |
|---|---|---|
| `DATABASE_URL` | `ondressme_app` | La API (`app/database/session.py`) |
| `MIGRATIONS_DATABASE_URL` | `ondressme_migrator` | Alembic (`migrations/env.py`) |

## 3. Migraciones (Alembic)

Desde `backend/`, con el entorno virtual activo.

| Paso | Comando |
|---|---|
| 1. Escribir o cambiar un modelo en `app/database/models/` e importarlo en su `__init__.py` | — |
| 2. Generar la migración comparando los modelos con MySQL | `alembic revision --autogenerate -m "create person"` |
| 3. **Leer** el archivo generado en `migrations/versions/` y corregirlo si hace falta | — |
| 4. Ver el SQL sin ejecutarlo | `alembic upgrade head --sql` |
| 5. Aplicarla | `alembic upgrade head` |
| Deshacer la última (solo en desarrollo) | `alembic downgrade -1` |
| ¿En qué migración está esta base? | `alembic current` |
| ¿Coinciden los modelos y la base? | `alembic check` |

Autogenerate solo crea estructura. Los **datos iniciales** de un catálogo se agregan a mano en la migración con `op.bulk_insert`, escritos literalmente (sin importar código de la app), para que la migración dé siempre el mismo resultado.

**Índices:** cada llave foránea, `unique` y PK ya crea su índice. Agrega uno a mano (`Index(...)` en `__table_args__`) solo para una consulta frecuente que filtra u ordena por columnas sin índice, y confírmalo con `EXPLAIN SELECT ...` (columna `key`).

**Índices funcionales** (sobre una expresión, como `uq_friendship_pair`): Alembic no sabe leerlos de vuelta desde MySQL, así que `migrations/env.py` omite compararlos cuando ya existen. Si cambias uno, escribe la migración a mano.

Alembic guarda en la tabla `alembic_version` la última migración aplicada; así cada computadora sabe cuáles le faltan.

**Si una migración falla a la mitad:** MySQL no deshace los `CREATE TABLE` que sí alcanzaron a correr y Alembic no la marca como aplicada, así que reintentar falla con *"Table already exists"*. Revisa el error original, borra a mano las tablas que quedaron (si están vacías), corrige y vuelve a correr. Pasó con `size.system` el 2026-12-03.

El autogenerado es un borrador, no la verdad. No detecta columnas renombradas (ve un borrado y un alta, y se pierden los datos) y puede no ver cambios en `CHECK` o valores por defecto.

| Archivo | Función |
|---|---|
| `app/database/base.py` | `Base`, nombres de restricciones y columnas compartidas `PublicUuid`, `Timestamps`, `SoftDelete` |
| `app/database/models/` | Un archivo por tabla (`account.py`, `person.py`, `store.py`). `_profile.py` tiene las columnas de foto y banner que comparten `person` y `store` |
| `app/database/session.py` | Conexión de la API; `get_session` es la dependencia de FastAPI |
| `migrations/versions/` | Migraciones, en git, aplicadas en orden |

## 4. Computadora central (Windows, `desktop-vs5lm9k`)

La base compartida, siempre encendida. No trae los datos de prueba de Linux: Alembic crea las mismas tablas, vacías.

1. Instalar Docker Desktop (con WSL 2). Activar "Start Docker Desktop when you sign in" y desactivar la suspensión de Windows.
2. `git pull` y agregar las variables `MYSQL_*` a `infra\.env`, con contraseñas **distintas** a las de desarrollo. Conservar las de Redis.
3. `docker compose -f infra/docker-compose.yml up -d --wait mysql`
4. Llenar `backend\.env` y correr `alembic upgrade head` en esa computadora.

`restart: unless-stopped` vuelve a levantar MySQL tras un reinicio, siempre que Docker Desktop arranque.

### Conectarse desde tu computadora Linux

| Dónde corre la API | `MYSQL_BIND_IP` en Windows | Host en `DATABASE_URL` |
|---|---|---|
| En la misma Windows | `127.0.0.1` (cerrado a la red) | `127.0.0.1:3307` |
| En Linux, contra la base de Windows | La IP de Tailscale de Windows | Esa IP `:3307` |

En el segundo caso, permitir el puerto 3307 en el Firewall de Windows **solo para la interfaz de Tailscale**. Nunca usar `0.0.0.0` ni poner MySQL detrás de un túnel público. Cada computadora tiene su propio `backend/.env` con su propia `DATABASE_URL`.

### Respaldos (pide la contraseña de root)

```powershell
docker compose -f infra/docker-compose.yml exec mysql sh -c 'mysqldump -uroot -p --single-transaction --databases ondressme --result-file=/tmp/ondressme.sql'
docker compose -f infra/docker-compose.yml cp mysql:/tmp/ondressme.sql ./ondressme.sql
```

Saca el archivo del repositorio y cópialo a otra computadora. Aún no está automatizado.

## 5. Cuentas y sesiones (API)

| Endpoint | Qué hace |
|---|---|
| `POST /api/auth/register` | Crea `account` + `person` o `store` + `consent` (aviso vigente) en una transacción y abre sesión. `409` si el correo o el username ya existen |
| `POST /api/auth/login` | Revisa la contraseña (Argon2id) y abre sesión. Mismo `401` para correo inexistente y contraseña incorrecta |
| `POST /api/auth/logout` | Llena `revoked_at` de la sesión y borra la cookie |
| `GET /api/auth/me` | La cuenta de la sesión actual, o `401` |

Ejemplo de registro personal:
```json
{"type": "personal", "email": "ana@example.com", "password": "al menos 8", "accept_privacy_notice": true,
 "username": "ana_c", "name": "Ana", "birth_date": "2000-05-01", "height_cm": "165.5", "phone": "+525512345678"}
```
Una tienda manda `"type": "store"`, `name` y opcionalmente `description`, sin datos de persona.

- **La sesión viaja en la cookie `odm_session`**: `HttpOnly` (JavaScript no puede leerla, así un XSS no la roba), `SameSite=Lax` (protege contra CSRF) y `Secure` si `COOKIE_SECURE=true` (obligatorio por HTTPS/túnel). En la base solo queda el SHA-256 del token.
- **Endpoints privados nuevos:** `account: Annotated[Account, Depends(current_account)]` (en `app/api/auth.py`) devuelve la cuenta o responde `401`.
- **Pruebas:** `test_auth_api.py` corre contra MySQL dentro de una transacción que se deshace al final; si MySQL está apagado, se omiten.

**Conectar el frontend:** instrucciones paso a paso en el README, sección "Para el frontend: conectar el registro y el inicio de sesión". Le toca al equipo de frontend.

**Pendiente en el backend:** verificar correo y recuperar contraseña (requieren enviar correos), límite de intentos de inicio de sesión, cambiar correo y contraseña, borrar cuenta.

## 6. Clóset (API)

| Endpoint | Qué hace |
|---|---|
| `GET /api/catalog` | Catálogos por `code` (público) |
| `GET /api/garments` | Prendas activas de la persona; filtros `category`, `garment_type`, `favorite`, `season`, `style`; recientes primero |
| `POST /api/garments` | Crea. `model_status` = `processing`, o `unsupported` si el tipo no tiene 3D |
| `GET`, `PATCH`, `DELETE /api/garments/{uuid}` | Ver, cambiar solo lo enviado, soft delete |

- Solo cuentas `personal` (`current_person`); una tienda recibe `403`. Una prenda ajena responde `404`.
- Las tallas deben coincidir con el tipo: calzado con `shoes`, ropa con `clothing`; `one_size` sirve para ambos.
- **`DELETE` aplica la regla de borrado** en la misma transacción: los outfits con la prenda pierden su captura (se borra el archivo), los que se quedan sin prendas activas reciben `deleted_at`, y sus publicaciones `draft`/`published` pasan a `withdrawn`. Los enlaces de `outfit_garment` se conservan.
- La lista usa `selectinload`: 8 consultas SQL sin importar cuántas prendas haya (sin problema "N+1").
- **Aún no:** fotos y modelo 3D (falta integrar el pipeline de `Crear_Ropa_3D_Prueba`), restaurar prendas borradas, paginación.

## 7. Más documentación

- Uso de toda la API: [`api.md`](api.md).
- Montar la computadora central Windows paso a paso: [`infra/README.md`](../infra/README.md) (amplía la sección 4 de esta guía).
- Archivos privados de usuarios: `backend/private/` (`PRIVATE_STORAGE_PATH`), ignorado por git y **no** publicado en `/storage`.

## Git: integrar cambios del equipo

Si `git pull` dice *"You have divergent branches"*, tú y alguien más tienen commits que el otro no tiene. Configúralo una vez:

```bash
git config pull.rebase true
```

Así `git pull` pone tus commits locales encima de los del remoto, en línea recta. Si dos personas cambiaron las mismas líneas de un archivo, git se detiene, marca el conflicto, lo corriges, `git add <archivo>` y `git rebase --continue`.

## Estado

- [x] MySQL 8.4 en Docker con usuarios de privilegio mínimo, probado en Linux (2026-12-02)
- [x] Usuario de migraciones renombrado a `ondressme_migrator`; el healthcheck revisa que existan los usuarios (2026-12-03)
- [x] SQLAlchemy 2.1 + Alembic 1.20 + PyMySQL en `backend/`, probado contra MySQL (2026-12-03)
- [x] Primera migración: `account` (2026-12-03, revisión `110df08f71ff`)
- [x] Segunda migración: `person` y `store` (2026-12-03, revisión `c49ce004a8d5`)
- [x] Tercera migración: `account_token`, `account_session`, `privacy_notice`, `consent` (2026-12-03, revisión `5b3daaeeb39b`)
- [x] Cuarta migración: `avatar`, `color_season`, `color_variant`, `colorimetry`, con los catálogos llenos (2026-12-03, revisión `24394785b821`)
- [x] Quinta migración: catálogos de prendas (`category`, `garment_type`, `size`, `season`, `style`, `occasion`), `garment` y sus puentes (2026-12-03, revisión `f44d6477fdba`)
- [x] Sexta migración: `outfit` y `outfit_garment` (2026-12-03, revisión `b95edf50d061`)
- [x] Séptima migración: `listing`, `listing_photo`, `favorite_listing`, `favorite_store` (2026-12-03, revisión `622aadd06181`)
- [x] Octava migración: `friendship`, `plan`, `plan_participant` (2026-12-03, revisión `1aeefd93ef56`). **Esquema completo: 29 tablas**
- [x] Migración de datos: aviso de privacidad v0.2 (revisión `0c70ee75e8ff`)
- [x] Registro, inicio y cierre de sesión en la API, con pruebas contra MySQL (2026-12-03)
- [ ] Conectar el frontend (proxy de Vite + `services/auth.js`): instrucciones en el README, a cargo del equipo de frontend
- [x] API del clóset con la regla de borrado de prendas en outfits y publicaciones (2026-12-03)
- [x] API de outfits con captura privada; límite de inicios de sesión (2026-12-03)
- [x] API completa (2026-12-03): cuenta, perfil, consentimientos, colorimetría guardada, avatar, fotos de prendas, marketplace y social. Ver [`api.md`](api.md)
- [ ] Workers GPU que implementen el contrato de jobs privados (`api.md`, sección 14)
- [ ] Tablas de las preguntas abiertas que se aprueben (p. ej. `block`)
- [ ] Base compartida en `desktop-vs5lm9k`
- [ ] Respaldo diario automático
