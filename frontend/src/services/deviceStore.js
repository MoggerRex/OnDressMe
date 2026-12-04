// Everything of the 3D mannequin lives on the device (IndexedDB): the body, its GLB and the garments
// made for it. The backend only processes; after it restarts the body is given back from here.
const DB_NAME = 'ondressme-device';
const STORES = ['avatar', 'garments'];

function open() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => {
      for (const name of STORES) {
        if (!request.result.objectStoreNames.contains(name)) request.result.createObjectStore(name);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function run(store, mode, action) {
  const db = await open();
  try {
    return await new Promise((resolve, reject) => {
      const transaction = db.transaction(store, mode);
      const request = action(transaction.objectStore(store));
      transaction.oncomplete = () => resolve(request?.result);
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error || new Error('The device storage is full.'));
    });
  } finally {
    db.close();
  }
}

// { glb, state, shape, source, baseKey }: the mannequin. baseKey changes only with a new photo.
export const loadAvatar = () => run('avatar', 'readonly', (store) => store.get('current'));
export const saveAvatar = (avatar) => run('avatar', 'readwrite', (store) => store.put(avatar, 'current'));

// { garmentId, bodyKey, garmentType, name, detail, category, image, glb, createdAt }
export const loadGarments = () => run('garments', 'readonly', (store) => store.getAll());
export const saveGarment = (garment) => run('garments', 'readwrite', (store) => store.put(garment, garment.garmentId));
export const deleteGarment = (garmentId) => run('garments', 'readwrite', (store) => store.delete(garmentId));

export async function deleteGarmentsOtherThan(baseKey) {
  const garments = await loadGarments();
  await Promise.all(garments
    .filter((garment) => !garment.bodyKey.startsWith(`${baseKey}|`))
    .map((garment) => deleteGarment(garment.garmentId)));
}

export function clearDevice() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(DB_NAME);
    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error);
    request.onblocked = () => resolve(); // borrado en cuanto se cierre la otra pestaña
  });
}

// A garment fits one body: the photo's body (baseKey) with one set of measurements.
export function bodyKeyOf(baseKey, shape) {
  const factors = Object.keys(shape || {}).sort().map((key) => `${key}:${shape[key]}`).join(',');
  return `${baseKey}|${factors}`;
}
