import { useState } from 'react';
import { LoaderCircle, WandSparkles } from 'lucide-react';
import useObjectUrl from '../../hooks/useObjectUrl';

const TYPES = [
  ['tshirt', 'Camiseta de manga corta'],
  ['tank', 'Camiseta sin mangas'],
  ['longsleeve', 'Camisa de manga larga'],
  ['jacket', 'Chaqueta'],
  ['blazer', 'Saco de vestir'],
  ['pants', 'Pantalón'],
  ['shorts', 'Short'],
];
const SIDES = [['front', 'Foto de frente'], ['back', 'Foto de espalda']];
const SELECT = 'min-h-11 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100 disabled:opacity-50';

function PhotoInput({ id, label, file, disabled, onChange }) {
  const url = useObjectUrl(file);
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs text-slate-300">{label}</label>
      <input
        id={id}
        type="file"
        accept="image/*"
        disabled={disabled}
        onChange={(event) => onChange(event.target.files?.[0] || null)}
        className="block w-full text-xs text-slate-400 file:mr-2 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-2 file:text-slate-200 hover:file:bg-slate-700 disabled:opacity-50"
      />
      {url && <img src={url} alt={label} className="mt-2 h-28 w-full rounded-lg bg-slate-950 object-contain" />}
    </div>
  );
}

function Pattern({ piece }) {
  // Outline segments are centimetres with y up.
  const xs = piece.outline.flatMap(([x1, , x2]) => [x1, x2]);
  const ys = piece.outline.flatMap(([, y1, , y2]) => [y1, y2]);
  const left = Math.min(...xs) - 1;
  const top = Math.max(...ys) + 1;
  const path = piece.outline
    .map(([x1, y1, x2, y2]) => `M${x1 - left} ${top - y1}L${x2 - left} ${top - y2}`)
    .join('');
  return (
    <figure className="rounded-lg bg-slate-950 p-2">
      <svg
        viewBox={`0 0 ${Math.max(...xs) - left + 1} ${top - Math.min(...ys) + 1}`}
        className="h-24 w-full"
        role="img"
        aria-label={`Patrón: ${piece.name}`}
      >
        <path d={path} stroke={piece.color} strokeWidth="1.5" fill="none" vectorEffect="non-scaling-stroke" />
      </svg>
      <figcaption className="mt-1 text-center text-[11px] text-slate-400">
        {piece.name}<br />{piece.width_cm} × {piece.height_cm} cm
      </figcaption>
    </figure>
  );
}

export default function CreatePanel({ avatarId, busy, onCreate }) {
  const [garmentType, setGarmentType] = useState('tshirt');
  const [openFront, setOpenFront] = useState(true);
  const [size, setSize] = useState('M');
  const [fit, setFit] = useState('regular');
  const [photos, setPhotos] = useState({ front: null, back: null });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const locked = busy || loading || !avatarId;

  function change(apply) {
    apply();
    setResult(null);
    setError('');
  }

  async function handleCreate() {
    setLoading(true);
    setError('');
    setResult(null);
    try {
      setResult(await onCreate({ ...photos, garmentType, size, fit, openFront: garmentType !== 'jacket' || openFront }));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="mb-3 flex items-center gap-3">
        <WandSparkles className="text-amber-400" size={21} />
        <h2 className="text-lg font-semibold">5. Crear prenda desde fotos</h2>
      </div>
      <p className="mb-3 text-xs leading-5 text-slate-400">
        No necesita modelo 3D: genera los patrones a partir de las fotos, los cose
        en tu maniquí y les pone las fotos como textura.
      </p>
      <div className="space-y-3">
        <label className="block text-xs text-slate-300" htmlFor="create-type">Tipo de prenda</label>
        <select id="create-type" value={garmentType} disabled={locked} className={SELECT}
          onChange={(event) => change(() => setGarmentType(event.target.value))}>
          {TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-xs text-slate-300">Talla
            <select value={size} disabled={locked} className={`${SELECT} mt-1`}
              onChange={(event) => change(() => setSize(event.target.value))}>
              {['S', 'M', 'L', 'XL'].map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <label className="text-xs text-slate-300">Ajuste
            <select value={fit} disabled={locked} className={`${SELECT} mt-1`}
              onChange={(event) => change(() => setFit(event.target.value))}>
              <option value="tight">Ajustado</option>
              <option value="regular">Normal</option>
              <option value="loose">Holgado</option>
            </select>
          </label>
        </div>
        {garmentType === 'jacket' && (
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input type="checkbox" checked={openFront} disabled={locked}
              onChange={(event) => change(() => setOpenFront(event.target.checked))} />
            Abierta (cortar el frente por el cierre; se ve la playera de abajo)
          </label>
        )}
        {SIDES.map(([side, label]) => (
          <PhotoInput key={side} id={`create-${side}`} label={label} file={photos[side]} disabled={locked}
            onChange={(file) => change(() => setPhotos((current) => ({ ...current, [side]: file })))} />
        ))}
        <button
          type="button"
          onClick={handleCreate}
          disabled={locked || !photos.front || !photos.back}
          className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-amber-700 px-4 py-2.5 text-sm font-semibold hover:bg-amber-600 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading && <LoaderCircle className="animate-spin" size={17} />}
          {loading ? 'Creando y cosiendo...' : 'Crear prenda'}
        </button>
        {loading && (
          <p role="status" className="text-xs text-slate-400">Puede tardar varios minutos.</p>
        )}
        {!avatarId && <p className="text-xs text-slate-400">Primero genera el maniquí.</p>}
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}

      {result && (
        <div className="mt-4 space-y-3">
          {result.notice && <p role="status" className="text-xs text-amber-200">{result.notice}</p>}
          <p className="text-xs text-slate-400">
            La silueta del patrón coincide un {Math.round(result.match * 100)} % con la foto.
          </p>
          <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
            {result.measures.map((row) => (
              <div key={row.name} className="flex justify-between gap-2">
                <dt className="text-slate-400">{row.name}</dt>
                <dd>{row.value}</dd>
              </div>
            ))}
          </dl>
          <div className="grid grid-cols-2 gap-2">
            {result.pieces.map((piece) => <Pattern key={piece.id} piece={piece} />)}
          </div>
          <div className="grid grid-cols-2 gap-2">
            {result.previews.map((preview, index) => (
              <a key={SIDES[index][0]} href={preview} target="_blank" rel="noreferrer">
                <img src={preview} alt={`Recortes: ${SIDES[index][1]}`} className="w-full rounded-lg" />
              </a>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
