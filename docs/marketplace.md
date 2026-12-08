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
- Las **cuentas de tienda** ven el Marketplace pero ya no publican: publicar exige una prenda del armario, y las
  tiendas no tienen armario.
- "Guardar" (corazón) sigue siendo local del navegador (no se guarda en `favorite_listing`).
- El Marketplace se refresca al abrirlo y cada 20 s mientras está abierto.
- Pruebas: `.venv\Scripts\python -m pytest tests/test_marketplace.py` (reglas puras). Las rutas se verificaron
  además de punta a punta contra MySQL con cuentas de prueba (ya eliminadas).
