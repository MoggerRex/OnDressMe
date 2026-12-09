// SAM 3D server (backend-sam3d). The colorimetry API (backend/) uses VITE_API_BASE_URL.
const API_BASE_URL = import.meta.env.VITE_SAM3D_URL || '/sam3d';

async function responseError(response) {
  let detail = `La solicitud falló (HTTP ${response.status}).`;
  try {
    const payload = await response.json();
    if (typeof payload.detail === 'string') detail = payload.detail;
  } catch {
    // Keep the HTTP status when the server does not return JSON.
  }
  const error = new Error(detail);
  error.status = response.status;
  return error;
}

// The request never got an answer (no server, or the phone cut the connection while waiting):
// the server may still finish the work.
export function connectionError(message) {
  const error = new Error(message);
  error.network = true;
  return error;
}

async function requestGlb(endpoint, options) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, options);
  } catch {
    throw connectionError(
      'No se pudo conectar con FastAPI. Verifica que el backend esté ejecutándose en el puerto 8000.',
    );
  }

  if (!response.ok) {
    throw await responseError(response);
  }

  const contentType = response.headers.get('content-type') || '';
  if (!contentType.includes('model/gltf-binary')) {
    throw new Error('El backend no devolvió un archivo GLB.');
  }

  const blob = await response.blob();
  const magic = new TextDecoder().decode(await blob.slice(0, 4).arrayBuffer());
  if (magic !== 'glTF') {
    throw new Error('La respuesta no contiene un GLB válido.');
  }
  return { blob, response };
}

async function requestAvatar(endpoint, formData) {
  const { blob, response } = await requestGlb(endpoint, { method: 'POST', body: formData });
  return {
    blob,
    avatarId: response.headers.get('x-avatar-id'),
    shape: JSON.parse(response.headers.get('x-body-shape') || 'null'),
    shapeSource: response.headers.get('x-body-shape-source'),
  };
}

export async function generateAvatar(imageFile) {
  const formData = new FormData();
  formData.append('image', imageFile);
  return requestAvatar('/generate-3d', formData);
}

export async function adjustAvatar(avatarId, shape) {
  const formData = new FormData();
  formData.append('avatar_id', avatarId);
  formData.append('shape', JSON.stringify(shape));
  return requestAvatar('/adjust-avatar', formData);
}

// The predicted body behind an avatar: the device keeps it to give it back after the backend restarts.
export async function getAvatarState(avatarId) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/avatar/${encodeURIComponent(avatarId)}/state`);
  } catch {
    throw new Error('No se pudo conectar con FastAPI para guardar el maniquí.');
  }
  if (!response.ok) throw await responseError(response);
  return response.blob();
}

export async function restoreAvatar(state, shape) {
  const formData = new FormData();
  formData.append('state', state, 'avatar.npz');
  formData.append('shape', JSON.stringify(shape || {}));
  return requestAvatar('/restore-avatar', formData);
}

export async function generateGarment(meshFile, avatarId, garmentType = 'tshirt', fit = 'regular', edits = null) {
  if (!avatarId) {
    throw new Error('Genera de nuevo el maniquí para vincular la prenda.');
  }

  const formData = new FormData();
  formData.append('garment_mesh', meshFile);
  formData.append('avatar_id', avatarId);
  formData.append('garment_type', garmentType);
  formData.append('fit', fit);
  if (edits) formData.append('edits', JSON.stringify(edits));
  const { blob, response } = await requestGlb('/generate-garment', {
    method: 'POST',
    body: formData,
  });
  const garmentId = response.headers.get('x-garment-id');
  if (!garmentId) {
    throw new Error('El backend no devolvió el identificador de la prenda guardada.');
  }
  return {
    blob,
    pipelineInfo: response.headers.get('x-pipeline-info'),
    garmentId,
    cached: response.headers.get('x-garment-cached') === 'true',
  };
}

export async function inspectGarment(meshFile, avatarId, garmentType, fit) {
  const formData = new FormData();
  formData.append('garment_mesh', meshFile);
  formData.append('avatar_id', avatarId || '');
  formData.append('garment_type', garmentType);
  formData.append('fit', fit);
  let response;
  try {
    response = await fetch(`${API_BASE_URL}/garment-patterns`, { method: 'POST', body: formData });
  } catch {
    throw new Error('No se pudo conectar con FastAPI para analizar la prenda.');
  }
  if (!response.ok) throw await responseError(response);
  const data = await response.json();
  const bytes = Uint8Array.from(atob(data.pieces_glb), (char) => char.charCodeAt(0));
  return { ...data, piecesBlob: new Blob([bytes], { type: 'model/gltf-binary' }) };
}

export async function listWardrobe(avatarId) {
  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/wardrobe/${encodeURIComponent(avatarId)}`,
    );
  } catch {
    throw new Error(
      'No se pudo conectar con FastAPI para cargar la biblioteca de prendas.',
    );
  }
  if (!response.ok) throw await responseError(response);

  const payload = await response.json();
  if (!Array.isArray(payload.items)) {
    throw new Error('El backend devolvió una biblioteca de prendas inválida.');
  }
  return payload.items;
}

export async function getGarmentModel(avatarId, garmentId) {
  const endpoint = getGarmentModelUrl(avatarId, garmentId).slice(API_BASE_URL.length);
  try {
    const { blob } = await requestGlb(endpoint, { method: 'GET' });
    return blob;
  } catch (error) {
    if (error.message.startsWith('No se pudo conectar con FastAPI')) {
      throw new Error(
        'El GLB sigue guardado localmente, pero FastAPI debe estar activo para cargarlo en el navegador por primera vez.',
        { cause: error },
      );
    }
    throw error;
  }
}

// Borra la prenda del servidor 3D junto con lo que se usó para hacerla (su caché),
// para que al volver a subirla se procese desde cero.
export async function deleteGarmentModel(avatarId, garmentId) {
  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/wardrobe/${encodeURIComponent(avatarId)}/${encodeURIComponent(garmentId)}`,
      { method: 'DELETE' },
    );
  } catch {
    throw connectionError('No se pudo conectar con FastAPI para borrar la prenda del servidor 3D.');
  }
  if (!response.ok) throw await responseError(response);
  return response.json();
}

export function getGarmentModelUrl(avatarId, garmentId) {
  return `${API_BASE_URL}/wardrobe/${encodeURIComponent(avatarId)}/${encodeURIComponent(garmentId)}/model`;
}

export async function addGarmentPhotos(avatarId, garmentId, front, back) {
  const formData = new FormData();
  formData.append('front', front); // the backend removes the background
  formData.append('back', back); // the backend removes the background
  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/wardrobe/${encodeURIComponent(avatarId)}/${encodeURIComponent(garmentId)}/photos`,
      { method: 'POST', body: formData },
    );
  } catch {
    throw new Error('No se pudo conectar con FastAPI para aplicar las fotos.');
  }
  if (!response.ok) throw await responseError(response);
  const data = await response.json();
  return {
    item: data.item,
    previews: data.previews.map((preview) => `data:image/jpeg;base64,${preview}`),
  };
}

export async function createGarmentFromPhotos(avatarId, { front, back, garmentType, size, fit, openFront = true, underId = '' }) {
  const formData = new FormData();
  formData.append('front', front); // the backend removes the background
  formData.append('back', back); // the backend removes the background
  formData.append('garment_type', garmentType);
  formData.append('size', size);
  formData.append('fit', fit);
  formData.append('open_front', String(openFront));
  formData.append('under_id', underId);
  let response;
  try {
    response = await fetch(
      `${API_BASE_URL}/wardrobe/${encodeURIComponent(avatarId)}/create-from-photos`,
      { method: 'POST', body: formData },
    );
  } catch {
    throw connectionError('No se pudo conectar con FastAPI para crear la prenda.');
  }
  if (!response.ok) throw await responseError(response);
  const data = await response.json();
  const failure = JSON.parse(data.pipeline_info || '{}').metrics?.sewing_failure;
  return {
    ...data,
    notice: failure ? `No se pudo coser por piezas (${failure}) Se usó el ajuste directo.` : '',
    previews: data.previews.map((preview) => `data:image/jpeg;base64,${preview}`),
  };
}

// Miniatura del clóset: la prenda recortada de su foto sobre fondo blanco (data URL), o null si el servidor no
// pudo (sin modelo de recorte, servidor sin esta ruta, sin conexión): entonces se deja la foto tal cual.
export async function garmentThumbnail(file, garmentType) {
  const formData = new FormData();
  formData.append('image', file);
  formData.append('garment_type', garmentType);
  try {
    const response = await fetch(`${API_BASE_URL}/garment-thumbnail`, { method: 'POST', body: formData });
    if (response.status !== 200) return null;
    const blob = await response.blob();
    return await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(typeof reader.result === 'string' ? reader.result : null);
      reader.onerror = () => resolve(null);
      reader.readAsDataURL(blob);
    });
  } catch {
    return null;
  }
}
