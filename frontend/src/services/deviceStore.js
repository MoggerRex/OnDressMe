// Copia en el dispositivo (IndexedDB) del maniquí 3D y su ropa, una base por cuenta: la página abre al
// instante sin esperar descargas. La fuente de verdad es la base de datos (cloudStore); el servidor 3D
// solo procesa, y tras reiniciarse se le devuelve el cuerpo desde aquí.
const LEGACY_DB = 'ondressme-device'; // antes de las cuentas reales: una sola base sin dueño
const STORES = ['avatar', 'garments'];
let dbName = LEGACY_DB;

// Cada cuenta tiene su propia copia: otra persona en el mismo navegador no ve el maniquí de nadie.
export function selectDeviceAccount(accountId) {
  dbName = accountId ? `${LEGACY_DB}-${accountId}` : LEGACY_DB;
}

function open(name = dbName) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(name, 1);
    request.onupgradeneeded = () => {
      for (const store of STORES) {
        if (!request.result.objectStoreNames.contains(store)) request.result.createObjectStore(store);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function run(store, mode, action, name = dbName) {
  const db = await open(name);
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

// { glb, state, shape, source, baseKey, synced }: the mannequin. baseKey changes only with a new photo;
// synced is the version the database has (null: not uploaded yet).
export const loadAvatar = () => run('avatar', 'readonly', (store) => store.get('current'));
export const saveAvatar = (avatar) => run('avatar', 'readwrite', (store) => store.put(avatar, 'current'));

// { garmentId, remoteId, bodyKey, garmentType, name, detail, category, size, fit, image, glb, createdAt }
// remoteId: its uuid in the database (null: not uploaded yet).
export const loadGarments = () => run('garments', 'readonly', (store) => store.getAll());
export const saveGarment = (garment) => run('garments', 'readwrite', (store) => store.put(garment, garment.garmentId));
export const deleteGarment = (garmentId) => run('garments', 'readwrite', (store) => store.delete(garmentId));

export async function deleteGarmentsOtherThan(baseKey) {
  const garments = await loadGarments();
  await Promise.all(garments
    .filter((garment) => !garment.bodyKey.startsWith(`${baseKey}|`))
    .map((garment) => deleteGarment(garment.garmentId)));
}

// El maniquí y la ropa que este navegador guardaba antes de las cuentas pasan a la cuenta que entra
// primero (luego se suben a la base de datos). Devuelve true si había algo.
export async function adoptLegacyDevice() {
  if (dbName === LEGACY_DB || !(await indexedDB.databases?.())?.some((db) => db.name === LEGACY_DB)) return false;
  const avatar = await run('avatar', 'readonly', (store) => store.get('current'), LEGACY_DB);
  const garments = await run('garments', 'readonly', (store) => store.getAll(), LEGACY_DB);
  if (avatar) await saveAvatar(avatar);
  await Promise.all(garments.map((garment) => saveGarment(garment)));
  await clearDevice(LEGACY_DB);
  return Boolean(avatar || garments.length);
}

export function clearDevice(name = dbName) {
  return new Promise((resolve, reject) => {
    const request = indexedDB.deleteDatabase(name);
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
