# Segmentación y patronaje de camisas

## 1. Análisis del proyecto

| Parte | Dónde está |
|---|---|
| Subida de la prenda | `src/App.jsx` → `src/services/ondressmeApi.js` → `POST /generate-garment` (`server.py`) |
| Carga de mallas (GLB/OBJ, `trimesh`) | `services/garment_pipeline.py::read_garment_scene` |
| Colocación sobre el avatar | `load_garment_mesh` (escala por secciones, mangas, torso) → `services/blender_simulator.py` (tela en Blender 4.2) |
| Caché de prendas | `services/garment_library.py` |
| Visor | `src/features/mannequin/MannequinScene.jsx` (`three`, `@react-three/fiber`) |
| Bibliotecas de geometría | `numpy`, `scipy`, `trimesh`; no se añadió ninguna |

Las camisas (`tshirt`, `tank`, `longsleeve`) se montan cosiendo sus piezas
(sección 4), y los pantalones y shorts también (sección 5b). El ajuste directo
anterior queda como respaldo y es el único método para zapatos. El archivo subido
nunca se altera.

## 2. Hallazgo sobre las prendas de prueba

Las UV de `camisa_manga_corta_1.obj` ya son su patronaje: delantero, espalda, dos
mangas y cuello. `camisa_manga_corta_2`, `Camisa_manga_larga` y `Camisa_sin_mangas`
también traen islas UV que corresponden a piezas. Por eso hay dos métodos de corte
y se elige solo.

## 3. Módulos (`services/patterns/`)

| Módulo | Qué hace | Algoritmo | Límite |
|---|---|---|---|
| `analyzer` (GarmentAnalyzer) | Vértices, caras, dimensiones, islas UV, aberturas | Soldado por posición, componentes conexas, bordes | Supone prenda erguida (eje Y) |
| `segmenter` (GarmentSegmenter) | Una etiqueta de pieza por triángulo | `uv`: islas UV nombradas por posición. `geometry`: plano en la axila (mangas), media profundidad por altura (hombros y costados), banda alrededor del escote (cuello) | `geometry` sigue los bordes de los triángulos (contorno dentado) y falla en mallas de muy pocos polígonos (`camisa_manga_corta_2` sin sus UV) |
| `flatten` (PatternGenerator) | Patrón 2D de cada pieza y costuras | Apertura del tubo por la costura bajo el brazo; LSCM + ARAP | No añade pinzas; una superficie con doble curvatura no se aplana sin distorsión |
| `editor` (PatternEditor + reconstrucción) | Ancho y largo por pieza | Deformación en el marco de cada pieza; costuras compartidas y corrección armónica en la vecina | Estira triángulos, no añade tela; factores de 70 % a 140 % |
| `fitting` (BodyFitting) | Holgura en pecho, cintura, cadera y brazos; sugerencia | Perímetros aproximados (elipse y círculo) | Orientativo, no es una toma de medidas |
| `validation` (ClothValidation) | Huecos en costuras, caras invertidas, cambio de área, vértices dentro del cuerpo | Comparación antes/después | No detecta autointersecciones |

No se usa el despliegue UV como patrón: en la camisa de prueba su distorsión de
longitudes es del 3–15 %, frente a 0.1–0.4 % de LSCM + ARAP.

## 4. Costura y física (`sewing.py` + `simulation/scripts/sew_garment.py`)

1. **Cortar:** delantero, espalda, cada manga en delantera y trasera, y cuello.
2. **Forma de reposo:** las piezas diseñadas, a la talla del avatar (contorno +
   holgura del ajuste) y con tus cambios de ancho/largo. De ahí salen las
   longitudes de la tela en la simulación.
3. **Colocar:** las piezas rodean el cuerpo casi sin deformar, con los brazos abiertos.
4. **Coser:** los resortes de costura de Blender juntan cada par de bordes; después
   los brazos bajan y la prenda cae por gravedad. No hay puntos fijos en los hombros.
5. **Acabado:** se cierran las costuras, se suaviza el ruido del solver y se saca
   lo que quede dentro del cuerpo. Se conserva la malla, las UV y los materiales.

Más de 9 000 vértices: se simula una copia ligera y el movimiento se traslada a la
malla completa. Si la prenda se resbala de los hombros se reintenta una vez; si
aun así falla, o quedan costuras abiertas, se usa el ajuste directo y se avisa.

## 5. Resultados con el avatar de `hombre_guapo.jpeg`

| Prenda | Método | Tiempo aproximado |
|---|---|---|
| `camisa_manga_corta_1` (ajustado, normal, holgado) | cosida | 1–3 min |
| `Camisa_manga_larga` | cosida | 1 min |
| `Camisa_sin_mangas` (82 000 caras) | cosida (copia ligera) | 1 min (sin la copia: 95 min) |
| `camisa_manga_corta_2` | ajuste directo (su cuello no se deja coser) | 7 min |

- Corte `geometry` sin UV: coincide en el 93 % de los triángulos con el de las UV.
- Distorsión media de los patrones: 0.1–0.4 %.
- Costuras: antes de cerrarlas, el 95 % de las puntadas queda a menos de 2 cm.

## 5b. Pantalones y shorts

Misma cadena que las camisas, en `lower_segmenter.py` y `sewing_lower.py`:

- **Piezas:** delantero y trasero de cada pierna, y pretina. Se toman de las UV;
  sin UV se corta por la costura central, la media profundidad y una banda en la
  cintura.
- **Talla:** cintura, cadera y piernas se ajustan al avatar más la holgura; la
  forma de la pierna (campana) se conserva.
- **Física:** piernas algo abiertas al coser, borde de la cintura sujeto (así no se
  caen), colisión sin brazos ni manos (solo se quita lo que la malla une al codo: la
  cadera junto a una mano en reposo sigue contando como cuerpo).
- **Detalles del modelo:** botones y presillas sueltos no se simulan, siguen a la
  tela; las costuras abiertas por décimas de milímetro y la solapa de la bragueta se cosen.
- **Respaldo:** si las costuras no cierran (modelos con volantes o capas) se usa el
  ajuste directo y se avisa.

| Prenda (avatar de `hombre_guapo`) | Resultado | Tiempo |
|---|---|---|
| `Short1.obj` (ajustado, normal, holgado) | cosida | 1–2 min |
| `Pantalon.glb` (ajustado, normal, holgado) | cosida | 1 min |
| `Pantalon_2.glb` (sin UV) | cosida | 40 s |
| `anime_pink_short_shorts.glb` | ajuste directo | 2–3 min |

## 6. Uso

1. Reiniciar el backend (`server.py`).
2. Generar el maniquí y elegir el archivo de la camisa.
3. «Simular» cose la prenda tal cual. «3. Piezas y patrones» permite ver las
   piezas, cambiar ancho/largo y «Coser las piezas y probar».

Sin cambios de ancho o largo, ambos botones dan la misma prenda.

API: `POST /garment-patterns` (`garment_mesh`, `garment_type`, `fit`, `avatar_id`
opcional) y el campo `edits` de `POST /generate-garment`, por ejemplo
`{"front": {"width": 1.1, "length": 1.0}}`.

## 7. Límites y pendientes

- La tela es genérica (punto de algodón); no hay selección de material.
- Blender puede dejar algunos pares de triángulos cruzando el cuerpo (decenas).
- Prendas con partes sueltas (cuellos con solapa) caen al ajuste directo, y tardan
  más porque primero se intenta coser.
- Puños, exportar patrones (SVG/DXF), márgenes de costura y editar el contorno
  punto a punto.
- Zapatos: siguen el ajuste rígido.

## Fotos como textura (`services/photo_texture.py`)

Primero se sube la malla y se ajusta como siempre. Después, en **4. Subir fotos**,
se elige ese modelo y se suben la foto de frente y la de espalda. El resultado se
guarda en el armario como `<nombre>_foto`; el original no cambia.

1. DINOv2 (`dinov2_vits14`, de la caché local de torch hub) y GrabCut separan la
   prenda del fondo.
2. Se dibuja el modelo 3D de frente y de espalda.
3. Los dos contornos se emparejan punto a punto, en orden, por posición, dirección
   y rasgos de DINOv2. El interior del torso se guía solo por sus paneles, para que
   unas mangas distintas no deformen el estampado.
4. Cada pieza del modelo (la misma que se cose) toma su recorte de la foto como
   textura. El panel muestra los recortes sobre cada foto.

Cómo deben ser las fotos: prenda extendida, vista de frente, entera, sobre un
fondo liso de otro color.

Límites: solo se probó con fotos sintéticas (error mediano de 0.5 a 5 % del tamaño
de la prenda; DINOv2 aporta poco ahí, casi todo lo da el contorno). Lo que se ve de
canto (costados, parte baja de las mangas) se estira. Hace falta una malla con UV si
la prenda usó el ajuste directo. Los zapatos no admiten fotos.

El mismo endpoint: `POST /wardrobe/{avatar}/{prenda}/photos` (`front`, `back`).

## Costura de camisas con brazos gruesos

Con la complexión medida en la foto (brazos más anchos) la axila quedaba tan
estrecha que las costuras no cerraban y se usaba el ajuste directo. Ahora:

- los brazos se abren poco (0.25 rad) al coser; si quedan costuras abiertas se
  reintenta con 0.45 y 0.85 y se conserva el mejor (hasta tres simulaciones);
- las manos no cuentan en la colisión de la camisa (enganchaban el bajo);
- la piel de la cadera junto a la mano ya no se levanta con el brazo;
- los resortes de costura de las camisas tiran más fuerte (25 en vez de 10).

Probado con las cuatro camisas en cuatro cuerpos (16 de 16 cosen). Con los
brazos levantados por encima de la cabeza (`hombre_mamado.jpg`) la prenda cose
pero se ve revuelta.

## Pantalones anchos sobre piernas juntas

Una pernera ancha invade el lado de la otra pierna. Antes esos puntos se aplastaban
contra el plano central y, al separar las piernas para coser, giraban con la pierna
contraria: quedaban láminas de tela atrapadas. Ahora cada sección de pierna se
comprime dentro de su lado, antes y después de separarlas
(`sewing_lower._keep_apart`). Vale para los pantalones subidos y los creados desde fotos.
