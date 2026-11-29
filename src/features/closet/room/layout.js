import * as THREE from 'three';

export const RAIL_Y = 2.0;
export const PER_RAIL = 14;
export const SPACING = 0.4; // separación entre ganchos: las prendas no se tocan
export const RAIL_LEN = PER_RAIL * SPACING;
export const ROOM = 8; // m: cuarto cuadrado de 8 x 8, una barra por pared
const WALL = ROOM / 2 - 0.3; // las barras van a 30 cm de cada pared
// Una pared por categoría, numeradas como reloj desde la que se ve al entrar: 1 frente, 2 derecha, 3 atrás, 4 izquierda.
// Las prendas miran hacia el centro del cuarto. ←/→ pasa a la pared de al lado.
export const RAILS = [
  { pos: [0, RAIL_Y, -WALL], rotY: 0 },
  { pos: [WALL, RAIL_Y, 0], rotY: -Math.PI / 2 },
  { pos: [0, RAIL_Y, WALL], rotY: Math.PI },
  { pos: [-WALL, RAIL_Y, 0], rotY: Math.PI / 2 },
];
export const START_RAIL = 0; // al entrar: pared 1 (camisas)

export const slotX = (n) => (n - (PER_RAIL - 1) / 2) * SPACING;
// lugar más cercano a una posición x a lo largo de la barra
export const slotAt = (x) => THREE.MathUtils.clamp(Math.round(x / SPACING + (PER_RAIL - 1) / 2), 0, PER_RAIL - 1);

export const FLOOR_Z = -0.17; // m: los zapatos van en el piso bajo la barra, casi contra la pared (está a -0.3)

// Cada prenda guarda su lugar fijo `slot = { rail, n }` (el usuario la puede arrastrar a otro).
// Prendas colgadas y zapatos tienen cada uno su propia fila de lugares en cada barra.
export function placeItems(items, isFloor) {
  return items.map((item) => ({ rail: item.slot.rail, x: slotX(item.slot.n), n: item.slot.n, floor: isFloor(item) }));
}

// Primer lugar libre en la pared de su categoría (`wall` del tipo de prenda), en su fila (colgada / piso).
// shortcut: con la fila llena (14 lugares) los lugares se reutilizan (se solapan); agregar más barras al llegar a ese límite.
export function freeSlot(items, cutDef, isFloor) {
  const rail = cutDef.wall, floor = Boolean(cutDef.floor);
  const taken = new Set(items.filter((i) => i.slot.rail === rail && isFloor(i) === floor).map((i) => i.slot.n));
  for (let n = 0; n < PER_RAIL; n++) if (!taken.has(n)) return { rail, n };
  return { rail, n: taken.size % PER_RAIL };
}

export function railRange(placed, rail, floor = false) {
  const xs = placed.filter((p) => p.rail === rail && p.floor === floor).map((p) => p.x);
  return xs.length ? [Math.min(...xs), Math.max(...xs)] : null;
}

// Mundo -> marco local de la barra (inverso de railToWorld, solo x/z): { x a lo largo, z hacia el cuarto }
export function worldToRail(rail, v) {
  const { pos, rotY } = RAILS[rail];
  const c = Math.cos(rotY), s = Math.sin(rotY), dx = v.x - pos[0], dz = v.z - pos[2];
  return { x: dx * c - dz * s, z: dx * s + dz * c };
}

// Punto en el marco local de la barra (x a lo largo, z hacia el cuarto) -> mundo.
export function railToWorld(rail, lx, ly, lz) {
  const { pos, rotY } = RAILS[rail];
  const c = Math.cos(rotY), s = Math.sin(rotY);
  return new THREE.Vector3(pos[0] + lx * c + lz * s, pos[1] + ly, pos[2] - lx * s + lz * c);
}
