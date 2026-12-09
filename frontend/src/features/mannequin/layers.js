// Prioridad_por_capas: when two garments overlap, the one with the lower
// priority is hidden (masked, never cut) where a higher one covers it.
// Everything runs in the browser, once per change of worn garments.
import { BufferAttribute, Ray, Vector3 } from 'three';
import { MeshBVH } from 'three-mesh-bvh';

// A garment type missing from this table takes no part.
export const LAYER_PRIORITY = {
  shoes: -1,
  pants: 0,
  shorts: 0,
  skirt: 0.5, // over pants or leggings, under a top worn over its waistband
  tshirt: 1,
  tank: 1,
  longsleeve: 1,
  jacket: 2,
  blazer: 2,
};

// Garments that can be worn open: what lies under them shows through the opening,
// so the whole body above their hem is not taken as covered.
const OPEN_TYPES = new Set(['jacket', 'blazer']);

const HIDDEN = 'layerHidden';
const SAME_SPOT = 0.004; // metres: closer than this to a higher layer is hidden
const REACH = 0.04; // farther than this the garments do not touch
const POKE_OUT = 0.04; // sticking out of the higher layer by less than this is a poke-through

export function priorityOf(type) {
  return LAYER_PRIORITY[type];
}

function meshesOf(scene) {
  const meshes = [];
  scene.updateMatrixWorld(true);
  scene.traverse((object) => {
    if (object.isMesh && object.geometry?.attributes?.position) meshes.push(object);
  });
  return meshes;
}

function worldGeometry(mesh) {
  const geometry = mesh.geometry.clone();
  geometry.applyMatrix4(mesh.matrixWorld);
  return geometry;
}

// What a higher layer offers to the ones below: its surface, in world space.
export function surfaceOf(scene, open = false) {
  return meshesOf(scene)
    .filter((mesh) => mesh.geometry.index)
    .map((mesh) => {
      const geometry = worldGeometry(mesh);
      geometry.computeBoundingBox();
      return { bvh: new MeshBVH(geometry), centre: geometry.boundingBox.getCenter(new Vector3()), open };
    });
}

const ROOM = 0.25; // a loose garment can hang this far from the one below
const MARGIN = 0.06; // metres of the lower garment kept above the edge of the higher one
const OPEN_MARGIN = 0.05; // metres of the lower garment kept beside the opening of an open one

const side = { value: 2 }; // three.DoubleSide
const ray = new Ray();
const hit = { point: new Vector3(), distance: 0, faceIndex: 0 };
const a = new Vector3(), b = new Vector3(), c = new Vector3(), normal = new Vector3(), away = new Vector3();

// Is `point` under a higher layer (1), or poking out through it (2)? 0: neither.
function covers(point, surfaces) {
  for (const { bvh, centre } of surfaces) {
    away.set(point.x - centre.x, 0, point.z - centre.z);
    if (away.lengthSq() > 1e-8) {
      // Under it: the layer is further out along the line from the body's axis.
      ray.origin.copy(point);
      ray.direction.copy(away).normalize();
      if (bvh.raycastFirst(ray, side.value, 0, ROOM)) return 1;
    }
    const near = bvh.closestPointToPoint(point, hit, 0, REACH);
    if (!near) continue;
    if (near.distance < SAME_SPOT) return 2;
    const { index } = bvh.geometry;
    const where = bvh.geometry.attributes.position;
    const face = near.faceIndex * 3;
    a.fromBufferAttribute(where, index.getX(face));
    b.fromBufferAttribute(where, index.getX(face + 1));
    c.fromBufferAttribute(where, index.getX(face + 2));
    normal.subVectors(b, a).cross(c.sub(a)).normalize();
    // Face winding is not reliable: outwards is away from the garment's axis.
    away.set(near.point.x - centre.x, 0, near.point.z - centre.z);
    if (normal.dot(away) < 0) normal.negate();
    const along = normal.dot(away.subVectors(point, near.point));
    // Through the sheet; below a hem the offset runs along it and stays visible.
    if (along < POKE_OUT && Math.abs(along) >= 0.8 * near.distance) return along > 0 ? 2 : 1;
  }
  return 0;
}

// The lowest edge of a higher layer all around the body: its lowest vertex in
// each slice of the turn, among those within the width of the garment below
// (so sleeves and the like do not count).
const SLICES = 72;
const hemCache = new WeakMap();

function sliceOf(x, z, centre) {
  const turn = Math.atan2(z - centre.z, x - centre.x) / (2 * Math.PI) + 0.5;
  return Math.min(SLICES - 1, Math.floor(turn * SLICES));
}

function hemsOf(surface, xRange) {
  const key = xRange.map((value) => value.toFixed(3)).join();
  if (!hemCache.has(surface)) hemCache.set(surface, new Map());
  if (hemCache.get(surface).has(key)) return hemCache.get(surface).get(key);
  const { bvh, centre } = surface;
  const where = bvh.geometry.attributes.position;
  const hems = new Float32Array(SLICES).fill(Infinity);
  for (let i = 0; i < where.count; i += 1) {
    const x = where.getX(i);
    if (x < xRange[0] || x > xRange[1]) continue;
    const slice = sliceOf(x, where.getZ(i), centre);
    hems[slice] = Math.min(hems[slice], where.getY(i));
  }
  // A slice with no vertex takes the nearest one that has.
  const filled = [...hems.keys()].filter((i) => Number.isFinite(hems[i]));
  const out = hems.map((value, i) => {
    if (Number.isFinite(value) || !filled.length) return value;
    const gap = (k) => Math.min((k - i + SLICES) % SLICES, (i - k + SLICES) % SLICES);
    return hems[filled.reduce((best, k) => (gap(k) < gap(best) ? k : best))];
  });
  hemCache.get(surface).set(key, out);
  return out;
}

// Per vertex of `positions` (world space): 1 where a higher layer covers it, and
// everything above the edge of the higher layer. Not the band of MARGIN just
// above that edge: there the lower garment stays, tucked under the other, so
// the cut is never seen.
export function coveredVertices(positions, surfaces) {
  const covered = new Float32Array(positions.count);
  const point = new Vector3(), lower = new Vector3();
  let low = Infinity, high = -Infinity;
  for (let i = 0; i < positions.count; i += 1) {
    low = Math.min(low, positions.getX(i));
    high = Math.max(high, positions.getX(i));
  }
  const xRange = [low - 0.03, high + 0.03];
  const open = surfaces.some((surface) => surface.open);
  for (let i = 0; i < positions.count; i += 1) {
    point.fromBufferAttribute(positions, i);
    const above = surfaces.some((surface) => {
      if (surface.open) return false;
      const hem = hemsOf(surface, xRange)[sliceOf(point.x, point.z, surface.centre)];
      return point.y > hem + MARGIN;
    });
    if (above) {
      covered[i] = 1;
      continue;
    }
    const how = covers(point, surfaces);
    if (!how) continue;
    lower.copy(point);
    lower.y -= MARGIN;
    if (!covers(lower, surfaces)) continue;
    // Beside the opening of an open garment, keep a band of the one below too:
    // hidden only if still covered a little to each side (what pokes out, always).
    if (open && how === 1) {
      lower.copy(point);
      lower.x -= OPEN_MARGIN;
      if (!covers(lower, surfaces)) continue;
      lower.x += 2 * OPEN_MARGIN;
      if (!covers(lower, surfaces)) continue;
    }
    covered[i] = 1;
  }
  return covered;
}

// The front opening of an open garment: where, looking at the body from the front, nothing of the
// garment is in the way (between its two front edges), from its hem up to its top. Under it, a
// garment of priority 1 shows only there: everything else of it is hidden, so it cannot poke out
// anywhere. The test is made point by point with a ray towards the front, not from the extremes
// of slices of the jacket (a collar, a zip or a pocket in a slice used to cut the gap wrongly:
// the top showed in stripes, or not at all on the chest).
const OPENING_OVERLAP = 0.015; // metres kept under each front edge: no skin shows at the seam
const FRONT_REACH = 0.5; // metres: how far in front of the body a ray looks for the garment

function openingOf(surfaces) {
  const points = [];
  for (const { bvh } of surfaces) {
    const where = bvh.geometry.attributes.position;
    for (let i = 0; i < where.count; i += 1) points.push([where.getX(i), where.getY(i), where.getZ(i)]);
  }
  if (!points.length) return null;
  const ys = points.map((p) => p[1]);
  const low = Math.min(...ys), high = Math.max(...ys);
  const xs = points.map((p) => p[0]), zs = points.map((p) => p[2]);
  const middle = (Math.min(...xs) + Math.max(...xs)) / 2;
  const depth = (Math.min(...zs) + Math.max(...zs)) / 2;
  // The hem beside the opening: below it the top would hang out of the jacket.
  const near = points.filter(([x, , z]) => z > depth && Math.abs(x - middle) < 0.1).map((p) => p[1]);
  const hem = near.length ? Math.min(...near) : low;
  return { low, high, depth, hem, surfaces };
}

function blockedInFront(point, dx, surfaces) {
  ray.origin.set(point.x + dx, point.y, point.z);
  ray.direction.set(0, 0, 1);
  return surfaces.some(({ bvh }) => bvh.raycastFirst(ray, side.value, 0, FRONT_REACH));
}

function inOpening(point, opening) {
  const { low, high, depth, hem, surfaces } = opening;
  if (point.z <= depth || point.y < Math.max(low, hem) || point.y > high) return false;
  // Clear to the front, or within the overlap of a front edge (the jacket edge then lies over it).
  return ![0, -OPENING_OVERLAP, OPENING_OVERLAP].every((dx) => blockedInFront(point, dx, surfaces));
}

function openingOnly(positions, opening) {
  const covered = new Float32Array(positions.count);
  const point = new Vector3();
  for (let i = 0; i < positions.count; i += 1) {
    point.fromBufferAttribute(positions, i);
    covered[i] = inOpening(point, opening) ? 0 : 1;
  }
  return covered;
}

function maskedMaterial(material) {
  if (material.userData.layerMasked) return material;
  const own = material.clone();
  own.userData.layerMasked = true;
  own.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float layerHidden;\nvarying float vLayerHidden;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvLayerHidden = layerHidden;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vLayerHidden;')
      .replace('void main() {', 'void main() {\n  if (vLayerHidden > 0.5) discard;');
  };
  own.customProgramCacheKey = () => 'layer-masked';
  return own;
}

function setMask(mesh, covered) {
  mesh.geometry.setAttribute(HIDDEN, new BufferAttribute(covered, 1));
  if (!mesh.userData.layerOriginal) mesh.userData.layerOriginal = mesh.material;
  const original = mesh.userData.layerOriginal;
  mesh.material = Array.isArray(original) ? original.map(maskedMaterial) : maskedMaterial(original);
}

function clearMask(mesh) {
  if (mesh.geometry.getAttribute(HIDDEN)) mesh.geometry.deleteAttribute(HIDDEN);
  if (mesh.userData.layerOriginal) {
    mesh.material = mesh.userData.layerOriginal;
    delete mesh.userData.layerOriginal;
  }
}

// entries: [{ type, scene }]. Hides, in each garment, what a garment of higher
// priority covers. Returns { id-less stats } as { type: hiddenVertices } for tests.
export function applyLayers(entries) {
  const stats = {};
  const surfaces = new Map();
  const surface = (entry) => {
    if (!surfaces.has(entry)) surfaces.set(entry, surfaceOf(entry.scene, OPEN_TYPES.has(entry.type)));
    return surfaces.get(entry);
  };
  for (const entry of entries) {
    for (const mesh of meshesOf(entry.scene)) clearMask(mesh);
  }
  for (const entry of entries) {
    const mine = priorityOf(entry.type);
    if (mine === undefined) continue;
    const above = entries.filter((other) => other !== entry && priorityOf(other.type) > mine);
    if (!above.length) continue;
    const covering = above.flatMap(surface);
    // Under an open garment, a top (priority 1) is only seen through its opening.
    const jacket = mine === 1 && above.find((other) => OPEN_TYPES.has(other.type));
    const opening = jacket ? openingOf(surface(jacket)) : null;
    for (const mesh of meshesOf(entry.scene)) {
      const positions = mesh.geometry.attributes.position.clone();
      positions.applyMatrix4(mesh.matrixWorld);
      const covered = opening ? openingOnly(positions, opening) : coveredVertices(positions, covering);
      setMask(mesh, covered);
      stats[entry.type] = (stats[entry.type] || 0) + covered.reduce((sum, value) => sum + value, 0);
    }
  }
  return stats;
}

// The body under the shoes. The shoe is the lowest layer above the body, but it is not tested
// for contact like the garments: wherever a shoe stands, the body below the top of that shoe is
// not drawn at all (whether or not the two meshes touch), so no foot can poke through. Above
// the top of the shoe the leg is left alone: it comes out of the collar.
const FOOT_CELL = 0.01; // metres: size of the cells of the footprint map
const FOOT_REACH = 0.01; // metres: the shoe hides the foot this far beyond its own edge too
const FOOT_SOLE_REACH = 0.06; // metres: around the shoe, the body at the level of the sole is not drawn either
const FOOT_SOLE_HEIGHT = 0.05; // metres above the bottom of the shoe that count as the level of the sole
const FOOT_ABOVE = -0.025; // metres from the top of the shoe where the hidden body ends (negative: below it, so the leg dips into the collar and no gap shows)

export function hideBodyUnderShoes(bodyScene, shoeScenes) {
  const bodyMeshes = meshesOf(bodyScene);
  for (const mesh of bodyMeshes) clearMask(mesh);
  if (!shoeScenes.length) return 0;

  // Sizes in metres: the avatar group is drawn scaled.
  const scale = new Vector3().setFromMatrixScale(bodyScene.matrixWorld).x || 1;
  const cell = FOOT_CELL * scale;
  const reach = Math.max(1, Math.round(FOOT_REACH / FOOT_CELL));
  const key = (i, j) => `${i},${j}`;

  const tops = new Map();
  let bottom = Infinity;
  const point = new Vector3(), p0 = new Vector3(), p1 = new Vector3(), p2 = new Vector3();
  for (const shoes of shoeScenes) {
    for (const mesh of meshesOf(shoes)) {
      const where = mesh.geometry.attributes.position;
      const index = mesh.geometry.index;
      const corner = (n) => (index ? index.getX(n) : n);
      const mark = (p) => {
        const k = key(Math.floor(p.x / cell), Math.floor(p.z / cell));
        if (!(tops.get(k) >= p.y)) tops.set(k, p.y);
        if (p.y < bottom) bottom = p.y;
      };
      // The whole surface counts, not only the vertices: a big flat face has none in the middle.
      const triangles = (index ? index.count : where.count) / 3;
      for (let t = 0; t < triangles; t += 1) {
        p0.fromBufferAttribute(where, corner(3 * t)).applyMatrix4(mesh.matrixWorld);
        p1.fromBufferAttribute(where, corner(3 * t + 1)).applyMatrix4(mesh.matrixWorld);
        p2.fromBufferAttribute(where, corner(3 * t + 2)).applyMatrix4(mesh.matrixWorld);
        const longest = Math.max(p0.distanceTo(p1), p1.distanceTo(p2), p2.distanceTo(p0));
        const steps = Math.min(60, Math.max(1, Math.ceil(longest / (cell * 0.5))));
        for (let i = 0; i <= steps; i += 1) {
          for (let j = 0; j <= steps - i; j += 1) {
            const u = i / steps, w = j / steps;
            point.set(
              p0.x + (p1.x - p0.x) * u + (p2.x - p0.x) * w,
              p0.y + (p1.y - p0.y) * u + (p2.y - p0.y) * w,
              p0.z + (p1.z - p0.z) * u + (p2.z - p0.z) * w,
            );
            mark(point);
          }
        }
      }
    }
  }
  // Each cell also takes the top of the cells around it (the shoe covers a little beyond itself).
  const wide = new Map(tops);
  for (const [k, top] of tops) {
    const [i, j] = k.split(',').map(Number);
    for (let di = -reach; di <= reach; di += 1) {
      for (let dj = -reach; dj <= reach; dj += 1) {
        const other = key(i + di, j + dj);
        if (!(wide.get(other) >= top)) wide.set(other, top);
      }
    }
  }

  // Around the shoe, farther out than the foot should go: whatever is at the level of the sole
  // (toes or heel sticking out of the shoe) is not drawn either.
  const soleReach = Math.round(FOOT_SOLE_REACH / FOOT_CELL);
  const near = new Set();
  for (const k of tops.keys()) {
    const [i, j] = k.split(',').map(Number);
    for (let di = -soleReach; di <= soleReach; di += 1) {
      for (let dj = -soleReach; dj <= soleReach; dj += 1) near.add(key(i + di, j + dj));
    }
  }
  const soleTop = bottom + FOOT_SOLE_HEIGHT * scale;

  let hidden = 0;
  for (const mesh of bodyMeshes) {
    const positions = mesh.geometry.attributes.position;
    const covered = new Float32Array(positions.count);
    for (let v = 0; v < positions.count; v += 1) {
      point.fromBufferAttribute(positions, v).applyMatrix4(mesh.matrixWorld);
      const cellKey = key(Math.floor(point.x / cell), Math.floor(point.z / cell));
      const top = wide.get(cellKey);
      if ((top !== undefined && point.y < top + FOOT_ABOVE * scale) || (near.has(cellKey) && point.y < soleTop)) {
        covered[v] = 1;
        hidden += 1;
      }
    }
    setMask(mesh, covered);
  }
  return hidden;
}
