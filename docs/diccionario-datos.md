# OnDressMe — Diccionario de datos

> **Versión:** 9 (2026-12-03). **Todas las tablas de este diccionario están creadas** (29, en 8 migraciones) **y tienen API** ([`api.md`](api.md)). Cada cambio nuevo: primero aquí, luego una migración.
> **Motor:** MySQL 8.4 LTS · **ORM y migraciones:** SQLAlchemy 2.1 + Alembic · **Frontend revisado:** `origin/backend` `73536bc` (incluye `origin/frontend` `8b2e7a4`).
> Puesta en marcha: [`base-datos.md`](base-datos.md). Borrador del aviso de privacidad: [`aviso-privacidad.md`](aviso-privacidad.md).
>
> **Marcas:** ✅ acordado · 🔶 propuesta, falta confirmar · ❓ pregunta abierta (sección 11).

## 1. Convenciones

- **Idioma:** la documentación está en español; **todos los nombres de la base de datos** (tablas, columnas, restricciones y valores guardados) están en **inglés**.
- `snake_case`, tablas en singular.
- **No usar palabras reservadas de SQL** como nombres (`user`, `order`, `group`, `session`, `system`), aunque MySQL las permita con comillas. Una prueba (`test_no_reserved_words_as_names`) lo revisa en cada tabla y columna.
- Llave primaria `id BIGINT UNSIGNED AUTO_INCREMENT`; `SMALLINT UNSIGNED` en catálogos. Las tablas puente usan llave compuesta.
- Las tablas marcadas **[uuid]** también tienen `uuid BINARY(16)` único (UUIDv7, lo genera el backend). La API muestra el `uuid`, nunca el `id`.
- Las llaves foráneas se llaman `<tabla>_id`, o por su papel cuando hay varias a la misma tabla (`host_id`).
- Los booleanos empiezan con `is_`, `has_` o `shows_`. Las restricciones se nombran `pk_`, `fk_`, `uq_`, `ix_`, `ck_` (automático, en `backend/app/database/base.py`).
- Fechas en UTC (`DATETIME(6)`). Juego de caracteres `utf8mb4`.
- **Columnas comunes** (no se repiten abajo): `created_at` y `updated_at` en todas las tablas salvo catálogos y puentes; `deleted_at` (NULL = activo) en las marcadas **[soft delete]**.
- **Los archivos nunca van en la base de datos.** Las columnas `*_path` (`VARCHAR(255)`) guardan una ruta relativa a la carpeta de almacenamiento **del servidor**, no del dispositivo del usuario. Ejemplo: `people/<uuid>/photo.webp`. El backend elige el nombre del archivo; nunca se usa el nombre original.
- **Listas de valores:** si el equipo administra la lista, es una tabla catálogo. Si el código depende de los valores (estados), es `VARCHAR` + `CHECK`.
- **Preferencias de interfaz** (tema claro/oscuro): en el `localStorage` del navegador, no en la base de datos.
- **Borrado entre tablas:** las llaves foráneas usan `RESTRICT` (el valor por defecto de MySQL): no se puede borrar una fila mientras otra apunte a ella. Borrar una cuenta es un proceso del backend que quita primero los datos dependientes y sus archivos, para que no queden archivos huérfanos en el storage. Excepción: en las tablas puente, la llave hacia la fila "dueña" usa `CASCADE` (no tienen archivos). Y `listing.garment_id` usa `SET NULL`: la publicación sobrevive como registro aunque la prenda se borre.

"Oblig." = la columna es `NOT NULL`.

### Cambiar tablas sin problemas
1. Todo cambio es una migración de Alembic en git. Las tablas nunca se modifican a mano.
2. Una migración ya compartida con el equipo nunca se edita: se crea otra.
3. Una columna nueva empieza opcional o con valor por defecto. Para hacerla obligatoria: agregarla, llenar los datos y después poner `NOT NULL`.
4. Para renombrar o quitar con datos reales: agregar la nueva, copiar, cambiar el código y borrar la vieja en una migración posterior.
5. MySQL no puede deshacer un cambio de estructura a medias: migraciones pequeñas y respaldo antes de aplicarlas en la base compartida.
6. Las restricciones tienen nombre explícito para poder cambiarlas después.
7. Todo cambio actualiza este diccionario en el mismo commit.

## 2. Mapa de tablas

```text
account ─┬─ 1:1 person ─┬─ 1:1 avatar
         │              ├─ 1:1 colorimetry ── color_variant ── color_season
         │              ├─ 1:N garment ── garment_type ── category
         │              │          └─ N:M season, style
         │              ├─ 1:N outfit ── N:M garment
         │              ├─ N:M person (friendship)
         │              ├─ 1:N plan ── N:M person (plan_participant)
         │              └─ N:M listing, store (favoritos)
         ├─ 1:1 store
         ├─ 1:N listing ── 1:N listing_photo
         └─ 1:N account_token, account_session, consent ── privacy_notice
```

**Por qué `account`, `person` y `store` están separadas:** los dos tipos de cuenta inician sesión igual, pero una tienda no tiene fecha de nacimiento, avatar ni outfits. Una sola tabla dejaría muchas columnas vacías. Con tablas separadas, `outfit` y `friendship` apuntan a `person`, así que la propia base de datos impide que una tienda los tenga. El backend revisa que una cuenta nunca tenga `person` y `store` a la vez.

**Por qué `person` y no `user`:** `USER` es palabra clave de SQL (y reservada en Postgres). Además, `person` coincide con el tipo de cuenta `personal`.

## 3. Cuenta, seguridad y privacidad

### `account` [uuid] [soft delete] — inicio de sesión ✅ **creada** (migración `110df08f71ff`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| type | VARCHAR(10) | sí | `personal` \| `store` (`ck_account_type`) |
| email | VARCHAR(254) | sí | Único. El backend lo guarda en minúsculas y sin espacios. Se puede cambiar (ver `account_token`) ✅ |
| password_hash | VARCHAR(255) | sí | Hash Argon2id; nunca la contraseña |
| email_verified_at | DATETIME(6) | no | NULL = no verificado |
| phone | VARCHAR(16) | no | Opcional ✅. Formato `+525512345678`. Solo se exige para publicar mostrando el teléfono |

El índice único de `email` ya ignora mayúsculas y acentos (`utf8mb4_0900_ai_ci`): `ANA@x.com` choca con `ana@x.com`. Por eso no hay `CHECK` de minúsculas: con esa comparación siempre se cumpliría.

### `person` [uuid] — usuarios individuales ✅ **creada** (migración `c49ce004a8d5`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| account_id | FK `account` | sí | Único (1:1) |
| username | VARCHAR(30) | sí | Único y modificable ✅. Ninguna tabla lo usa como llave foránea. El formato (letras, números, `_` y `.`) lo valida el backend |
| name | VARCHAR(80) | sí | |
| birth_date | DATE | sí | Fecha y no edad, porque la edad cambia. El backend exige 18+ (un `CHECK` de MySQL no puede usar la fecha actual). Nunca se muestra a otros |
| height_cm | DECIMAL(4,1) | sí | Único lugar donde se guarda la estatura (perfil, avatar y lobby). `CHECK` 100–250 🔶 |
| photo_path | VARCHAR(255) | no | Foto de perfil |
| banner_path | VARCHAR(255) | no | Imagen del banner ✅ |
| banner_color_hex | CHAR(7) | no | Banner de color liso (selector del frontend) ✅. `CHECK`: formato `#rrggbb` (`ck_person_banner_color_hex`) y no imagen y color a la vez (`ck_person_one_banner`) |

### `store` [uuid] — marca o negocio ✅ **creada** (migración `c49ce004a8d5`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| account_id | FK `account` | sí | Único (1:1) |
| name | VARCHAR(80) | sí | |
| description | VARCHAR(500) | no | |
| photo_path | VARCHAR(255) | no | |
| banner_path | VARCHAR(255) | no | |
| banner_color_hex | CHAR(7) | no | Misma regla que `person` ✅ |

### `account_token` — verificar correo, cambiar correo, recuperar contraseña ✅ **creada** (migración `5b3daaeeb39b`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| account_id | FK `account` | sí | |
| type | VARCHAR(20) | sí | `verify_email` \| `change_email` \| `reset_password` |
| new_email | VARCHAR(254) | no | Obligatorio en `change_email` y prohibido en los demás (`ck_account_token_new_email`). `account.email` conserva el anterior hasta verificar el nuevo |
| token_hash | BINARY(32) | sí | Único. SHA-256 del token: una filtración de la base no sirve para entrar |
| expires_at | DATETIME(6) | sí | |
| used_at | DATETIME(6) | no | Un solo uso |

### `account_session` — sesiones abiertas ✅ **creada** (migración `5b3daaeeb39b`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| account_id | FK `account` | sí | |
| token_hash | BINARY(32) | sí | Único |
| expires_at | DATETIME(6) | sí | |
| revoked_at | DATETIME(6) | no | Permite "cerrar sesión en todos los dispositivos" |

### `privacy_notice` — versiones publicadas ✅ **creada** (migración `5b3daaeeb39b`). `id` SMALLINT, como los catálogos
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| version | VARCHAR(20) | sí | Único |
| document_path | VARCHAR(255) | sí | |
| effective_from | DATETIME(6) | sí | |

### `consent` — prueba de aceptación ✅ **creada** (migración `5b3daaeeb39b`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| account_id | FK `account` | sí | |
| privacy_notice_id | FK `privacy_notice` | sí | Qué versión se aceptó |
| purpose | VARCHAR(30) | sí | `general` \| `face_photo` \| `body_photo_avatar` |
| granted_at | DATETIME(6) | sí | |
| revoked_at | DATETIME(6) | no | Posterior a `granted_at` (`ck_consent_revoked_after_granted`) |

Las filas de `consent` son evidencia legal: no se borran ni se editan, salvo `revoked_at`. Aceptar de nuevo crea otra fila.

### Notas legales (México)
Resumen del texto vigente de la [LFPDPPP](https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPDPPP.pdf) (última reforma DOF 14-11-2025). **No es asesoría legal: un abogado debe revisarlo antes de abrir la plataforma.**

| Artículo | Qué dice | Efecto en el diseño |
|---|---|---|
| 2-VI | Datos sensibles: afectan la esfera más íntima o conllevan riesgo grave, e **incluyen expresamente los que pueden revelar origen racial o étnico**. La lista no es exhaustiva y no menciona biométricos | Rostro, cuerpo, avatar y **tono de piel** se tratan como sensibles |
| 7 | El consentimiento se puede revocar en cualquier momento | `consent.revoked_at` |
| 8 | Los datos sensibles requieren consentimiento **expreso y por escrito** (firma o mecanismo de autenticación) | Casilla separada y sin marcar antes de cada tipo de foto, con sesión iniciada |
| 10, 12 | Solo los datos necesarios; eliminarlos cuando dejan de serlo | Fotos borradas tras procesarse; no se pide género; colorimetría guarda solo el resultado |
| 14–16 | Aviso de privacidad con identidad y domicilio del responsable, datos, finalidades y derechos ARCO | [Borrador](aviso-privacidad.md) |
| 19 | Avisar de inmediato a los titulares de vulneraciones de seguridad importantes | Definir un procedimiento |

- El soft delete **no basta** si alguien pide cancelar sus datos: tras el periodo de bloqueo hay que borrarlos o anonimizarlos, archivos incluidos.
- El texto de la ley no tiene una regla de edad propia. La fecha de nacimiento es autodeclarada: baja el riesgo pero no comprueba la edad.
- Sin investigar: ley de protección al consumidor para el marketplace y alojar datos fuera de México.

### Lista de cumplimiento antes de abrir la plataforma
Un túnel público también cuenta como abrirla. Entre paréntesis, artículos de la LFPDPPP.

- [ ] Aviso de privacidad integral y simplificado, con identidad y domicilio del responsable (14–16). Hay un [borrador](aviso-privacidad.md)
- [x] Consentimiento expreso para rostro y cuerpo, guardado en `consent` (8): `/api/consents`; falta la casilla en el frontend
- [ ] Si se usan personas reales en pruebas o demos: su consentimiento y sus archivos fuera del repositorio (6, 8, 18). El equipo indica que los modelos actuales son personas ficticias
- [x] Borrado automático de fotos de rostro y cuerpo, también cuando el procesamiento falla (10, 12). La de colorimetría nunca se guarda; la del avatar se borra al terminar el job
- [x] Archivos privados servidos solo a su dueño, con sesión iniciada (18). Todos en `backend/private/`; nada de usuarios en `/storage`
- [x] Autenticación en toda la API; cada quien accede solo a sus datos (18). Públicos solo el catálogo, el feed, las tiendas y el análisis de colorimetría sin guardar
- [x] Token de workers obligatorio y contraseñas en Redis y MySQL (18)
- [x] Revisar el tipo real del archivo y quitar metadatos EXIF, que pueden incluir ubicación (12, 18)
- [ ] Responsable de solicitudes ARCO (29); respuesta en 20 días hábiles (31)
- [x] Borrado o anonimización de cuentas, incluidos archivos (24 en adelante): `DELETE /api/account`. Los respaldos rotan a los 14 días
- [ ] Procedimiento ante vulneraciones (19) y acuerdo de confidencialidad del equipo (20)
- [ ] No guardar el resultado de colorimetría con tono de piel en el `localStorage` del navegador cuando haya cuentas (18). La API ya lo guarda (`/api/colorimetry/me`); falta el cambio en el frontend
- [ ] Revisión legal, incluidos los proveedores por los que pasan los datos (35, 36)

## 4. Avatar y colorimetría

### `avatar` [uuid] — uno por persona ✅ **creada** (migración `24394785b821`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| person_id | FK `person` | sí | **Único**: la base impide un segundo avatar. Regenerar actualiza la fila |
| model_path | VARCHAR(255) | no | GLB. NULL mientras se genera |
| base_path | VARCHAR(255) | no | `.npz` con el cuerpo base y los puntos de referencia, para reesculpir sin la foto |
| body_fingerprint | CHAR(64) | no | SHA-256 del cuerpo; indica a qué cuerpo se ajustó cada prenda |
| status | VARCHAR(12) | sí | `processing` \| `ready` \| `failed`. Por defecto `processing`. `ready` exige `model_path` (`ck_avatar_ready_has_model`) |
| shape_source | VARCHAR(20) | no | `photo` \| `manual` \| `no_segmentation` \| `error` |
| chest_factor | DECIMAL(3,2) | sí | 0.85–1.40, neutro 1.00 |
| waist_factor | DECIMAL(3,2) | sí | 0.80–1.35 |
| hips_factor | DECIMAL(3,2) | sí | 0.85–1.40 |
| arms_factor | DECIMAL(3,2) | sí | 0.80–1.70 |
| legs_factor | DECIMAL(3,2) | sí | 0.80–1.50 |
| bust_cm | DECIMAL(4,2) | sí | 0–11 **cm**, neutro 0 |

Los seis controles son los de `body_shape.py` ✅; cada uno tiene su `CHECK` de rango y valor por defecto neutro (1.00 o 0). Si SAM 3D Body no reconoce el pecho de alguien, se corrige a mano con `bust_cm`; no se guarda sexo ni género. No se guardan peso, hombros, grasa ni músculo. La foto de cuerpo se borra tras procesarse ✅.

### `color_season` (catálogo) ✅ **creada** (migración `24394785b821`), con los 4 valores
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| code | VARCHAR(10) | sí | Único: `spring`, `summer`, `autumn`, `winter` |
| name | VARCHAR(20) | sí | |

### `color_variant` (catálogo) ✅ **creada** (migración `24394785b821`), con las 12 variantes
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| color_season_id | FK `color_season` | sí | |
| code | VARCHAR(20) | sí | Único: `light_spring`, `true_spring`, `bright_spring`, `light_summer`, `true_summer`, `soft_summer`, `soft_autumn`, `true_autumn`, `deep_autumn`, `deep_winter`, `true_winter`, `bright_winter` |
| name | VARCHAR(30) | sí | "Deep Autumn" (el mismo nombre que `variants.py`) |

**Las paletas se quedan en el código del backend** (`colorimetry/variants.py` y `palettes.py`), no en tablas. Cada variante tiene unos 10 colores, colores a evitar, consejos de maquillaje y descripción, y el motor de reglas los necesita. Copiarlos a la base crearía dos fuentes de verdad. La base guarda qué variante obtuvo cada persona y el backend agrega la paleta al responder. Si el equipo quiere editar paletas sin desplegar código, pasarían a una tabla `palette_color`. 🔶

### `colorimetry` — un resultado por persona ✅ **creada** (migración `24394785b821`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| person_id | FK `person` | sí | Único. "Repetir análisis" reemplaza la fila |
| color_variant_id | FK `color_variant` | sí | La estación sale de aquí; guardarla también sería redundante |
| undertone | VARCHAR(10) | sí | `warm` \| `cool` \| `neutral` |
| undertone_lean | VARCHAR(4) | sí | `warm` \| `cool` (hacia dónde se inclina un neutro) |
| undertone_strength | VARCHAR(10) | sí | `clear` \| `leaning` \| `balanced`. `balanced` usa la paleta neutra. `undertone = neutral` si y solo si no es `clear` (`ck_colorimetry_neutral_strength`) |
| depth | VARCHAR(5) | sí | `light` \| `deep` |
| contrast | VARCHAR(6) | sí | `high` \| `medium` \| `soft` |
| undertone_score | DECIMAL(4,3) | sí | −1 frío … +1 cálido |
| depth_score | DECIMAL(4,3) | sí | −1 claro … +1 profundo |
| chroma_score | DECIMAL(4,3) | sí | −1 suave … +1 vivo. Con las dos anteriores, el backend recalcula el color estrella |
| confidence | DECIMAL(3,2) | sí | 0–1 |
| confidence_label | VARCHAR(6) | sí | `low` \| `medium` \| `high` |
| rules_version | VARCHAR(20) | sí | Versión de las reglas usadas, para identificar resultados viejos si cambian |
| analyzed_at | DATETIME(6) | sí | |

- La foto de rostro se borra tras el análisis ✅. El backend ya lo hace: analiza en memoria y no la guarda.
- **No se guardan** ✅: respuestas del cuestionario, colores detectados de piel, cabello y ojos, ni la lista de "razones". El tono de piel puede revelar origen étnico (art. 2-VI) y nada de eso hace falta para mostrar el resultado. Los chips de "lo que detectamos" solo se ven justo después del análisis.
- La colorimetría requiere cuenta ✅: el resultado siempre pertenece a una `person`.
- Los datos de `color_season` y `color_variant` se insertan en la misma migración que crea las tablas. Una prueba (`test_database_base.py`) revisa que las 12 variantes coincidan con `variants.py`.
- El código aún devuelve claves en español (`Primavera`, `Cálido`, `Alto`). El backend las traducirá a los códigos en inglés de arriba al guardar. 🔶

## 5. Prendas

### Catálogos (los administra el equipo) ✅ **creadas** (migración `f44d6477fdba`), con datos iniciales
| Tabla | Columnas | Valores iniciales |
|---|---|---|
| `category` | code, name | top, bottom, outerwear, shoes, accessory |
| `garment_type` | category_id, code, name, slot, pipeline_code (NULL si no hay soporte 3D) | `tshirt`→`tshirt`, `tank_top`→`tank`, `long_sleeve`→`longsleeve`, `pants`, `shorts`, `jacket`→`jacket`, `blazer`→`jacket`, `shoes`→`shoes`, `cap` y `earrings` sin 3D |
| `size` | kind (`clothing` \| `shoes` \| `one_size`), code, sort_order. Único (kind, code). `kind` y no `system`: SYSTEM es palabra reservada | XS–XXL; calzado MX 22–30 de media en media; `ONE` |
| `season` | code, name | spring, summer, autumn, winter |
| `style` | code, name | classic, relaxed, minimal |
| `occasion` | code, name | work, weekend, party, formal, sport 🔶 |

`slot` es la zona del maniquí: `torso`, `legs`, `feet`, `head`, `accessory`. `season` (cuándo se usa una prenda) es una idea distinta de `color_season` (colorimetría).

### `garment` [uuid] [soft delete] — clóset ✅ **creadas** (migración `f44d6477fdba`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| person_id | FK `person` | sí | |
| name | VARCHAR(80) | sí | |
| garment_type_id | FK `garment_type` | sí | La categoría sale de aquí; guardarla también sería redundante |
| fit | VARCHAR(8) | sí | `tight` \| `regular` \| `loose` (los valores del pipeline 3D). Por defecto `regular` |
| size_id | FK `size` | no | |
| brand | VARCHAR(80) | no | Texto libre 🔶 |
| primary_color_hex | CHAR(7) | no | También sirve para combinar prendas con la paleta de colorimetría |
| secondary_color_hex | CHAR(7) | no | NULL en prendas de un solo color. No puede haber secundario sin principal (`ck_garment_secondary_needs_primary`) |
| is_favorite | BOOLEAN | sí | Por defecto falso. Alimenta el filtro "Favoritas" del clóset |
| model_status | VARCHAR(12) | sí | `processing` \| `ready` \| `failed` \| `unsupported`. Por defecto `processing`. `ready` exige `model_path` |
| front_crop_path | VARCHAR(255) | no | Recorte privado sin fondo; también es la miniatura del clóset ✅ |
| back_crop_path | VARCHAR(255) | no | Recorte privado sin fondo ✅ |
| mesh_path | VARCHAR(255) | no | Malla original, independiente del cuerpo |
| model_path | VARCHAR(255) | no | GLB ajustado y texturizado para el avatar actual |
| body_fingerprint | CHAR(64) | no | Cuerpo al que se ajustó. Si difiere de `avatar.body_fingerprint`, hay que reajustar |
| pipeline_info | JSON | no | Métricas y advertencias. La base nunca filtra por aquí |

- Color principal y secundario son dos datos distintos con cantidad fija, así que dos columnas no rompen la primera forma normal.
- El tono de color del filtro (cálido, frío, neutro) se calcula del hex y no se guarda. 🔶
- Las fotos de frente y espalda son obligatorias al crear una prenda. Los originales se borran y **se guardan los recortes sin fondo** ✅, para retexturizar cuando cambia el cuerpo. El pipeline aún no los guarda y falta probar si acepta recortes como entrada `[POR VERIFICAR]`.

### `garment_season` y `garment_style` ✅ **creadas** (migración `f44d6477fdba`)
Puentes N:M: (`garment_id`, `season_id`) y (`garment_id`, `style_id`), PK compuesta. Opcionales para el usuario. `garment_id` usa `ON DELETE CASCADE`. En Python: `garment.seasons` y `garment.styles`.

## 6. Outfits

### `outfit` [uuid] [soft delete] ✅ **creada** (migración `b95edf50d061`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| person_id | FK `person` | sí | |
| name | VARCHAR(80) | sí | |
| occasion_id | FK `occasion` | no | |
| image_path | VARCHAR(255) | no | Captura del maniquí vestido ✅ |

La imagen evita cargar modelos 3D en las listas. Muestra el cuerpo del usuario, así que es privada (en `backend/private/`, servida por `GET /api/outfits/{uuid}/image` solo al dueño) y se borra con la cuenta. Si se quita una prenda del outfit, la captura queda vieja: el backend la borra y el frontend genera otra. 🔶

### `outfit_garment` ✅ **creada** (migración `b95edf50d061`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| outfit_id | FK `outfit` | sí | PK compuesta con `garment_id`. `ON DELETE CASCADE` |
| garment_id | FK `garment` | sí | Se permiten varias piezas del mismo tipo, pero no la misma prenda dos veces (PK). `ON DELETE CASCADE` |
| layer | TINYINT UNSIGNED | sí | Orden de capas: 0 abajo (playera), mayor encima (chamarra). Por defecto 0. En Python, `outfit.items` sale ordenado por capa |

**Regla de borrado:** al borrar una prenda, el outfit muestra las restantes. Si no queda ninguna activa, el backend llena `outfit.deleted_at` en la misma transacción. Implementada en `DELETE /api/garments/{uuid}` (`app/services/closet.py`), que además borra la captura vieja de cada outfit afectado.

**Lo revisa el backend, no la base:** que todas las prendas de un outfit sean de la misma persona que el outfit.

## 7. Marketplace

### `listing` [uuid] [soft delete] ✅ **creada** (migración `622aadd06181`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| account_id | FK `account` | sí | Vendedor: persona o tienda |
| garment_id | FK `garment` | no | Prenda del clóset del vendedor. NULL para artículo nuevo de tienda. `ON DELETE SET NULL` |
| title | VARCHAR(80) | sí | |
| description | VARCHAR(1000) | sí | |
| garment_type_id | FK `garment_type` | sí | |
| size_id | FK `size` | sí | |
| brand | VARCHAR(80) | no | |
| item_condition | VARCHAR(15) | sí | `new_with_tags` \| `like_new` \| `very_good` \| `good` \| `fair` (las cinco del frontend). No `condition`: es palabra clave de SQL |
| price | DECIMAL(10,2) | sí | Mayor que 0. Nunca `FLOAT` para dinero |
| currency | CHAR(3) | sí | Por defecto `MXN`. `CHECK`: solo `MXN` por ahora; agregar otra moneda es una migración |
| status | VARCHAR(10) | sí | `draft` \| `published` \| `sold` \| `withdrawn`. Por defecto `draft` |
| shows_phone | BOOLEAN | sí | Por defecto falso |
| shows_email | BOOLEAN | sí | Por defecto verdadero. `CHECK`: al menos uno de los dos es verdadero (`ck_listing_has_contact`) |

**Índice** `ix_listing_status_created_at` (status, created_at): acelera el feed "publicadas, las más nuevas primero". `EXPLAIN` confirma que MySQL lo usa.

- Los datos de contacto se leen de `account`: un teléfono nuevo actualiza todas las publicaciones. Si se muestra el teléfono, el backend exige que exista.
- Título, tipo, talla y marca se copian de la prenda **a propósito**: una publicación es una foto del momento y no debe cambiar al editar el clóset.
- Si se borra la prenda, su publicación pasa a `withdrawn`. 🔶
- Pagos, envíos y chat quedan fuera de la plataforma ✅.

### `listing_photo` ✅ **creada** (migración `622aadd06181`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| listing_id | FK `listing` | sí | `RESTRICT`: el backend borra el archivo antes que la fila |
| photo_path | VARCHAR(255) | sí | Se conserva: los compradores necesitan verla |
| sort_order | TINYINT UNSIGNED | sí | Único por publicación; la primera es la portada |

### `favorite_listing` y `favorite_store` ✅ **creada** (migración `622aadd06181`)
Puentes (`person_id`, `listing_id`) y (`person_id`, `store_id`), PK compuesta, con `created_at` (sin `updated_at`), ambas llaves con `CASCADE`. Las prendas propias usan `garment.is_favorite`. Dos tablas en lugar de una genérica "tipo + id", para que la base pueda revisar las llaves foráneas.

## 8. Social

### `friendship` ✅ **creada** (migración `1aeefd93ef56`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| requester_id | FK `person` | sí | |
| addressee_id | FK `person` | sí | Distinto de quien envía |
| status | VARCHAR(10) | sí | `pending` \| `accepted` \| `rejected`. Por defecto `pending` |
| responded_at | DATETIME(6) | no | NULL si y solo si está `pending` (`ck_friendship_responded_at`) |

Índice único **funcional** `uq_friendship_pair` sobre `(LEAST(requester_id, addressee_id), GREATEST(...))`: A→B y B→A dan la misma llave, así que no pueden existir a la vez. Además, `ck_friendship_not_self` impide una solicitud a uno mismo. Ambas llaves usan `CASCADE` (sin archivos). Bloquear usuarios: ❓ P3.

### `plan` [uuid] [soft delete] ✅ **creada** (migración `1aeefd93ef56`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| host_id | FK `person` | sí | |
| title | VARCHAR(80) | sí | |
| outfit_id | FK `outfit` | no | Obligatorio al crear (backend); `ON DELETE SET NULL` |
| starts_at | DATETIME(6) | sí | UTC |

### `plan_participant` ✅ **creada** (migración `1aeefd93ef56`)
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| plan_id | FK `plan` | sí | PK compuesta con `person_id` |
| person_id | FK `person` | sí | Debe ser amigo del anfitrión (lo revisa el backend) |
| outfit_id | FK `outfit` | no | Qué va a usar 🔶. `ON DELETE SET NULL` |
| status | VARCHAR(10) | sí | `invited` \| `accepted` \| `declined`. Por defecto `invited` |

No se guardan mensajes ✅. Quién está en línea es efímero y vive en Redis, como los jobs.

## 9. Diferencias con el frontend (`origin/backend` `73536bc`)

| Pantalla | Hoy | Acordado / en la base |
|---|---|---|
| Registro | Nombre, correo, teléfono obligatorio, contraseña, tipo de cuenta (modo demo en `sessionStorage`) | **La API ya existe** (`POST /api/auth/register`, ver `base-datos.md` §5). Al formulario le faltan `username`, fecha de nacimiento, estatura y la casilla del aviso; el teléfono pasa a opcional |
| Registro | Sin verificación de correo ni recuperación de contraseña | `account_token` |
| Editar perfil | "Fit preferido" y "Estilo" | Se quitan; no se guardan |
| Banner | Foto **o** selector de color, guardado en `localStorage` | `banner_path` o `banner_color_hex` |
| Perfil de tienda | Nombre, correo, teléfono, banner | Faltan foto y descripción |
| Agregar prenda | 1 foto, categoría, fit | 2 fotos, `garment_type`, talla opcional |
| Editar prenda | Nombre, categoría y un campo libre "fit o talla" | `fit` (lista) y `size` (catálogo) separados |
| Fit de prenda | Relaxed / Classic / Tailored | tight / regular / loose (lo que entiende el pipeline) |
| Detalle de prenda | — | Falta editar marca, colores, temporadas y estilos |
| Outfits | Una pieza por zona (`pieces: {shirt, pants…}`); la captura no se sube | Varias piezas por tipo, ocasión e imagen guardada |
| Vender | Nombre, precio, categoría, talla, estado, descripción, foto | Persona: desde su clóset. Falta elegir contacto |
| Contacto | Solo WhatsApp | Teléfono, correo o ambos |
| Favoritos | Solo publicaciones | También prendas y tiendas |
| Lobby | "Conectar" instantáneo | Solicitud, aceptar o rechazar |
| Lobby | "Rol" y "estilo" de cada miembro | No se guardan 🔶 (P4) |
| Controles de cuerpo (perfil) | Pecho 70–130 %, busto 0–140, cintura/cadera/brazos/piernas 70–130 % | Rangos del backend: pecho 85–140 %, cintura 80–135 %, cadera 85–140 %, brazos 80–170 %, piernas 80–150 %, busto 0–11 cm |
| Colorimetría | Foto + 6 preguntas + hasta 3 confirmaciones; resultado en `localStorage` | `colorimetry` (una fila por persona) |
| Colorimetría | Muestra colores detectados de piel, cabello y ojos | No se guardan; solo se ven justo después del análisis |

## 10. Registro de decisiones

| Fecha | Decisión |
|---|---|
| 2026-12-01 | Un avatar por persona; sin tabla de ajuste de prendas; normalizar lo que se filtra; BIGINT + UUID público; soft delete; tienda separada; SQLAlchemy + Alembic |
| 2026-12-02 | Se quita género; teléfono opcional; controles actuales del avatar; se guardan recortes de prendas e imagen del outfit; tema en `localStorage`; banner personal; username y correo modificables; MySQL 8.4 en Docker |
| 2026-12-03 | **Nombres de la base en inglés**; `person` en lugar de `user`; colorimetría rediseñada para las 12 variantes; paletas en código (propuesta); se guarda el color del banner; no se guardan respuestas ni colores detectados de colorimetría; colorimetría requiere cuenta; **documentación en español**; tablas `account`, `person`, `store`, `account_token`, `account_session`, `privacy_notice`, `consent`, `avatar`, `color_season`, `color_variant` y `colorimetry` creadas; catálogos con datos iniciales en la migración; catálogos de prendas y `garment` creados; `size.system` pasa a `size.kind` (palabra reservada); se agrega `jacket` al catálogo porque el pipeline ya lo soporta; `outfit` y `outfit_garment` creadas (ambas llaves del puente con `CASCADE`); marketplace creado (`SET NULL` en `listing.garment_id`, moneda solo `MXN`, primer índice explícito); social creado con índice funcional para el par de amigos; **todas las tablas del diccionario creadas**; llaves foráneas con `RESTRICT` |
| 2026-12-03 (API) | **Cerrar la cuenta** borra el contenido y los archivos al instante (sin periodo de bloqueo) y anonimiza `account`, `person`/`store`, que se quedan porque `consent` apunta a ellos; **revocar un consentimiento** borra lo obtenido con él (`face_photo` → `colorimetry`, `body_photo_avatar` → `avatar`); toda imagen subida se vuelve a codificar como WebP (sin EXIF); las fotos de entrada de los jobs se borran al terminar aunque fallen; perfiles de personas solo con sesión, tiendas y feed públicos; el contacto de una publicación solo con sesión; quien envía una solicitud de amistad no ve el rechazo; los del plan ven la captura de los outfits elegidos para él; se agrega `Listing.account` (relación, sin cambio en la base) |

## 11. Preguntas abiertas

| # | Pregunta | Propuesta |
|---|---|---|
| P3 | ¿Una persona puede bloquear a otra? | Sí, tabla `block` antes de abrir el lobby |
| P4 | ¿Se conserva el "rol" del lobby? | No |
| P5 | ¿Los amigos ven tu avatar 3D en el lobby? | Solo con consentimiento aparte, desactivado por defecto |
| P6 | ¿Se puede probar en el avatar una publicación ajena o de tienda? | Después; requiere un modelo 3D por publicación |
| P7 | Cuestionario de preferencias de outfits: ¿qué preguntas? (No el de colorimetría) | Sin tablas hasta definirlo |
| P9 | Colores de las paletas: ¿en código o en una tabla que edite el equipo? | En código por ahora |
