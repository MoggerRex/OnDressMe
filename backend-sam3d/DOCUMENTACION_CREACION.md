# Crear una prenda desde sus fotos (apartado 5)

No necesita modelo 3D. Es independiente: no cambia el corte, la costura ni las
texturas de las prendas que se suben; las reutiliza.

## Pasos

1. DINOv2 + GrabCut recortan la prenda de la foto de frente (`photo_texture.garment_mask`).
2. Un patrón plano paramétrico se ajusta hasta que su silueta coincide con el recorte.
   Las medidas se redondean a centímetros enteros según la talla (S, M, L, XL).
3. Las piezas se convierten en una malla igual a un modelo subido: cada pieza es una
   isla UV y las costuras comparten posición (`services/garment_creator.py`).
4. Esa malla pasa por la biblioteca de siempre: corte, costura en Blender y fotos
   como textura (`services/garment_from_photos.py`).

Endpoint: `POST /wardrobe/{avatar}/create-from-photos` (`front`, `back`,
`garment_type`, `size`, `fit`). La prenda aparece en el armario como
`creada_<tipo>_<talla>` y `..._foto`.

## Qué sale de la foto

| Prenda | Piezas | De la foto | Fijo (bloque estándar) |
|---|---|---|---|
| Pantalón, short | delantero y trasero de cada pierna | contorno de la pierna altura por altura, cadera, tiro, largo | cintura (por talla) |
| Sin mangas | delantero y espalda | largo | resto |
| Manga corta | delantero, espalda y dos mangas | largo y largo de manga | resto |
| Manga larga | delantero, espalda y dos mangas | largo | resto |

**Forma del pantalón:** se mide el contorno de cada pierna en once alturas y el patrón
se corta con él. Después de coser (la costura endereza las piernas) se le devuelve a
cada altura su ancho y su curva en proporción a la cintura del maniquí
(`services/lower_shape.py`), en los cortes abombado y acampanado (entero) y holgado
(a la mitad); el recto y el entallado se dejan como salen de la costura.

| Corte | Cómo se reconoce (en anchos de cintura) |
|---|---|
| abombado | la curva exterior pasa de 0.06, o la media pierna es más ancha que muslo y bajo |
| holgado | muslo de al menos 0.62 y curva de al menos 0.022 (solo pantalón largo) |
| acampanado | el bajo es más ancho que la media pierna |
| entallado / recto | el resto, según cuánto se estrecha hacia el bajo |

El panel dice el corte. Los umbrales salen de pocas fotos: tu recto mide 0.019 de curva,
cerca del límite del holgado, aunque su muslo (0.57) lo deja fuera. La forma solo añade volumen: un corte más estrecho que la pierna queda
como lo deja la costura. De frente y atrás crece la mitad que a los lados (la foto
no muestra la profundidad). Las dos piernas deben verse separadas en la foto.

**Recorte en fondos de estudio:** si el borde de la foto es de un solo color, todo lo que
tenga exactamente ese color y llegue al borde es fondo (antes quedaba un halo alrededor de
la prenda). En fondos de estudio con degradado (gris claro a oscuro, viñeteado) el color del
fondo se calcula en cada punto y, si la prenda tiene color propio, la sombra gris que la rodea
cuenta como fondo. Se conservan las franjas blancas finas del cuello y los hombros, y se quita la
sombra suave bajo los dobladillos. Con fondos con textura o muebles se recorta como antes. Una prenda del mismo color que el fondo sigue sin poder separarse.

**Largo del short:** se cose hasta la rodilla y se recortan las filas que sobran para dejar la
misma proporción de pierna bajo la entrepierna (respecto al tiro) que tiene en la foto.

**Manga corta:** se cose el bloque de manga larga, que se asienta bien en el brazo,
y se recortan las mangas al largo medido. Cosida sola, la manga corta se subía y
quedaba abierta en la axila. Si la manga larga no cose, se usa la corta directa.

El largo de las camisas se mueve solo entre -10 % y +6 % del estándar: las fotos de
producto hacen que se vean más largas de lo que son. La talla cambia los números del
patrón; el ajuste final siempre se adapta al maniquí.

## Probado con fotos reales

Playera de México (corta y larga), camiseta rosa de muestra y pantalón de mezclilla,
sobre los maniquíes de `Leo_puñeton.jpeg` y `Mujer_3.jpg`: las 8 combinaciones cosieron.

**Cuello y forro:** en las camisas creadas desde fotos el borde del escote delantero
se fija donde cae el cuello de la foto, y por dentro llevan un forro liso (antes se
veía la foto de la espalda por la abertura y parecía un cuello doble). Las prendas
subidas como modelo no cambian.

Defectos vistos: la franja del cuello queda algo ondulada;
las luces y sombras de la foto quedan pintadas en la tela; el bajo del pantalón largo
llega al suelo; algún puño queda con un pliegue suelto.

## Límites

- Solo cinco tipos: no hay vestidos, faldas, chaquetas, cuellos, bolsillos ni capuchas.
- La sin mangas y el short no se probaron con fotos reales.
- Las fotos: prenda entera, de frente y de espalda, fondo liso de otro color.
- El escote y el ancho no se leen de la foto en las camisas.

## Chaquetas (tipo `jacket`)

- **Lógica**: es la camisa de manga larga (`_open_jacket`): se cose el bloque `STANDARD["jacket"]` (más grande) con `sew_shirt_on_body`, igual que la playera, empezando con ajuste `loose` (luego `regular`; `tight` solo si se pide). Después se quitan las caras de una franja central del frente (`ZIPPER_HALF`, cortada por las columnas del patrón para que el borde salga recto). Con `open_front=false` no se corta. Sin pieza de cuello: el escote es el de la camisa.
- **Abombado** (`services/jacket_shape.py` + `add_volume` en `patterns/sewing.py`): las piezas se cortan más amplias **antes** de coser, y Blender deja caer la tela sobrante con sus arrugas (antes se inflaba después y parecía globo). De la foto: `puff_from_photo` (ancho del cuerpo contra su bajo: recto ≤1.03 → 0 %, globo ≥1.2 → 100 %) y `cuff_from_photo` (ancho del puño contra el de la manga). `jacket_volume` da +5…15 % de contorno al cuerpo (nada en el bajo ni desde la sisa) y +4…12 % a las mangas a media altura; el puño se estrecha según la foto, hasta 75 % (`TIGHTEST_CUFF`; más estrecho, el brazo atravesaba la manga).
- **Cuello ajustado** (`hug_neck`): abierta por delante, el escote no es un anillo y la espalda se caía. Tras coser, cada punto del escote se acerca a 1.2 cm del cuello a su altura, la espalda no queda más baja que los lados y sube 2.5 cm por el cuello (`NECK_RISE`); la tela de debajo lo sigue en 7 cm. Escote del bloque: 14 cm. (Probado fijar los hombros en Blender: la costura se disparaba.)
- **Recorte con DINO**: el frente se divide en `front_left`/`front_right` (`segment_jacket`; si no, el segmentador de la camisa). La franja cortada no se usa de la foto; el ajuste de contorno usa la silueta completa. `_without_lining` quita de los colores del atlas el forro visible entre las solapas.
- **Capas**: la chaqueta se cose solo sobre el cuerpo (unos 50 s, como las demás prendas), sin tener en cuenta lo que lleve debajo. En el navegador tiene prioridad 2 (`src/features/mannequin/layers.js`): oculta con una máscara lo que cubre de la playera (1) y del pantalón (0), y por la abertura se ve la playera. `under_id` sigue existiendo en el endpoint pero el panel ya no lo usa.
- **Fondo**: `cut_photos` quita primero el fondo (máscara DINO limpiada con apertura y componente mayor) y recorta los patrones sobre la prenda sola.
- **Endpoint**: `POST /wardrobe/{avatar_id}/create-from-photos` acepta `open_front` y `under_id`.
- **Límites**: largo de la chaqueta fijo (estándar); el cierre puede desviarse ~10 px en el bajo; restos mínimos del piso en el borde de la foto; la máscara de capas deja algún punto suelto donde la playera atraviesa una manga.
