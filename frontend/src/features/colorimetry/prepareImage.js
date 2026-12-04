const MAX_SIDE = 1280;

// Antes de subir la foto: se respeta la orientación del celular (EXIF) y se achica a 1280 px de lado largo. Pesa mucho
// menos, sube más rápido y el análisis no pierde nada (el servidor igual la reduce). Si algo falla, se sube tal cual.
export async function prepareImage(file) {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close?.();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.92));
    return blob ? new File([blob], 'face.jpg', { type: 'image/jpeg' }) : file;
  } catch {
    return file;
  }
}
