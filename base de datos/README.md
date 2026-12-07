# Base de datos de OnDressMe

Guarda las cuentas, el maniquí 3D y el clóset de cada usuario. Así, al entrar a su cuenta desde
cualquier computadora o celular, la página descarga su maniquí y su ropa y los deja en ese dispositivo.

```
OnDressMe/
├── base de datos/            ← esta carpeta
│   ├── docker-compose.yml    MySQL 8.4 (contenedor ondressme-mysql, puerto 3307)
│   ├── mysql/init/           esquema + catálogos (01), cambios de OnDressMe (02), faldas (03), workers y admin (04)
│   ├── api/                  API de datos (FastAPI, puerto 8002) + coordinador de workers (modo central)
│   ├── respaldo/             copia de la base + archivos entre computadoras (comandos y agente)
│   ├── tests/                pruebas del reparto (pytest) y un worker simulado
│   ├── consultas.sql         consultas de solo lectura para revisar los datos
│   ├── .env.example          plantilla de configuración (.env no se sube a git)
│   └── requirements.txt
└── almacenamiento/           archivos de cada usuario (no se sube a git)
    └── personas/<uuid>/avatar/{modelo.glb, cuerpo.npz}
                       /prendas/<uuid>/{modelo.glb, foto.jpg}
```

MySQL guarda los datos y las **rutas relativas** de los archivos. Los archivos viven en `almacenamiento/`.

## Cómo encaja con lo demás

```
Navegador ──/data──▶ API de datos (8002) ──▶ MySQL (3307)  +  almacenamiento/
          ──/sam3d─▶ servidor 3D (8000): solo procesa (maniquí, prendas)
          ──/color─▶ colorimetría (8001)
```

El proxy de Vite (`frontend/vite.config.js`) manda `/data` a la API. La página y la API comparten
dirección, así la cookie de sesión funciona igual en la PC, en la red local y por el túnel de Cloudflare.

- **Al iniciar sesión:** la página muestra lo que tiene el dispositivo y luego se pone al día con la base.
  Baja lo que se hizo en otro dispositivo, sube lo hecho aquí sin conexión y quita lo que se borró en otro lado.
- **Al generar o ajustar el maniquí, o al crear una prenda:** se guarda en el dispositivo y se sube a la
  cuenta en segundo plano. Si la API no responde, se sube en la siguiente sincronización.
- **Outfits guardados ("Save look"):** tabla `outfit` (nombre y captura del maniquí en
  `almacenamiento/personas/<uuid>/outfits/<uuid>/`) y `outfit_garment` con **referencias** a las prendas del
  clóset, no copias. En el perfil, picar un outfit viste el maniquí con esas prendas (las que ya tiene el
  dispositivo). Si se borra una prenda, sale sola de sus outfits; en un maniquí nuevo la ropa anterior se
  borra, así que sus outfits quedan vacíos.
- **"Borrado temporal":** borra el maniquí y su ropa de la cuenta y del dispositivo.
- **Conexiones (Lobby):** se busca a otras personas por nombre o username y se les pide conexión (tabla
  `friendship`). La solicitud le llega como notificación (la página consulta `/friends` cada 15 s); al
  aceptarla quedan conectados y aparecen en "Your connections".

## Modo central + workers (opcional)

Con `ONDRESSME_MODE=central` en `.env`, esta API también reparte la generación de avatares y ropa entre
computadoras workers (ver [../docs/modo-central-workers.md](../docs/modo-central-workers.md)). Con
`local` (por defecto) no cambia nada.

- **Tabla `worker`** y `account.type = 'admin'`: `mysql/init/04-workers-admin.sql`. En una base que ya existe,
  aplícalo una sola vez (se puede repetir sin daño):
  ```powershell
  Get-Content "mysql/init/04-workers-admin.sql" -Raw | docker exec -i ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot ondressme'
  ```
- **Cuenta admin:** al arrancar, la API crea (o actualiza) la cuenta con `ADMIN_USERNAME` y `ADMIN_PASSWORD` de `.env`
  y guarda solo su hash Argon2. No tiene maniquí ni clóset; en la página entra directo a la ventana *Workers*.
  Con `ADMIN_PASSWORD` vacío no se crea.
- **Endpoints** `/admin/workers` (listar, agregar, pausar, quitar, comprobar): solo admin.
- **Variables:** `ONDRESSME_MODE`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `WORKER_TOKEN`, `LOCAL_3D_URL`,
  `WORKER_CHECK_SECONDS` (en `.env.example`). Dependencia nueva: `httpx`.
- **Pruebas:** `.\.venv\Scripts\python -m pip install -r requirements-dev.txt` y `.\.venv\Scripts\python -m pytest tests -q`.

## Respaldo entre computadoras

`python -m respaldo estado|enviar|traer` (agente: `python -m respaldo.servidor`) copia la base y
`almacenamiento/` entre la central y el worker de respaldo, reescribiendo por completo el destino y guardando
antes lo que tenía en `../respaldos/anterior`. Variables `BACKUP_*` y `MYSQL_CONTAINER` en `.env.example`.
Pasos completos en [../docs/modo-central-workers.md](../docs/modo-central-workers.md#respaldo-de-la-base-entre-computadoras).

## Primera vez en una computadora

1. Copia `.env.example` como `.env` y llena las contraseñas:
   `python -c "import secrets; print(secrets.token_hex(24))"`.
2. Arranca MySQL desde esta carpeta, con Docker Desktop abierto. La primera vez crea la base con `mysql/init/`.
   ```powershell
   docker compose up -d
   ```
3. Crea el entorno de Python de la API:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python -m pip install -r requirements.txt
   ```

## Encender (cada vez)

Desde esta carpeta:

```powershell
docker compose up -d
.\.venv\Scripts\python -m uvicorn api.main:app --host 127.0.0.1 --port 8002
```

Comprueba que responde en <http://127.0.0.1:8002/health>. La documentación interactiva está en
<http://127.0.0.1:8002/docs>. Además, como siempre, el frontend y el servidor 3D.

## Revisar los datos

```powershell
docker exec -it ondressme-mysql mysql -u root -p ondressme
```

Las consultas de `consultas.sql` sirven tal cual: cambia `'ana'` por un username real. Desde un cliente
gráfico (MySQL Workbench, DBeaver): host `127.0.0.1`, puerto `3307`, base `ondressme`.

## Llevar la base a otra computadora

1. En la computadora nueva: Docker, esta carpeta y su `.env`.
2. Respalda en la actual y restaura en la nueva:
   ```powershell
   docker exec ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot ondressme' > respaldo.sql
   docker exec -i ondressme-mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot ondressme' < respaldo.sql
   ```
3. Copia la carpeta `almacenamiento/` completa. También puede ir en otro disco: cambia `STORAGE_PATH` en `.env`.
4. Si la API corre en una computadora distinta a la de MySQL:
   - En la de MySQL, pon en `MYSQL_BIND_IP` la IP por la que se llega a ella (por ejemplo, la de Tailscale).
   - En la de la API, pon esa misma IP en `MYSQL_HOST`.
5. Si la página corre en otra computadora que la API, cambia el destino de `/data` en `frontend/vite.config.js`.

## Cambios al esquema

`01-esquema.sql` es la PARTE 1 de `ondressme-consultas.sql` (generada con Alembic). `02-cambios-ondressme.sql`
agrega lo que la página necesitaba:

- `avatar.base_key`.
- `avatar.shape`: las medidas exactas del maniquí.

Las prendas 3D guardan su cuerpo, texto y categoría en `garment.pipeline_info`.

Los scripts de `mysql/init/` solo corren con el volumen vacío. Para aplicar un cambio nuevo a una base que
ya existe, córrelo a mano con `docker exec -i ondressme-mysql ... < archivo.sql`.

Para empezar de cero (**borra todos los datos**): `docker compose down -v` y luego `docker compose up -d`.
