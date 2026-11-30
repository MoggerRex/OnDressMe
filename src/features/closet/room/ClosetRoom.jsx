import { useEffect, useRef, useState } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import HangingGarment from './HangingGarment';
import FloorShoe from './FloorShoe';
import { CUTS, WALL_SIGNS } from './cuts';
import WallSign from './WallSign';
import { FLOOR_Z, PER_RAIL, RAILS, RAIL_LEN, RAIL_Y, ROOM, SPACING, caps, fitRoom, placeItems, railToWorld, room, slotAt, slotX, worldToRail } from './layout';

export const isFloor = (item) => Boolean(CUTS[item.cut]?.floor);

const H = 3;

const OVERVIEW_DIST = 5.4; // m de la barra en vista general vertical (la barra de enfrente está a 7.4 m: queda espacio para sus prendas)
const CENTER = ROOM / 2 - 0.3; // m de cada barra al centro del cuarto
const TURN = 4.5; // 1/s: rapidez del giro de la cámara entre paredes (resorte críticamente amortiguado)

// Cámara estática: en 'overview' mira la barra elegida desde el centro; en 'rail'/'detail' se acerca a ella y sigue a scroll.cur.
function CameraRig({ mode, zoom, rail, floor, scroll, motion }) {
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  // estado de la cámara: posición + hacia dónde mira (yaw/pitch, con su velocidad de giro)
  const cam = useRef(null);
  const tmp = useRef(new THREE.Vector3()).current;

  useFrame((_, rawDt) => {
    const dt = Math.min(rawDt, 0.05);
    const prev = scroll.cur;
    // arrastrando una prenda la cámara la sigue más rápido (no se queda atrás)
    scroll.cur = THREE.MathUtils.damp(scroll.cur, scroll.target, scroll.dragging ? 12 : 5, dt);
    motion.vel = (scroll.cur - prev) / Math.max(dt, 0.001);

    const near = mode !== 'overview';
    // en detalle la cámara se aleja 30 cm de la barra (la prenda abierta se adelanta lo mismo): deja espacio para el desenfoque
    // pantalla vertical (celular): la vista es angosta, así que en vista general y de barra la cámara se aleja para ver más
    // prendas. En detalle no: la prenda abierta ya cabe y el desenfoque depende de esa distancia.
    const portrait = size.width < size.height;
    // vista general en vertical: se abre el ángulo de la cámara lo justo para ver la barra completa de pared a pared
    const aspect = size.width / size.height;
    const fov = mode === 'overview' && portrait
      ? Math.min(95, THREE.MathUtils.radToDeg(2 * Math.atan((RAIL_LEN / 2 + 0.25) / (OVERVIEW_DIST * aspect))))
      : 60;
    if (Math.abs(camera.fov - fov) > 0.01) {
      camera.fov = THREE.MathUtils.damp(camera.fov, fov, 4, dt);
      camera.updateProjectionMatrix();
    }
    const back = mode === 'detail' ? 0.3 : portrait ? 0.6 : 0;
    // piso (zapatos): la cámara baja y mira la fila de zapatos bajo la barra
    // vista general en vertical: se retrocede frente a la barra elegida, casi hasta la pared de enfrente
    // vista general: en horizontal desde el centro del cuarto; en vertical más atrás, frente a la pared elegida
    const mid = mode === 'rail' && zoom === 'mid';
    const wantPos = !near ? railToWorld(rail, 0, -0.35, portrait ? OVERVIEW_DIST : CENTER)
      // en detalle de zapatos cámara y zapato se adelantan 20 cm más: el desenfoque queda delante de las prendas
      // colgadas (cuyo dobladillo baja hasta la altura de la cámara) y detrás del zapato al girarlo
      // vista media: a medio camino entre la lejana y la cercana (se ven varias prendas y, abajo, el calzado)
      : mid ? railToWorld(rail, scroll.cur, -0.4, portrait ? 3.4 : 2.6)
      : floor ? railToWorld(rail, scroll.cur, -RAIL_Y + 0.42, FLOOR_Z + 0.62 + (mode === 'detail' ? back + 0.2 : back))
      : railToWorld(rail, scroll.cur, -0.35, 1.6 + back);
    const wantLook = !near ? railToWorld(rail, 0, -0.3, 0)
      : mid ? railToWorld(rail, scroll.cur, -0.45, 0)
      : floor ? railToWorld(rail, scroll.cur, -RAIL_Y + 0.12 + (mode === 'detail' ? 0.3 : 0), FLOOR_Z)
      : railToWorld(rail, scroll.cur, -0.35, 0);
    const d = tmp.copy(wantLook).sub(wantPos);
    const yawW = Math.atan2(d.x, d.z), pitchW = Math.atan2(d.y, Math.hypot(d.x, d.z));
    if (!cam.current) cam.current = { pos: wantPos.clone(), yaw: yawW, pitch: pitchW, vy: 0, vp: 0 };
    const c = cam.current;
    c.pos.lerp(wantPos, 1 - Math.exp(-(scroll.dragging ? 12 : 4) * dt));
    // Giro hacia la pared elegida con un resorte críticamente amortiguado: arranca y se detiene suave, y una pared
    // lejana (p. ej. la de atrás) se alcanza con más velocidad de giro, no con más tiempo. Siempre por el lado corto.
    const dYaw = Math.atan2(Math.sin(yawW - c.yaw), Math.cos(yawW - c.yaw));
    c.vy += (TURN * TURN * dYaw - 2 * TURN * c.vy) * dt; c.yaw += c.vy * dt;
    c.vp += (TURN * TURN * (pitchW - c.pitch) - 2 * TURN * c.vp) * dt; c.pitch += c.vp * dt;
    camera.position.copy(c.pos);
    const cp = Math.cos(c.pitch);
    camera.lookAt(tmp.set(c.pos.x + Math.sin(c.yaw) * cp, c.pos.y + Math.sin(c.pitch), c.pos.z + Math.cos(c.yaw) * cp));
  });
  return null;
}

// Vista detalle: un "vidrio esmerilado" entre la prenda y el resto del cuarto. Su transmisión con rugosidad
// desenfoca lo que hay detrás y lo oscurece un poco, así la prenda sacada resalta sobre el fondo.
const BACKDROP_DIST = 1.4; // m frente a la cámara: detrás de la prenda abierta (~1.15 m) y delante de las colgadas (las mangas de perfil llegan a ~1.55 m)
function DetailBackdrop({ active, dist }) {
  const camera = useThree((s) => s.camera);
  const mesh = useRef();
  const k = useRef(0);
  const dir = useRef(new THREE.Vector3()).current;
  useFrame((_, dt) => {
    k.current = THREE.MathUtils.damp(k.current, active ? 1 : 0, 5, dt);
    const m = mesh.current;
    m.visible = k.current > 0.01;
    if (!m.visible) return;
    camera.getWorldDirection(dir);
    m.position.copy(camera.position).addScaledVector(dir, dist);
    m.quaternion.copy(camera.quaternion);
    const hgt = 2.4 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * dist;
    m.scale.set(hgt * camera.aspect, hgt, 1);
    m.material.roughness = 0.45 * k.current; // desenfoque (se distinguen las formas de atrás, sin detalle)
    m.material.color.setScalar(1 - 0.35 * k.current); // oscurecido suave (no tanto como Pinterest)
  });
  return (
    <mesh ref={mesh} visible={false} renderOrder={-1}>
      <planeGeometry />
      <meshPhysicalMaterial transmission={1} thickness={0} ior={1.5} metalness={0} specularIntensity={0} roughness={0} />
    </mesh>
  );
}

// Arrastrar prendas con el mouse (vista general o de barra). Al presionar, la prenda se levanta; mientras se mantiene
// presionado sigue al puntero a lo largo de la barra (o salta a otra barra); al soltar se acomoda en el lugar más cercano.
const X_MIN = slotX(0);
const xMax = (rail) => slotX(caps[rail] - 1); // último lugar de esa barra (crece con la pared)
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), hit = new THREE.Vector3();
const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);

// ¿Sobre qué barra y en qué x está el puntero? Colgadas: plano vertical de cada barra. Zapatos: el piso, junto a la pared.
function pointerOnRail(floor, wall) {
  let best = null;
  RAILS.forEach(({ pos, rotY }, rail) => {
    if (rail !== wall) return; // cada prenda se queda en la pared de su categoría
    let local, score;
    if (floor) {
      if (!ray.ray.intersectPlane(floorPlane, hit)) return;
      local = worldToRail(rail, hit);
      if (local.z < -0.5 || local.z > 1.5) return;
      score = Math.abs(local.z - FLOOR_Z);
    } else {
      const normal = new THREE.Vector3(Math.sin(rotY), 0, Math.cos(rotY));
      const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, new THREE.Vector3(...pos));
      if (!ray.ray.intersectPlane(plane, hit)) return;
      if (hit.y < RAIL_Y - 1.8 || hit.y > RAIL_Y + 0.6) return;
      local = worldToRail(rail, hit);
      score = ray.ray.origin.distanceTo(hit);
    }
    if (local.x < X_MIN - 0.4 || local.x > xMax(rail) + 0.4) return;
    if (!best || score < best.score) best = { rail, x: THREE.MathUtils.clamp(local.x, X_MIN, xMax(rail)), score };
  });
  return best;
}

function DragController({ drag, setDrag, held, mode, railNow, scroll, onMove }) {
  const { camera, gl } = useThree();
  const pointer = useRef(null);

  useEffect(() => {
    if (!drag) return undefined;
    const toNdc = (e) => {
      const r = gl.domElement.getBoundingClientRect();
      return { x: ((e.clientX - r.left) / r.width) * 2 - 1, y: -((e.clientY - r.top) / r.height) * 2 + 1 };
    };
    const onMoveEv = (e) => {
      pointer.current = toNdc(e);
      if (Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) > 4) drag.moved = true;
    };
    const onUp = () => {
      if (drag.moved) onMove(drag.id, drag.rail, slotAt(held.x, caps[drag.rail]));
      pointer.current = null;
      setDrag(null);
    };
    window.addEventListener('pointermove', onMoveEv);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    document.body.style.cursor = 'grabbing';
    return () => {
      window.removeEventListener('pointermove', onMoveEv);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      document.body.style.cursor = '';
    };
  }, [drag, gl, held, onMove, setDrag]);

  // cada cuadro (la cámara puede estar moviéndose): rayo desde el puntero hasta la barra
  useFrame((_, rawDt) => {
    scroll.dragging = Boolean(drag?.moved);
    if (!drag || !drag.moved || !pointer.current) return;
    const dt = Math.min(rawDt, 0.05);
    // el dedo puede salir del cuarto (al navbar, fuera de la pantalla): se toma la orilla de la vista
    const px = THREE.MathUtils.clamp(pointer.current.x, -1, 1), py = THREE.MathUtils.clamp(pointer.current.y, -1, 1);
    // cerca del borde la vista de barra se desplaza sola, más rápido cuanto más cerca del borde
    const edge = (Math.abs(px) - 0.55) / 0.45;
    if (mode === 'rail' && edge > 0) {
      scroll.target = THREE.MathUtils.clamp(scroll.target + Math.sign(px) * 4 * edge * dt, X_MIN, xMax(railNow));
    }
    ndc.set(px, py);
    ray.setFromCamera(ndc, camera);
    const on = pointerOnRail(drag.floor, drag.rail);
    if (!on) return;
    held.x = on.x;
    // vista de barra: la prenda nunca va más rápido que la cámara; se queda dentro de lo que la cámara ve en ese momento
    if (mode === 'rail' && on.rail === railNow) {
      const cam = worldToRail(on.rail, camera.position);
      const halfW = Math.max(0, cam.z * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect - 0.25);
      held.x = THREE.MathUtils.clamp(held.x, cam.x - halfW, cam.x + halfW);
    }
    if (on.rail !== drag.rail) setDrag({ ...drag, rail: on.rail });
  });
  return null;
}

// b: límites del cuarto (room de layout.js); crece si alguna barra necesita más lugares
function Room({ b }) {
  const W = b.xMax - b.xMin, D = b.zMax - b.zMin;
  return (
    <group position={[(b.xMin + b.xMax) / 2, 0, (b.zMin + b.zMax) / 2]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[W, D]} />
        <meshStandardMaterial color="#5b4636" roughness={0.6} />
      </mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, H, 0]}>
        <planeGeometry args={[W, D]} />
        <meshStandardMaterial color="#e9e4dc" />
      </mesh>
      {[[0, -D / 2, 0, W], [0, D / 2, Math.PI, W], [-W / 2, 0, Math.PI / 2, D], [W / 2, 0, -Math.PI / 2, D]].map(([x, z, ry, w], i) => (
        <mesh key={i} position={[x, H / 2, z]} rotation={[0, ry, 0]}>
          <planeGeometry args={[w, H]} />
          <meshStandardMaterial color="#d9d2c6" roughness={0.9} />
        </mesh>
      ))}
    </group>
  );
}

// look: opciones del usuario (letra/acabado/color de los letreros y la luz del cuarto)
export default function ClosetRoom({ items, nav, scroll, motion, gesture, look, onSelect, onHover, onMove, onGarmentError }) {
  fitRoom(items); // largo de cada pared según sus prendas (mueve las barras de RAILS)
  const bounds = { ...room };
  const placed = placeItems(items, isFloor);
  const floor = nav.level === 'floor';
  // drag: { id, rail (barra actual bajo el puntero), floor, sx, sy (inicio en pantalla), moved }; held.x: x del puntero en la barra
  const [drag, setDrag] = useState(null);
  const held = useRef({ x: 0 }).current;
  const grab = (item, pl) => (e) => {
    if (e.button !== 0 || nav.mode === 'detail') return;
    e.stopPropagation();
    gesture.onItem = true; // el dedo agarró una prenda: ClosetPage no lo toma como deslizar
    held.x = pl.x;
    setDrag({ id: item.id, rail: pl.rail, floor: pl.floor, sx: e.nativeEvent.clientX, sy: e.nativeEvent.clientY, moved: false });
  };
  return (
    <>
      <color attach="background" args={['#14111a']} />
      {/* luz del cuarto: encendida con el color elegido; apagada queda una penumbra (se ven los letreros de neón) */}
      <ambientLight intensity={look.lightOn ? 0.9 : 0.06} color={look.lightColor} />
      <pointLight position={[0, 2.8, 0]} intensity={look.lightOn ? 14 : 0} color={look.lightColor} />
      <pointLight position={[0, 2.6, -2]} intensity={look.lightOn ? 8 : 0} color={look.lightColor} />
      <Room b={bounds} />
      <CameraRig mode={nav.mode} zoom={nav.zoom} rail={nav.rail} floor={floor} scroll={scroll} motion={motion} />
      <DragController drag={drag} setDrag={setDrag} held={held} mode={nav.mode} railNow={nav.rail} scroll={scroll} onMove={onMove} />
      {/* zapatos: el seleccionado queda a ~0.6 m de la cámara y los del piso a ~1.1 m */}
      <DetailBackdrop active={nav.mode === 'detail'} dist={floor ? 0.7 : BACKDROP_DIST} />
      {RAILS.map((r, ri) => (
        // copia de pos: RAILS cambia en su lugar y el mismo arreglo no se volvería a aplicar
        <group key={ri} position={[...r.pos]} rotation={[0, r.rotY, 0]}>
          {/* la barra se alarga hacia su derecha con los lugares extra */}
          <mesh position={[(caps[ri] - PER_RAIL) * SPACING / 2, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.015, 0.015, RAIL_LEN + 0.3 + (caps[ri] - PER_RAIL) * SPACING, 10]} />
            <meshStandardMaterial color="#c9a45c" metalness={0.8} roughness={0.25} />
          </mesh>
          <WallSign text={WALL_SIGNS[ri]} font={look.font} color={look.color} finish={look.finish} light={look.lightOn ? look.lightColor : null} />
        </group>
      ))}
      {/* cada prenda en el marco de su barra; al arrastrarla a otra barra solo cambia ese marco (no se vuelve a cargar) */}
      {items.map((item, i) => {
        const pl = placed[i];
        const isHeld = drag?.id === item.id;
        const rail = isHeld ? drag.rail : pl.rail;
        const common = {
          item,
          x: pl.x,
          held: isHeld,
          heldPos: held,
          interactive: nav.mode === 'rail' && rail === nav.rail && (nav.zoom === 'mid' || pl.floor === floor),
          draggable: nav.mode !== 'detail',
          selected: nav.selected === item.id,
          steps: nav.steps,
          scroll,
          onSelect,
          onHover,
          onGrab: grab(item, pl),
          onError: onGarmentError,
        };
        return (
          <group key={item.id} position={[...RAILS[rail].pos]} rotation={[0, RAILS[rail].rotY, 0]}>
            {pl.floor
              ? <group position={[0, -RAIL_Y, FLOOR_Z]}><FloorShoe {...common} /></group>
              : <HangingGarment {...common} motion={motion} />}
          </group>
        );
      })}
    </>
  );
}
