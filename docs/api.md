# API de OnDressMe

Guía de uso de la API central (FastAPI). Versión `0.3.0`, rama `backend`, 2026-12-03.

- **Documentación interactiva:** con la API corriendo, abre `http://127.0.0.1:8000/docs`. Ahí aparece cada endpoint con sus campos, y el botón **"Try it out"** permite probarlos desde el navegador. `/redoc` muestra lo mismo en formato de lectura. Ambas se generan solas a partir del código.
- **Esta guía** explica lo que `/docs` no dice: cómo funciona la sesión, las reglas de negocio, la privacidad y ejemplos.

## Contenido
1. [Arrancar la API](#1-arrancar-la-api)
2. [Convenciones](#2-convenciones)
3. [Recorrido con curl](#3-recorrido-completo-con-curl)
4. [Cuentas y sesión](#4-cuentas-y-sesión-apiauth)
5. [Mi cuenta](#5-mi-cuenta-apiaccount)
6. [Perfil, personas y tiendas](#6-perfil-personas-y-tiendas)
7. [Consentimientos](#7-consentimientos-apiconsents)
8. [Colorimetría](#8-colorimetría)
9. [Avatar](#9-avatar-apiavatar)
10. [Catálogo y clóset](#10-catálogo-y-clóset)
11. [Outfits](#11-outfits-apioutfits)
12. [Marketplace](#12-marketplace)
13. [Amigos y planes](#13-amigos-y-planes)
14. [Jobs y workers](#14-jobs-y-workers)
15. [Otros y pendientes](#15-otros-y-pendientes)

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
| Formato | JSON en ambos sentidos, salvo subidas de archivos (`multipart/form-data`) |
| Identificadores | Cada objeto se identifica por su `uuid`; las personas, por su `username`. Los `id` internos nunca salen de la API |
| Catálogos | Por `code`: `"tshirt"`, `"summer"`, `{"kind": "clothing", "code": "M"}`. Lista completa en `GET /api/catalog` |
| Fechas | ISO 8601 en UTC, sin zona: `2026-12-03T21:15:00.123456`. Al enviar, una fecha con zona (`-06:00`) se convierte a UTC; sin zona se toma como UTC |
| Campos desconocidos | Se rechazan con `422`, para detectar errores de escritura |
| `PATCH` | Cambia solo los campos enviados. `null` borra un campo opcional |
| Listas | Paginación con `?limit=` (1–100) y `?offset=`. Ejemplo: `?limit=20&offset=40` es la tercera página de 20 |
| Borrado | La mayoría de los `DELETE` son *soft delete*: deja de aparecer pero queda en la base |

### Sesión
- `register` y `login` devuelven la cookie **`odm_session`**: `HttpOnly` (JavaScript no puede leerla), `SameSite=Lax`, 30 días, solo para rutas `/api`.
- El navegador la manda sola **si el frontend y la API están en el mismo sitio**: por eso el frontend usa el proxy de Vite (README, sección "Para el frontend").
- Con `curl`: se guarda con `-c cookies.txt` y se envía con `-b cookies.txt`.

### Imágenes y archivos
- Todas las imágenes que suben los usuarios (perfil, outfits, prendas, publicaciones, avatar) se **decodifican y se vuelven a guardar como WebP**. Así se rechaza lo que no sea una imagen real y se **eliminan los metadatos EXIF**, que pueden incluir la ubicación GPS. También se reduce el tamaño si es muy grande.
- Se aceptan PNG, JPEG y WebP de hasta `MAX_UPLOAD_MB` (10 MB por defecto).
- Viven en `backend/private/`, que **no** se publica. Cada archivo se sirve por un endpoint que decide quién lo ve. Las URLs que devuelve la API llevan `?v=` para que el navegador no muestre una versión vieja: úsalas tal cual, por ejemplo en `<img src>`.

### Códigos de respuesta
| Código | Significado |
|---|---|
| `200` / `201` / `202` / `204` | Bien / creado / aceptado (se procesa después) / bien, sin contenido |
| `400` | Enlace de correo inválido, vencido o ya usado |
| `401` | Sin sesión, sesión vencida, correo y contraseña incorrectos, o token de worker inválido |
| `403` | Con sesión, pero no se puede: tipo de cuenta incorrecto, contraseña actual incorrecta, falta un consentimiento, o no eres el anfitrión |
| `404` | No existe **o no es tuyo**: la API no distingue, para no revelar datos ajenos |
| `409` | Ya existe o ya está en proceso (correo o username registrados, solicitud ya enviada, avatar procesándose) |
| `413` | Archivo demasiado grande |
| `422` | Datos inválidos o regla de negocio. `detail` es un texto, o una lista con el campo (`loc`) y el motivo (`msg`) |
| `429` | Demasiados intentos de inicio de sesión. `Retry-After` dice cuántos segundos esperar |
| `503` | Falta configuración (aviso de privacidad, token de workers) o la cola de Redis no responde |

Todos los errores tienen la forma `{"detail": ...}`.

## 3. Recorrido completo con `curl`

`API=http://127.0.0.1:8000`.

```bash
# Registro (abre sesión y guarda la cookie)
curl -c cookies.txt -b cookies.txt -X POST $API/api/auth/register -H "Content-Type: application/json" -d '{
  "type": "personal", "email": "demo@example.com", "password": "una contraseña larga",
  "accept_privacy_notice": true, "username": "demo", "name": "Demo",
  "birth_date": "2000-05-01", "height_cm": "170"}'

curl -b cookies.txt $API/api/auth/me                                          # ¿quién soy?
curl -b cookies.txt -X PUT $API/api/profile/photo -F "image=@yo.jpg"          # foto de perfil

# Una prenda y sus fotos
curl -b cookies.txt -X POST $API/api/garments -H "Content-Type: application/json" -d '{
  "name": "White tee", "garment_type": "tshirt", "size": {"kind": "clothing", "code": "M"}}'
curl -b cookies.txt -X PUT $API/api/garments/<uuid-prenda>/photos -F "front=@frente.jpg" -F "back=@espalda.jpg"

# Un outfit y su captura
curl -b cookies.txt -X POST $API/api/outfits -H "Content-Type: application/json" -d '{
  "name": "Friday", "occasion": "weekend", "items": [{"garment": "<uuid-prenda>", "layer": 0}]}'
curl -b cookies.txt -X PUT $API/api/outfits/<uuid-outfit>/image -F "image=@captura.png"

# Vender la prenda: borrador → foto → publicar
curl -b cookies.txt -X POST $API/api/listings -H "Content-Type: application/json" -d '{
  "garment": "<uuid-prenda>", "description": "Como nueva", "item_condition": "like_new", "price": "150"}'
curl -b cookies.txt -X POST $API/api/listings/<uuid-publicacion>/photos -F "image=@venta.jpg"
curl -b cookies.txt -X PATCH $API/api/listings/<uuid-publicacion> -H "Content-Type: application/json" -d '{"status": "published"}'
curl $API/api/listings                                                        # feed público

curl -b cookies.txt -c cookies.txt -X POST $API/api/auth/logout
```

## 4. Cuentas y sesión (`/api/auth`)

### `POST /api/auth/register` → `201`
Crea la cuenta, su perfil (`person` o `store`) y el consentimiento `general` con el aviso de privacidad vigente, todo en una transacción. Abre sesión.

| Campo | Personal | Tienda | Reglas |
|---|---|---|---|
| `type` | `"personal"` | `"store"` | Decide qué otros campos se aceptan |
| `email` | sí | sí | Se guarda en minúsculas |
| `password` | sí | sí | 8 a 128 caracteres. Se guarda como hash Argon2id |
| `accept_privacy_notice` | sí | sí | Debe ser `true` |
| `phone` | opcional | opcional | Internacional (`+525512345678`); acepta espacios y guiones |
| `username` | sí | — | 3 a 30: letras, números, `_` o `.`; en minúsculas |
| `name` | sí | sí | 1 a 80 |
| `birth_date` | sí | — | `AAAA-MM-DD`, mínimo 18 años |
| `height_cm` | sí | — | 100 a 250, un decimal |
| `description` | — | opcional | Máximo 500 |

Respuesta (igual en `login`, `me` y `PATCH /api/account`):
```json
{"uuid": "01a23f49-...", "type": "personal", "email": "demo@example.com", "phone": null,
 "email_verified": false, "person": {"uuid": "...", "username": "demo", "name": "Demo"}, "store": null}
```
Errores: `409` correo o username ya registrado; `422` datos inválidos o menor de edad.

### Sesión
| Método y ruta | Qué hace |
|---|---|
| `POST /api/auth/login` | `{"email", "password"}`. Mismo `401` si el correo no existe o la contraseña es incorrecta. Tras **5 fallos con el mismo correo en 15 minutos** responde `429` hasta que pase la ventana, aunque la contraseña sea correcta |
| `POST /api/auth/logout` → `204` | Cierra la sesión actual y borra la cookie |
| `GET /api/auth/me` | La cuenta de la sesión, o `401`. El frontend lo llama al cargar |

### Enlaces que llegan por correo (sin sesión)
Los correos contienen un enlace al **frontend** (`APP_BASE_URL`), por ejemplo `http://localhost:5173/reset-password?token=...`. La página del frontend lee `token` de la URL y llama a la API:

| Página del frontend | Llama a | Cuerpo | Respuesta |
|---|---|---|---|
| `/verify-email` | `POST /api/auth/verify-email` | `{"token"}` | `{"email_verified": true}` |
| `/confirm-email` | `POST /api/auth/confirm-email-change` | `{"token"}` | `{"email": "nuevo@..."}` |
| `/reset-password` | `POST /api/auth/password-reset/confirm` → `204` | `{"token", "new_password"}` | Cierra **todas** las sesiones; luego hay que iniciar sesión |

Para pedir el enlace de recuperación: `POST /api/auth/password-reset` con `{"email"}`. **Siempre responde `202`**, exista o no el correo, para no revelar qué cuentas existen. Hay un límite de 5 solicitudes por correo cada 15 minutos; después responde `202` sin enviar nada.

Cada enlace sirve **una sola vez** y caduca: verificación 48 h, cambio de correo 24 h, recuperación 1 h. Pedir otro anula el anterior. Un enlace inválido, vencido o usado responde `400`.

> **Sin `SMTP_HOST` configurado, los correos no se envían**: se escriben en la consola de la API (con el enlace). Sirve para desarrollo; para usuarios reales hay que configurar un servidor SMTP en `backend/.env`.

## 5. Mi cuenta (`/api/account`)

Todo requiere sesión.

| Método y ruta | Cuerpo | Qué hace |
|---|---|---|
| `PATCH /api/account` | `{"phone"}` | Cambia el teléfono (`null` lo quita) |
| `POST /api/account/password` → `204` | `{"current_password", "new_password"}` | `403` si la actual es incorrecta. Cierra las **demás** sesiones; la actual sigue |
| `POST /api/account/sessions/revoke-others` | — | "Cerrar sesión en los otros dispositivos". Devuelve `{"sessions_closed": 2}` |
| `POST /api/account/verify-email` → `202` | — | Envía el enlace de verificación. `409` si ya está verificado |
| `POST /api/account/email` → `202` | `{"new_email", "password"}` | Envía el enlace al correo nuevo y un aviso al anterior. El correo **no cambia** hasta abrir el enlace |
| `DELETE /api/account` → `204` | `{"password"}` | **Cierra la cuenta y borra sus datos.** No se puede deshacer |

### Qué borra `DELETE /api/account` (derecho de cancelación)
- **Se borran** prendas, outfits, avatar, colorimetría, publicaciones, favoritos, amistades, planes, sesiones, tokens y **todos los archivos**.
- **Se anonimizan** las filas que no se pueden borrar porque los consentimientos (evidencia legal) apuntan a ellas: el correo pasa a `deleted-<uuid>@deleted.invalid`, el nombre a "Deleted user", sin teléfono ni fotos, con una contraseña que nadie conoce. Los consentimientos quedan revocados.
- El correo y el username quedan libres para registrarse de nuevo.
- Los respaldos conservan los datos hasta que rotan (14 días).

## 6. Perfil, personas y tiendas

### Mi perfil (`/api/profile`), con sesión
| Método y ruta | Qué hace |
|---|---|
| `GET /api/profile` | Persona: `uuid, username, name, birth_date, height_cm, photo_url, banner_url, banner_color_hex`. Tienda: `uuid, name, description, photo_url, banner_url, banner_color_hex` |
| `PATCH /api/profile` | Persona: `name`, `username`, `birth_date` (18+), `height_cm`. Tienda: `name`, `description`. Ambas: `banner_color_hex` (`#rrggbb`). Un campo que no corresponde al tipo de cuenta → `422`; username ocupado → `409` |
| `PUT /api/profile/photo` · `PUT /api/profile/banner` → `204` | Multipart `image`. Foto hasta 1024 px; banner hasta 2048 px |
| `DELETE /api/profile/photo` · `DELETE /api/profile/banner` → `204` | Quita la imagen |

El banner es **una imagen o un color, no ambos**: elegir un color borra la imagen, y subir una imagen quita el color.

### Personas (`/api/people`), solo con sesión
| Método y ruta | Qué hace |
|---|---|
| `GET /api/people?q=an` | Busca por inicio del username o parte del nombre (mínimo 2 caracteres; sin distinguir acentos ni mayúsculas). Devuelve tarjetas `{username, name, photo_url}`. Nunca te incluye a ti |
| `GET /api/people/{username}` | `{username, name, photo_url, banner_url, banner_color_hex, relation}`. `relation`: `self`, `friends`, `request_sent`, `request_received` o `none`. La fecha de nacimiento y la estatura no se muestran a nadie más |
| `GET /api/people/{username}/photo` · `/banner` | La imagen (solo con sesión) |

### Tiendas (`/api/stores`), públicas
| Método y ruta | Qué hace |
|---|---|
| `GET /api/stores?q=` | Lista de tiendas, por nombre |
| `GET /api/stores/{uuid}` | Perfil de la tienda. `is_favorite` es `true`/`false` con sesión de persona, `null` si no |
| `GET /api/stores/{uuid}/photo` · `/banner` | Imágenes públicas |

Las publicaciones de una tienda: `GET /api/listings?store=<uuid>`.

## 7. Consentimientos (`/api/consents`)

La ley (LFPDPPP art. 8) pide consentimiento **expreso** para datos sensibles. El rostro y el cuerpo tienen cada uno el suyo, aparte del `general` del registro. El frontend debe mostrar una **casilla sin marcar** y llamar a `POST` solo cuando la persona la marque.

| Método y ruta | Qué hace |
|---|---|
| `GET /api/consents` | Consentimientos vigentes: `[{purpose, notice_version, granted_at}]` |
| `POST /api/consents` → `201` | `{"purpose": "face_photo"}` o `{"purpose": "body_photo_avatar"}`. Si ya está vigente, devuelve el mismo. Solo cuentas personales |
| `DELETE /api/consents/{purpose}` | Revoca **y borra lo obtenido con él**: `face_photo` → la colorimetría guardada; `body_photo_avatar` → el avatar y su modelo. Devuelve `{"data_deleted": true}`. `general` no se revoca aquí: se cierra la cuenta |

| Para usar… | Hace falta |
|---|---|
| `PUT /api/colorimetry/me` (guardar colorimetría) | `face_photo` |
| `POST /api/avatar` (crear avatar) | `body_photo_avatar` |

Sin el consentimiento, esos endpoints responden `403`.

## 8. Colorimetría

### Análisis (sin guardar, sin sesión)
La foto se analiza en memoria y **no se guarda**.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/colorimetry/photo` | Multipart `image`. Detecta el rostro y mide piel, ojos y cabello. Devuelve `{"status": "completed", "features": {...}}` |
| `POST /api/colorimetry/result` | `{"features": <lo anterior>, "answers": {...}}`. Devuelve la variante (de 12), paleta, colores a evitar, maquillaje, subtono, contraste y confianza |
| `POST /api/colorimetry?profile_id=` | Versión anterior en un solo paso (la usa el frontend actual) |

Respuestas del cuestionario (`answers`, todas opcionales): `veins`, `tan_color`, `sun_reaction`, `freckles`, `grey_hair`, `hair_color`, `scarves`, `eye_color`, `skin_tone`. Los valores válidos aparecen en `/docs`. Errores `422`: no hay rostro o la foto está muy lejos.

### Mi colorimetría guardada (`/api/colorimetry/me`), sesión de persona
| Método y ruta | Qué hace |
|---|---|
| `PUT /api/colorimetry/me` | Mismo cuerpo que `/result`. Calcula, **guarda** (reemplaza la anterior) y devuelve el resultado. Requiere `face_photo` |
| `GET /api/colorimetry/me` | El resultado guardado, con paleta, maquillaje y descripción, más `analyzed_at` y `rules_version`. `404` si no hay |
| `DELETE /api/colorimetry/me` → `204` | Lo borra |

Solo se guarda el resultado: ni la foto, ni las respuestas, ni los colores detectados (el tono de piel puede revelar origen étnico). Por eso `GET` no incluye `detected` ni `reasons`. Con cuentas, el frontend debe usar `GET /api/colorimetry/me` en lugar de guardar el resultado en `localStorage`.

## 9. Avatar (`/api/avatar`)

Sesión de persona y consentimiento `body_photo_avatar`.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/avatar` → `202` | Multipart `image` (foto de cuerpo completo). Encola el job y devuelve `{"job_id", "status": "queued"}`. `409` si ya se está procesando; `503` si Redis no responde |
| `GET /api/avatar` | `{uuid, status, shape_source, model_url, chest_factor, waist_factor, hips_factor, arms_factor, legs_factor, bust_cm, updated_at}`. `status`: `processing` → `ready` o `failed` |
| `PATCH /api/avatar` | Ajustes manuales (1.00 = sin cambio): pecho 0.85–1.40, cintura 0.80–1.35, cadera 0.85–1.40, brazos 0.80–1.70, piernas 0.80–1.50, `bust_cm` 0–11 |
| `GET /api/avatar/model` | El GLB. Solo su dueño |
| `DELETE /api/avatar` → `204` | Borra el avatar y sus archivos |

Flujo en el frontend: `POST /api/avatar` → consultar `GET /api/jobs/{job_id}` cada 2–3 segundos → al llegar a `completed`, `GET /api/avatar` y cargar `model_url` en Three.js.

**La foto de cuerpo se borra al terminar el job, salga bien o mal.** Solo quedan el modelo y la base para volver a ajustar.

## 10. Catálogo y clóset

### `GET /api/catalog` (público)
```json
{"categories": [{"code": "top", "name": "Tops"}, ...],
 "garment_types": [{"code": "tshirt", "name": "T-shirt", "category": "top", "slot": "torso", "has_3d": true}, ...],
 "sizes": [{"kind": "clothing", "code": "M"}, {"kind": "shoes", "code": "25.5"}, {"kind": "one_size", "code": "ONE"}, ...],
 "seasons": [...], "styles": [...], "occasions": [...]}
```

### Prendas (`/api/garments`), sesión de persona
| Método y ruta | Qué hace |
|---|---|
| `GET /api/garments` | Prendas activas, recientes primero. Filtros: `category`, `garment_type`, `favorite`, `season`, `style`. Paginación (100 por defecto) |
| `POST /api/garments` → `201` | Crea una prenda |
| `GET /api/garments/{uuid}` | Una prenda |
| `PATCH /api/garments/{uuid}` | Cambia solo lo enviado |
| `DELETE /api/garments/{uuid}` | Soft delete, con efectos (abajo) |
| `POST /api/garments/{uuid}/restore` | Deshace el borrado. Los outfits borrados y las publicaciones retiradas **no** vuelven solos |
| `PUT /api/garments/{uuid}/photos` → `202` | Multipart `front` (obligatoria) y `back` (opcional) |
| `GET /api/garments/{uuid}/front` · `/back` · `/model` | Recortes (WebP) y modelo 3D (GLB). Solo el dueño |

Cuerpo de `POST` (solo `name` y `garment_type` son obligatorios):
```json
{"name": "White tee", "garment_type": "tshirt", "fit": "regular", "size": {"kind": "clothing", "code": "M"},
 "brand": "Acme", "primary_color_hex": "#ffffff", "secondary_color_hex": null, "is_favorite": false,
 "seasons": ["summer"], "styles": ["minimal"]}
```
La respuesta agrega `uuid`, `garment_type` completo, `model_status`, `front_url`, `back_url`, `model_url`, `created_at` y `updated_at`.

Reglas:
- `fit`: `tight` | `regular` | `loose`. Colores `#rrggbb`; no hay secundario sin principal.
- El calzado usa tallas `shoes` y el resto `clothing`; `one_size` sirve para ambos.
- **Fotos de un tipo con 3D** (`has_3d: true`): inicia un job `garment_3d` y devuelve `{"job_id"}`. El worker quita el fondo y genera el modelo. Al terminar, `model_status` pasa a `ready` (con `front_url` y `model_url`) o `failed`, y las fotos originales se borran.
- **Fotos de un tipo sin 3D** (gorra, aretes): se guardan directamente como recortes y la respuesta es `{"job_id": null, "status": "completed"}`. `model_status` sigue en `unsupported`.
- **`DELETE`** devuelve `{"outfits_updated": 1, "outfits_deleted": 0, "listings_withdrawn": 1}`: los outfits con la prenda pierden su captura, los que se quedan sin prendas se borran, y sus publicaciones pasan a `withdrawn`.

## 11. Outfits (`/api/outfits`)

Sesión de persona.

| Método y ruta | Qué hace |
|---|---|
| `GET /api/outfits` | Outfits activos, recientes primero. Filtro `occasion`; paginación |
| `POST /api/outfits` → `201` | Crea un outfit |
| `GET /api/outfits/{uuid}` | Un outfit |
| `PATCH /api/outfits/{uuid}` | Cambia nombre, ocasión o prendas |
| `DELETE /api/outfits/{uuid}` → `204` | Soft delete |
| `PUT /api/outfits/{uuid}/image` → `204` | Sube o reemplaza la captura (multipart `image`) |
| `GET /api/outfits/{uuid}/image` | La captura (solo el dueño) |
| `POST /api/outfits/jobs` → `202` | Pide sugerencias al worker de outfits: `{"garments": [uuid...], "preferences": {...}}`. El worker aún no está implementado |

Cuerpo de `POST`:
```json
{"name": "Friday", "occasion": "weekend",
 "items": [{"garment": "<uuid-playera>", "layer": 0}, {"garment": "<uuid-chamarra>", "layer": 1}]}
```
Respuesta: `{uuid, name, occasion, has_image, items: [{layer, garment: {...}}], created_at, updated_at}`.

Reglas:
- `layer`: 0 abajo (playera) y números mayores encima (chamarra), hasta 255. `items` sale ordenado por capa.
- De 1 a 20 prendas, todas tuyas y activas, sin repetir. Una prenda ajena responde `422 Unknown garment`, igual que una que no existe.
- `PATCH` con `items` **reemplaza la lista completa** y borra la captura, que mostraba las prendas anteriores (`has_image` pasa a `false`).

## 12. Marketplace

Pueden vender personas y tiendas.

### Publicaciones (`/api/listings`)
| Método y ruta | Sesión | Qué hace |
|---|---|---|
| `GET /api/listings` | no | Feed: publicaciones `published`, las más nuevas primero (30 por página). Filtros: `q` (título), `category`, `garment_type`, `size`, `condition`, `min_price`, `max_price`, `store` (uuid), `seller` (username) |
| `GET /api/listings/mine` | sí | Mis publicaciones en cualquier estado; filtro `status` |
| `POST /api/listings` → `201` | sí | Crea un **borrador** |
| `GET /api/listings/{uuid}` | no | Una publicación. `draft` y `withdrawn` solo las ve quien vende |
| `PATCH /api/listings/{uuid}` | sí | Cambia datos o `status` |
| `DELETE /api/listings/{uuid}` → `204` | sí | Soft delete; las fotos se borran |
| `POST /api/listings/{uuid}/photos` → `201` | sí | Multipart `image`; hasta 8 fotos. Devuelve la publicación |
| `DELETE /api/listings/{uuid}/photos/{n}` → `204` | sí | Quita la foto `n` (el número de su URL) |
| `GET /api/listings/{uuid}/photos/{n}` | no | La foto, si la publicación es visible |

Cuerpo de `POST`:
```json
{"title": "Denim jacket", "description": "Barely used", "garment_type": "jacket",
 "size": {"kind": "clothing", "code": "M"}, "brand": "Acme", "item_condition": "like_new",
 "price": "450.00", "shows_phone": false, "shows_email": true}
```
- Con `"garment": "<uuid>"` (una prenda de tu clóset) se copian título, tipo, talla y marca si no los envías. Es una **foto del momento**: editar la prenda después no cambia la publicación.
- `item_condition`: `new_with_tags`, `like_new`, `very_good`, `good` o `fair`. Precio en MXN, mayor que 0.
- Debe mostrarse al menos un contacto (`shows_phone` o `shows_email`).

Respuesta: los mismos datos más `uuid`, `currency`, `status`, `photos` (URLs), `seller` (`{type, name, username, store_uuid, photo_url}`), `is_mine`, `is_favorite`, `contact`, `garment` (solo para quien vende), `created_at`, `updated_at`.

**Estados:**
```text
draft ──► published ──► sold (final)
              │  ▲
              ▼  │
           withdrawn
```
- Publicar exige al menos una foto y, si `shows_phone` es `true`, un teléfono en la cuenta. Una publicada no puede quedarse sin fotos.
- Una publicación vendida ya no se puede editar.
- **Contacto:** `contact` (`{email, phone}`, según lo que se eligió mostrar) solo aparece **con sesión iniciada** y si la publicación está `published`, para que los bots no recolecten correos y teléfonos.

### Favoritos (`/api/favorites`), sesión de persona
| Método y ruta | Qué hace |
|---|---|
| `GET /api/favorites/listings` | Publicaciones favoritas que siguen visibles |
| `PUT /api/favorites/listings/{uuid}` → `204` | Agrega (repetirlo no hace nada). No se puede con una publicación propia (`422`) |
| `DELETE /api/favorites/listings/{uuid}` → `204` | Quita |
| `GET /api/favorites/stores` | Tiendas favoritas |
| `PUT` / `DELETE /api/favorites/stores/{uuid}` → `204` | Agrega / quita |

Las prendas propias no usan favoritos: tienen `is_favorite` en el clóset.

## 13. Amigos y planes

Sesión de persona. Las tiendas reciben `403`.

### Amigos (`/api/friends`)
| Método y ruta | Qué hace |
|---|---|
| `GET /api/friends` | Mis amigos (tarjetas) |
| `GET /api/friends/requests` | `{"received": [...], "sent": [...]}` |
| `POST /api/friends/{username}` | Envía la solicitud: `{"relation": "request_sent"}`. Si esa persona ya te había enviado una, quedan como amigos: `{"relation": "friends"}`. `409` si ya son amigos o ya la enviaste |
| `POST /api/friends/{username}/accept` · `/reject` → `204` | Responder una solicitud recibida |
| `DELETE /api/friends/{username}` → `204` | Terminar la amistad, o cancelar una solicitud que enviaste |

Reglas:
- **Quien envió una solicitud no se entera si se la rechazaron:** la sigue viendo como enviada.
- Pedirla de nuevo tras un rechazo la vuelve a dejar pendiente.
- Al terminar una amistad se quitan las invitaciones entre ambos en sus planes.

### Planes (`/api/plans`)
| Método y ruta | Quién | Qué hace |
|---|---|---|
| `GET /api/plans` | todos | Planes que organizo o a los que me invitaron, del más próximo al más lejano. `?include_past=true` incluye los pasados |
| `POST /api/plans` → `201` | — | `{"title", "starts_at", "outfit"?, "invite": ["username", ...]}` |
| `GET /api/plans/{uuid}` | anfitrión e invitados | El plan. Para los demás no existe (`404`) |
| `PATCH /api/plans/{uuid}` | anfitrión | `title`, `starts_at`, `outfit` |
| `DELETE /api/plans/{uuid}` → `204` | anfitrión | Cancela el plan |
| `POST /api/plans/{uuid}/participants` | anfitrión | `{"usernames": [...]}` invita a más amigos |
| `DELETE /api/plans/{uuid}/participants/{username}` → `204` | anfitrión, o el invitado a sí mismo | Quitar a alguien, o salir del plan |
| `POST /api/plans/{uuid}/respond` | invitado | `{"status": "accepted", "outfit": "<uuid>"}` o `{"status": "declined"}` |
| `GET /api/plans/{uuid}/outfits/{outfit_uuid}/image` | anfitrión e invitados | Captura de un outfit elegido para el plan |

Respuesta: `{uuid, title, starts_at, host, is_host, outfit, participants: [{person, status, outfit}], created_at, updated_at}`. Cada `outfit` es `{uuid, name, image_url}`.

Reglas:
- Solo se invita a **amigos**; el anfitrión no se invita a sí mismo.
- Los outfits deben ser propios. Al elegir un outfit para un plan, **su captura la pueden ver los del plan** (por la URL del plan, no por `/api/outfits/...`, que sigue siendo solo del dueño).
- No se guardan mensajes; el chat y quién está en línea quedan fuera de la base.

## 14. Jobs y workers

Los procesos largos (avatar, prendas 3D, sugerencias) se encolan en Redis y los hace un worker en otra computadora con GPU.

### Para el cliente
`GET /api/jobs/{job_id}`: `status` pasa por `queued` → `running` (con `progress: {stage, percent}`) → `completed` (con `result`) o `failed` (con `error: {code, detail}`). Un job con dueño **solo lo ve su dueño**. Formato completo: `shared/contracts/job.schema.json`.

### Para los workers: `/api/internal/...`
Exigen el encabezado `X-Worker-Token` igual a `INTERNAL_WORKER_TOKEN`. **Sin ese valor configurado, responden `503`.** Nunca deben publicarse: el proxy de Vite los bloquea y el firewall solo deja entrar a Tailscale.

| Método y ruta | Qué hace |
|---|---|
| `POST /api/internal/jobs/{id}/progress` | `{"stage", "percent"}`. Pasa el job a `running` |
| `GET /api/internal/jobs/{id}/inputs/{i}` | Baja la foto de entrada `i` (de `input.asset_refs`). Solo mientras el job está abierto |
| `PUT /api/internal/jobs/{id}/outputs/{nombre}` → `204` | Sube un resultado como cuerpo de la petición (hasta `MAX_MODEL_MB`). Nombres: letras minúsculas, números y `_`, con extensión `.glb`, `.npz`, `.webp`, `.png` o `.json` |
| `POST /api/internal/jobs/{id}/result` | `{"status": "completed", "result": {...}}` o `{"status": "failed", "error": {"code", "detail"}}`. Cierra el job |

Archivos que espera el backend en cada tipo de job:

| Job | Entrada (`asset_refs`) | Salidas que reconoce | Campos extra en `result` |
|---|---|---|---|
| `avatar` | foto de cuerpo | `model.glb` (obligatorio), `base.npz` | `shape_source` (`photo`, `manual`, `no_segmentation`, `error`), `body_fingerprint` (SHA-256 en hex) |
| `garment_3d` | frente y, si hay, espalda | `model.glb` (obligatorio), `front_crop.webp`, `back_crop.webp`, `mesh.glb` | `metrics`, `body_fingerprint` |

Al recibir el resultado, el backend actualiza el avatar o la prenda y **borra las fotos de entrada**, también si el job falló. Sin `model.glb`, el job cuenta como fallido.

Ejemplo de un worker en Python:
```python
api = httpx.Client(base_url=f"{BACKEND_URL}/api/internal/jobs", headers={"X-Worker-Token": TOKEN})
photo = api.get(f"/{job_id}/inputs/0").content
api.post(f"/{job_id}/progress", json={"stage": "segmenting", "percent": 30})
api.put(f"/{job_id}/outputs/model.glb", content=glb_bytes)
api.post(f"/{job_id}/result", json={"status": "completed", "result": {"asset_refs": ["model.glb"], "shape_source": "photo"}})
```

## 15. Otros y pendientes

| Ruta | Estado |
|---|---|
| `GET /health` | Prueba de vida: `{"status": "ok", "service": "backend"}` |
| `/storage/...` | Carpeta pública para archivos de demostración. **Ningún archivo de usuario se guarda ahí** |

Lo que la API todavía no hace:
- Los workers de GPU no están conectados: el avatar y las prendas 3D se quedan en `processing` hasta que un worker procese la cola. El contrato de arriba es lo que deben implementar.
- Correos reales: hace falta un servidor SMTP (`SMTP_HOST`).
- Sugerencias de outfits: el worker no está implementado.
- Chat y presencia en línea de los planes (no se guardan en la base).
- El límite de inicios de sesión vive en memoria: con varios procesos de uvicorn habría que moverlo a Redis.
