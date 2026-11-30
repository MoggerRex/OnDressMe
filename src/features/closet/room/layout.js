import * as THREE from 'three';

export const RAIL_Y = 2.0;
export const PER_RAIL = 14;
export const SPACING = 0.4; // separación entre ganchos: las prendas no se tocan
export const RAIL_LEN = PER_RAIL * SPACING;
export const ROOM = 8; // m: cuarto base de 8 x 8, una barra por pared (crece si una barra necesita más lugares)
const GAP = 0.3; // las barras van a 30 cm de cada pared
const WALL = ROOM / 2 - GAP;
// Una pared por categoría, numeradas como reloj desde la que se ve al entrar: 1 frente, 2 derecha, 3 atrás, 4 izquierda.
// Las prendas miran hacia el centro del cuarto. ←/→ pasa a la pared de al lado.
export const RAILS = [
  { pos: [0, RAIL_Y, -WALL], rotY: 0 },
  { pos: [WALL, RAIL_Y, 0], rotY: -Math.PI / 2 },
  { pos: [0, RAIL_Y, WALL], rotY: Math.PI },
  { pos: [-WALL, RAIL_Y, 0], rotY: Math.PI / 2 },
];
export const START_RAIL = 0; // al entrar: pared 1 (camisas)

// Paredes que crecen: cada barra tiene de base PER_RAIL lugares; si se necesitan más, la barra se alarga hacia su
// derecha (vista de frente) y la pared que tiene ahí se recorre hacia afuera lo mismo, así nada se encima. Las vistas
// de la cámara son relativas a cada barra, así que se ven igual. Los lugares ya ocupados no se mueven.
// caps[rail]: lugares de la barra. room: límites del cuarto en x/z.
export const caps = [PER_RAIL, PER_RAIL, PER_RAIL, PER_RAIL];
export const room = { xMin: -ROOM / 2, xMax: ROOM / 2, zMin: -ROOM / 2, zMax: ROOM / 2 };

// Ajusta caps, room y la posición de las barras a las prendas (se llama al dibujar; RAILS se actualiza en su lugar).
export function fitRoom(items) {
  for (let r = 0; r < RAILS.length; r++) {
    caps[r] = Math.max(PER_RAIL, ...items.filter((i) => i.slot.rail === r).map((i) => i.slot.n + 1));
  }
  const extra = (r) => (caps[r] - PER_RAIL) * SPACING;
  // +x local de cada barra en el mundo: frente -> +x, derecha -> +z, atrás -> -x, izquierda -> -z
  room.xMax = ROOM / 2 + extra(0);
  room.zMax = ROOM / 2 + extra(1);
  room.xMin = -ROOM / 2 - extra(2);
  room.zMin = -ROOM / 2 - extra(3);
  RAILS[0].pos[2] = room.zMin + GAP;
  RAILS[1].pos[0] = room.xMax - GAP;
  RAILS[2].pos[2] = room.zMax - GAP;
  RAILS[3].pos[0] = room.xMin + GAP;
  return caps;
}

export const slotX = (n) => (n - (PER_RAIL - 1) / 2) * SPACING;
// lugar más cercano a una posición x a lo largo de la barra (cap: lugares que tiene esa barra)
export const slotAt = (x, cap = PER_RAIL) => THREE.MathUtils.clamp(Math.round(x / SPACING + (PER_RAIL - 1) / 2), 0, cap - 1);

export const FLOOR_Z = -0.17; // m: los zapatos van en el piso bajo la barra, casi contra la pared (está a -0.3)

// Cada prenda guarda su lugar fijo `slot = { rail, n }` (el usuario la puede arrastrar a otro).
// Prendas colgadas y zapatos tienen cada uno su propia fila de lugares en cada barra.
export function placeItems(items, isFloor) {
  return items.map((item) => ({ rail: item.slot.rail, x: slotX(item.slot.n), n: item.slot.n, floor: isFloor(item) }));
}

// Primer lugar libre en la pared de su categoría (`wall` del tipo de prenda), en su fila (colgada / piso).
// Con la fila llena toma el siguiente lugar y la barra se alarga (ver fitRoom).
export function freeSlot(items, cutDef, isFloor) {
  const rail = cutDef.wall, floor = Boolean(cutDef.floor);
  const taken = new Set(items.filter((i) => i.slot.rail === rail && isFloor(i) === floor).map((i) => i.slot.n));
  let n = 0;
  while (taken.has(n)) n++;
  return { rail, n };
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
