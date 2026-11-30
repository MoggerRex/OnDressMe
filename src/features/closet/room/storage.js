// Prendas guardadas en este navegador, para que sigan ahí al recargar la página.
// - Los datos (nombre, tipo, lugar...) van en localStorage: son pocos y se reescriben con cada cambio.
// - Los archivos 3D van en IndexedDB: pesan megas (localStorage solo aguanta ~5 MB en total) y se escriben una vez.

const META_KEY = 'ondressme.closet.items';
const DB = 'ondressme-closet', STORE = 'files';

let dbp = null;
function db() {
  dbp ??= new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  return dbp;
}

async function run(mode, fn) {
  const d = await db();
  return new Promise((resolve, reject) => {
    const tx = d.transaction(STORE, mode);
    const req = fn(tx.objectStore(STORE));
    tx.oncomplete = () => resolve(req?.result);
    tx.onerror = () => reject(tx.error);
  });
}

export const saveFile = (id, blob) => run('readwrite', (s) => s.put(blob, id));
export const deleteFile = (id) => run('readwrite', (s) => s.delete(id));

// Datos de las prendas, sin `url` (es del archivo cargado en esta sesión; se vuelve a crear al cargar).
export function saveMeta(items) {
  localStorage.setItem(META_KEY, JSON.stringify(items.map(({ url, ...rest }) => rest))); // eslint-disable-line no-unused-vars
}

// Prendas guardadas, con un `url` nuevo para su archivo. Las que perdieron su archivo se omiten.
export async function loadItems() {
  let meta;
  try { meta = JSON.parse(localStorage.getItem(META_KEY) || '[]'); } catch { return []; }
  const out = [];
  for (const m of meta) {
    const blob = await run('readonly', (s) => s.get(m.id)).catch(() => null);
    if (blob) out.push({ ...m, url: URL.createObjectURL(blob) });
  }
  return out;
}

// Body (maniquí de SAM 3D Body) que se ve parado en el cuarto en la vista lejana. Se guarda junto a los archivos de las
// prendas, con su propia clave.
const BODY_KEY = 'body';
export const saveBody = (blob) => run('readwrite', (s) => s.put(blob, BODY_KEY));
export async function loadBody() {
  const blob = await run('readonly', (s) => s.get(BODY_KEY)).catch(() => null);
  return blob ? URL.createObjectURL(blob) : null;
}
