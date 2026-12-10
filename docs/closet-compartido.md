# Closet compartido (jam)

Sala en la que hasta **4 personas** se ven vestirse en vivo. Se abre desde el **Lobby → "Enter shared closet"**.

## Cómo funciona para el usuario

- Entrar crea una jam nueva contigo adentro (si ya estás en una, vuelves a ella). La jam **se elimina cuando sale el último**.
- La sala es un escenario único (estilo sala de espera de un videojuego): los avatares de pie, lado a lado, sobre una sombra circular suave, con el @usuario del dueño flotando encima; el tuyo dice **"Tú"** y queda al centro, un poco al frente. Sin cuadros. Como en Studio, **arrastrar gira tu avatar** (los demás se quedan de frente) y la **rueda del ratón o pellizcar con dos dedos hace zoom hacia ti**. El orden de los demás es el de llegada.
- Abajo está tu clóset 3D: al ponerte o quitarte una prenda, los demás lo ven en ~1.5 s.
- **Invite friends** abre un panel que se desliza desde la derecha con tus conexiones (amigos). Solo se invita a amigos; el invitado ve la invitación en su Lobby (con una insignia en el icono del Lobby) y elige *Join* o la X para rechazar.
- **Leave jam** sale de la sala. Máximo 4 personas: con la jam llena no se puede invitar ni aceptar.
- **Chat**: el botón redondo de arriba a la izquierda abre el chat de la jam, con todo el historial (quién lo mandó y a qué hora). Con la ventana cerrada, los mensajes nuevos flotan unos segundos debajo del botón como "@usuario: mensaje". El chat se borra cuando la jam se elimina; hasta 300 caracteres por mensaje y se conservan los últimos 100.
- **Voz**: el botón negro del micrófono (fijo abajo a la derecha, como el de agregar prendas) enciende o apaga tu micrófono; arranca apagado. Quien lo tiene encendido muestra un micrófono junto a su nombre. Para escuchar no hace falta encender el tuyo.
- Si recargas la página, sales de la jam (y puedes volver a entrar o te vuelven a invitar).

## Diseño

| Pieza | Dónde | Qué hace |
|---|---|---|
| `JamStore` + rutas `/jam` | `base de datos/api/jam.py` | Estado **en memoria** de la API de datos: jams, miembros, invitaciones. Sin tablas nuevas. |
| Cliente HTTP | `frontend/src/services/cloudStore.js` (sección *Closet compartido*) | `getJam`, `enterJam`, `joinJam`, `leaveJam`, `inviteToJam`, `setJamOutfit`, descarga de modelos. |
| `useJam` | `frontend/src/features/jam/useJam.js` | Consulta `GET /jam` cada 1.5 s dentro de la sala y cada 5 s fuera (para ver invitaciones); publica el outfit al entrar y cuando cambia. |
| `ClosetJam` + `JamStage` | `frontend/src/features/jam/` | La sala. `JamStage` es un solo `Canvas` con todos los avatares (reutiliza `Avatar` y `Mannequin` de `MannequinScene`, sin `OrbitControls`), sombras circulares y nombres como etiquetas DOM proyectadas desde la cámara (el `Html` de drei fallaba al mostrar "Tú"). `ClosetJam` añade la barra, tu clóset y el panel de amigos. |
| Integración | `frontend/src/page/Main.jsx` | Tarjeta en el Lobby, invitaciones y la sala (reemplaza el contenido de la página mientras estás en una jam). |

**Sincronización: polling, no WebSocket.** Funciona igual por el proxy de Vite, la red local y el túnel de Cloudflare, no añade dependencias y basta para cambios de ropa. El `GET /jam` es también la señal de vida: quien lleva más de 20 s sin consultar sale solo (pestaña cerrada, sin red); también se avisa con `DELETE /jam` al cerrar la pestaña.

**Modo local y central.** La jam vive en la API de datos, que ya existe en ambos modos (`ONDRESSME_MODE=local|central`); no depende del servidor 3D ni de los workers. Limitación: el estado está en el proceso, así que **la API debe correr con un solo proceso** (el arranque documentado ya es uno) y al reiniciarla las jams se pierden.

### Endpoints (cuenta personal con sesión)

| Método y ruta | Descripción |
|---|---|
| `GET /jam` | `{ jam, invites, maxMembers }`; `jam` es `null` si no estás en una. Cuenta como señal de vida. |
| `POST /jam` | Entra a tu jam o crea una nueva. |
| `POST /jam/{id}/join` | Acepta una invitación (404 si venció o no existe, 409 si está llena). |
| `POST /jam/{id}/decline` | Rechaza una invitación. |
| `DELETE /jam` | Sale de la jam. |
| `PUT /jam/outfit` | `{ garment_ids }`: prendas de tu clóset que llevas puestas (se validan: solo las tuyas). |
| `POST /jam/chat` | `{ text }` (1–300 caracteres): manda un mensaje al chat de tu jam. Los mensajes llegan en `jam.messages` de `GET /jam`; con `?after=<id>` solo los posteriores. |
| `PUT /jam/mic` | `{ on }`: avisa si tienes el micrófono encendido (`members[].mic`). |
| `POST /jam/signal/{person_id}` | `{ type: "offer" \| "answer", sdp }`: mensaje para conectar la voz con otro miembro. Llega en `jam.signals` de `GET /jam`; se borra al confirmarlo con `?signal_after=<id>`. |
| `POST /jam/invite/{person_id}` | Invita a una conexión (403 si no es tu amigo; 409 si ya está o la jam está llena). Las invitaciones caducan a los 5 min. |
| `GET /jam/members/{person_id}/avatar` | GLB del maniquí de otro miembro. |
| `GET /jam/members/{person_id}/garments/{garment_id}` | GLB de una prenda **que ese miembro lleva puesta ahora**. |

Privacidad: los modelos de otra persona solo se sirven a quien comparte jam con ella, y de sus prendas solo las puestas en ese momento. Fuera de la jam siguen siendo privados como antes.

## Voz

El audio va **directo entre navegadores** (WebRTC, `frontend/src/features/jam/useVoice.js`); no pasa por tu computadora ni por el túnel. La API solo intercambia la oferta y la respuesta para conectarlos, así que tarda unos segundos en conectar la primera vez.

- El micrófono requiere **HTTPS** (el túnel de Cloudflare) o `localhost`; por la IP de la red local con `http` el navegador no lo permite.
- Cada navegador usa el servidor STUN de Cloudflare (`stun.cloudflare.com`) para averiguar su dirección pública, y los miembros de la jam intercambian direcciones IP para conectarse.
- No hay servidor TURN (relevo): en algunas redes móviles o de empresa dos personas pueden no lograr oírse. Si pasa, hay que agregar un TURN en `ICE` dentro de `useVoice.js`.

## Pruebas

- `base de datos/tests/test_jam.py` (sin base de datos): crea/elimina la jam, máximo 4, invitaciones (requeridas, caducan, rechazo), cambiar de jam, outfit visible para los demás, salida por inactividad y permisos HTTP de los modelos.

  ```powershell
  cd "base de datos"
  .venv\Scripts\python -m pytest tests -q
  ```

- Verificado a mano (API y Vite en copias aparte, cuentas de prueba ya borradas): flujo completo con tres cuentas contra MySQL — amistad, invitar, unirse, ver el avatar y la prenda del otro en vivo, salir y borrado de la jam, y rechazo (403) de modelos a quien no comparte jam.

## Sin verificar

- Con avatares/prendas reales de SAM 3D: la prueba visual usó GLB mínimos (un triángulo) como avatar y prenda; la carga real usa el mismo camino (`MannequinScene`), pero no se probó con modelos reales ni con 4 personas a la vez en pantalla (probado con 3, con maniquíes básicos) (ahora es un solo lienzo WebGL).
- Celular/pantallas angostas: el CSS pasa a 2 columnas bajo 760 px, sin probarlo en un teléfono.
- Más de un proceso de la API (el estado en memoria no se comparte entre procesos).
