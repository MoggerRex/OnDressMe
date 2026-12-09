import { Suspense, useEffect, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { CanvasTexture, Vector3 } from 'three';
import { ContactShadows, Environment } from '@react-three/drei';
import { Avatar, Mannequin } from '../mannequin/MannequinScene.jsx';
import useObjectUrl from '../../hooks/useObjectUrl.js';

const BASE_FOV = 32;
const GAP = 1.35; // separación entre avatares
// Blanco y negro, como el resto de la página: tú con el aro blanco; los demás, en grises.
const NAME_HEIGHT = 3.45; // a qué altura (sobre el piso) flota el nombre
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

function Figure({ slot, avatarUrl, ownGarments, remote, measurements }) {
  const { member } = slot;
  const remoteUrl = useObjectUrl(remote?.avatarBlob);
  const url = member.you ? avatarUrl : remoteUrl;
  const garments = member.you ? ownGarments : remote.garments;
  return (
    <group position={[slot.x, 0, slot.z]}>
      <Pedestal you={member.you} />
      <group position={[0, 0, 0]}>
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
  const { camera, size } = useThree();
  const point = useRef(new Vector3());
  /* eslint-disable react-hooks/immutability -- se escribe en el DOM y en un vector en cada cuadro, como se hace en useFrame */
  useFrame(() => {
    for (const slot of slots) {
      const tag = tags.current[slot.member.id];
      if (!tag) continue;
      point.current.set(slot.x, NAME_HEIGHT, slot.z).project(camera);
      const x = (point.current.x * 0.5 + 0.5) * size.width;
      const y = (-point.current.y * 0.5 + 0.5) * size.height;
      tag.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
      tag.style.visibility = 'visible';
    }
  });
  /* eslint-enable react-hooks/immutability */
  return null;
}

// Acerca o aleja la cámara según el ancho de la pantalla para que todos queden juntos y bien grandes (en el celular,
// que es angosto, la cámara se acerca; con más gente se aleja lo justo).
function Rig({ count }) {
  const { camera, size, gl } = useThree();
  useEffect(() => {
    // En celular el lienzo mide siempre lo mismo (todo el alto de pantalla) y el escenario lo recorta al abrir o cerrar el
    // panel (igual que en Studio, ver StudioFraming en MannequinScene.jsx): el campo de visión se ajusta al alto del lienzo
    // para que los avatares conserven su tamaño y no se reescalen ni den brincos.
    camera.fov = BASE_FOV;
    if (gl.domElement.closest('.studio-page') && window.matchMedia('(max-width: 640px)').matches) {
      const baseHeight = Math.min(window.innerWidth * 1.1, 435) + 24 - 74; // alto que tenía el lienzo con el panel abierto
      camera.fov = (2 * Math.atan(Math.tan((BASE_FOV * Math.PI) / 360) * (size.height / baseHeight)) * 180) / Math.PI;
    }
    const aspect = size.width / Math.max(size.height, 1);
    const halfWidth = ((count - 1) / 2) * GAP + 0.95; // avatares + margen
    const dist = Math.min(11, Math.max(6.2, halfWidth / (Math.tan((camera.fov * Math.PI) / 360) * aspect)));
    camera.position.set(0, 1.55 + (dist * 0.08), dist);
    camera.lookAt(0, 1.55, 0);
    camera.updateProjectionMatrix();
  }, [camera, gl, size.width, size.height, count]);
  return null;
}

// Escenario fijo (sin controles de órbita): los avatares no se giran ni se mueven.
export default function JamStage({ members, avatarUrl, ownGarments, measurements, looks }) {
  const slots = slotsFor(members);
  const tags = useRef({});
  return (
    <div className="jam-stage-inner">
      <Canvas camera={{ position: [0, 2.3, 9.4], fov: 32 }} dpr={[1, 1.7]} shadows gl={{ antialias: true, alpha: true }}
        resize={{ scroll: false, offsetSize: true }}
        onCreated={({ camera }) => camera.lookAt(0, 1.55, 0)}>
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
            />
          ))}
        </Suspense>
        <Rig count={slots.length} />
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
            <strong>{member.you ? 'Tú' : member.name}</strong>
            {!member.you && member.username && <span>@{member.username}</span>}
          </div>
        ))}
      </div>
    </div>
  );
}
