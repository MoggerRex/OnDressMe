# Servidor central en Windows (`desktop-vs5lm9k`)

Guía paso a paso para dejar funcionando la computadora central: MySQL y Redis en Docker, la API en Python y los respaldos. Los comandos son de **PowerShell** salvo que se indique otra cosa.

> **Estado:** los comandos de Docker, MySQL, respaldo y restauración se probaron en Linux, y el contenedor es el mismo en Windows. Los pasos propios de Windows (instalación, firewall, Programador de tareas, `backup-mysql.ps1`) **no se han probado todavía en `desktop-vs5lm9k`**: al hacerlo, marca aquí lo que funcionó y corrige lo que no.

## Qué va a correr en esta computadora

```text
                       desktop-vs5lm9k (Windows, siempre encendida)
 ┌──────────────────────────────────────────────────────────────────────────┐
 │  Docker Desktop (dentro de WSL 2, Linux)       Python (Windows)           │
 │  ┌──────────────┐  ┌──────────────┐            ┌──────────────────────┐   │
 │  │ MySQL 8.4    │  │ Redis 7      │ ◄────────  │ API FastAPI (uvicorn)│   │
 │  │ 127.0.0.1:3307│ │ IP-Tailscale │           │ :8000                │   │
 │  └──────────────┘  └──────▲───────┘            └──────────▲───────────┘   │
 └───────────────────────────┼───────────────────────────────┼───────────────┘
              cola de jobs   │        fotos y resultados     │  Tailscale (100.x.x.x)
                             └──── Workers GPU (avatar, prendas) ────┘
```

- **MySQL** escucha solo en `127.0.0.1`: únicamente la API, en la misma computadora, puede hablar con él.
- **Redis** escucha en la IP de Tailscale, **con contraseña**: los workers GPU toman los jobs de su cola.
- **La API** escucha en el puerto 8000. Los workers bajan las fotos y suben los resultados por ella, con `X-Worker-Token`. El firewall solo deja entrar direcciones de Tailscale.
- **Nada se publica a internet** salvo, durante la presentación, el túnel de Cloudflare al frontend (sección 10).

## 1. Requisitos

- Windows 10 22H2 o Windows 11, 64 bits, con una cuenta de administrador.
- Virtualización activada en la BIOS (en el Administrador de tareas → Rendimiento → CPU debe decir "Virtualización: Habilitado").
- Tailscale instalado y conectado a la red del equipo.
- Unos 20 GB libres (imágenes de Docker, datos y respaldos).

## 2. WSL 2 y Docker Desktop

Docker necesita Linux; en Windows lo da **WSL 2** (Windows Subsystem for Linux).

1. En PowerShell **como administrador**:
   ```powershell
   wsl --install
   ```
   Reinicia cuando lo pida. Comprueba con `wsl --status` que diga "Versión predeterminada: 2".
2. Descarga e instala **Docker Desktop** desde docker.com. En el instalador deja marcada la opción **"Use WSL 2 instead of Hyper-V"**.
3. Abre Docker Desktop → **Settings**:
   - **General → "Start Docker Desktop when you sign in to your computer"**: activado.
   - **Resources**: 4 GB de memoria bastan para MySQL y Redis.
4. Comprueba en una PowerShell normal:
   ```powershell
   docker version
   docker compose version
   docker run --rm hello-world
   ```

### Que la computadora siga encendida
- **Docker Desktop solo arranca cuando alguien inicia sesión en Windows.** Tras un reinicio, alguien debe entrar a la cuenta (o configurar inicio de sesión automático, que es menos seguro si otras personas tienen acceso físico).
- Desactiva la suspensión con la computadora conectada:
  ```powershell
  powercfg /change standby-timeout-ac 0
  powercfg /change hibernate-timeout-ac 0
  ```
- En Windows Update → Opciones avanzadas → **Horas activas**, pon el horario en que más se use, para que no se reinicie durante una presentación.

## 3. Herramientas: Git y Python

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.14 -e
```

Cierra y abre PowerShell para que reconozca los comandos. Comprueba con `git --version` y `py --version`.

> Usamos Python 3.14 como en Linux. Si `pip install` falla con MediaPipe u OpenCV, instala Python 3.12 (`winget install --id Python.Python.3.12 -e`) y usa `py -3.12` en el paso 6: el backend también funciona ahí.

## 4. Descargar el proyecto

```powershell
cd $env:USERPROFILE
git clone https://github.com/MoggerRex/OnDressMe.git
cd OnDressMe
git switch backend
```

El archivo `.gitattributes` del repositorio hace que el script de MySQL (`infra/mysql/init/01-users.sh`) conserve los finales de línea de Linux. Si alguna vez ves el error `/bin/bash^M: bad interpreter`, vuelve a clonar el repositorio.

## 5. Contraseñas y arranque de MySQL y Redis

1. Copia la plantilla de configuración:
   ```powershell
   Copy-Item infra\.env.example infra\.env
   notepad infra\.env
   ```
2. Genera **cuatro contraseñas nuevas**, distintas a las de tu computadora Linux. Corre esto cuatro veces:
   ```powershell
   py -c "import secrets; print(secrets.token_hex(24))"
   ```
3. En `infra\.env` deja así las líneas (con tus contraseñas):
   ```ini
   REDIS_BIND_IP=<IP-Tailscale-de-Windows>
   REDIS_PASSWORD=<contraseña 4>
   MYSQL_BIND_IP=127.0.0.1
   MYSQL_PORT=3307
   MYSQL_ROOT_PASSWORD=<contraseña 1>
   MYSQL_MIGRATOR_PASSWORD=<contraseña 2>
   MYSQL_APP_PASSWORD=<contraseña 3>
   ```
   **Nunca subas este archivo a git** (ya está en `.gitignore`) ni pegues las contraseñas en chats. Guarda una copia en un gestor de contraseñas del equipo: sin la de root no se pueden hacer respaldos.
4. Arranca los dos servicios:
   ```powershell
   docker compose -f infra\docker-compose.yml up -d --wait
   docker compose -f infra\docker-compose.yml ps
   ```
   Ambos deben decir `running`, y MySQL `(healthy)`. La primera vez tarda uno o dos minutos: descarga las imágenes y crea los usuarios.

Si MySQL nunca queda *healthy*, revisa `docker compose -f infra\docker-compose.yml logs mysql`. Casi siempre es una variable que falta en `infra\.env`. Corrígela y vuelve a crear el volumen (borra los datos, así que solo al principio):
```powershell
docker compose -f infra\docker-compose.yml rm -sf mysql
docker volume rm infra_mysql-data
docker compose -f infra\docker-compose.yml up -d --wait mysql
```

## 6. La API (backend)

1. Entorno virtual e instalación:
   ```powershell
   cd backend
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   Si `Activate.ps1` da un error de "ejecución de scripts deshabilitada", corre una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y repite.
2. Configuración:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
   Cambia estas líneas (las contraseñas son las de `infra\.env`):
   ```ini
   REDIS_URL=redis://:<contraseña 4>@<IP-Tailscale-de-Windows>:6379/0
   DATABASE_URL=mysql+pymysql://ondressme_app:<contraseña 3>@127.0.0.1:3307/ondressme?charset=utf8mb4
   MIGRATIONS_DATABASE_URL=mysql+pymysql://ondressme_migrator:<contraseña 2>@127.0.0.1:3307/ondressme?charset=utf8mb4
   INTERNAL_WORKER_TOKEN=<otra contraseña generada con secrets.token_hex(24)>
   CORS_ORIGINS=http://localhost:5173
   COOKIE_SECURE=false
   ```
   El mismo `INTERNAL_WORKER_TOKEN` va en `WORKER_TOKEN` de cada worker GPU, y el mismo `REDIS_URL` en el suyo. Sin token, los endpoints de los workers responden `503`.
3. Crea las tablas (aplica todas las migraciones):
   ```powershell
   alembic upgrade head
   alembic current
   ```
   `alembic current` debe terminar en `(head)`.
4. Pruebas (opcional, recomendado la primera vez): `pip install -r requirements-dev.txt` y luego `python -m pytest -q`. Las pruebas de base de datos usan transacciones que se deshacen: no dejan datos.
5. Arranca la API:
   ```powershell
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   En otra PowerShell: `curl.exe http://127.0.0.1:8000/health` debe responder `{"status":"ok",...}`. La documentación interactiva queda en `http://127.0.0.1:8000/docs` (ver [`docs/api.md`](../docs/api.md)).

   La primera vez Windows pregunta si Python puede usar la red: permite solo **redes privadas**, y luego aplica la regla de la sección 7.

## 7. Firewall: solo Tailscale

`--host 0.0.0.0` hace que la API escuche en todas las interfaces. Esta regla deja entrar al puerto 8000 **solo** desde direcciones de Tailscale (`100.64.0.0/10`). En PowerShell **como administrador**:

```powershell
New-NetFirewallRule -DisplayName "OnDressMe API (solo Tailscale)" -Direction Inbound -Protocol TCP -LocalPort 8000 -RemoteAddress 100.64.0.0/10 -Action Allow
```

Si al permitir Python en el paso anterior Windows creó reglas que abren el puerto a todas las redes, desactívalas en "Firewall de Windows con seguridad avanzada" → Reglas de entrada → "python".

Prueba desde tu Linux: `curl http://<IP-Tailscale-de-Windows>:8000/health`.

Redis, para los workers (solo Tailscale):
```powershell
New-NetFirewallRule -DisplayName "OnDressMe Redis (solo Tailscale)" -Direction Inbound -Protocol TCP -LocalPort 6379 -RemoteAddress 100.64.0.0/10 -Action Allow
```
Cuidado: si Tailscale aún no está conectado cuando arranca Docker, Redis no puede usar esa IP y no arranca. Con `restart: unless-stopped` Docker lo reintenta; si sigue apagado, `docker compose -f infra\docker-compose.yml up -d redis` cuando Tailscale esté arriba. Prueba desde un worker: `redis-cli -u redis://:<contraseña 4>@<IP>:6379 ping` → `PONG`.

**MySQL no se abre a la red.** Se queda en `127.0.0.1`.

### Opcional: usar la base de Windows desde tu Linux
Solo si necesitas que tu API de desarrollo use la base compartida. En `infra\.env` de Windows pon `MYSQL_BIND_IP=<IP-Tailscale-de-Windows>`, recrea el contenedor (`docker compose -f infra\docker-compose.yml up -d mysql`) y agrega la regla:
```powershell
New-NetFirewallRule -DisplayName "OnDressMe MySQL (solo Tailscale)" -Direction Inbound -Protocol TCP -LocalPort 3307 -RemoteAddress 100.64.0.0/10 -Action Allow
```
Cuidado: si Tailscale aún no está conectado cuando arranca Docker, MySQL no puede usar esa IP y no arranca; reinícialo cuando Tailscale esté arriba. Nunca uses `0.0.0.0` para MySQL ni lo pongas detrás de un túnel público.

## 8. Que la API arranque sola

Docker ya reinicia MySQL y Redis (`restart: unless-stopped`). Para la API, crea `C:\OnDressMe-start-api.ps1` (fuera del repositorio):

```powershell
Set-Location "$env:USERPROFILE\OnDressMe\backend"
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 *>> "$env:USERPROFILE\ondressme-api.log"
```

Luego en el **Programador de tareas** → Crear tarea:
- **General:** nombre "OnDressMe API"; "Ejecutar solo cuando el usuario haya iniciado sesión".
- **Desencadenadores:** "Al iniciar sesión", con un retraso de 1 minuto (para que Docker y Tailscale arranquen antes).
- **Acciones:** programa `powershell.exe`, argumentos `-ExecutionPolicy Bypass -WindowStyle Hidden -File C:\OnDressMe-start-api.ps1`.
- **Configuración:** "Si la tarea falla, reiniciar cada 1 minuto", hasta 3 veces.

Los errores de la API quedan en `%USERPROFILE%\ondressme-api.log`.

## 9. Respaldos automáticos

`infra\windows\backup-mysql.ps1` crea `ondressme_AAAA-MM-DD_HHMM.sql.gz` en `%USERPROFILE%\ondressme-backups` y conserva los últimos 14.

1. Pruébalo a mano:
   ```powershell
   powershell -ExecutionPolicy Bypass -File infra\windows\backup-mysql.ps1
   ```
2. Prográmalo en el **Programador de tareas**: diario a las 03:00, acción `powershell.exe` con argumentos `-ExecutionPolicy Bypass -File C:\Users\<usuario>\OnDressMe\infra\windows\backup-mysql.ps1`.
3. **Copia los respaldos a otra computadora** (por ejemplo, una carpeta sincronizada o `scp` por Tailscale). Un respaldo en el mismo disco no sirve si el disco falla. Los respaldos contienen datos personales: no los subas a servicios públicos.

### Restaurar un respaldo
Reemplaza toda la base por la del archivo. Primero detén la API.
```powershell
docker compose -f infra\docker-compose.yml cp C:\ruta\ondressme_2026-12-03_0300.sql.gz mysql:/tmp/restore.sql.gz
docker compose -f infra\docker-compose.yml exec -T mysql sh -c 'gunzip -f /tmp/restore.sql.gz && MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot < /tmp/restore.sql && rm -f /tmp/restore.sql'
```
Luego `alembic current` en `backend` debe mostrar la misma migración que tenía el respaldo. Practícalo una vez antes de necesitarlo.

## 10. Presentación por túnel de Cloudflare

Para que los jueces vean la página sin publicar IPs ni contraseñas:
1. El equipo de frontend conecta el proxy de Vite (README principal, sección "Para el frontend").
2. En `backend\.env` pon `COOKIE_SECURE=true` y reinicia la API: el túnel usa HTTPS y la cookie de sesión debe exigirlo.
3. Abre el túnel **solo al frontend** (`cloudflared tunnel --url http://localhost:5173`). El proxy de Vite reenvía `/api` a la API y bloquea `/api/internal`.
4. Al terminar, cierra el túnel. Revisa antes la lista de cumplimiento de `docs/diccionario-datos.md`.

## 11. Actualizar cuando hay cambios en git

```powershell
cd $env:USERPROFILE\OnDressMe
git pull
powershell -ExecutionPolicy Bypass -File infra\windows\backup-mysql.ps1   # respaldo ANTES de migrar
cd backend
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
```
Después reinicia la API (en el Programador de tareas: clic derecho → Finalizar y luego Ejecutar). Si cambió `infra/docker-compose.yml`: `docker compose -f infra\docker-compose.yml up -d --wait`.

## 12. Problemas comunes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `docker: command not found` o "cannot connect to the Docker daemon" | Docker Desktop no está abierto | Ábrelo y espera a que diga "Engine running" |
| MySQL no queda *healthy* | Falta una variable en `infra\.env` | Sección 5 |
| `port is already allocated` en 3307 o 6379 | Otro MySQL/Redis instalado en Windows | Detén ese servicio o cambia `MYSQL_PORT` |
| La API: `Can't connect to MySQL server` | MySQL apagado o `DATABASE_URL` incorrecta | `docker compose ... ps`; revisa puerto 3307 y contraseña |
| La API: `Access denied for user` | Contraseña de `backend\.env` distinta a la de `infra\.env` | Cópiala de nuevo, sin espacios |
| Los workers no llegan a la API | Firewall o API escuchando solo en 127.0.0.1 | `--host 0.0.0.0` y la regla de la sección 7 |
| Los workers: `NOAUTH` o `invalid password` en Redis | `REDIS_URL` sin la contraseña o con otra | `redis://:<contraseña>@<IP>:6379/0` (con los dos puntos) |
| Los workers: `503 INTERNAL_WORKER_TOKEN is not configured` | Falta el token en `backend\.env` | Ponerlo y reiniciar la API |
| `required variable REDIS_PASSWORD is missing` | Falta en `infra\.env` | Sección 5 |
| Después de reiniciar Windows no hay nada | Nadie inició sesión | Inicia sesión; Docker y la tarea de la API arrancan solos |

## Lista final

- [ ] `docker compose -f infra\docker-compose.yml ps`: MySQL *healthy* y Redis *running*
- [ ] `alembic current` termina en `(head)`
- [ ] `curl.exe http://127.0.0.1:8000/health` responde
- [ ] Desde Linux por Tailscale: `curl http://<IP>:8000/health` responde
- [ ] Desde fuera de Tailscale el puerto 8000 **no** responde
- [ ] Respaldo manual creado y restaurado una vez
- [ ] Tareas programadas de la API y del respaldo creadas
- [ ] Tras reiniciar Windows e iniciar sesión, todo vuelve solo
