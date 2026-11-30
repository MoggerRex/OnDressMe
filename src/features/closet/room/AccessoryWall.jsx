import { useMemo } from 'react';
import * as THREE from 'three';
import { BELTS_PER_HOOK, CABINET, MANNEQUIN_Z, RAIL_Y, SPACING, rowX, slotX } from './layout';

// Muebles de la pared de accesorios, en el marco de su barra (y desde la barra, z hacia el cuarto; la pared está en
// z = -0.3). cells: cubos que tiene la pared (crece con las prendas, igual que la barra).
const WOOD = { color: '#7a4f2c', roughness: 0.65 };
const METAL = { color: '#1b1b1d', metalness: 0.6, roughness: 0.4 };
const Y0 = -RAIL_Y; // piso

// Mueble como zapatera: dos filas de cubos (abajo tenis/zapatos, arriba gorras/sombreros), patas de metal negro.
function Cabinet({ cells }) {
  const { depth, z, board, bottom, middle, top } = CABINET;
  const left = slotX(0) - SPACING / 2, len = cells * SPACING;
  const cx = left + len / 2;
  const shelf = (yTop) => (
    <mesh position={[cx, Y0 + yTop - board / 2, z]}>
      <boxGeometry args={[len + 0.02, board, depth]} />
      <meshStandardMaterial {...WOOD} />
    </mesh>
  );
  const inner = top - board - bottom; // alto de las divisiones, de la tabla de abajo a la de arriba
  return (
    <group>
      {shelf(bottom)}
      {shelf(middle)}
      {shelf(top)}
      {/* fondo */}
      <mesh position={[cx, Y0 + (bottom + top) / 2 - board / 2, z - depth / 2 + 0.006]}>
        <boxGeometry args={[len, top - bottom + board, 0.012]} />
        <meshStandardMaterial {...WOOD} color="#5e3c21" />
      </mesh>
      {/* divisiones: una entre cada cubo y los costados */}
      {Array.from({ length: cells + 1 }, (_, i) => (
        <mesh key={i} position={[left + i * SPACING, Y0 + bottom + inner / 2, z]}>
          <boxGeometry args={[0.02, inner, depth]} />
          <meshStandardMaterial {...WOOD} />
        </mesh>
      ))}
      {/* patas en las cuatro esquinas y barra de metal al frente, bajo la tabla de abajo */}
      {[left - 0.012, left + len + 0.012].flatMap((x) => [z - depth / 2 + 0.012, z + depth / 2 - 0.012].map((pz) => (
        <mesh key={`${x}${pz}`} position={[x, Y0 + top / 2, pz]}>
          <boxGeometry args={[0.024, top, 0.024]} />
          <meshStandardMaterial {...METAL} />
        </mesh>
      )))}
      <mesh position={[cx, Y0 + bottom - board - 0.012, z + depth / 2 - 0.012]}>
        <boxGeometry args={[len + 0.024, 0.024, 0.024]} />
        <meshStandardMaterial {...METAL} />
      </mesh>
    </group>
  );
}

// Maniquí de cuello para collares (busto de terciopelo negro: hombros redondos y anchos, cuello corto y grueso con la
// tapa ovalada), uno sobre cada cubo, casi contra la pared: al frente quedan pulseras, relojes y lentes.
function useBustGeometry() {
  return useMemo(() => {
    const s = new THREE.Shape();
    // mitad izquierda de abajo hacia arriba y luego la derecha (espejo): base un poco abierta, costados rectos,
    // hombros redondos y un cuello corto, bien marcado (mucho más angosto que los hombros)
    s.moveTo(-0.1, 0);
    s.bezierCurveTo(-0.09, 0.06, -0.092, 0.12, -0.098, 0.165); // costado
    s.bezierCurveTo(-0.102, 0.205, -0.085, 0.218, -0.06, 0.221); // hombro ancho y casi plano
    s.lineTo(-0.045, 0.224);
    s.quadraticCurveTo(-0.034, 0.23, -0.034, 0.245); // base del cuello
    s.lineTo(-0.031, 0.285);
    s.quadraticCurveTo(0, 0.291, 0.031, 0.285); // tapa del cuello
    s.lineTo(0.034, 0.245);
    s.quadraticCurveTo(0.034, 0.23, 0.045, 0.224);
    s.lineTo(0.06, 0.221);
    s.bezierCurveTo(0.085, 0.218, 0.102, 0.205, 0.098, 0.165);
    s.bezierCurveTo(0.092, 0.12, 0.09, 0.06, 0.1, 0);
    s.closePath();
    // bisel grueso: se ve redondeado de frente y de lado, como un busto acolchado
    const g = new THREE.ExtrudeGeometry(s, { depth: 0.05, bevelEnabled: true, bevelThickness: 0.022, bevelSize: 0.008, bevelSegments: 6, curveSegments: 24 });
    g.translate(0, 0, -0.025);
    return g;
  }, []);
}

function Mannequins({ cells, bust }) {
  const y = Y0 + CABINET.top;
  return Array.from({ length: cells }, (_, i) => (
    <group key={i} position={[slotX(i), y, MANNEQUIN_Z]}>
      <mesh position={[0, 0.006, 0]}>
        <boxGeometry args={[0.23, 0.012, 0.11]} />
        <meshStandardMaterial color="#141416" roughness={0.9} />
      </mesh>
      <mesh geometry={bust} position={[0, 0.012, 0]}>
        <meshStandardMaterial color="#1d1b20" roughness={0.95} />
      </mesh>
    </group>
  ));
}

// Ganchitos de cintos soldados al tubo, parejos a lo largo de toda la barra (BELTS_PER_HOOK por cubo): bajan del tubo y
// se doblan hacia el frente y arriba (J); de cada uno cuelga un cinto en línea recta.
function usePegGeometry() {
  return useMemo(() => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(
    [[0, -0.008, 0.004], [0, -0.03, 0.006], [0, -0.046, 0.022], [0, -0.036, 0.04]].map((p) => new THREE.Vector3(...p)),
  ), 20, 0.003, 6), []);
}

function BeltPegs({ cells, peg }) {
  return Array.from({ length: cells * BELTS_PER_HOOK }, (_, n) => (
    <mesh key={n} geometry={peg} position={[rowX('belt', n), 0, 0]}>
      <meshStandardMaterial color="#c9a45c" metalness={0.8} roughness={0.25} />
    </mesh>
  ));
}

export default function AccessoryWall({ cells }) {
  const bust = useBustGeometry();
  const peg = usePegGeometry();
  return (
    <group>
      <Cabinet cells={cells} />
      <Mannequins cells={cells} bust={bust} />
      <BeltPegs cells={cells} peg={peg} />
    </group>
  );
}
