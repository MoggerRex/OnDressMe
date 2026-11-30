import { Component, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { useFrame, useLoader } from '@react-three/fiber';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { useCursor, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { buildShoe } from './cuts/shoes';

const damp = THREE.MathUtils.damp;
const _m = new THREE.Matrix4();
const QUARTER = Math.PI / 2;

class SkipOnError extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onError(); }
  render() { return this.state.failed ? null : this.props.children; }
}

// Accesorio estático (tenis, gorra, collar, cinto...). fit: tamaño y si cuelga. present: [y, z] a donde se mueve al
// abrirlo en detalle (relativo a su lugar).
// Jerarquía: place (lugar en el mueble / sacado) > yaw (giro en vista detalle) > zapato estático
function ShoeModel({ scene, fit, present, hit, x, interactive, held, heldPos, draggable, onGrab, selected, steps, scroll, onSelect, onHover }) {
  const place = useRef();
  const yaw = useRef();
  const [hovered, setHovered] = useState(false);
  useCursor(hovered && (interactive || draggable) && !held);

  const shoe = useMemo(() => buildShoe(scene, fit), [scene, fit.size, fit.hang, fit.single, fit.drape]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => shoe.dispose(), [shoe]);

  useFrame((_, rawDt) => {
    const dt = Math.min(rawDt, 0.05);
    const p = place.current.position;
    // hover: se levanta un poco; seleccionado: sale al frente de la cámara
    // arrastrado: sigue al puntero y queda levantado como en hover
    p.x = damp(p.x, selected ? scroll.cur : held ? heldPos.x : x, held ? 12 : 7, dt);
    // el collar no se levanta al pasar encima: está puesto en el maniquí
    const ty = selected ? present[0] : (hovered && interactive && !fit.drape) || held ? 0.06 : 0;
    p.y = damp(p.y, ty, ty < p.y ? 3.5 : 7, dt); // baja más despacio de lo que sube: se posa suave
    p.z = damp(p.z, selected ? present[1] : 0, 7, dt);
    const cur = yaw.current.rotation.y, goal = selected ? steps * QUARTER : 0;
    yaw.current.rotation.y = damp(cur, goal + 2 * Math.PI * Math.round((cur - goal) / (2 * Math.PI)), 8, dt);
    if (shoe.rig) {
      // física de cuerda/cadena en el marco del lugar: la matriz del accesorio dentro de él
      place.current.updateMatrix();
      yaw.current.updateMatrix();
      _m.multiplyMatrices(place.current.matrix, yaw.current.matrix);
      const home = !selected && !held && Math.abs(p.x - x) + Math.abs(p.y) + Math.abs(p.z) < 0.004
        && Math.abs(Math.sin(yaw.current.rotation.y / 2)) < 0.005;
      shoe.rig.frame(dt, _m, { home, x });
    }
  });

  return (
    <group
      ref={place}
      position={[x, 0, 0]}
      onPointerOver={(e) => { e.stopPropagation(); setHovered(true); onHover(true); if (interactive) shoe.rig?.poke(); }}
      onPointerOut={() => { setHovered(false); onHover(false); }}
      onPointerDown={onGrab}
      onClick={(e) => { e.stopPropagation(); if (interactive && e.delta <= 4) onSelect(); }} // delta > 4 px: fue un arrastre
    >
      {/* caja de clic invisible (más grande que el accesorio): no se dibuja pero sí recibe el puntero */}
      {hit && (
        <mesh position={[hit[3], hit[4], hit[5]]}>
          <boxGeometry args={[hit[0], hit[1], hit[2]]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} colorWrite={false} />
        </mesh>
      )}
      <group ref={yaw}>
        <primitive object={shoe.root} />
      </group>
    </group>
  );
}

const GlbShoe = ({ url, ...rest }) => <ShoeModel scene={useGLTF(url).scene} {...rest} />;
const ObjShoe = ({ url, ...rest }) => {
  const scene = useLoader(OBJLoader, url);
  scene.traverse((o) => { if (o.isMesh) o.material = new THREE.MeshStandardMaterial({ color: '#8fa3c7', roughness: 0.8 }); });
  return <ShoeModel scene={scene} {...rest} />;
};

export default function FloorShoe({ item, onError, onSelect, onHover, ...rest }) {
  const Loader = item.ext === 'obj' ? ObjShoe : GlbShoe;
  return (
    <SkipOnError onError={() => onError(item.id)}>
      <Suspense fallback={null}>
        <Loader url={item.url} onSelect={() => onSelect(item.id)} onHover={(on) => onHover(on ? item.id : null)} {...rest} />
      </Suspense>
    </SkipOnError>
  );
}
