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

- **Medición automática** (`_relief`): un estimador de profundidad
  (`depth_anything_v2_small.onnx`, 99 MB, Apache-2.0, en `~/.ondressme/models/` o la
  ruta de `ONDRESSME_DEPTH_MODEL`; se ejecuta en local con OpenCV) da el relieve de la
  foto. Se compara con la profundidad del cuerpo que predijo SAM, dibujado sobre la foto:
  ese cuerpo ya trae la postura, la inclinación, el cuello y un pecho plano (SAM le da
  3–5 cm de pecho a todos, hombres y mujeres). En el torso, fuera de la zona del busto,
  se ajusta «profundidad = escala × cuerpo + plano inclinado» (robusto: pelo, pliegues y
  manos se descartan); lo que la foto tiene de más en la zona del busto, contra la franja
  de debajo, es el busto. Se mide cada lado por separado y se toma el mayor (el pelo o un
  torso girado tapan uno) y se corrige por el giro del torso.
- **Por qué cambió:** antes el relieve se medía contra la línea cuello–bajo busto y la
  escala salía de lo redondo de muslos y brazos. Un escote dejaba el cuello muy atrás y
  todo el torso parecía busto (`Mujer_4` salía con el máximo, 11 cm), y una postura
  inclinada lo escondía (`Mujer_2` salía plana).
- **Figura de mujer:** si la foto no deja leer el pecho (suéter grueso, brazos delante) y
  el cuerpo tiene cadera ancha contra la cintura (≥ 1.30; las mujeres de prueba 1.35–1.46,
  los hombres 1.14–1.24), se le da un busto pequeño (4.5 cm) en lugar de pecho plano.
- **Proporción:** busto = 2 × (relieve − 2.8 cm), hasta 11 cm; por debajo de 3.2 cm de
  relieve el pecho se lee plano.
- **Forma** (`shape_bust`):
  1. Se refina la malla solo en el pecho (la del modelo no alcanza para una forma
     redonda), sin abrir grietas; dos niveles más sobre cada seno completo (el polo
     inferior casi vertical lo necesita). El borde de un refinado no puede quedar dentro
     del seno: el aplanado avanza distinto en malla fina y deja un escalón.
  2. Se aplana lo predicho hasta las costillas: se ajusta una superficie lisa
     (polinomio en ancho y altura, robusto a pelo y manos) al pecho que rodea el busto
     y la zona del busto se lleva hasta ella. Antes se promediaban vecinos: en la malla
     refinada avanzaba la mitad y el pliegue que ya traía el modelo bajo su propio busto
     quedaba como una arruga cruzando el polo inferior nuevo.
     - La superficie se **pega al pecho real en todo el contorno**: lo que el ajuste
       falla en el borde se lleva suave hacia dentro (núcleo gaussiano de 3 cm). Sin eso,
       en un pecho musculoso el pectoral quedaba fuera del ajuste y dejaba un escalón
       horizontal.
     - Hacia arriba solo llega 8 cm (su busto, no el pectoral): aplanar más arriba dejaba
       un hueco con un aro encima de un busto pequeño.
     - Cubre todo el esternón entre los senos, y puede rellenar hasta 3 cm el surco de un
       pliegue (y quitar hasta 5 cm), para que una pose mal leída no rompa el pecho.
  3. Se construyen los dos senos con las mismas medidas, en espejo respecto al centro
     del pecho (`breast_proportions` + `breast_height`), siguiendo la anatomía de las
     fotos de referencia (de lado, una gota: pendiente recta arriba, arco abajo):
     - **Base fija en el pecho:** va de la 2.ª costilla al pliegue inframamario y del
       esternón a la axila; el punto más lleno queda al 64.5 % de la altura cadera–hombro
       (`FULLEST`). La base es mayor que la proyección (radio 4.6 cm + 0.36 × proyección),
       así no parece un cono pegado.
     - **Dos perfiles, cada uno con una sola curvatura** (sin bandas ni pliegues a media
       altura):
       - abajo y hacia la axila, un arco `(1 − r²)^0.55` (`ROUND`): el polo inferior es
         lleno, cuelga por debajo de la punta y vuelve al pecho en el pliegue, que solo se
         marca ahí;
       - arriba, a los lados y hacia el esternón, `(1 − r^2.5)^2` (`SLOPE`): plano junto
         a la punta, luego una pendiente recta que se funde con el pecho. Hacia el
         esternón da un escote en valle y no una ranura; a los lados evita que un busto
         pequeño parezca un disco pegado (solo con `heavy` los lados se redondean).
       - La mezcla entre los dos gira despacio con la dirección (un giro rápido marcaba
         un pliegue a media altura) y la altura se promedia sobre la piel (40 pasadas)
         en todas partes salvo el pliegue de abajo, mezclando con un peso que cambia
         lento: así el borde de arriba y de los lados se funde sin aro.
     - **Extensiones:** arriba 1.4 → 1.7 × radio (mínimo 9.5 cm, hasta donde se aplana),
       abajo 0.95 → 1.25 × radio, por dentro hasta 1.3 cm del centro (`CLEAVAGE`), por
       fuera hacia la axila.
     - **Con el tamaño cambia la proporción, no solo la escala** (`heavy`, de 2.5 a 7.5 cm
       de proyección): el polo superior se alarga, el inferior se llena, la base se
       ensancha a los lados, la punta gira más hacia fuera (12 % → 22 %) y el seno entero
       baja por su peso (`drop`, hasta 0.30 × proyección). Esa caída se reparte con la
       base (`breast_base`, pareja hasta el borde) y no con la altura, que sube de golpe
       en el pliegue y doblaba la piel.
     - Cada punto tiene una sola altura, así la superficie no puede plegarse.
  4. Se suavizan las facetas.
  Son reglas geométricas de proporción, no una simulación de tejido blando: no hay
  sostén ni cambia la forma al mover los brazos. No se modelan pezón ni areola (es un
  maniquí para probar ropa).
- **Fotos de prueba** (relieve → busto):

  | Foto | Antes | Relieve | Ahora |
  |---|---|---|---|
  | `Mujer_3` (busto grande, de tres cuartos) | 9.5 cm | 7.2 cm | 8.9 cm |
  | `Mujer_4` (mediano, escote) | 11 cm | 5.9 cm | 6.3 cm |
  | `Mujer_2` (suéter grueso, brazos arriba) | 0 | 2.2 cm | 4.5 cm (figura de mujer) |
  | `hombre_guapo`, `hombre_mamado`, `Leo_puñeton` | 0 | 1.5–2.6 cm | 0 |

- **Revisión visual** (frente, tres cuartos y perfil a 4, 6.5 y 9 cm): la versión
  anterior daba «huevos» verticales con bordes duros y caída en cuña; la actual da frente
  redondo, polo superior suave, pliegue solo abajo y escote separado. Con las fotos de
  perfil de referencia se corrigió además la «repisa» y la arruga del polo inferior, y
  el aro en la parte de arriba de un busto pequeño. Probado en dos avatares (brazos
  abajo con pecho musculoso, brazos arriba). Pendiente: a 9 cm en esos dos avatares
  queda una línea tenue a media altura del seno, que viene de la malla de SAM.
- **Tiempo:** 2–3.5 s por avatar (antes ~1.4 s), por el pegado al contorno.
- **Calibración:** umbrales y ganancia salen de esas seis fotos, sin medidas reales. Pelo,
  brazos o ropa gruesa delante del pecho cambian el resultado; en esos casos conviene el
  control manual «Busto».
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
