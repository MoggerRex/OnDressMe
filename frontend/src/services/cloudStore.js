// API de datos (base de datos/api): la cuenta, su maniquí 3D y su clóset viven en la base de datos.
// El dispositivo (deviceStore) guarda una copia para abrir sin esperar; esta API es la fuente de verdad.
const DATA_API_URL = import.meta.env.VITE_DATA_API_URL || '/data';

export async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${DATA_API_URL}${path}`, { credentials: 'include', ...options });
  } catch {
    const error = new Error('Could not reach the OnDressMe database. Check that the data API is running.');
    error.network = true;
    throw error;
  }
  if (!response.ok) {
    let detail = `The request failed (HTTP ${response.status}).`;
    try {
      const payload = await response.json();
      if (typeof payload.detail === 'string') detail = payload.detail;
    } catch {
      // sin JSON: se queda el estado HTTP
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return response;
}

const json = (body) => ({ headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

function form(fields) {
  const data = new FormData();
  Object.entries(fields).forEach(([key, value]) => {
    if (value !== undefined && value !== null) data.append(key, value);
  });
  return data;
}

function asDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

// ---------- Cuenta ----------
export const registerRequest = async (body) => (await request('/auth/register', { method: 'POST', ...json(body) })).json();
export const loginRequest = async (body) => (await request('/auth/login', { method: 'POST', ...json(body) })).json();
export const logoutRequest = () => request('/auth/logout', { method: 'POST' });
export const meRequest = async () => (await request('/auth/me')).json();
export const updateMeRequest = async (body) => (await request('/auth/me', { method: 'PATCH', ...json(body) })).json();

// ---------- Perfil: foto, banner y colorimetría ----------
export const getProfileExtras = async () => (await request('/profile')).json();
export const profileImageUrl = (kind, version) => (version ? `${DATA_API_URL}/profile/${kind}?v=${version}` : null);
export const uploadProfileImage = (kind, file) => request(`/profile/${kind}`, { method: 'PUT', body: form({ image: file }) });
export const deleteProfileBanner = () => request('/profile/banner', { method: 'DELETE' });
export const saveCloudBannerColor = (color) => request('/profile/banner-color', { method: 'PUT', ...json({ color }) });
export const saveCloudColorimetry = (saved) => request('/profile/colorimetry', { method: 'PUT', ...json(saved) });

// ---------- Maniquí ----------
// { id, baseKey, shape, source, version } o null si la cuenta aún no tiene maniquí.
export async function getCloudAvatar() {
  try {
    return await (await request('/avatar')).json();
  } catch (error) {
    if (error.status === 404) return null;
    throw error;
  }
}

export async function downloadCloudAvatar() {
  const [glb, state] = await Promise.all([
    request('/avatar/model').then((response) => response.blob()),
    request('/avatar/state').then((response) => response.blob()),
  ]);
  return { glb, state };
}

export async function uploadCloudAvatar(avatar, bodyKey) {
  const body = form({
    model: new File([avatar.glb], 'modelo.glb', { type: 'model/gltf-binary' }),
    state: new File([avatar.state], 'cuerpo.npz', { type: 'application/octet-stream' }),
    shape: JSON.stringify(avatar.shape || {}),
    base_key: avatar.baseKey,
    body_key: bodyKey,
    source: avatar.source || '',
  });
  return (await request('/avatar', { method: 'PUT', body })).json();
}

export const deleteCloudAvatar = () => request('/avatar', { method: 'DELETE' });

// ---------- Clóset ----------
export const listCloudGarments = async () => (await request('/garments')).json();

export async function downloadCloudGarment(garment) {
  const id = encodeURIComponent(garment.id);
  const [glb, image] = await Promise.all([
    request(`/garments/${id}/model`).then((response) => response.blob()),
    garment.hasImage
      ? request(`/garments/${id}/image`).then((response) => response.blob()).then(asDataUrl)
      : Promise.resolve(null),
  ]);
  return { glb, image };
}

export async function uploadCloudGarment(record) {
  const image = record.image ? await (await fetch(record.image)).blob() : null; // data URL -> archivo
  const body = form({
    model: new File([record.glb], 'modelo.glb', { type: 'model/gltf-binary' }),
    image: image ? new File([image], 'foto.jpg', { type: image.type || 'image/jpeg' }) : null,
    garment_type: record.garmentType,
    name: record.name,
    body_key: record.bodyKey,
    detail: record.detail || '',
    category: record.category || '',
    size: record.size || '',
    fit: record.fit || 'regular',
    sam3d_id: record.garmentId,
  });
  return (await request('/garments', { method: 'POST', body })).json();
}

export const deleteCloudGarment = (id) => request(`/garments/${encodeURIComponent(id)}`, { method: 'DELETE' });

// ---------- Conexiones (amigos) ----------
// { friends, incoming, outgoing }: incoming son las solicitudes recibidas (las notificaciones).
export const getConnections = async () => (await request('/friends')).json();
// Personas por username o nombre, cada una con relation: none | sent | received | friends.
export const searchPeople = async (query) => (await request(`/friends/search?q=${encodeURIComponent(query)}`)).json();
const personPath = (personId) => `/friends/${encodeURIComponent(personId)}`;
export const requestConnection = async (personId) => (await request(personPath(personId), { method: 'POST' })).json();
export const acceptConnection = async (personId) => (await request(`${personPath(personId)}/accept`, { method: 'POST' })).json();
export const declineConnection = async (personId) => (await request(`${personPath(personId)}/decline`, { method: 'POST' })).json();
export const removeConnection = (personId) => request(personPath(personId), { method: 'DELETE' });

// ---------- Closet compartido (jam) ----------
// { jam: { id, members: [{ id, name, username, you, worn: [{ id, type }], avatarVersion }], invited } | null,
//   invites: [{ jamId, from, members }], maxMembers }. Consultarlo es también la señal de vida del miembro.
// jam.messages: [{ id, from, name, username, you, text, at }], solo los posteriores a `after`.
export const getJam = async (after = 0, signalAfter = 0) => (await request(`/jam?after=${after}&signal_after=${signalAfter}`)).json();
export const enterJam = async () => (await request('/jam', { method: 'POST' })).json();
export const joinJam = async (jamId) => (await request(`/jam/${encodeURIComponent(jamId)}/join`, { method: 'POST' })).json();
export const declineJamInvite = (jamId) => request(`/jam/${encodeURIComponent(jamId)}/decline`, { method: 'POST' });
export const leaveJam = (options = {}) => request('/jam', { method: 'DELETE', ...options });
export const sendJamMessage = (text) => request('/jam/chat', { method: 'POST', ...json({ text }) });
export const setJamMic = (on) => request('/jam/mic', { method: 'PUT', ...json({ on }) });
export const sendJamSignal = (personId, type, sdp) => request(`/jam/signal/${encodeURIComponent(personId)}`, { method: 'POST', ...json({ type, sdp }) });
export const inviteToJam = (personId) => request(`/jam/invite/${encodeURIComponent(personId)}`, { method: 'POST' });
export const setJamOutfit = (garmentIds) => request('/jam/outfit', { method: 'PUT', ...json({ garment_ids: garmentIds }) });
export const downloadJamAvatar = async (personId) => (await request(`/jam/members/${encodeURIComponent(personId)}/avatar`)).blob();
export const downloadJamGarment = async (personId, garmentId) => (
  await request(`/jam/members/${encodeURIComponent(personId)}/garments/${encodeURIComponent(garmentId)}`)
).blob();

// ---------- Outfits guardados ----------
// { id, name, garmentIds, hasImage, createdAt }: garmentIds son ids de prendas del clóset (su remoteId).
export const listCloudOutfits = async () => (await request('/outfits')).json();
export const outfitImageUrl = (id) => `${DATA_API_URL}/outfits/${encodeURIComponent(id)}/image`;

export async function createCloudOutfit(name, garmentIds, image) {
  const picture = image ? await (await fetch(image)).blob() : null; // data URL -> archivo
  const body = form({
    name,
    garment_ids: JSON.stringify(garmentIds),
    image: picture ? new File([picture], 'captura.png', { type: picture.type || 'image/png' }) : null,
  });
  return (await request('/outfits', { method: 'POST', body })).json();
}

export const renameCloudOutfit = async (id, name) => (
  await request(`/outfits/${encodeURIComponent(id)}`, { method: 'PATCH', ...json({ name }) })
).json();
export const deleteCloudOutfit = (id) => request(`/outfits/${encodeURIComponent(id)}`, { method: 'DELETE' });

// ---------- Administración de workers (solo la cuenta admin) ----------
// { mode, alive, total, central: {status, load, gpu} | null, workers: [{ id, host, port, label, status, load, ... }] }
export const listWorkers = async () => (await request('/admin/workers')).json();
export const addWorker = async (body) => (await request('/admin/workers', { method: 'POST', ...json(body) })).json();
export const removeWorker = (id) => request(`/admin/workers/${id}`, { method: 'DELETE' });
export const setWorkerActive = async (id, active) => (await request(`/admin/workers/${id}`, { method: 'PATCH', ...json({ active }) })).json();
export const checkWorkers = async () => (await request('/admin/workers/check', { method: 'POST' })).json();

// ---------- Marketplace ----------
// Publicación: { id, name, description, category, size, condition, price, currency, status, hasPhoto, mine,
//   seller: { id, name, username, phone, email } }. status: available | paused | sold.
export const listMarketplace = async (query = '') => (await request(`/marketplace?q=${encodeURIComponent(query)}`)).json();
export const listMyListings = async () => (await request('/marketplace/mine')).json();
export const publishListing = async (body) => (await request('/marketplace', { method: 'POST', ...json(body) })).json();
export const setListingStatus = async (id, status) => (
  await request(`/marketplace/${encodeURIComponent(id)}/status`, { method: 'PATCH', ...json({ status }) })
).json();
export const listingPhotoUrl = (id) => `${DATA_API_URL}/marketplace/${encodeURIComponent(id)}/photo`;
export const deleteListing = (id) => request(`/marketplace/${encodeURIComponent(id)}`, { method: 'DELETE' });

// Perfil público de una tienda: { name, bannerColor, bannerVersion, mine }
export const getStorePage = async (sellerId) => (await request(`/marketplace/stores/${encodeURIComponent(sellerId)}`)).json();
export const storeBannerUrl = (sellerId, version) => `${DATA_API_URL}/marketplace/stores/${encodeURIComponent(sellerId)}/banner?v=${version}`;
export const sellerPhotoUrl = (sellerId) => `${DATA_API_URL}/marketplace/sellers/${encodeURIComponent(sellerId)}/photo`;
