import { useState } from 'react';
import { Camera, LoaderCircle } from 'lucide-react';
import useObjectUrl from '../../hooks/useObjectUrl';

const SIDES = [['front', 'Foto de frente'], ['back', 'Foto de espalda']];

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

export default function PhotoPanel({ items, busy, onApply }) {
  const [selectedId, setSelectedId] = useState('');
  const [photos, setPhotos] = useState({ front: null, back: null });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [previews, setPreviews] = useState([]);

  const models = items.filter((item) => item.texturable);
  const selected = models.some((item) => item.id === selectedId) ? selectedId : '';
  const locked = busy || loading;

  async function handleApply() {
    setLoading(true);
    setError('');
    setPreviews([]);
    try {
      setPreviews(await onApply(selected, photos.front, photos.back));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="mb-3 flex items-center gap-3">
        <Camera className="text-sky-400" size={21} />
        <h2 className="text-lg font-semibold">4. Subir fotos</h2>
      </div>
      <p className="mb-3 text-xs leading-5 text-slate-400">
        Elige un modelo ya ajustado y sube las fotos de la prenda extendida, de
        frente y de espalda, sobre un fondo liso de otro color.
      </p>
      {models.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-700 px-3 py-4 text-center text-xs text-slate-400">
          Primero sube la malla y simúlala. Si la prenda ya estaba en el armario,
          vuelve a simularla una vez (se reutiliza lo guardado).
        </p>
      ) : (
        <div className="space-y-3">
          <label htmlFor="photo-model" className="block text-xs text-slate-300">Modelo</label>
          <select
            id="photo-model"
            value={selected}
            disabled={locked}
            onChange={(event) => {
              setSelectedId(event.target.value);
              setPreviews([]);
              setError('');
            }}
            className="min-h-11 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100 disabled:opacity-50"
          >
            <option value="">Selecciona un modelo…</option>
            {models.map((item) => (
              <option key={item.id} value={item.id}>{item.name}</option>
            ))}
          </select>
          {SIDES.map(([side, label]) => (
            <PhotoInput
              key={side}
              id={`photo-${side}`}
              label={label}
              file={photos[side]}
              disabled={locked || !selected}
              onChange={(file) => {
                setPhotos((current) => ({ ...current, [side]: file }));
                setPreviews([]);
                setError('');
              }}
            />
          ))}
          <button
            type="button"
            onClick={handleApply}
            disabled={locked || !selected || !photos.front || !photos.back}
            className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-sky-700 px-4 py-2.5 text-sm font-semibold hover:bg-sky-600 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading && <LoaderCircle className="animate-spin" size={17} />}
            {loading ? 'Recortando las fotos...' : 'Recortar y aplicar textura'}
          </button>
        </div>
      )}
      {error && <p role="alert" className="mt-2 text-sm text-red-300">{error}</p>}
      {previews.length > 0 && (
        <div className="mt-3">
          <p className="mb-2 text-xs text-slate-400">
            Recortes por pieza. Si no caen sobre la prenda, cambia la foto.
          </p>
          <div className="grid grid-cols-2 gap-2">
            {previews.map((preview, index) => (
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
