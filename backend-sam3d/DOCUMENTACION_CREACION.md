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

- No hay vestidos, cuellos, bolsillos ni capuchas (las faldas y chaquetas tienen su propia sección).
- La sin mangas y el short no se probaron con fotos reales.
- Las fotos: prenda entera, de frente y de espalda, fondo liso de otro color.
- El escote y el ancho no se leen de la foto en las camisas.

## Chaquetas (tipo `jacket`)

- **Lógica**: es la camisa de manga larga (`_open_jacket`): se cose el bloque `STANDARD["jacket"]` (más grande) con `sew_shirt_on_body`, igual que la playera, empezando con ajuste `loose` (luego `regular`; `tight` solo si se pide). Después se quitan las caras de una franja central del frente (`ZIPPER_HALF`, cortada por las columnas del patrón para que el borde salga recto). Con `open_front=false` no se corta. Sin pieza de cuello: el escote es el de la camisa.
- **Abombado** (`services/jacket_shape.py` + `add_volume` en `patterns/sewing.py`): las piezas se cortan más amplias **antes** de coser, y Blender deja caer la tela sobrante con sus arrugas (antes se inflaba después y parecía globo). De la foto: `puff_from_photo` (ancho del cuerpo contra su bajo: recto ≤1.03 → 0 %, globo ≥1.2 → 100 %) y `cuff_from_photo` (ancho del puño contra el de la manga). `jacket_volume` da +5…15 % de contorno al cuerpo (nada en el bajo ni desde la sisa) y +4…12 % a las mangas a media altura; el puño se estrecha según la foto, hasta 75 % (`TIGHTEST_CUFF`; más estrecho, el brazo atravesaba la manga).
- **Cuello ajustado** (`hug_neck`): abierta por delante, el escote no es un anillo y la espalda se caía. Tras coser, cada punto del escote se acerca a 1.2 cm del cuello a su altura, la espalda no queda más baja que los lados y sube 2.5 cm por el cuello (`NECK_RISE`); la tela de debajo lo sigue en 7 cm. Escote del bloque: 14 cm. (Probado fijar los hombros en Blender: la costura se disparaba.)
- **Recorte con DINO**: el frente se divide en `front_left`/`front_right` (`segment_jacket`; si no, el segmentador de la camisa). La franja cortada no se usa de la foto. `_without_lining` encuentra el forro visible entre las solapas por su color (relleno desde sus dos colores típicos, forro y etiqueta). `_dino_lining` lo busca también con DINO: un recorte cuadrado del cuello a 672 px compara cada parche con el interior junto al cierre y con la tela típica de los delanteros (DINO se confunde con prendas claras; el color, con solapas en sombra). `_collar_notch` usa donde coinciden ambos, toma solo tres puntos (esquinas de arriba, mismo ancho a cada lado, y punta en el cierre), ajusta cada lado al borde real de la solapa y recorta una V del contorno: así el contorno baja por una solapa hasta la V y sube por la otra, sin el interior del cuello de atrás. Los colores pierden el forro dentro de la V y, a 2 % del ancho alrededor, lo muy distinto a la tela de la solapa (etiqueta); se rellena difuminado. `_to_zipper` estira cada delantero hasta donde empieza la tela junto al cierre (en el cuello, la orilla de la solapa), y la parte alta de los delanteros toma la solapa real.
- **Capas**: la chaqueta se cose solo sobre el cuerpo (unos 50 s, como las demás prendas), sin tener en cuenta lo que lleve debajo. En el navegador tiene prioridad 2 (`src/features/mannequin/layers.js`): oculta con una máscara lo que cubre de la playera (1) y del pantalón (0), y por la abertura se ve la playera. `under_id` sigue existiendo en el endpoint pero el panel ya no lo usa.
- **Fondo**: `cut_photos` quita primero el fondo (máscara DINO limpiada con apertura y componente mayor) y recorta los patrones sobre la prenda sola.
- **Endpoint**: `POST /wardrobe/{avatar_id}/create-from-photos` acepta `open_front` y `under_id`.
- **Límites**: largo de la chaqueta fijo (estándar); el cierre puede desviarse ~10 px en el bajo; restos mínimos del piso en el borde de la foto; la máscara de capas deja algún punto suelto donde la playera atraviesa una manga.

## Sacos de vestir (tipo `blazer`)

- **Lógica**: se mide y se patrona como chaqueta (`kind = "jacket"`) y se cose igual (`_open_jacket(..., kind="blazer")`), siempre abierto, y se guarda como `blazer` (archivo `creada_saco_*.glb`). El frente no se corta en una franja recta: abajo del botón queda una ranura de 1.2 cm por lado (`LAPEL_SLIT`, los delanteros casi se tocan) que se abre en V hasta 7.5 cm por lado en el escote (`LAPEL_HALF`); el botón está a la mitad del alto del frente (`LAPEL_BUTTON`). Tras coser, `_smooth_cut` endereza el borde de la V (el corte por triángulos salía en dientes); en el patrón que usa la foto, el borde se pone exacto sobre la línea de la solapa.
- **Volumen y caída**: un saco es entallado, no abombado: bloque propio (`BLAZER_BLOCK`, pecho 53, sisa 24, puño 10), sin tela extra (`BLAZER_VOLUME`: cuerpo sin extra, mangas -10 %, puño 0.9) y ajuste `regular` primero (`tight` arrugaba más). Después de coser (`jacket_shape.py`):
  - `hug_neck` no toca las orillas de las solapas (antes las jalaba hacia el cuello y arrugaba la textura del cuello).
  - `close_front`: abajo del botón los dos delanteros se juntan (como abotonado); arriba se desvanece en 8 cm y las solapas quedan abiertas.
  - `drape`: el cuerpo cae recto por todos lados (pecho, omóplatos, costados): ningún punto queda más adentro que la tela de arriba menos 12 cm por metro. Así puentea la cintura y la parte baja de la espalda: corte cuadrado de saco.
  - `snug_sleeves`: las mangas se acercan al brazo (60 % de la holgura, dejando 1.5 cm), midiendo solo contra el brazo (alrededor de hombro-codo-muñeca), no contra el torso. Cortarlas más angostas antes de coser (-30 %) rompía la simulación; se dejan en -10 %.
  - `press` lo "plancha": 12 pasadas de suavizado Taubin y se separa 6 mm del cuerpo.
- **Recorte de la foto**: la misma lógica de la chaqueta con la V profunda (`LAPEL_DEPTH = 0.6` del alto, contra `LINING_DEPTH = 0.25` en chaquetas): el forro entre las solapas se busca hasta el botón, el cuadro de DINO crece hasta esa altura, y la punta de la V baja hasta donde se cruzan las orillas de las dos solapas. `_to_zipper` deja abrir los delanteros hasta `NOTCH_WINDOW`, y todo lo de dentro de la V (forro, etiqueta, interior del cuello) queda fuera de la tela, así que el borde de cada delantero sigue la orilla de su solapa. `_to_zipper` (también en chaquetas) ya no deja ningún punto pasar la orilla de la tela ni el borde exterior de la pieza (antes un punto salía disparado y la media del borde metía la pieza en el forro).
- **Fondo verde**: si la foto llega sobre el verde plano del navegador (`src/services/greenBackdrop.js`), `garment_mask` toma la prenda solo por color (`CHROMA_*`); DINO se comía partes de las mangas.
- **Frontend**: opción "Saco de vestir" en el panel; prioridad 2 y abierto en `layers.js`, como la chaqueta.
- **Probado** con `Saco_frente.jpeg`/`Saco_detras.jpeg` (pasadas a verde): la V sigue las solapas hasta su cruce y la espalda sale limpia. **Límites**: el corte 3D en V es fijo (no se lee de la foto); la vista previa de los patrones muestra unos picos en las axilas (solo en la vista previa, la tela es del mismo color); sin probar dentro de la app.

## Faldas (tipo `skirt`)

- **De la foto** (`garment_creator.skirt_profile`): DINOv2 + GrabCut recortan la falda; se mide su ancho en
  once alturas, de la pretina (0) al bajo (1), en anchos de cintura. Las filas bajo el 85 % del alto son el
  dobladillo redondeado o su sombra: ahí el ancho sigue la pendiente de arriba. La talla da la cintura en cm;
  el largo y el bajo salen en proporción. El corte (`skirt_style`), por bajo / cintura: menos de 0.97
  **lápiz**, menos de 1.12 **recta**, menos de 1.6 **línea A**, si no **con vuelo**.
- **Piezas**: delantero y trasero (`skirt_front`, `skirt_back`), cada uno tan ancho como la foto a cada altura,
  unidos por los costados. Son las dos islas UV que reciben las fotos (`segment_skirt`).
- **Caída** (`services/skirt.py`): las piezas forman un tubo alrededor de cadera y piernas. La pretina es la
  cintura del maniquí más la holgura del ajuste. Cada fila de abajo se ensancha como en la foto, y nunca menos
  de lo que piden cadera y piernas; si la cadera la empuja, sigue abriéndose desde ahí. Las filas se separan
  por el largo real de la tela (una fila con vuelo queda más afuera y un poco más arriba). En Blender se sujeta
  la pretina y el resto cae con gravedad: el vuelo se dobla en pliegues sobre las piernas. La tela es más rígida
  que la de una playera (`BENDING = 0.6`, tejido plano), así una línea A conserva algo de su forma.
- **Largo**: los cm de la talla, un poco más en un maniquí alto (`TYPICAL_HEIGHT`); nunca llega al suelo.
- **Ajuste**: holgura de cintura y cadera (`EASE`: ajustado, normal, holgado).
- **Capas**: prioridad 0.5 en `layers.js`: encima del pantalón y debajo de las playeras.
- **Base de datos**: `mysql/init/03-faldas.sql` agrega el tipo `skirt` al catálogo.
- **Probado** con `Falda_frente.jpg` / `Falda_detras.jpg` (minifalda plisada de cuadros): coincide con la
  silueta en 95 %, sale «línea A» (vuelo 50 %), 39 cm de largo en talla M. Cosida en los dos maniquíes
  guardados con los tres ajustes, en unos 32 s cada una, sin cruces con el cuerpo. Pruebas: `tests/test_skirt.py`.
- **Límites**: los pliegues de la tabla se ven en la textura de la foto, no en la forma 3D; solo se crea desde
  fotos (no se puede subir un modelo de falda); las manos no chocan con la falda (como con el pantalón).
