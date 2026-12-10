import { Suspense, useEffect, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { CanvasTexture, MathUtils, Vector3 } from 'three';
import { ContactShadows, Environment } from '@react-three/drei';
import { Mic } from 'lucide-react';
import { Avatar, Mannequin } from '../mannequin/MannequinScene.jsx';
import useObjectUrl from '../../hooks/useObjectUrl.js';

const BASE_FOV = 32;
const GAP = 1.35; // separación entre avatares
// Blanco y negro, como el resto de la página: tú con el aro blanco; los demás, en grises.
const NAME_HEIGHT = 3.3; // a qué altura (sobre el piso) flota el nombre
const MOBILE_LIFT = 0.35; // en celular la cámara mira un poco más arriba: los avatares bajan y los nombres caben
const ZOOM_DISTANCE = 4.2; // distancia de la cámara a tu avatar con el zoom al máximo
const ZOOM_HEIGHT = 1.9; // a qué altura de tu avatar mira la cámara con el zoom al máximo
const PEDESTAL_COLORS = ['#ffffff', '#c4c4c4', '#a3a3a3', '#dcdcdc'];

// Posiciones de la sala: todos de pie en una fila; tú en el centro y un poco más al frente.
function slotsFor(members) {
  const count = members.length;
  const youIndex = Math.floor(count / 2);
  const others = members.filter((member) => !member.you);
  let next = 0;
  return Array.from({ length: count }, (_, index) => {
    const member = index === youIndex ? members.find((item) => item.you) : others[next++];
    return { member, x: (index - (count - 1) / 2) * GAP, z: member?.you ? 0.5 : -0.2, color: member?.you ? PEDESTAL_COLORS[0] : PEDESTAL_COLORS[1 + (index % 3)] };
  }).filter((slot) => slot.member);
}

// Sombra circular suave bajo los pies (degradado radial), en vez de una base.
let shadowTexture;
function getShadowTexture() {
  if (!shadowTexture) {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 128;
    const ctx = canvas.getContext('2d');
    const grad = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0, 'rgba(0,0,0,0.55)');
    grad.addColorStop(0.55, 'rgba(0,0,0,0.25)');
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 128, 128);
    shadowTexture = new CanvasTexture(canvas);
  }
  return shadowTexture;
}

function Pedestal({ you }) {
  return (
    <mesh position={[0, 0.01, 0]} rotation={[-Math.PI / 2, 0, 0]} scale={you ? 1 : 0.92}>
      <circleGeometry args={[1.15, 48]} />
      <meshBasicMaterial map={getShadowTexture()} transparent depthWrite={false} toneMapped={false} />
    </mesh>
  );
}

function Figure({ slot, avatarUrl, ownGarments, remote, measurements, view }) {
  const { member } = slot;
  const body = useRef(null);
  useFrame(() => { body.current.rotation.y = member.you ? view.current.yaw : 0; });
  const remoteUrl = useObjectUrl(remote?.avatarBlob);
  const url = member.you ? avatarUrl : remoteUrl;
  const garments = member.you ? ownGarments : remote.garments;
  return (
    <group position={[slot.x, 0, slot.z]}>
      <Pedestal you={member.you} />
      <group ref={body}>
        {url ? <Avatar url={url} garments={garments} /> : (
          // Sin maniquí 3D guardado (o aún bajando): el maniquí básico.
          <Mannequin bodyMetrics={measurements} />
        )}
      </group>
    </group>
  );
}

// Coloca cada etiqueta (un div normal, fuera del lienzo) sobre la cabeza de su avatar proyectando su posición con
// la cámara. Se evita `Html` de drei: monta una raíz de React aparte y a veces no llegaba a pintar el nombre.
function NameTags({ slots, tags }) {
  const { camera, size, gl } = useThree();
  const point = useRef(new Vector3());
  /* eslint-disable react-hooks/immutability -- se escribe en el DOM y en un vector en cada cuadro, como se hace en useFrame */
  useFrame(() => {
    // En celular el lienzo empieza más arriba que el escenario (queda tapado por el encabezado): ese tramo no se ve.
    const stage = gl.domElement.closest('.jam-stage');
    const hidden = stage ? Math.max(0, stage.getBoundingClientRect().top - gl.domElement.getBoundingClientRect().top) : 0;
    for (const slot of slots) {
      const tag = tags.current[slot.member.id];
      if (!tag) continue;
      point.current.set(slot.x, NAME_HEIGHT, slot.z).project(camera);
      const x = (point.current.x * 0.5 + 0.5) * size.width;
      // Con zoom, la cabeza puede quedar arriba del borde: el nombre se queda en la parte visible.
      const y = Math.max((-point.current.y * 0.5 + 0.5) * size.height, hidden + tag.offsetHeight + 8);
      tag.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
      tag.style.visibility = 'visible';
    }
  });
  /* eslint-enable react-hooks/immutability */
  return null;
}

// Acerca o aleja la cámara según el ancho de la pantalla para que todos queden juntos y bien grandes (en el celular,
// que es angosto, la cámara se acerca; con más gente se aleja lo justo). Con el zoom, va de esa vista de grupo hacia ti.
/* eslint-disable react-hooks/immutability -- la cámara de three se ajusta mutándola */
function Rig({ count, you, view }) {
  const { camera, size, gl } = useThree();
  const groupDistance = useRef(9.4);
  const zoom = useRef(0); // zoom que se ve ahora; persigue suavemente a view.current.zoom
  const lift = useRef(0);
  useEffect(() => {
    // En celular el lienzo mide siempre lo mismo (todo el alto de pantalla) y el escenario lo recorta al abrir o cerrar el
    // panel (igual que en Studio, ver StudioFraming en MannequinScene.jsx): el campo de visión se ajusta al alto del lienzo
    // para que los avatares conserven su tamaño y no se reescalen ni den brincos.
    camera.fov = BASE_FOV;
    lift.current = 0;
    if (gl.domElement.closest('.studio-page') && window.matchMedia('(max-width: 640px)').matches) {
      lift.current = MOBILE_LIFT;
      const baseHeight = Math.min(window.innerWidth * 1.1, 435) + 24 - 74; // alto que tenía el lienzo con el panel abierto
      camera.fov = (2 * Math.atan(Math.tan((BASE_FOV * Math.PI) / 360) * (size.height / baseHeight)) * 180) / Math.PI;
    }
    const aspect = size.width / Math.max(size.height, 1);
    const halfWidth = ((count - 1) / 2) * GAP + 0.95; // avatares + margen
    groupDistance.current = Math.min(11, Math.max(6.2, halfWidth / (Math.tan((camera.fov * Math.PI) / 360) * aspect)));
    camera.updateProjectionMatrix();
  }, [camera, gl, size.width, size.height, count]);
  useFrame((_, delta) => {
    zoom.current = MathUtils.damp(zoom.current, view.current.zoom, 12, delta);
    const t = zoom.current;
    const x = (you?.x || 0) * t;
    const y = MathUtils.lerp(1.55, ZOOM_HEIGHT, t) + lift.current;
    const z = (you?.z || 0) * t;
    const dist = MathUtils.lerp(groupDistance.current, ZOOM_DISTANCE, t);
    camera.position.set(x, y + dist * 0.08, z + dist);
    camera.lookAt(x, y, z);
  });
  return null;
}

/* eslint-enable react-hooks/immutability */

// Como en Studio: arrastrar gira (solo tu avatar) y la rueda o pellizcar con dos dedos hace zoom hacia ti.
function useStageGestures() {
  const stage = useRef(null);
  const view = useRef({ yaw: 0, zoom: 0 }); // zoom: 0 = todo el grupo, 1 = de cerca contigo
  useEffect(() => {
    const element = stage.current;
    const pointers = new Map();
    let pinch = 0;
    const zoomBy = (amount) => { view.current.zoom = MathUtils.clamp(view.current.zoom + amount, 0, 1); };
    const down = (event) => {
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      pinch = 0;
      element.setPointerCapture(event.pointerId); // seguir el arrastre aunque el dedo salga del escenario
    };
    const move = (event) => {
      const previous = pointers.get(event.pointerId);
      if (!previous) return;
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (pointers.size === 1) view.current.yaw += (event.clientX - previous.x) * 0.012;
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        const spread = Math.hypot(a.x - b.x, a.y - b.y);
        if (pinch) zoomBy((spread - pinch) / 220);
        pinch = spread;
      }
    };
    const up = (event) => { pointers.delete(event.pointerId); pinch = 0; };
    const wheel = (event) => { event.preventDefault(); zoomBy(-event.deltaY * 0.0015); };
    const events = { pointerdown: down, pointermove: move, pointerup: up, pointercancel: up };
    for (const [name, handler] of Object.entries(events)) element.addEventListener(name, handler);
    element.addEventListener('wheel', wheel, { passive: false }); // passive: false para que la página no se desplace
    return () => {
      for (const [name, handler] of Object.entries(events)) element.removeEventListener(name, handler);
      element.removeEventListener('wheel', wheel);
    };
  }, []);
  return { stage, view };
}

export default function JamStage({ members, avatarUrl, ownGarments, measurements, looks }) {
  const slots = slotsFor(members);
  const tags = useRef({});
  const { stage, view } = useStageGestures();
  return (
    <div className="jam-stage-inner" ref={stage}>
      <Canvas camera={{ position: [0, 2.3, 9.4], fov: 32 }} dpr={[1, 1.7]} shadows gl={{ antialias: true, alpha: true }}
        resize={{ scroll: false, offsetSize: true }}>
        <ambientLight intensity={1} />
        <directionalLight castShadow intensity={2} position={[3, 6, 5]} />
        <directionalLight intensity={0.7} position={[-4, 3, -2]} />
        <Suspense fallback={null}>
          {slots.map((slot) => (
            <Figure
              key={slot.member.id}
              slot={slot}
              avatarUrl={avatarUrl}
              ownGarments={ownGarments}
              remote={slot.member.you ? null : looks(slot.member)}
              measurements={measurements}
              view={view}
            />
          ))}
        </Suspense>
        <Rig count={slots.length} you={slots.find((slot) => slot.member.you)} view={view} />
        <NameTags slots={slots} tags={tags} />
        <ContactShadows position={[0, 0.001, 0]} opacity={0.35} scale={14} blur={2.4} far={3.5} />
        <Environment preset="city" />
      </Canvas>
      <div className="jam-names">
        {slots.map(({ member }) => (
          <div
            key={member.id}
            className={`jam-name${member.you ? ' is-you' : ''}`}
            data-testid={`jam-name-${member.you ? 'you' : member.username}`}
            ref={(element) => { if (element) tags.current[member.id] = element; else delete tags.current[member.id]; }}
          >
            <strong>{member.mic && <Mic size={13} aria-label="Microphone on" />}{member.you ? 'Tú' : (member.username ? `@${member.username}` : member.name)}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}
