# Marketplace

Las publicaciones viven en la base de datos (tabla `listing` del esquema original; **no hace falta ningún script SQL
nuevo**). Cada persona publica una prenda **de su armario** (ya no se sube una foto), los demás la ven en el
Marketplace y contactan al vendedor, y el vendedor maneja la venta desde **Mis artículos**.

## Cómo se usa

1. **Publicar**: Marketplace → botón `+` → "Give a good piece a new home". Se elige la prenda entre las del armario
   (con su imagen) y se llenan nombre, precio (MXN), talla, condición y descripción. La categoría sale de la prenda.
   Solo salen prendas 3D ya guardadas en la cuenta; una prenda no se puede publicar dos veces mientras su publicación
   esté Disponible o En pausa (si está Vendida, se puede volver a publicar).
2. **Ver y contactar**: el Marketplace muestra todo lo Disponible. En el detalle hay "Contact on WhatsApp" (teléfono de
   la cuenta del vendedor) y "Send an email" (su correo).
3. **Mis artículos**: pestaña del Marketplace con todas tus publicaciones y tres botones de estado:

| Botón | Estado API | Valor en `listing.status` | ¿Sale en el Marketplace? |
|---|---|---|---|
| Disponible | `available` | `published` | Sí |
| En pausa | `paused` | `withdrawn` | No (solo tú la ves) |
| Vendido | `sold` | `sold` | No |

Se puede cambiar de un estado a cualquiera de los otros (p. ej. volver de En pausa a Disponible).

**Eliminar**: el icono de bote de basura de cada publicación en Mis artículos la elimina (pide confirmación; no se deshace). La prenda sigue en el armario y se puede volver a publicar.

Se quitaron las publicaciones de ejemplo (Vintage wool blazer, Linen trousers, Merino knit, Leather loafers) que
estaban en el código: ahora el Marketplace empieza vacío.

## API (`base de datos/api/marketplace.py`, requiere sesión)

| Método y ruta | Qué hace |
|---|---|
| `GET /marketplace?q=` | Publicaciones Disponibles de cualquier persona (busca por nombre o vendedor) |
| `GET /marketplace/mine` | Tus publicaciones en cualquier estado (solo cuentas personales) |
| `POST /marketplace` | Publica `{garment_id, title, price, size, condition, description}`; copia la foto de la prenda |
| `PATCH /marketplace/{id}/status` | `{status: available\|paused\|sold}`; solo el dueño |
| `DELETE /marketplace/{id}` | Elimina tu publicación (borrado lógico; la prenda del armario no se toca) |
| `GET /marketplace/{id}/photo` | Foto; solo si está Disponible o es tuya |

Reglas: la prenda debe ser tuya y estar lista (`404` si no); precio > 0 con hasta 2 decimales; talla de ropa
(XS–XXL) o de calzado (22–30) según la prenda; condición `new_with_tags|like_new|very_good|good|fair`. Moneda: MXN
(el esquema solo la admite; la interfaz decía USD).

La foto se **copia** a `almacenamiento/personas/<persona>/marketplace/<publicación>/foto.jpg`, así los demás la ven
sin acceder al armario del vendedor y no desaparece si la prenda se borra.

## Notas y límites

- El contacto es el teléfono/correo de la cuenta del vendedor (`shows_phone` queda activo si hay teléfono). No hay
  mensajería interna: el proyecto no tenía y WhatsApp ya era el canal que usaba el Marketplace.
- Las **cuentas de tienda** también publican (ver abajo).
- "Guardar" (corazón) sigue siendo local del navegador (no se guarda en `favorite_listing`).
- El Marketplace se refresca al abrirlo y cada 20 s mientras está abierto.
- Pruebas: `.venv\Scripts\python -m pytest tests/test_marketplace.py` (reglas puras). Las rutas se verificaron
  además de punta a punta contra MySQL con cuentas de prueba (ya eliminadas).

## Cuentas de tienda

Una tienda tiene las mismas secciones que una persona: Studio (maniquí 3D), My closet (botón `+` para generar
prendas), Marketplace (publicar y manejar sus publicaciones) y su perfil. No tiene amigos, Lobby ni closet compartido,
y no aparece en la búsqueda de personas. En el Marketplace sale con el nombre de la tienda.

Por dentro, maniquí, prendas y publicaciones cuelgan de la tabla `person`, así que la API le crea a la tienda una fila
interna en `person` la primera vez que la usa (`current_person` en `api/auth.py`). Usuario, fecha de nacimiento y
estatura de esa fila son de relleno y nunca se muestran.

**No hay cambio de esquema ni script SQL.** Para aplicarlo, en la central y en cada PC con API de datos: actualizar el
código, reiniciar la API (puerto 8002) y volver a generar o recargar el frontend. Las tiendas que ya existen no
necesitan nada.

## Perfil de tienda

Las publicaciones de una tienda tienen el botón **Ver perfil** (en la tarjeta y en el detalle). Abre "Publicaciones de <tienda>": una cuadrícula al estilo de Facebook Marketplace con todo lo que la tienda tiene Disponible, con búsqueda, filtro por categoría y orden por fecha o precio. La API marca estas publicaciones con `seller.isStore`.

Arriba de las publicaciones va el **banner** de la tienda en grande (imagen o color). La tienda lo sube desde su perfil o desde esta misma página con **Customize**; los demás solo lo ven. Rutas: `GET /marketplace/stores/{seller.id}` y `.../banner`.

## Detalle de una publicación

Se abre como una hoja desde abajo: categoría, nombre, foto, precio, descripción, categoría/talla/estado, tarjeta del vendedor (con su foto, `GET /marketplace/sellers/{seller.id}/photo`) y los botones de WhatsApp y correo. Solo las **tiendas** muestran "Vendedor verificado" y el botón **Ver tienda**.
