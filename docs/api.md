# API de OnDressMe

Guía de uso de la API central (FastAPI). Versión `0.2.0`, rama `backend`, 2026-12-03.

- **Documentación interactiva:** con la API corriendo, abre `http://127.0.0.1:8000/docs`. Ahí aparece cada endpoint con sus campos, y el botón **"Try it out"** permite probarlos desde el navegador. `http://127.0.0.1:8000/redoc` muestra lo mismo en formato de lectura. Ambas se generan solas a partir del código, así que siempre están al día.
- **Esta guía** explica lo que `/docs` no dice: cómo funciona la sesión, las reglas de negocio y un recorrido completo con ejemplos.

## 1. Arrancar la API

Necesita MySQL y Redis corriendo ([`base-datos.md`](base-datos.md) en Linux, [`infra/README.md`](../infra/README.md) en Windows) y `backend/.env` configurado.

```bash
cd backend
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
alembic upgrade head                # tablas al día
uvicorn app.main:app --reload --port 8000
curl http://127.0.0.1:8000/health   # {"status":"ok","service":"backend"}
```

## 2. Convenciones

| Tema | Regla |
|---|---|
| Formato | JSON en ambos sentidos, salvo subidas de imágenes (`multipart/form-data`) |
| Identificadores | Cada objeto se identifica por su `uuid`. Los `id` internos de la base nunca salen de la API |
| Catálogos | Se referencian por `code`: `"tshirt"`, `"summer"`, `{"kind": "clothing", "code": "M"}`. Lista completa en `GET /api/catalog` |
| Fechas | ISO 8601 en UTC, sin zona: `2026-12-03T21:15:00.123456` |
| Campos desconocidos | Se rechazan con `422`, para detectar errores de escritura en el frontend |
| `PATCH` | Cambia solo los campos enviados. Mandar `null` borra un campo opcional |
| Borrado | `DELETE` hace *soft delete*: el objeto deja de aparecer pero se conserva en la base |

### Sesión
- `register` y `login` devuelven una cookie **`odm_session`**: `HttpOnly` (JavaScript no puede leerla), `SameSite=Lax`, válida 30 días, solo para rutas `/api`.
- El navegador la manda sola en cada petición a la API **si el frontend y la API están en el mismo sitio**. Por eso el frontend usa el proxy de Vite (README, sección "Para el frontend").
- Desde `curl` se guarda con `-c cookies.txt` y se envía con `-b cookies.txt`.

### Códigos de respuesta
| Código | Significado |
|---|---|
| `200` / `201` / `204` | Bien / creado / bien, sin contenido |
| `401` | Sin sesión, sesión vencida, o correo y contraseña incorrectos |
| `403` | Con sesión, pero la cuenta no puede hacer esto (una tienda no tiene clóset) |
| `404` | No existe **o no es tuyo**: la API no distingue, para no revelar datos ajenos |
| `409` | Ya existe (correo o username registrados) |
| `413` | Archivo demasiado grande (`MAX_UPLOAD_MB`, 10 MB por defecto) |
| `422` | Datos inválidos. `detail` es un texto, o una lista con el campo (`loc`) y el motivo (`msg`) |
| `429` | Demasiados intentos de inicio de sesión. El encabezado `Retry-After` dice cuántos segundos esperar |
| `501` | Reservado para una fase posterior |

## 3. Recorrido completo con `curl`

Estos comandos se probaron contra la API real. `API=http://127.0.0.1:8000`.

```bash
# 1. Registro (abre sesión y guarda la cookie)
curl -c cookies.txt -b cookies.txt -X POST $API/api/auth/register -H "Content-Type: application/json" -d '{
  "type": "personal", "email": "demo@example.com", "password": "una contraseña larga",
  "accept_privacy_notice": true, "username": "demo", "name": "Demo",
  "birth_date": "2000-05-01", "height_cm": "170"}'

# 2. ¿Quién soy?
curl -b cookies.txt $API/api/auth/me

# 3. Una prenda
curl -b cookies.txt -X POST $API/api/garments -H "Content-Type: application/json" -d '{
  "name": "White tee", "garment_type": "tshirt", "size": {"kind": "clothing", "code": "M"}, "seasons": ["summer"]}'

# 4. Mi clóset, solo tops
curl -b cookies.txt "$API/api/garments?category=top"

# 5. Un outfit con esa prenda (usa el uuid que devolvió el paso 3)
curl -b cookies.txt -X POST $API/api/outfits -H "Content-Type: application/json" -d '{
  "name": "Friday", "occasion": "weekend", "items": [{"garment": "<uuid-prenda>", "layer": 0}]}'

# 6. Subir y ver la captura del outfit
curl -b cookies.txt -X PUT $API/api/outfits/<uuid-outfit>/image -F "image=@captura.png;type=image/png"
curl -b cookies.txt $API/api/outfits/<uuid-outfit>/image -o captura-descargada.png

# 7. Cerrar sesión
curl -b cookies.txt -c cookies.txt -X POST $API/api/auth/logout
```

## 4. Cuentas (`/api/auth`)

### `POST /api/auth/register` → `201`
Crea la cuenta, su perfil (`person` o `store`) y el consentimiento del aviso de privacidad vigente, en una sola transacción. Abre sesión.

| Campo | Personal | Tienda | Reglas |
|---|---|---|---|
| `type` | `"personal"` | `"store"` | Decide qué otros campos se aceptan |
| `email` | sí | sí | Se guarda en minúsculas y sin espacios |
| `password` | sí | sí | 8 a 128 caracteres. Se guarda como hash Argon2id |
| `accept_privacy_notice` | sí | sí | Debe ser `true` |
| `phone` | opcional | opcional | Internacional (`+525512345678`); acepta espacios y guiones |
| `username` | sí | — | 3 a 30: letras, números, `_` o `.`; se guarda en minúsculas |
| `name` | sí | sí | 1 a 80 |
| `birth_date` | sí | — | `AAAA-MM-DD`, mínimo 18 años |
| `height_cm` | sí | — | 100 a 250, un decimal |
| `description` | — | opcional | Máximo 500 |

Respuesta (también la de `login` y `me`):
```json
{"uuid": "01a23f49-...", "type": "personal", "email": "demo@example.com", "phone": null,
 "email_verified": false, "person": {"uuid": "...", "username": "demo", "name": "Demo"}, "store": null}
```
Errores: `409` correo o username ya registrado; `422` datos inválidos o menor de edad.

### `POST /api/auth/login` → `200`
`{"email": "...", "password": "..."}`. Mismo `401` si el correo no existe o la contraseña es incorrecta. Tras **5 intentos fallidos con el mismo correo en 15 minutos**, responde `429` hasta que pase la ventana, aunque la contraseña sea correcta. Un inicio de sesión correcto reinicia el conteo.

### `POST /api/auth/logout` → `204`
Cierra la sesión actual en la base y borra la cookie.

### `GET /api/auth/me` → `200`
La cuenta de la sesión, o `401`. El frontend lo llama al cargar para saber si hay sesión.

## 5. Catálogos y clóset

### `GET /api/catalog` → `200` (público)
```json
{"categories": [{"code": "top", "name": "Tops"}, ...],
 "garment_types": [{"code": "tshirt", "name": "T-shirt", "category": "top", "slot": "torso", "has_3d": true}, ...],
 "sizes": [{"kind": "clothing", "code": "M"}, {"kind": "shoes", "code": "25.5"}, {"kind": "one_size", "code": "ONE"}, ...],
 "seasons": [...], "styles": [...], "occasions": [...]}
```

### Prendas (`/api/garments`), solo cuentas personales
| Método y ruta | Qué hace |
|---|---|
| `GET /api/garments` | Prendas activas, recientes primero. Filtros opcionales: `category`, `garment_type`, `favorite`, `season`, `style` |
| `POST /api/garments` → `201` | Crea una prenda |
| `GET /api/garments/{uuid}` | Una prenda |
| `PATCH /api/garments/{uuid}` | Cambia solo lo enviado |
| `DELETE /api/garments/{uuid}` | Soft delete, con efectos (abajo) |

Cuerpo de `POST` (solo `name` y `garment_type` son obligatorios):
```json
{"name": "White tee", "garment_type": "tshirt", "fit": "regular", "size": {"kind": "clothing", "code": "M"},
 "brand": "Acme", "primary_color_hex": "#ffffff", "secondary_color_hex": null, "is_favorite": false,
 "seasons": ["summer"], "styles": ["minimal"]}
```
Respuesta: lo mismo, más `uuid`, `garment_type` como objeto del catálogo, `model_status`, `created_at` y `updated_at`.

Reglas:
- `fit`: `tight` | `regular` | `loose`. Colores en formato `#rrggbb`; no hay secundario sin principal.
- Calzado usa tallas `shoes`; el resto, `clothing`; `one_size` sirve para ambos.
- `model_status` empieza en `processing`, o `unsupported` si el tipo no tiene 3D (`has_3d: false`). Las fotos y el modelo 3D aún no están conectados.
- **`DELETE`** devuelve `{"outfits_updated": 1, "outfits_deleted": 0, "listings_withdrawn": 1}`: los outfits con la prenda pierden su captura, los que se quedan sin prendas se borran, y sus publicaciones pasan a `withdrawn`.

## 6. Outfits (`/api/outfits`), solo cuentas personales

| Método y ruta | Qué hace |
|---|---|
| `GET /api/outfits` | Outfits activos, recientes primero. Filtro opcional `occasion` |
| `POST /api/outfits` → `201` | Crea un outfit |
| `GET /api/outfits/{uuid}` | Un outfit |
| `PATCH /api/outfits/{uuid}` | Cambia nombre, ocasión o prendas |
| `DELETE /api/outfits/{uuid}` → `204` | Soft delete |
| `PUT /api/outfits/{uuid}/image` → `204` | Sube o reemplaza la captura (multipart, campo `image`) |
| `GET /api/outfits/{uuid}/image` | Descarga la captura (solo el dueño) |

Cuerpo de `POST`:
```json
{"name": "Friday", "occasion": "weekend",
 "items": [{"garment": "<uuid-playera>", "layer": 0}, {"garment": "<uuid-chamarra>", "layer": 1}]}
```
Respuesta:
```json
{"uuid": "...", "name": "Friday", "occasion": "weekend", "has_image": false,
 "items": [{"layer": 0, "garment": {...prenda completa...}}, {"layer": 1, "garment": {...}}],
 "created_at": "...", "updated_at": "..."}
```

Reglas:
- `layer`: 0 abajo (playera), números mayores encima (chamarra), máximo 255. `items` sale ordenado por capa.
- De 1 a 20 prendas, todas tuyas y activas, sin repetir. Una prenda ajena responde `422 Unknown garment`, igual que una que no existe.
- Las prendas borradas después no aparecen en `items`.
- `PATCH` con `items` **reemplaza la lista completa** y borra la captura, porque mostraba las prendas anteriores. `has_image` indica si hay que generar otra.
- Captura: PNG, JPEG o WebP (se revisa el contenido real, no la extensión), hasta `MAX_UPLOAD_MB`. Se guarda en una carpeta privada que no se publica en `/storage`; solo el dueño la descarga, con sesión.

## 7. Colorimetría (`/api/colorimetry`)

Todavía **no guarda el resultado** en la base ni pide sesión; eso es el siguiente paso (tabla `colorimetry`). La foto se analiza en memoria y no se guarda.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/colorimetry/photo` | Multipart `image`. Detecta el rostro y mide piel, ojos y cabello. Devuelve `{"status": "completed", "features": {...}}` |
| `POST /api/colorimetry/result` | JSON `{"features": <lo del paso anterior>, "answers": {...}}`. Devuelve la variante de las 12, paleta, colores a evitar, subtono, contraste y confianza |
| `POST /api/colorimetry?profile_id=` | Versión anterior en un solo paso (multipart `image` + `answers` opcional) |

Respuestas del cuestionario (`answers`): `veins`, `tan_color`, `sun_reaction`, `freckles`, `grey_hair`, `hair_color`, `scarves`, `eye_color`, `skin_tone`. Los valores válidos aparecen en `/docs`. Errores `422`: no se encontró un rostro o la foto está muy lejos.

## 8. Jobs (procesos largos en GPU)

El avatar 3D y los renders de outfits tardan, así que se encolan en Redis y los procesa un worker en otra computadora. El cliente consulta el estado hasta que termina.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/avatar/jobs?profile_id=` → `202` | Multipart `image` (foto de cuerpo). Devuelve `{"job_id": "...", "status": "queued"}` |
| `POST /api/outfits/jobs` → `202` | JSON `{"profile_id", "wardrobe_item_ids", "preferences"}` |
| `GET /api/jobs/{job_id}` | `status`: `queued` → `running` (con `progress`) → `completed` (con `result.asset_refs`) o `failed` (con `error.code` y `error.detail`) |

El formato completo está en `shared/contracts/job.schema.json`. Estos endpoints aún usan `profile_id` en lugar de la sesión: se cambiarán al conectar el avatar a la base.

### Solo para workers: `/api/internal/...`
`POST /api/internal/jobs/{job_id}/progress` y `/result` exigen el encabezado `X-Worker-Token` igual a `INTERNAL_WORKER_TOKEN`. **Nunca deben publicarse**: el proxy de Vite los bloquea y el firewall solo deja entrar a Tailscale.

## 9. Otros

| Ruta | Estado |
|---|---|
| `GET /health` | Prueba de vida: `{"status": "ok", "service": "backend"}` |
| `GET /api/profile/{profile_id}`, `GET /api/wardrobe` | `501`, de la versión anterior. Los reemplazan `/api/auth/me` y `/api/garments`; se pueden borrar cuando el frontend deje de usarlos |
| `/storage/...` | Archivos públicos (modelos 3D de prueba). Los archivos privados de usuarios **no** están aquí |

## 10. Pendiente

- Verificación de correo, recuperación y cambio de contraseña (requieren un servicio de correo).
- Guardar la colorimetría por persona; fotos de prendas y pipeline 3D; avatar con sesión.
- Marketplace, amistades y planes (las tablas ya existen).
- Paginación en las listas.
