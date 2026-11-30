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
export function fitRoom(items, rowOfItem) {
  for (let r = 0; r < RAILS.length; r++) {
    caps[r] = Math.max(PER_RAIL, ...items.filter((i) => i.slot.rail === r).map((i) => cellOf(rowOfItem(i), i.slot.n) + 1));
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

// Mueble de accesorios (pared 3): un cubo de SPACING de ancho por lugar, en dos filas (abajo tenis/zapatos, arriba
// gorras/sombreros); encima, un maniquí de cuello por cubo (collares) pegado a la pared y, frente a él, pulseras, relojes y
// lentes; en la barra, BELTS_PER_HOOK ganchitos de cintos por cubo, soldados al tubo. Alturas en m desde el piso.
export const CABINET_RAIL = 2; // pared de accesorios
export const CABINET = { depth: 0.38, z: -0.1, board: 0.025, bottom: 0.09, middle: 0.385, top: 0.69 };
export const BELTS_PER_HOOK = 4;
export const BELT_GAP = SPACING / BELTS_PER_HOOK; // m entre ganchitos: parejos a lo largo de toda la barra
export const MANNEQUIN_Z = -0.2; // casi contra la pared (está a -0.3): deja lugar al frente para las pulseras
// Dónde se apoya cada fila, en el marco de la barra (y desde la barra, z hacia el cuarto)
export const SPOTS = {
  shoe: { y: -RAIL_Y + CABINET.bottom, z: CABINET.z },
  hat: { y: -RAIL_Y + CABINET.middle, z: CABINET.z },
  neck: { y: -RAIL_Y + CABINET.top + 0.012, z: MANNEQUIN_Z }, // base del maniquí (el collar se acomoda con NECK)
  top: { y: -RAIL_Y + CABINET.top, z: 0.02 },
  belt: { y: -0.05, z: 0.03 }, // cuelgan de los ganchitos del tubo
};

// Collar en el maniquí (m, desde su base; el busto es plano y su frente está en z = 0.047): pegado al frente, apenas
// ladeado hacia el cuello; la parte de arriba rodea la base del cuello (top) y el dije cae sobre el pecho.
// width: ancho del collar (más que el cuello, que mide ~8 cm).
export const NECK = { top: 0.238, back: 0.05, front: 0.058, width: 0.11, perimeter: 0.5, center: 0.08 };

// Niveles de la vista cercana, de arriba a abajo. En la pared de accesorios: cintos (en la barra), maniquíes con lo que
// va sobre el mueble, y el mueble de madera. En las demás paredes solo hay prendas colgadas.
export const LEVELS = ['hang', 'top', 'floor'];
export const levelOf = (row) => (row === 'hang' || row === 'belt' ? 'hang' : row === 'neck' || row === 'top' ? 'top' : 'floor');

// Fila de un tipo de prenda: 'hang' (colgada con física) o un lugar del mueble de accesorios (spot del tipo)
export const rowOf = (cutDef) => cutDef?.spot ?? 'hang';
// Cubo / lugar de la barra que ocupa el lugar n de una fila (los cintos van de 4 en 4 por cubo)
export const cellOf = (row, n) => (row === 'belt' ? Math.floor(n / BELTS_PER_HOOK) : n);
export const rowX = (row, n) => (row === 'belt'
  ? slotX(cellOf(row, n)) + ((n % BELTS_PER_HOOK) - (BELTS_PER_HOOK - 1) / 2) * BELT_GAP
  : slotX(n));
// lugar de la fila más cercano a una x de la barra (cap: cubos que tiene esa barra)
export function rowAt(row, x, cap = PER_RAIL) {
  const cell = slotAt(x, cap);
  if (row !== 'belt') return cell;
  const k = THREE.MathUtils.clamp(Math.round((x - slotX(cell)) / BELT_GAP + (BELTS_PER_HOOK - 1) / 2), 0, BELTS_PER_HOOK - 1);
  return cell * BELTS_PER_HOOK + k;
}

// Cada prenda guarda su lugar fijo `slot = { rail, n }` (el usuario la puede arrastrar a otro).
// Cada fila (colgadas, y cada lugar del mueble) tiene sus propios lugares en cada barra. rowOfItem: item -> fila.
// level: nivel de la vista cercana donde se ve (ver LEVELS).
export function placeItems(items, rowOfItem) {
  return items.map((item) => {
    const row = rowOfItem(item);
    return { rail: item.slot.rail, x: rowX(row, item.slot.n), n: item.slot.n, row, level: levelOf(row) };
  });
}

// Primer lugar libre en la pared de su categoría (`wall` del tipo de prenda), en su fila (colgada / piso).
// Con la fila llena toma el siguiente lugar y la barra (y el mueble) se alarga (ver fitRoom).
export function freeSlot(items, cutDef, rowOfItem) {
  const rail = cutDef.wall, row = rowOf(cutDef);
  const taken = new Set(items.filter((i) => i.slot.rail === rail && rowOfItem(i) === row).map((i) => i.slot.n));
  let n = 0;
  while (taken.has(n)) n++;
  return { rail, n };
}

export function railRange(placed, rail, level = 'hang') {
  const xs = placed.filter((p) => p.rail === rail && p.level === level).map((p) => p.x);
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
