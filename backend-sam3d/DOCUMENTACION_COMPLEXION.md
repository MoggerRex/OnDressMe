# Complexión del avatar según la foto

## Problema
SAM 3D Body predice el cuerpo con un modelo estadístico: un físico poco común
(muy musculoso, busto grande) sale cercano al promedio.

## Solución (`services/body_shape.py`)
1. **Silueta:** se recorta a la persona con `u2net_human_seg.onnx`
   (`~/.rembg/models/u2net_human_seg/`, o la ruta de `ONDRESSME_SEGMENTATION_MODEL`).
2. **Medición:** para brazos, piernas, cadera, cintura y pecho se compara el ancho
   de la silueta con el de la malla predicha. El busto va aparte (sección «Busto»).
3. **Ropa:** donde no se ve piel (color de la cara) solo se cree parte del ancho extra.
4. **Esculpido:** cada parte se ensancha alrededor de su hueso. Las articulaciones
   no se mueven, así que la ropa se sigue ajustando.
5. **Corrección manual:** panel «Complexión» y `POST /adjust-avatar`
   (`avatar_id`, `shape` = `{"bust": 1.3, "arms": 1.2}`).

Se descartó optimizar los parámetros de forma del modelo contra la silueta:
coincidía mejor, pero rellenaba con grasa (el fisicoculturista salía obeso).

## Resultados (coincidencia entre silueta de la foto y del avatar)

| Foto | Antes | Después | Factores medidos |
|---|---|---|---|
| `hombre_mamado.jpg` | 84 % | 90 % | pecho 1.24, cintura 0.95, brazos 1.50, piernas 1.28 |
| `Prueba_foto_mujer.jpg` | 76 % | 83 % | busto 7.8 cm, pecho 1.27, cintura 1.28, cadera 1.29 |
| `hombre_guapo.jpeg` | 83 % | 86 % | brazos 1.22, piernas 1.09 |

## Busto (`services/bust.py`, lógica independiente)

- **Medición automática:** un estimador de profundidad
  (`depth_anything_v2_small.onnx`, 99 MB, Apache-2.0, en `~/.ondressme/models/` o la
  ruta de `ONDRESSME_DEPTH_MODEL`; se ejecuta en local con OpenCV) da el relieve del
  pecho, también de frente. La escala se obtiene de la redondez de muslos, brazos y
  abdomen, cuyo tamaño conoce la malla.
- **Proporción:** el tamaño sale de la foto y no de lo que predijo SAM. Por debajo
  de 5.5 cm de relieve se considera pecho plano y no se toca.
- **Forma** (`shape_bust`):
  1. Se refina la malla solo en el pecho (la del modelo no alcanza para una forma
     redonda), sin abrir grietas.
  2. Se aplana lo predicho hasta las costillas.
  3. Se construyen los dos senos con las mismas medidas, en espejo respecto al centro
     del pecho (`breast_height`). De lado: pendiente casi recta desde la parte alta
     del pecho, punta ancha y redonda (sin pico) y parte inferior llena que vuelve al
     pecho. De frente: óvalo algo estrecho arriba e inclinado hacia la axila. La base
     es mucho mayor que la proyección para que no parezca un cono despegado, y cada
     punto tiene una sola altura, así la superficie no puede plegarse.
  4. Se suavizan las facetas.
  Son reglas geométricas de proporción, no una simulación de tejido blando: no hay
  sostén ni cambia la forma al mover los brazos.
- **Fotos de prueba:** `Mujer_2` 4.6 cm, `Prueba_foto_mujer` 7.8 cm, `Mujer_3`
  9.5 cm; `hombre_mamado` y `hombre_guapo` 0.
- **Calibración:** umbral y ganancia se ajustaron a ojo con esas cinco fotos, sin
  medidas reales. Pelo, brazos o ropa gruesa delante del pecho cambian el resultado.
- Sin el modelo de profundidad el busto queda como lo predijo SAM.

## Límites
- Da volumen, no definición muscular: no aparecen abdominales ni estrías.
- La ropa holgada se confunde en parte con el cuerpo (cintura de la mujer, brazos
  de `hombre_guapo` con manga larga). Conviene corregir con los controles.
- Con una sola foto la profundidad (busto, abdomen, glúteos) es una estimación.
- El avatar conserva la pose de la foto; con brazos en alto o piernas cruzadas la
  ropa se ajusta mal. Para probar prendas conviene una foto de frente, de pie.
- Sin el modelo de silueta se genera el cuerpo predicho y se ajusta a mano.
- El backend recuerda los últimos 12 cuerpos base para poder re-esculpirlos.
