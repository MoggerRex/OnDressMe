import { API_BASE_URL } from './api.js';

// Llamadas del flujo de colorimetría. El análisis va en dos pasos para poder pedir la foto mientras la persona
// contesta el formulario: /photo mide la foto y /result aplica las reglas a esas medidas + las respuestas.

export class ColorimetryError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'ColorimetryError';
    this.status = status;
  }
}

function friendlyMessage(status, detail) {
  const text = typeof detail === 'string' ? detail : '';
  if (status === 422 && /alejada/i.test(text)) {
    return 'That photo is too far away. Move closer so your face fills the frame.';
  }
  if (status === 422 && /tono de tu piel/i.test(text)) {
    return "We couldn't read your skin tone. Try a photo with more light and no harsh shadows on your face.";
  }
  if (status === 422) {
    return "We couldn't find a clear face in that photo. Try a close-up in natural light, facing the camera, with nothing covering your face.";
  }
  if (status === 413) return 'That photo is too large. Try one under 10 MB.';
  if (status === 400) return "We couldn't read that image. Try a different photo.";
  if (status === 404 || status === 405) {
    return 'The color analysis service is out of date. Restart the backend so it picks up the new analysis endpoints.';
  }
  if (status === 503) return "The face detection model isn't available on the server yet.";
  return 'Something went wrong while analyzing. Please try again.';
}

async function post(path, body, signal) {
  let response;
  try {
    const headers = typeof body === 'string' ? { 'Content-Type': 'application/json' } : undefined;
    response = await fetch(`${API_BASE_URL}${path}`, { method: 'POST', body, headers, signal });
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
    throw new ColorimetryError("We can't reach the color analysis service. Check that the server is running and try again.");
  }
  let data = null;
  try {
    data = await response.json();
  } catch {
    // respuesta sin JSON: se usa el mensaje genérico
  }
  if (!response.ok) throw new ColorimetryError(friendlyMessage(response.status, data?.detail), response.status);
  return data;
}

// Mide la foto (piel, ojos, cabello). Devuelve las medidas tal cual, para mandarlas después a requestResult.
export async function analyzePhoto(image, signal) {
  const form = new FormData();
  form.append('image', image, image.name || 'face.jpg');
  const data = await post('/api/colorimetry/photo', form, signal);
  if (!data?.features) throw new ColorimetryError('The color analysis service returned an incomplete result.');
  return data.features;
}

// Aplica las reglas de colorimetría a las medidas de la foto y las respuestas del formulario.
export async function requestResult(features, answers, signal) {
  const data = await post('/api/colorimetry/result', JSON.stringify({ features, answers }), signal);
  if (!data?.result || typeof data.result.season !== 'string') {
    throw new ColorimetryError('The color analysis service returned an incomplete result.');
  }
  return data.result;
}
