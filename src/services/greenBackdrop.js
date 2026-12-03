// Garment photos on a flat green backdrop before they go to the backend: with a
// busy background (a bed, a tiled floor) DINO sometimes cuts the pattern pieces
// badly. The background is removed in the browser (@imgly/background-removal) and
// the garment, at full opacity, is laid on plain chroma green.
const GREEN = [0, 177, 64];
const FAINT = 24; // alpha (0-255) the model still gives to light parts of a garment
const SURE = 200; // alpha of what is surely garment
const THIN = 0.012; // share of the photo's short side: thinner strokes (floor grout) are dropped

// Pixels of a square window (2r+1) around each pixel that are set, from an integral image.
function windowCounts(mask, width, height, r) {
  const stride = width + 1;
  const sums = new Int32Array(stride * (height + 1));
  for (let y = 0; y < height; y += 1) {
    let row = 0;
    for (let x = 0; x < width; x += 1) {
      row += mask[y * width + x];
      sums[(y + 1) * stride + x + 1] = sums[y * stride + x + 1] + row;
    }
  }
  const counts = new Int32Array(width * height);
  const areas = new Int32Array(width * height);
  for (let y = 0; y < height; y += 1) {
    const top = Math.max(0, y - r);
    const bottom = Math.min(height, y + r + 1);
    for (let x = 0; x < width; x += 1) {
      const left = Math.max(0, x - r);
      const right = Math.min(width, x + r + 1);
      counts[y * width + x] = sums[bottom * stride + right] - sums[top * stride + right]
        - sums[bottom * stride + left] + sums[top * stride + left];
      areas[y * width + x] = (bottom - top) * (right - left);
    }
  }
  return { counts, areas };
}

// Pixels reachable from the seeds through set pixels (4-connected).
function reach(mask, width, height, seeds) {
  const seen = new Uint8Array(width * height);
  const stack = [];
  for (const seed of seeds) if (mask[seed] && !seen[seed]) { seen[seed] = 1; stack.push(seed); }
  while (stack.length) {
    const i = stack.pop();
    const x = i % width;
    for (const j of [x > 0 ? i - 1 : -1, x < width - 1 ? i + 1 : -1, i - width, i + width]) {
      if (j >= 0 && j < seen.length && mask[j] && !seen[j]) { seen[j] = 1; stack.push(j); }
    }
  }
  return seen;
}

// The garment from the model's alpha: its faint light parts kept, thin floor lines
// dropped, only what joins the surely-garment part, holes filled.
export function garmentMask(alpha, width, height) {
  const r = Math.max(2, Math.round(THIN * Math.min(width, height)));
  const faint = alpha.map((a) => (a > FAINT ? 1 : 0));
  const eroded = windowCounts(faint, width, height, r);
  const core = eroded.counts.map((c, i) => (c === eroded.areas[i] ? 1 : 0));
  const opened = windowCounts(core, width, height, r).counts.map((c, i) => (c > 0 && faint[i] ? 1 : 0));
  const sure = [];
  alpha.forEach((a, i) => { if (a > SURE && opened[i]) sure.push(i); });
  const garment = reach(opened, width, height, sure);
  const empty = garment.map((g) => 1 - g);
  const border = [];
  for (let x = 0; x < width; x += 1) border.push(x, (height - 1) * width + x);
  for (let y = 0; y < height; y += 1) border.push(y * width, y * width + width - 1);
  const outside = reach(empty, width, height, border);
  return outside.map((o) => 1 - o);
}

export async function onGreen(file) {
  if (!file) return file;
  try {
    const { removeBackground } = await import('@imgly/background-removal');
    const cutout = await createImageBitmap(await removeBackground(file, { model: 'isnet_fp16' }));
    const { width, height } = cutout;
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext('2d', { willReadFrequently: true });
    context.drawImage(cutout, 0, 0);
    const rgba = context.getImageData(0, 0, width, height).data;
    const alpha = new Uint8Array(width * height);
    for (let i = 0; i < alpha.length; i += 1) alpha[i] = rgba[4 * i + 3];
    const mask = garmentMask(alpha, width, height);
    // The original pixels at full opacity: the model's alpha is faint on light cloth.
    context.drawImage(await createImageBitmap(file), 0, 0, width, height);
    const image = context.getImageData(0, 0, width, height);
    for (let i = 0; i < mask.length; i += 1) {
      if (!mask[i]) image.data.set(GREEN, 4 * i);
      image.data[4 * i + 3] = 255;
    }
    context.putImageData(image, 0, 0);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.95));
    const name = (file.name || 'foto').replace(/\.[^.]+$/, '') + '_verde.jpg';
    return new File([blob], name, { type: 'image/jpeg' });
  } catch (error) {
    // Without the cut-out the backend still finds the garment on its own.
    console.warn('No se pudo quitar el fondo; se envía la foto original.', error);
    return file;
  }
}
