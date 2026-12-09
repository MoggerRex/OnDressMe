# Instalar OnDressMe en otra computadora

Guía para dejar todo el proyecto funcionando en una computadora nueva (Windows) a partir de la rama
`Aplicacion_web`. Probado con Windows 11, GPU NVIDIA RTX 4050 (6 GB), Docker Desktop, Node 22,
Python 3.11 (API de datos y colorimetría) y Python 3.10 (servidor 3D).

## 0. Qué lleva git y qué no

Git lleva el código. **No** lleva lo siguiente, y hay que ponerlo en cada computadora:

| Falta | Qué es | Dónde se resuelve |
|---|---|---|
| `base de datos/.env` | Contraseñas de MySQL y de la API | Paso 3 |
| `frontend/.env.local` | Dónde están los backends | Paso 7 |
| `backend-sam3d/sam-3d-body/` | Repositorio de Meta (se clona aparte) | Paso 5 |
| Pesos de SAM 3D Body (2.3 GB) | Se bajan de Hugging Face (acceso con solicitud) | Paso 5 |
| 3 modelos `.onnx` (~450 MB) | Silueta, fondo verde y profundidad | Paso 5 |
| Entornos de Python y `node_modules` | Se crean con `pip` / `npm` | Pasos 3 a 7 |
| Blender 4.2 | Simula las prendas | Paso 5 |
| `almacenamiento/` y los datos de MySQL | Cuentas, maniquíes y ropa ya creados | Paso 4 (opcional) |

## 1. Requisitos

- **GPU NVIDIA con CUDA.** SAM 3D Body no arranca sin ella. Con 6 GB de memoria funciona.
- **Docker Desktop** (para MySQL), abierto antes de empezar.
- **Node.js 20 o más nuevo.**
- **Python 3.11** (`py -3.11`) para la API de datos y la de colorimetría.
- **Miniconda** para el servidor 3D (Python 3.10).
- **Blender 4.2** en `C:\Program Files\Blender Foundation\Blender 4.2\`. Si está en otra ruta, define
  `ONDRESSME_BLENDER_PATH` con la ruta a `blender.exe`.
- **Git**, y una cuenta de Hugging Face (paso 5).

## 2. Bajar el proyecto

```powershell
git clone -b Aplicacion_web https://github.com/MoggerRex/OnDressMe.git
cd OnDressMe
```

Si ya lo tienes clonado: `git fetch` y `git checkout Aplicacion_web`.

## 3. Base de datos (Docker) y API de datos (:8002)

Desde la carpeta `base de datos`:

```powershell
cd "base de datos"
Copy-Item .env.example .env
```

Abre `.env` y llena `MYSQL_ROOT_PASSWORD` y `MYSQL_APP_PASSWORD`. Genera cada una con:

```powershell
python -c "import secrets; print(secrets.token_hex(24))"
```

Arranca MySQL. La primera vez crea la base `ondressme` con los scripts de `mysql/init/` (esquema, cambios
de OnDressMe y faldas):

```powershell
docker compose up -d
```

Comprueba que está sano (tarda unos segundos la primera vez; debe decir `healthy`):

```powershell
docker compose ps
```

Crea el entorno de la API y arráncala:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn api.main:app --host 127.0.0.1 --port 8002
```

Comprueba <http://127.0.0.1:8002/health>: debe responder `{"status":"ok","database":"ok",...}`.

Notas:
- Los scripts de `mysql/init/` **solo corren con el volumen vacío**. Para empezar de cero (borra todo):
  `docker compose down -v` y luego `docker compose up -d`.
- Si cambias las contraseñas de `.env` después de crear la base, MySQL conserva las anteriores: borra el
  volumen con el comando de arriba.
- `.env` tiene una copia de las contraseñas en texto: no lo subas a git (ya está ignorado).

## 4. Llevar tus datos de la otra computadora (opcional)

Sirve para conservar cuentas, maniquíes, ropa y outfits. Si empiezas de cero, salta este paso y crea una
cuenta nueva en la página.

**En la computadora de origen**, con MySQL encendido. Usa `cmd` para el volcado: el `>` de PowerShell
guarda el archivo en UTF-16 y se rompe al restaurarlo.

```powershell
cmd /c 'docker exec ondressme-mysql sh -c "MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysqldump -uroot --default-character-set=utf8mb4 ondressme" > respaldo.sql'
```

Copia `respaldo.sql` y la carpeta `almacenamiento/` completa (los GLB y fotos) a la computadora nueva.

**En la nueva**, con MySQL ya arriba (paso 3) y la carpeta `almacenamiento/` en la raíz del proyecto:

```powershell
Get-Content .\respaldo.sql -Raw -Encoding utf8 | docker exec -i ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot ondressme'
```

El respaldo reemplaza las tablas (`DROP TABLE` + `CREATE TABLE`), así que puedes restaurarlo sobre la base
que creó el paso 3: lo que tuviera esa base se pierde.

La base guarda **rutas relativas**, así que `almacenamiento/` puede estar en otra carpeta o disco: cambia
`STORAGE_PATH` en `.env`.

## 5. Servidor 3D (:8000): SAM 3D Body + Blender

Es la parte pesada. Procesa el maniquí y las prendas; necesita la GPU.

**5.1 Entorno de Python** (en una terminal de Anaconda / Miniconda):

```powershell
conda create -n sam3d python=3.10 -y
conda activate sam3d
pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu121
pip install -r backend-sam3d\requirements.txt
```

Comprueba que ve la GPU: `python -c "import torch; print(torch.cuda.is_available())"` debe imprimir `True`.

**5.2 Repositorio de SAM 3D Body.** Va dentro de `backend-sam3d/` y se usó este commit:

```powershell
git clone https://github.com/facebookresearch/sam-3d-body.git backend-sam3d\sam-3d-body
git -C backend-sam3d\sam-3d-body checkout b5c765a0d89d789985e186d396315e7590887b94
```

**5.3 Pesos del modelo.** Están en Hugging Face y requieren permiso:
1. Crea una cuenta en <https://huggingface.co> y pide acceso en
   <https://huggingface.co/facebook/sam-3d-body-vith> (la aprobación puede tardar).
2. Crea un token de lectura en Settings → Access Tokens y entra con él:
   ```powershell
   hf auth login
   ```
3. La primera vez que arranca el servidor baja ~2.3 GB a `~\.cache\huggingface`.

**5.4 Modelos `.onnx`.** Sin ellos el servidor arranca, pero esas funciones (silueta, medida del busto y
fondo de las fotos de prendas) no se aplican. Lo más seguro es **copiarlos de la computadora donde ya funcionan** (tamaños aproximados):

| Archivo | Ruta | Tamaño | Para qué |
|---|---|---|---|
| `u2net_human_seg.onnx` | `~\.rembg\models\u2net_human_seg\` | 176 MB | Silueta de la persona (complexión) |
| `isnet-general-use.onnx` | `~\.rembg\models\isnet-general-use\` | 179 MB | Fondo de las fotos de prendas |
| `depth_anything_v2_small.onnx` | `~\.ondressme\models\` | 99 MB | Relieve de la foto (busto) |

`~` es la carpeta de usuario (`C:\Users\<tu usuario>`). Se pueden guardar en otra ruta con las variables
`ONDRESSME_SEGMENTATION_MODEL` y `ONDRESSME_DEPTH_MODEL`.

**5.5 Arrancar.** Con el entorno `sam3d` activo:

```powershell
cd backend-sam3d
uvicorn server:app --port 8000
```

- **No uses `--reload`** (recorre `sam-3d-body` y se traba). Reinicia a mano al cambiar código.
- Tarda en cargar el modelo en la GPU; está listo cuando imprime «¡Modelo SAM 3D Body cargado exitosamente!».
- Comprueba <http://127.0.0.1:8000/health>.
- Pruebas (opcional, ~1 min): `python -m unittest discover -s tests`.

### 5.6 Zapatos desde foto: Stable Fast 3D (opcional)

Sin esto, la página sigue creando zapatos desde un GLB; con esto, también desde la **foto** del zapato. Corre en un entorno **aparte** (no toques `sam3d`) y en CPU, así no compite por la VRAM con SAM 3D Body. (SAM 3D Objects, el modelo de la demo de Meta, no se puede usar aquí: su repo oficial pide Linux y una GPU de 32 GB.)

1. **Acceso al modelo**: entra a <https://huggingface.co/stabilityai/stable-fast-3d> con tu cuenta, acepta las condiciones (Stability AI Community License) y haz `hf auth login` (o ten ya el token guardado). Pesos: `model.safetensors`, **4.0 GB**.
2. **Entorno** (Python 3.11, Visual Studio 2022 con «Desarrollo para el escritorio con C++»), en tu carpeta de caché:
   ```powershell
   mkdir $HOME\.cache\ondressme-sf3d; cd $HOME\.cache\ondressme-sf3d
   git clone --depth 1 https://github.com/Stability-AI/stable-fast-3d repo
   py -3.11 -m venv venv
   .\venv\Scripts\python -m pip install -U pip "setuptools==69.5.1" wheel
   .\venv\Scripts\python -m pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu
   .\venv\Scripts\python -m pip install -r <repo OnDressMe>\backend-sam3d\requirements-sf3d.txt
   ```
3. **Compilar** las dos extensiones de SF3D (en «x64 Native Tools Command Prompt for VS 2022»):
   ```bat
   set USE_CUDA=0 & set USE_NATIVE_ARCH=0 & set DISTUTILS_USE_SDK=1
   cd %USERPROFILE%\.cache\ondressme-sf3d\repo
   ..\venv\Scripts\python -m pip install --no-build-isolation ./texture_baker/ ./uv_unwrapper/
   ```
4. **Pesos**:
   ```powershell
   cd $HOME\.cache\ondressme-sf3d
   .\venv\Scripts\python -c "from huggingface_hub import hf_hub_download as d; [d('stabilityai/stable-fast-3d', f, local_dir='weights') for f in ('config.yaml','model.safetensors')]"
   ```
   La primera generación baja además DINOv2-large (1.2 GB) y CLIP (0.6 GB) a la caché de Hugging Face y tarda ~5 min; después, ~1.5 min por zapato.
5. El recorte usa el mismo ISNet de la ropa (`~/.rembg/models/isnet-general-use/`, paso 5.4). Reinicia el servidor 3D (el código nuevo se carga al arrancar).

Variables opcionales: `ONDRESSME_SF3D_HOME` (carpeta, por defecto `~/.cache/ondressme-sf3d`), `ONDRESSME_SF3D_PYTHON`, `ONDRESSME_SF3D_DEVICE` (`cpu`; `cuda` solo si te sobra VRAM, no compila el baker de CUDA aquí) y `ONDRESSME_SF3D_TIMEOUT`. Gasta ~6 GB de RAM mientras genera. Prueba real (lenta): `set ONDRESSME_RUN_SF3D=1` y `python -m unittest tests.test_shoe_from_photo`. Detalles en `backend-sam3d/DOCUMENTACION_CREACION.md`.

## 6. Colorimetría (:8001)

Es independiente del servidor 3D y no necesita GPU ni Redis (Redis solo lo usa la cola de trabajos de
los workers, que esta versión de la página no usa).

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

El detector de rostros (`backend/models/blaze_face_short_range.tflite`) ya viene en git.

## 7. Página (:5173)

```powershell
cd frontend
npm install
```

Crea `frontend/.env.local` con este contenido (los backends se llaman por el proxy de Vite, que está en
`vite.config.js`):

```
VITE_SAM3D_URL=/sam3d
VITE_API_BASE_URL=/color
```

```powershell
npm run dev
```

Abre <http://127.0.0.1:5173>. El proxy manda `/data` a :8002, `/sam3d` a :8000 (o al coordinador
de :8002 en modo central) y `/color` a :8001. Mantén `VITE_SAM3D_URL=/sam3d`: así el navegador usa el
proxy y no intenta conectarse a `127.0.0.1:8000` desde el dispositivo que abre la página.
Si alguna API corre en otra computadora, cambia su destino en `frontend/vite.config.js`
(`/data` también se puede redirigir con la variable `ONDRESSME_DATA_API`).

## 8. Orden de encendido y comprobación

| # | Qué | Puerto | Comprobar |
|---|---|---|---|
| 1 | Docker Desktop + `docker compose up -d` (en `base de datos`) | 3307 | `docker compose ps` → healthy |
| 2 | API de datos | 8002 | <http://127.0.0.1:8002/health> |
| 3 | Servidor 3D (entorno `sam3d`) | 8000 | <http://127.0.0.1:8000/health> |
| 4 | Colorimetría | 8001 | <http://127.0.0.1:8001/docs> |
| 5 | Página | 5173 | <http://127.0.0.1:5173> |

Cada una va en su propia terminal. Después de reiniciar el PC, solo hay que repetir esta tabla: MySQL
vuelve solo si Docker Desktop abre con Windows (`restart: unless-stopped`).

## 9. Usarlo desde el celular u otra computadora

- **Misma red:** `npm run dev -- --host` y abre `http://<IP de la computadora>:5173`.
- **Desde internet:** un túnel de Cloudflare. Ya está permitido en `vite.config.js` (`.trycloudflare.com`).
  Con HTTPS, pon `COOKIE_SECURE=true` en `base de datos/.env` y reinicia la API de datos.
  - **Recomendado, versión compilada** (~0.4 MB por dispositivo, carga en segundos): en `frontend`,
    `npm run share` (compila, sirve en `127.0.0.1:4173` con el mismo proxy `/data`, `/sam3d`, `/color` y
    recompila sola al guardar cambios) y en otra terminal `cloudflared tunnel --url http://127.0.0.1:4173`.
    No usa la caché de Vite, así que `--force` no la afecta.
  - **Modo dev** (`npm run dev`, túnel a `:5173`): sirve cientos de módulos (`@react-three/drei` pesa ~10 MB
    sin comprimir). `frontend/vite-compress.js` (activo en `vite.config.js`) los comprime con brotli/gzip:
    la primera carga baja de ~29 MB a ~5 MB, y las siguientes salen de la caché del navegador.
  - No uses `npm run dev -- --force` salvo que haga falta: borra la caché de dependencias y el navegador
    vuelve a bajar ~30 MB (la primera carga puede bajar `drei` dos veces, porque Vite reoptimiza al descubrir
    dependencias nuevas). Con `npm run dev` normal las dependencias quedan en caché un año (`immutable`).
  - No arranques dos servidores de Vite desde la misma carpeta `frontend`: comparten la caché
    `node_modules/.vite`, y uno re-optimiza las dependencias del otro (cambian los hashes y la página
    del primero carga a medias o muy lenta).
  - Si el link nuevo no abre en tu PC pero sí en el celular, es la caché negativa de DNS: `ipconfig /flushdns`.

## 10. Problemas comunes

| Síntoma | Causa y solución |
|---|---|
| `Falta MYSQL_ROOT_PASSWORD en base de datos/.env` | No existe `.env`: paso 3. |
| La página dice «Could not reach the OnDressMe database» | La API de datos (:8002) no está encendida, o MySQL no está `healthy`. |
| `SAM 3D Body requiere una GPU CUDA disponible` | `torch` quedó sin CUDA: repite `pip install torch==2.5.1 ... --index-url .../cu121`. |
| Error 401/403 al bajar el modelo | Falta el acceso en Hugging Face o no hiciste `hf auth login`. |
| La complexión o el busto no cambian | Faltan los `.onnx` (paso 5.4). |
| «Falta SF3D…» al subir la foto de un zapato | No hiciste el paso 5.6 (o `ONDRESSME_SF3D_HOME` apunta a otro lado): sube el zapato como GLB o instálalo. |
| «No se encontró un zapato en la foto» | Foto con varios objetos o muy parecida al fondo: usa un solo zapato, de lado, sobre fondo liso. |
| `No se encontró Blender` | Instala Blender 4.2 o define `ONDRESSME_BLENDER_PATH`. |
| La página dice «No worker is connected…» | Modo central sin workers vivos y sin servidor 3D local: conecta un worker o arranca el servidor 3D de la central. |
| Un worker sale «Offline» con «token» | El `WORKER_TOKEN` del worker no es el de la central. |
| Puerto 3307 ocupado | Cambia `MYSQL_PORT` en `base de datos/.env` y el puerto de la API. |
| Tras restaurar el respaldo los acentos salen mal | El volcado se hizo con `>` de PowerShell: repítelo con `cmd /c` (paso 4). |

## 11. Varias computadoras: central + workers (opcional)

Todo lo anterior es el **modo local** (una sola computadora) y sigue funcionando igual. Para repartir la
generación de avatares y ropa entre varias computadoras de la misma cuenta de Tailscale, mira
[modo-central-workers.md](modo-central-workers.md) (arquitectura, flujo y seguridad). Resumen:

| Rol | Instala (de esta guía) | Arranca |
|---|---|---|
| **Frontend + túnel** | paso 7 y `cloudflared` | `npm run dev` con `ONDRESSME_MODE=central`, `ONDRESSME_DATA_API=http://<IP Tailscale de la central>:8002` y `VITE_SAM3D_URL=/sam3d`; `cloudflared` |
| **Central** | pasos 3 y 4 (y 5 si quieres que también sea respaldo) | MySQL + API de datos con `ONDRESSME_MODE=central` (IP Tailscale: `--host <IP>`) |
| **Worker** | solo el paso 5 (servidor 3D) | `python run_server.py` en modo worker |

**Central** (`base de datos/.env`, ver `.env.example`):

```
ONDRESSME_MODE=central
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<la contraseña del admin>
WORKER_TOKEN=<token compartido>
```

Si la base ya existía, aplica una vez el script nuevo y reinicia la API:

```powershell
cd "base de datos"
Get-Content "mysql/init/04-workers-admin.sql" -Raw | docker exec -i ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot ondressme'
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn api.main:app --host <IP Tailscale de la central> --port 8002
```

(`httpx` es la dependencia nueva de la API.) Con `--host <IP Tailscale>` la API queda alcanzable por la red
privada; si el frontend corre en la misma computadora, `127.0.0.1` basta.

**Worker** (`backend-sam3d/.env`, copia de `.env.example`): el mismo `WORKER_TOKEN`, y `WORKER_BIND_IP` con la IP
Tailscale de esa computadora (la ves en el menú de Tailscale). Abre el puerto 8000 al firewall solo para
Tailscale. Arranque (entorno `sam3d` activo, desde `backend-sam3d`):

```powershell
python run_server.py
```

Comprueba desde la central: `curl -H "X-Worker-Token: <token>" http://<IP del worker>:8000/worker/health`.

**Agregar el worker:** abre la página, entra con el usuario `admin` (y su contraseña del `.env`) y en la ventana
*Workers* agrega la IP. Cuando se vea «Connected», ya recibe trabajos. Quitar o pausar se hace en la misma
ventana.

Sin workers conectados la central usa su propio servidor 3D (`LOCAL_3D_URL`), así que no se pierde nada si
todos se apagan.

**Computadora de respaldo de la base:** un worker puede guardar una copia completa de la base y de
`almacenamiento/` (con su propio MySQL de los pasos 3). Se envía o se trae con
`python -m respaldo enviar|traer`; reescribe la otra por completo. Detalle y requisitos en
[modo-central-workers.md](modo-central-workers.md#respaldo-de-la-base-entre-computadoras).
