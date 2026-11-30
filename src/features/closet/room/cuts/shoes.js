import * as THREE from 'three';
import { beltRig, necklaceRig } from './rope';

export const label = 'Tenis / zapatos';
export const wall = 2; // pared 3 del closet
export const floor = true; // estático (sin física), en el mueble
export const spot = 'shoe'; // fila de abajo del mueble de accesorios
export const size = 0.3; // m: lado más largo del modelo

// Accesorio estático (sin física): tenis, gorras, joyería, cintos... size: m del lado más largo.
// Apoyado: el lado largo queda a lo ancho (de perfil hacia la cámara), con la base en y = 0.
// hang (cintos): el lado largo queda vertical, de frente (lo ancho hacia la cámara), y la parte de arriba en y = 0.
// single (gorras): si el archivo trae varias piezas separadas (p. ej. dos gorras), se queda solo con la principal.
// drape (collares, ver layout.NECK): parado, de frente y ladeado para que rodee el cuello del maniquí; el origen queda
// en la base del maniquí.
export function buildShoe(scene, { size: LENGTH = 0.3, hang = false, single = false, drape = null } = {}) {
  scene.updateMatrixWorld(true);
  const meshes = [];
  scene.traverse((o) => {
    if (!o.isMesh) return;
    const geo = o.geometry.clone();
    geo.applyMatrix4(o.matrixWorld);
    if (!geo.attributes.normal) geo.computeVertexNormals();
    const mat = Array.isArray(o.material) ? o.material.map(solid) : solid(o.material);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = o.name;
    meshes.push(mesh);
  });

  if (single && meshes.length > 1) keepMainPiece(meshes);

  const box = new THREE.Box3();
  const measure = () => {
    box.makeEmpty();
    meshes.forEach((m) => { m.geometry.computeBoundingBox(); box.union(m.geometry.boundingBox); });
    return box.getSize(new THREE.Vector3());
  };
  let size = measure();
  const turn = (rot) => { meshes.forEach((m) => m.geometry.applyMatrix4(rot)); size = measure(); };
  if (hang) {
    // lado largo vertical
    if (size.x >= size.y && size.x >= size.z) turn(new THREE.Matrix4().makeRotationZ(Math.PI / 2));
    else if (size.z >= size.y) turn(new THREE.Matrix4().makeRotationX(Math.PI / 2));
  } else if (drape && size.y < Math.min(size.x, size.z)) turn(new THREE.Matrix4().makeRotationX(-Math.PI / 2)); // acostado: se para
  // lado ancho a lo ancho (de frente a la cámara); en lo apoyado, el lado largo
  if (size.z > size.x) turn(new THREE.Matrix4().makeRotationY(Math.PI / 2));
  if (drape) {
    // con física de cadena si el modelo es una cadena cerrada; si no, rígido sobre el pecho
    const rig = necklaceRig(meshes, drape);
    if (rig) return finish(meshes, rig);
    fitDrape(meshes, box, drape);
    return finish(meshes);
  }
  const c = box.getCenter(new THREE.Vector3());
  const s = LENGTH / (hang ? size.y : Math.max(size.x, size.z) || 1);
  const mx = new THREE.Matrix4().makeScale(s, s, s)
    .multiply(new THREE.Matrix4().makeTranslation(-c.x, hang ? -box.max.y : -box.min.y, -c.z));
  meshes.forEach((m) => m.geometry.applyMatrix4(mx));

  return finish(meshes, hang ? beltRig(meshes, LENGTH) : null); // lo que cuelga se mece como cuerda
}

// Escala el collar al ancho del maniquí y lo ladea hacia atrás desde el dije: arriba queda detrás del cuello y el dije
// al frente del pecho.
function fitDrape(meshes, box, { top, back, front, width }) {
  const size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
  const s = width / (size.x || 1), h = size.y * s;
  const tilt = Math.asin(Math.min(1, (front - back) / h));
  const mx = new THREE.Matrix4()
    .makeTranslation(0, top - h * Math.cos(tilt), front) // el dije, al frente; lo de arriba llega a `top`, detrás
    .multiply(new THREE.Matrix4().makeRotationX(-tilt))
    .multiply(new THREE.Matrix4().makeScale(s, s, s))
    .multiply(new THREE.Matrix4().makeTranslation(-c.x, -box.min.y, -c.z));
  meshes.forEach((m) => m.geometry.applyMatrix4(mx));
}

// Agrupa las piezas que se tocan y deja solo el grupo de la pieza más grande (desecha las demás).
function keepMainPiece(meshes) {
  const boxes = meshes.map((m) => { m.geometry.computeBoundingBox(); return m.geometry.boundingBox.clone(); });
  const vol = (b) => { const v = b.getSize(new THREE.Vector3()); return v.x * v.y * v.z; };
  let main = 0;
  boxes.forEach((b, i) => { if (vol(b) > vol(boxes[main])) main = i; });
  const keep = new Set([main]);
  const area = boxes[main].clone();
  for (let grew = true; grew;) {
    grew = false;
    boxes.forEach((b, i) => {
      if (!keep.has(i) && b.intersectsBox(area)) { keep.add(i); area.union(b); grew = true; }
    });
  }
  for (let i = meshes.length - 1; i >= 0; i--) {
    if (keep.has(i)) continue;
    meshes[i].geometry.dispose();
    meshes.splice(i, 1);
  }
}

// Copia del material. Si el archivo lo marca transparente sin serlo (p. ej. el cinto), se vuelve sólido con recorte:
// lo transparente no se ve a través del vidrio esmerilado de la vista detalle, y el accesorio desaparecía mientras
// ese vidrio se desvanecía (~1 s al regresarlo a su lugar).
function solid(m) {
  const c = m.clone();
  if (c.transparent && c.opacity >= 1) {
    c.transparent = false;
    c.depthWrite = true;
    c.alphaTest = c.map || c.alphaMap ? 0.5 : 0;
  }
  return c;
}

function finish(meshes, rig = null) {
  const root = new THREE.Group();
  meshes.forEach((m) => root.add(m));

  return {
    root,
    rig,
    dispose() {
      meshes.forEach((m) => {
        m.geometry.dispose();
        (Array.isArray(m.material) ? m.material : [m.material]).forEach((x) => x.dispose());
      });
    },
  };
}
