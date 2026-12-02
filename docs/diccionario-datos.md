# OnDressMe — Diccionario de datos

> **Versión:** borrador 1 (2026-12-02). Todavía **no hay DDL**: este documento se revisa y acuerda antes de crear tablas.
> **Motor:** MySQL 8.4 LTS · **ORM y migraciones:** SQLAlchemy 2.0 + Alembic · **Frontend revisado:** `origin/frontend` `98c0da0`.
>
> **Marcas:** ✅ acordado · 🔶 propuesta, falta confirmar · ❓ pregunta abierta (sección 10).

## 1. Convenciones

- `snake_case`, en español, singular, sin acentos ni ñ en los nombres (`contrasena_hash`).
- Clave primaria `id BIGINT UNSIGNED AUTO_INCREMENT`; en catálogos, `SMALLINT UNSIGNED`. Las tablas puente usan clave compuesta.
- `uuid BINARY(16)` único (UUIDv7, lo genera el backend) en las tablas marcadas **[uuid]**. La API expone el `uuid`, nunca el `id`.
- Claves foráneas `<tabla>_id`, o un nombre de rol si hay varias a la misma tabla (`anfitrion_id`).
- Booleanos `es_` / `tiene_` / `muestra_`. Restricciones `fk_`, `uq_`, `ix_`, `ck_`.
- Fechas en UTC (`DATETIME(6)`). Charset `utf8mb4`.
- **Columnas comunes** (no se repiten abajo): `creado_en` y `actualizado_en` en todas las tablas salvo catálogos y puentes; `eliminado_en` (NULL = activo) en las marcadas **[borrado lógico]**.
- **Los archivos no van en la BD.** Las columnas `ruta_*` (`VARCHAR(255)`) guardan la ruta relativa al storage central.
- **Listas de valores:** si la administra el equipo, es una tabla catálogo. Si el código depende de los valores (estados), es `VARCHAR` + `CHECK`.

"Oblig." = la columna es `NOT NULL`.

## 2. Mapa de tablas

```text
cuenta ─┬─ 1:1 usuario ─┬─ 1:1 avatar
        │               ├─ 1:1 colorimetria ── estacion_color ── color_paleta
        │               ├─ 1:N prenda ── tipo_prenda ── categoria
        │               │         └─ N:M temporada, estilo
        │               ├─ 1:N outfit ── N:M prenda
        │               ├─ N:M usuario (amistad)
        │               ├─ 1:N plan ── N:M usuario (plan_participante)
        │               └─ N:M publicacion, tienda (favoritos)
        ├─ 1:1 tienda
        ├─ 1:N publicacion ── 1:N publicacion_foto
        └─ 1:N token_cuenta, sesion, consentimiento ── aviso_privacidad
```

**Por qué `cuenta`, `usuario` y `tienda` por separado:** ambos tipos de cuenta inician sesión igual, pero una tienda no tiene fecha de nacimiento, avatar ni outfits. Con una sola tabla habría muchas columnas vacías. Así, además, `outfit` y `amistad` apuntan a `usuario` y la BD impide que una tienda los tenga. Que una cuenta no tenga a la vez `usuario` y `tienda` lo valida el backend.

## 3. Cuenta, seguridad y privacidad

### `cuenta` [uuid] [borrado lógico] — inicio de sesión ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| tipo | VARCHAR(10) | sí | `personal` \| `tienda` |
| correo | VARCHAR(254) | sí | Único, en minúsculas |
| contrasena_hash | VARCHAR(255) | sí | Hash Argon2id; nunca la contraseña |
| correo_verificado_en | DATETIME(6) | no | NULL = sin verificar |
| telefono | VARCHAR(16) | no | Formato `+525512345678`. ❓ P1 |
| tema | VARCHAR(10) | sí | `claro` \| `oscuro` |

### `usuario` [uuid] — datos de la persona ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| cuenta_id | FK `cuenta` | sí | Único (1:1) |
| nombre_usuario | VARCHAR(30) | sí | Único |
| nombre | VARCHAR(80) | sí | |
| fecha_nacimiento | DATE | sí | El backend exige 18 años (un `CHECK` de MySQL no puede usar la fecha actual) |
| genero | VARCHAR(20) | sí | `hombre` \| `mujer` \| `otro` \| `prefiere_no_decir`. No afecta al avatar. ❓ P2 |
| altura_cm | DECIMAL(4,1) | sí | Única fuente de la altura (perfil, avatar y lobby) |
| ruta_foto | VARCHAR(255) | no | Foto de perfil |
| ruta_banner | VARCHAR(255) | no | 🔶 El frontend ya lo muestra en cuentas personales. ❓ P3 |

### `tienda` [uuid] — marca o negocio ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| cuenta_id | FK `cuenta` | sí | Único (1:1) |
| nombre | VARCHAR(80) | sí | |
| descripcion | VARCHAR(500) | no | |
| ruta_foto | VARCHAR(255) | no | |
| ruta_banner | VARCHAR(255) | no | |

### `token_cuenta` — verificar correo y recuperar contraseña 🔶
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| cuenta_id | FK `cuenta` | sí | |
| tipo | VARCHAR(25) | sí | `verificar_correo` \| `recuperar_contrasena` |
| token_hash | BINARY(32) | sí | Único. SHA-256 del token, para que una fuga de la BD no permita usarlo |
| expira_en | DATETIME(6) | sí | |
| usado_en | DATETIME(6) | no | Un solo uso |

### `sesion` — sesiones abiertas 🔶
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| cuenta_id | FK `cuenta` | sí | |
| token_hash | BINARY(32) | sí | Único |
| expira_en | DATETIME(6) | sí | |
| revocada_en | DATETIME(6) | no | Permite cerrar sesión en todos los dispositivos |

### `aviso_privacidad` — versiones publicadas 🔶
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| version | VARCHAR(20) | sí | Única |
| ruta_documento | VARCHAR(255) | sí | |
| vigente_desde | DATETIME(6) | sí | |

### `consentimiento` — prueba de aceptación 🔶
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| cuenta_id | FK `cuenta` | sí | |
| aviso_privacidad_id | FK `aviso_privacidad` | sí | Qué versión aceptó |
| finalidad | VARCHAR(30) | sí | `general` \| `foto_rostro` \| `foto_cuerpo_avatar` |
| otorgado_en | DATETIME(6) | sí | |
| revocado_en | DATETIME(6) | no | |

### Notas legales (México)
Resumen del texto vigente de la [LFPDPPP](https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPDPPP.pdf) (última reforma DOF 14-11-2025). **No es asesoría legal: conviene que lo revise un abogado antes de abrir la plataforma.**

| Artículo | Qué dice | Efecto en el diseño |
|---|---|---|
| 2-VI | Son sensibles los datos de la esfera más íntima o de riesgo grave. La lista no es limitativa y **no menciona los biométricos** | Por prudencia, tratamos rostro, cuerpo y avatar como sensibles |
| 7 | El consentimiento se puede revocar en cualquier momento | `consentimiento.revocado_en` |
| 8 | Los datos sensibles requieren consentimiento **expreso y por escrito** (firma o mecanismo de autenticación) | Casilla separada y sin premarcar antes de cada tipo de foto, con sesión iniciada |
| 10 y 12 | Solo datos necesarios; suprimirlos cuando dejen de serlo | Borrar fotos tras procesarlas; justificar `genero` (P2) |
| 14 a 16 | Aviso de privacidad con identidad y domicilio del responsable, datos, finalidades y derechos ARCO | Enlace en el registro; hay que redactarlo |
| 19 | Avisar de inmediato a los titulares de vulneraciones significativas | Definir un procedimiento |

- El borrado lógico **no basta** si alguien pide cancelar sus datos: tras el periodo de bloqueo hay que borrarlos o anonimizarlos, incluidos los archivos.
- La búsqueda en el texto de la ley no encontró una regla de edad propia. La fecha de nacimiento es autodeclarada: reduce el riesgo, pero no prueba la edad.
- Sin investigar: normas de consumo para el marketplace y condiciones de alojar los datos fuera de México.

## 4. Avatar y colorimetría

### `avatar` [uuid] — uno por usuario ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| usuario_id | FK `usuario` | sí | **Único**: la BD impide un segundo avatar. Regenerar actualiza la fila |
| ruta_modelo | VARCHAR(255) | no | GLB. NULL mientras se genera |
| ruta_base | VARCHAR(255) | no | `.npz` con cuerpo base y anclas, para re-esculpir sin la foto |
| huella_cuerpo | CHAR(64) | no | SHA-256 del cuerpo; identifica a qué cuerpo se ajustó cada prenda |
| estado | VARCHAR(12) | sí | `procesando` \| `listo` \| `fallido` |
| origen_complexion | VARCHAR(20) | no | `foto` \| `manual` \| `sin_segmentacion` \| `error` |
| factor_pecho | DECIMAL(3,2) | sí | 0.85–1.40, neutro 1.00 |
| factor_cintura | DECIMAL(3,2) | sí | 0.80–1.35 |
| factor_cadera | DECIMAL(3,2) | sí | 0.85–1.40 |
| factor_brazos | DECIMAL(3,2) | sí | 0.80–1.70 |
| factor_piernas | DECIMAL(3,2) | sí | 0.80–1.50 |
| busto_cm | DECIMAL(4,2) | sí | 0–11 **cm**, neutro 0. Ya no es un factor |

Son los controles que existen hoy en `body_shape.py`. Masculinización y feminización aún no existen en el código. ❓ P4
La foto de cuerpo se borra tras procesarla. ✅

### `estacion_color` (catálogo) ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| codigo | VARCHAR(20) | sí | Único: `otono`, `primavera`, `invierno`, `verano` |
| nombre | VARCHAR(40) | sí | |
| descripcion | TEXT | sí | Explicación que verá el usuario |

### `color_paleta` (catálogo) 🔶
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| estacion_color_id | FK `estacion_color` | sí | |
| nombre | VARCHAR(40) | sí | "Terracota" |
| hex | CHAR(7) | sí | `#bb6949` |
| tipo | VARCHAR(12) | sí | `recomendado` \| `evitar` |

### `colorimetria` — un resultado por usuario ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| usuario_id | FK `usuario` | sí | Único. Repetir el análisis reemplaza el resultado |
| estacion_color_id | FK `estacion_color` | sí | |
| subtono | VARCHAR(10) | sí | `calido` \| `frio` |
| contraste | VARCHAR(10) | sí | `alto` \| `suave` |
| indice_calidez | DECIMAL(6,2) | sí | `skin_warmth_index` |
| indice_contraste | DECIMAL(6,2) | sí | `contrast_index` |

La foto de rostro se borra tras el análisis. ✅
`analyzer.py` devuelve estación, subtono, contraste y descripción, pero **no una paleta**. Las paletas están fijas por estación en el frontend, así que dos personas "Otoño" ven los mismos colores. Guardarlos por usuario solo copiaría el catálogo. ❓ P5

## 5. Prendas

### Catálogos (los administra el equipo) ✅
| Tabla | Columnas | Valores iniciales |
|---|---|---|
| `categoria` | codigo, nombre | superior, inferior, abrigo, calzado, accesorio |
| `tipo_prenda` | categoria_id, codigo, nombre, ranura, codigo_pipeline (NULL si no hay soporte 3D) | camiseta→`tshirt`, sin mangas→`tank`, manga larga→`longsleeve`, pantalón→`pants`, short→`shorts`, zapatos→`shoes`, blazer, gorra, aretes… |
| `talla` | sistema (`ropa` \| `calzado` \| `unica`), codigo, orden | XS–XXL, números de calzado, única |
| `temporada` | codigo, nombre | primavera, verano, otono, invierno |
| `estilo` | codigo, nombre | clasico, relajado, minimalista |
| `ocasion` | codigo, nombre | trabajo, fin_de_semana… |

`ranura` es la zona del maniquí: `torso`, `piernas`, `pies`, `cabeza`, `accesorio`.

### `prenda` [uuid] [borrado lógico] — clóset ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| usuario_id | FK `usuario` | sí | |
| nombre | VARCHAR(80) | sí | |
| tipo_prenda_id | FK `tipo_prenda` | sí | La categoría se obtiene de aquí; guardarla también sería redundante |
| ajuste | VARCHAR(10) | sí | `ajustado` \| `regular` \| `holgado` (pipeline: `tight`, `regular`, `loose`) |
| talla_id | FK `talla` | no | |
| marca | VARCHAR(80) | no | Texto libre 🔶 |
| color_principal_hex | CHAR(7) | no | |
| color_secundario_hex | CHAR(7) | no | NULL si es de un solo color |
| es_favorita | BOOLEAN | sí | Por defecto, falso |
| estado_modelo | VARCHAR(12) | sí | `procesando` \| `listo` \| `fallido` \| `sin_soporte` |
| ruta_miniatura | VARCHAR(255) | no | 🔶 Imagen para la cuadrícula del clóset. ❓ P6 |
| ruta_malla | VARCHAR(255) | no | Malla fuente, independiente del cuerpo |
| ruta_modelo | VARCHAR(255) | no | GLB ajustado y texturizado para el avatar actual |
| huella_cuerpo | CHAR(64) | no | Cuerpo para el que se ajustó. Si difiere de `avatar.huella_cuerpo`, hay que reajustarla |
| info_pipeline | JSON | no | Métricas y avisos. La BD nunca filtra por aquí |

- Principal y secundario son dos datos distintos con cantidad fija, así que dos columnas no rompen la primera forma normal.
- El tono de color (cálido, frío, neutro) del filtro se calcula a partir del hex y no se guarda. 🔶
- Las fotos de frente y espalda son obligatorias al crear la prenda y no se conservan. **Esto choca con el pipeline actual.** ❓ P6

### `prenda_temporada` y `prenda_estilo` ✅
Puentes N:M: (`prenda_id`, `temporada_id`) y (`prenda_id`, `estilo_id`). Opcionales para el usuario.

## 6. Outfits

### `outfit` [uuid] [borrado lógico] ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| usuario_id | FK `usuario` | sí | |
| nombre | VARCHAR(80) | sí | |
| ocasion_id | FK `ocasion` | no | |

El frontend ya captura una imagen del maniquí al guardar; por ahora no se guarda. ❓ P7

### `outfit_prenda` ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| outfit_id | FK `outfit` | sí | PK compuesta con `prenda_id` |
| prenda_id | FK `prenda` | sí | Admite varias piezas del mismo tipo |
| capa | TINYINT UNSIGNED | sí | Orden de superposición (camiseta debajo de chaqueta) |

**Regla de borrado:** al eliminar una prenda, el outfit muestra las restantes. Si no queda ninguna activa, el backend marca `outfit.eliminado_en` en la misma transacción.

## 7. Marketplace

### `publicacion` [uuid] [borrado lógico] ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| cuenta_id | FK `cuenta` | sí | Vendedor: persona o tienda |
| prenda_id | FK `prenda` | no | Prenda del clóset. NULL si es artículo nuevo de una tienda |
| titulo | VARCHAR(80) | sí | |
| descripcion | VARCHAR(1000) | sí | |
| tipo_prenda_id | FK `tipo_prenda` | sí | |
| talla_id | FK `talla` | sí | |
| marca | VARCHAR(80) | no | |
| condicion | VARCHAR(15) | sí | `nueva` \| `como_nueva` \| `muy_buena` \| `buena` |
| precio | DECIMAL(10,2) | sí | Mayor que 0. Nunca `FLOAT` para dinero |
| moneda | CHAR(3) | sí | `MXN` por defecto 🔶 |
| estado | VARCHAR(12) | sí | `borrador` \| `publicada` \| `vendida` \| `retirada` |
| muestra_telefono | BOOLEAN | sí | |
| muestra_correo | BOOLEAN | sí | `CHECK`: al menos uno de los dos es verdadero |

- El contacto se lee de `cuenta`, así un cambio de teléfono se refleja en todas las publicaciones. Si muestra el teléfono, el backend exige que exista.
- Título, tipo, talla y marca se copian de la prenda **a propósito**: el anuncio es una foto del momento y no debe cambiar si se edita el clóset.
- Si se elimina la prenda, su publicación pasa a `retirada`. 🔶
- Pagos, envíos y chat quedan fuera de la plataforma. ✅

### `publicacion_foto` 🔶
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| publicacion_id | FK `publicacion` | sí | |
| ruta_foto | VARCHAR(255) | sí | Se conserva: el comprador necesita verla |
| orden | TINYINT UNSIGNED | sí | Único por publicación; la primera es la portada |

### `favorito_publicacion` y `favorito_tienda` ✅
Puentes (`usuario_id`, `publicacion_id`) y (`usuario_id`, `tienda_id`), con `creado_en`. Las prendas propias usan `prenda.es_favorita`. Son dos tablas, y no una genérica con "tipo + id", para que la BD pueda validar las claves foráneas.

## 8. Social

### `amistad` ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| solicitante_id | FK `usuario` | sí | |
| destinatario_id | FK `usuario` | sí | Distinto del solicitante |
| estado | VARCHAR(12) | sí | `pendiente` \| `aceptada` \| `rechazada` |
| respondida_en | DATETIME(6) | no | |

Índice único sobre la pareja ordenada (menor, mayor), para que A→B y B→A no coexistan. Bloquear usuarios: ❓ P8.

### `plan` [uuid] [borrado lógico] ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| anfitrion_id | FK `usuario` | sí | |
| titulo | VARCHAR(80) | sí | |
| outfit_id | FK `outfit` | no | Obligatorio al crear; queda oculto si luego se elimina |
| fecha_hora | DATETIME(6) | sí | En UTC |

### `plan_participante` ✅
| Columna | Tipo | Oblig. | Descripción |
|---|---|---|---|
| plan_id | FK `plan` | sí | PK compuesta con `usuario_id` |
| usuario_id | FK `usuario` | sí | Debe ser amigo del anfitrión (lo valida el backend) |
| outfit_id | FK `outfit` | no | Lo que llevará 🔶 |
| estado | VARCHAR(12) | sí | `invitado` \| `aceptado` \| `rechazado` |

No se guardan mensajes. ✅ Quién está en línea es efímero y va en Redis, igual que los jobs.

## 9. Diferencias con el frontend (`98c0da0`)

| Pantalla | Hoy | Acordado / en la BD |
|---|---|---|
| Registro | Nombre, correo, teléfono obligatorio, contraseña, tipo de cuenta | Faltan `nombre_usuario`, nacimiento, género, altura y aviso/consentimiento |
| Registro | Sin verificación de correo ni recuperación de contraseña | `token_cuenta` |
| Editar perfil | "Preferred fit" y "Style" | Se quitan; no se guardan |
| Perfil de tienda | Nombre, correo, teléfono, banner | Faltan foto y descripción |
| Agregar prenda | 1 foto, categoría, ajuste | 2 fotos, `tipo_prenda`, talla opcional |
| Ajuste de prenda | Relaxed / Classic / Tailored | ajustado / regular / holgado (lo que entiende el pipeline) |
| Detalle de prenda | — | Falta editar marca, colores, temporadas, estilos y favorita |
| Outfits | Una pieza por ranura (`pieces: {shirt, pants…}`) | Varias piezas por tipo, más ocasión |
| Publicar | Formulario libre; condición fija "Just listed" | Persona: desde su clóset. Falta condición y elegir contacto |
| Contacto | Solo WhatsApp | Teléfono, correo o ambos |
| Favoritos | Solo publicaciones | También prendas y tiendas |
| Lobby | "Connect" inmediato | Solicitar, aceptar o rechazar |
| Lobby | "role" y "style" de cada miembro | No se guardan 🔶 (P9) |
| Medidas | Nueve medidas en memoria; el editor solo muestra altura | Altura y los seis controles del avatar (P4) |

## 10. Preguntas abiertas

| # | Pregunta | Propuesta |
|---|---|---|
| P1 | ¿El teléfono es obligatorio al registrarse? El frontend lo exige; tu lista no lo incluye | Opcional; exigirlo solo para publicar con teléfono |
| P2 | ¿Para qué se usa `genero`? La ley pide recoger solo datos necesarios | Quitarlo, o declarar su finalidad en el aviso |
| P3 | ¿Las cuentas personales tienen banner? | Sí, ya está en la interfaz |
| P4 | ¿Cómo se representan masculinización/feminización? ¿Se guardan peso, hombros, grasa y músculo? | Añadir columnas cuando existan en el código; no guardar medidas que el avatar no usa |
| P5 | ¿Paleta por estación, o calculada por persona? | Por estación ahora; la otra exige ampliar el analizador |
| P6 | Reajustar una prenda a un cuerpo nuevo requiere volver a texturizarla, y `texture_garment` pide las fotos. ¿Las conservamos? | Guardar recortes privados de frente y espalda, sin fondo; el frontal sirve de miniatura |
| P7 | ¿Guardamos la captura del outfit? | Sí: el frontend ya la genera y evita cargar 3D en las listas |
| P8 | ¿Se puede bloquear a otro usuario? | Sí, tabla `bloqueo` antes de abrir el lobby |
| P9 | ¿Se conserva el "role" del lobby? | No |
| P10 | ¿Los amigos ven tu avatar 3D en el lobby? | Solo con consentimiento aparte, apagado por defecto |
| P11 | ¿Se puede probar en el avatar una publicación ajena o de tienda? | Dejarlo para después; requeriría modelo 3D por publicación |
| P12 | Cuestionario: ¿qué preguntas tendrá? | Sin tablas hasta definirlo |
