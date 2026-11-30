import { useMemo } from 'react';
import * as THREE from 'three';
import { BELTS_PER_HOOK, BELT_GAP, CABINET, MANNEQUIN_Z, RAIL_Y, SPACING, slotX } from './layout';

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

// Maniquí de cuello para collares (busto plano de terciopelo negro sobre una base), uno sobre cada cubo, casi contra
// la pared: al frente queda lugar para pulseras, relojes y lentes.
function useBustGeometry() {
  return useMemo(() => {
    const s = new THREE.Shape();
    s.moveTo(-0.075, 0);
    s.bezierCurveTo(-0.08, 0.07, -0.085, 0.12, -0.06, 0.15); // costado y hombro
    s.bezierCurveTo(-0.04, 0.17, -0.024, 0.175, -0.022, 0.2); // del hombro al cuello
    s.lineTo(-0.022, 0.255);
    s.quadraticCurveTo(0, 0.275, 0.022, 0.255); // tapa del cuello
    s.lineTo(0.022, 0.2);
    s.bezierCurveTo(0.024, 0.175, 0.04, 0.17, 0.06, 0.15);
    s.bezierCurveTo(0.085, 0.12, 0.08, 0.07, 0.075, 0);
    s.closePath();
    const g = new THREE.ExtrudeGeometry(s, { depth: 0.04, bevelEnabled: true, bevelThickness: 0.008, bevelSize: 0.008, bevelSegments: 3, curveSegments: 16 });
    g.translate(0, 0, -0.02);
    return g;
  }, []);
}

function Mannequins({ cells, bust }) {
  const y = Y0 + CABINET.top;
  return Array.from({ length: cells }, (_, i) => (
    <group key={i} position={[slotX(i), y, MANNEQUIN_Z]}>
      <mesh position={[0, 0.006, 0]}>
        <boxGeometry args={[0.15, 0.012, 0.08]} />
        <meshStandardMaterial color="#141416" roughness={0.9} />
      </mesh>
      <mesh geometry={bust} position={[0, 0.012, 0]}>
        <meshStandardMaterial color="#1d1b20" roughness={0.95} />
      </mesh>
    </group>
  ));
}

// Gancho de cintos: tabla plana que cuelga de la barra con un gancho de alambre, con BELTS_PER_HOOK ganchitos que
// salen al frente; de cada uno cuelga un cinto en línea recta.
const tube = (pts, r) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p))), 24, r, 6);
function useHangerGeometry() {
  return useMemo(() => ({
    // sube por delante de la barra, pasa por encima y baja por detrás
    hook: tube([[0, -0.064, 0], [0, -0.035, 0.022], [0, 0, 0.027], [0, 0.024, 0.012], [0, 0.026, -0.012], [0, 0.008, -0.027], [0, -0.012, -0.024]], 0.003),
    // ganchito: baja de la tabla y se dobla hacia el frente y arriba (J)
    peg: tube([[0, -0.1, 0.006], [0, -0.122, 0.012], [0, -0.134, 0.03], [0, -0.124, 0.046]], 0.0028),
  }), []);
}

function BeltHangers({ cells, geo }) {
  const width = BELT_GAP * BELTS_PER_HOOK + 0.02;
  return Array.from({ length: cells }, (_, i) => (
    <group key={i} position={[slotX(i), 0, 0]}>
      <mesh geometry={geo.hook}>
        <meshStandardMaterial color="#b8b8bc" metalness={0.9} roughness={0.25} />
      </mesh>
      <mesh position={[0, -0.0835, 0]}>
        <boxGeometry args={[width, 0.04, 0.016]} />
        <meshStandardMaterial color="#26262a" roughness={0.55} />
      </mesh>
      {Array.from({ length: BELTS_PER_HOOK }, (_, k) => (
        <mesh key={k} geometry={geo.peg} position={[(k - (BELTS_PER_HOOK - 1) / 2) * BELT_GAP, 0, 0]}>
          <meshStandardMaterial color="#b8b8bc" metalness={0.9} roughness={0.25} />
        </mesh>
      ))}
    </group>
  ));
}

export default function AccessoryWall({ cells }) {
  const bust = useBustGeometry();
  const hanger = useHangerGeometry();
  return (
    <group>
      <Cabinet cells={cells} />
      <Mannequins cells={cells} bust={bust} />
      <BeltHangers cells={cells} geo={hanger} />
    </group>
  );
}
