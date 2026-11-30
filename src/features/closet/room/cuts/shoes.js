import * as THREE from 'three';

export const label = 'Tenis / zapatos';
export const wall = 2; // pared 3 del closet
export const floor = true; // estático (sin física), en el mueble
export const spot = 'shoe'; // fila de abajo del mueble de accesorios
export const size = 0.3; // m: lado más largo del modelo

// Accesorio estático (sin física): tenis, gorras, joyería, cintos... size: m del lado más largo.
// Apoyado: el lado largo queda a lo ancho (de perfil hacia la cámara), con la base en y = 0.
// hang (cintos): el lado largo queda vertical y la parte de arriba en y = 0 (cuelga de un ganchito).
export function buildShoe(scene, { size: LENGTH = 0.3, hang = false } = {}) {
  scene.updateMatrixWorld(true);
  const meshes = [];
  scene.traverse((o) => {
    if (!o.isMesh) return;
    const geo = o.geometry.clone();
    geo.applyMatrix4(o.matrixWorld);
    if (!geo.attributes.normal) geo.computeVertexNormals();
    const mat = Array.isArray(o.material) ? o.material.map((m) => m.clone()) : o.material.clone();
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = o.name;
    meshes.push(mesh);
  });

  const box = new THREE.Box3();
  const measure = () => {
    box.makeEmpty();
    meshes.forEach((m) => { m.geometry.computeBoundingBox(); box.union(m.geometry.boundingBox); });
    return box.getSize(new THREE.Vector3());
  };
  let size = measure();
  let rot = new THREE.Matrix4();
  if (hang) {
    // lado largo vertical
    if (size.x >= size.y && size.x >= size.z) rot = new THREE.Matrix4().makeRotationZ(Math.PI / 2);
    else if (size.z >= size.y) rot = new THREE.Matrix4().makeRotationX(Math.PI / 2);
  } else if (size.z > size.x) rot = new THREE.Matrix4().makeRotationY(Math.PI / 2); // lado largo a lo ancho
  meshes.forEach((m) => m.geometry.applyMatrix4(rot));
  size = measure();
  const c = box.getCenter(new THREE.Vector3());
  const s = LENGTH / (hang ? size.y : Math.max(size.x, size.z) || 1);
  const mx = new THREE.Matrix4().makeScale(s, s, s)
    .multiply(new THREE.Matrix4().makeTranslation(-c.x, hang ? -box.max.y : -box.min.y, -c.z));
  meshes.forEach((m) => m.geometry.applyMatrix4(mx));

  const root = new THREE.Group();
  meshes.forEach((m) => root.add(m));

  return {
    root,
    dispose() {
      meshes.forEach((m) => {
        m.geometry.dispose();
        (Array.isArray(m.material) ? m.material : [m.material]).forEach((x) => x.dispose());
      });
    },
  };
}
