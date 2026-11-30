import { useEffect, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { CUTS } from './cuts';
import { buildShoe } from './cuts/shoes';

// Miniaturas de las prendas (para los contenedores del outfit): cada modelo se dibuja una sola vez en una imagen
// pequeña, con un solo lienzo 3D compartido; así no hace falta un lienzo 3D vivo por contenedor.
const SIZE = 256;
const cache = new Map(); // url del modelo -> Promise<dataURL>
let gl = null;

const draco = new DRACOLoader().setDecoderPath('https://www.gstatic.com/draco/versioned/decoders/1.5.5/'); // el mismo que usa drei
const gltf = new GLTFLoader().setDRACOLoader(draco).setMeshoptDecoder(MeshoptDecoder);

async function load(item) {
  if (item.ext === 'obj') {
    const obj = await new OBJLoader().loadAsync(item.url);
    obj.traverse((o) => { if (o.isMesh) o.material = new THREE.MeshStandardMaterial({ color: '#8fa3c7', roughness: 0.8 }); });
    return obj;
  }
  return (await gltf.loadAsync(item.url)).scene;
}

async function make(item) {
  const raw = await load(item);
  let model = raw;
  // accesorios: igual que en el mueble (una sola gorra si el archivo trae varias, el cinto colgado)
  const spot = CUTS[item.cut]?.spot;
  if (spot && spot !== 'neck') model = buildShoe(raw, { size: 1, hang: spot === 'belt', single: spot === 'hat' }).root;
  gl ??= new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  gl.setSize(SIZE, SIZE, false);
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight('#ffffff', '#55505a', 2.2));
  const sun = new THREE.DirectionalLight('#ffffff', 2);
  sun.position.set(2, 3, 4);
  scene.add(sun, model);
  // de frente y un poco de lado y desde arriba (se ve el volumen), con el modelo llenando la imagen
  const box = new THREE.Box3().setFromObject(model), c = box.getCenter(new THREE.Vector3());
  const r = box.getSize(new THREE.Vector3()).length() / 2 || 1;
  const cam = new THREE.PerspectiveCamera(30, 1, r / 100, r * 100);
  cam.position.copy(c).addScaledVector(new THREE.Vector3(0.45, 0.3, 1).normalize(), (r / Math.sin(THREE.MathUtils.degToRad(15))) * 0.95);
  cam.lookAt(c);
  gl.setClearColor(0x000000, 0);
  gl.render(scene, cam);
  const url = gl.domElement.toDataURL('image/png');
  disposeTree(model);
  if (model !== raw) disposeTree(raw);
  return url;
}

function disposeTree(root) {
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.geometry.dispose();
    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => { m.map?.dispose(); m.dispose(); });
  });
}

export function thumbnail(item) {
  if (!cache.has(item.url)) cache.set(item.url, make(item).catch(() => null));
  return cache.get(item.url);
}

// Miniatura de una prenda (null mientras se dibuja). Úsese con key={item.id} para que cambie de prenda limpia.
export function useThumb(item) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    let live = true;
    thumbnail(item).then((s) => { if (live) setSrc(s); });
    return () => { live = false; };
  }, [item]);
  return src;
}
