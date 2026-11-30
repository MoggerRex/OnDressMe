import { useRef, useState } from 'react';
import { ArrowLeftRight, Check, PanelRightClose, PanelRightOpen, Shirt, Upload, X } from 'lucide-react';
import { CirclePersonArmsSpread, Jacket } from './icons';
import { OUTFIT_SLOTS } from './outfitSlots';
import { useThumb } from './thumbs';

function Thumb({ item, className }) {
  const src = useThumb(item);
  return src
    ? <img src={src} alt="" draggable={false} className={`min-h-0 object-contain ${className}`} />
    : <span className={`animate-pulse rounded bg-slate-700/60 ${className}`} />;
}

// Un contenedor: vacío muestra su ícono; con prenda, su miniatura (y el nombre en los grandes) y una X para quitarla
// (en los grandes arriba a la derecha, por dentro; en los chicos justo arriba, por fuera). extra: botones propios.
function Slot({ id, item, active, onOpen, onClear, className = '', pad = '', children }) {
  const { label, Icon, small } = OUTFIT_SLOTS[id];
  return (
    <div className={`relative min-h-0 min-w-0 ${small ? 'size-7 self-center justify-self-center' : ''} ${className}`}>
      <button
        type="button"
        data-slot={id}
        aria-label={item ? `${label}: ${item.name}` : `${label}: elegir prenda`}
        aria-haspopup="dialog"
        aria-expanded={active}
        title={item ? `${label}: ${item.name}` : label}
        onClick={(e) => onOpen(id, e.currentTarget)}
        className={`flex size-full flex-col items-center justify-center gap-1 overflow-hidden rounded-lg border text-slate-400 transition-colors ${
          item ? 'border-violet-500/80 bg-violet-500/10 text-slate-200' : 'border-dashed border-slate-600 bg-slate-800/40 hover:border-slate-400'
        } ${active ? 'ring-2 ring-violet-400' : ''} ${small ? '' : `p-1 ${pad}`}`}
      >
        {item ? (
          <>
            <Thumb key={item.id} item={item} className={small ? 'size-6' : 'w-full flex-1'} />
            {!small && <span className="w-full shrink-0 truncate text-center text-[11px] leading-tight">{item.name}</span>}
          </>
        ) : (
          <>
            <Icon size={small ? 15 : 22} className="shrink-0" />
            {!small && <span className="w-full truncate text-center text-[11px] leading-tight">{label}</span>}
          </>
        )}
      </button>
      {item && (
        <button
          type="button"
          aria-label={`Quitar ${item.name} de ${label.toLowerCase()}`}
          onClick={() => onClear(id)}
          className={`absolute flex items-center justify-center rounded-full border border-slate-600 bg-slate-900 text-slate-300 hover:text-white ${
            small ? '-top-4 left-1/2 size-4 -translate-x-1/2' : 'right-1 top-1 size-5'
          }`}
        >
          <X size={small ? 10 : 12} />
        </button>
      )}
      {children}
    </div>
  );
}

// Lista de prendas de un contenedor (debajo o arriba de él): elegir una la pone en el contenedor; también se puede subir
// una nueva, que va al closet (a su pared) y a este contenedor.
function Picker({ slot, items, chosen, place, onPick, onUpload, onClose }) {
  const { label, cuts } = OUTFIT_SLOTS[slot];
  const mine = items.filter((i) => cuts.includes(i.cut));
  return (
    <>
      <div className="absolute inset-0 z-10" onClick={onClose} aria-hidden="true" />
      <div
        role="dialog"
        aria-label={`Elegir ${label.toLowerCase()}`}
        onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose(); } }}
        className="absolute inset-x-2 z-20 flex max-h-[45%] flex-col rounded-lg border border-slate-600 bg-slate-900 p-1.5 shadow-2xl"
        style={place}
      >
        <p className="px-1.5 pb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-400">{label}</p>
        <ul className="min-h-0 flex-1 space-y-0.5 overflow-auto">
          {mine.map((i) => (
            <li key={i.id}>
              <button
                type="button"
                onClick={() => onPick(slot, i.id)}
                aria-pressed={chosen === i.id}
                className={`flex w-full items-center gap-1.5 rounded-md px-1.5 py-1.5 text-left text-xs ${chosen === i.id ? 'bg-violet-600/25 text-white' : 'text-slate-200 hover:bg-slate-800'}`}
              >
                <span className="min-w-0 flex-1 truncate">{i.name}</span>
                {chosen === i.id && <Check size={13} className="shrink-0 text-violet-300" />}
              </button>
            </li>
          ))}
          {!mine.length && <li className="px-1.5 py-1 text-xs text-slate-500">Aún no tienes de este tipo.</li>}
        </ul>
        <label className="mt-1 flex cursor-pointer items-center justify-center gap-1.5 rounded-md bg-violet-600 px-2 py-1.5 text-xs font-semibold text-white hover:bg-violet-500">
          <Upload size={13} /> Subir prenda
          <input
            type="file"
            accept=".glb,.obj"
            hidden
            onChange={(e) => {
              const f = [...e.target.files].filter((x) => /\.(glb|obj)$/i.test(x.name));
              e.target.value = '';
              if (f.length) onUpload(slot, f);
            }}
          />
        </label>
      </div>
    </>
  );
}

// Panel del outfit (vista lejana): una pestaña en la orilla derecha lo abre y ocupa la mitad derecha de la pantalla
// (en la izquierda queda el body). Contenedores de arriba a abajo como el cuerpo: gorra, camisa o chaqueta (uno a la vez),
// pantalón y calzado; los chicos (accesorios) a los lados, a la altura donde se usan.
// outfit: { contenedor: id de la prenda }.
// bodyOn: el body del cuarto se dibuja o no (el botón de arriba de la pestaña lo prende y apaga; no lo borra).
export default function OutfitPanel({ open, onToggle, bodyOn, onToggleBody, items, outfit, onPick, onUpload }) {
  const [torso, setTorso] = useState('shirt'); // contenedor de en medio: camisa o chaqueta
  const [picking, setPicking] = useState(null); // { slot, place } lista abierta
  const panel = useRef();
  const itemOf = (slot) => items.find((i) => i.id === outfit[slot]) || null;

  function openPicker(slot, el) {
    if (picking?.slot === slot) { setPicking(null); return; }
    const p = panel.current.getBoundingClientRect(), b = el.getBoundingClientRect();
    // debajo del contenedor si está en la mitad de arriba; si no, arriba de él
    const place = b.top + b.height / 2 < p.top + p.height / 2 ? { top: b.bottom - p.top + 6 } : { bottom: p.bottom - b.top + 6 };
    setPicking({ slot, place });
  }
  const slot = (id, className, children, pad) => (
    <Slot
      pad={pad}
      id={id}
      item={itemOf(id)}
      active={picking?.slot === id}
      onOpen={openPicker}
      onClear={(s) => onPick(s, null)}
      className={className}
    >
      {children}
    </Slot>
  );
  const Other = torso === 'shirt' ? Jacket : Shirt;

  return (
    <div
      className="pointer-events-none absolute inset-y-0 right-0 flex items-end"
      style={{ width: open ? 'calc(50% + 1.75rem)' : undefined }}
      onPointerDown={(e) => e.stopPropagation()}
    >
      {/* abajo a la derecha, arriba del navbar: prender/apagar el body y abrir/cerrar el panel */}
      <div className="flex shrink-0 flex-col gap-1.5 pb-3">
      <button
        type="button"
        aria-pressed={bodyOn}
        aria-label={bodyOn ? 'Ocultar el maniquí' : 'Mostrar el maniquí'}
        title={bodyOn ? 'Ocultar el maniquí' : 'Mostrar el maniquí'}
        onClick={onToggleBody}
        className={`pointer-events-auto flex h-10 w-7 items-center justify-center rounded-l-lg border border-r-0 shadow-lg backdrop-blur ${
          bodyOn ? 'border-violet-500/70 bg-violet-600/30 text-violet-100 hover:text-white' : 'border-slate-700 bg-slate-900/90 text-slate-500 hover:text-slate-200'
        }`}
      >
        <CirclePersonArmsSpread size={18} />
      </button>
      <button
        type="button"
        aria-expanded={open}
        aria-controls="outfit-panel"
        aria-label={open ? 'Cerrar panel del outfit' : 'Abrir panel del outfit'}
        onClick={() => { setPicking(null); onToggle(); }}
        className="pointer-events-auto flex h-14 w-7 shrink-0 items-center justify-center rounded-l-lg border border-r-0 border-slate-700 bg-slate-900/90 text-slate-200 shadow-lg backdrop-blur hover:text-white"
      >
        {open ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
      </button>
      </div>
      {open && (
        <section
          ref={panel}
          id="outfit-panel"
          aria-label="Outfit"
          className="pointer-events-auto relative grid h-full min-w-0 flex-1 grid-cols-[1.75rem_minmax(0,1fr)_1.75rem] grid-rows-[1fr_auto_1.6fr_auto_1.4fr_0.8fr] gap-x-1 gap-y-2 border-l border-slate-700 bg-slate-900/90 p-2 pt-4 backdrop-blur"
        >
          {slot('hat', 'col-start-2 row-start-1')}
          {slot('glasses', 'col-start-3 row-start-1')}
          {slot('neck', 'col-start-1 row-start-2')}
          {slot('wristL', 'col-start-1 row-start-3')}
          {slot(torso, 'col-start-2 row-start-3', (
            <button
              type="button"
              aria-label={`Cambiar a ${torso === 'shirt' ? 'chaqueta' : 'camisa'}`}
              title={`Cambiar a ${torso === 'shirt' ? 'chaqueta' : 'camisa'}`}
              onClick={() => { setTorso((t) => (t === 'shirt' ? 'jacket' : 'shirt')); setPicking(null); }}
              className="absolute bottom-1 left-1 flex items-center gap-0.5 rounded-md border border-slate-600 bg-slate-900/90 px-1 py-0.5 text-slate-300 hover:text-white"
            >
              <Other size={13} /><ArrowLeftRight size={11} />
            </button>
          ), 'pb-7')}
          {slot('wristR', 'col-start-3 row-start-3')}
          {slot('belt', 'col-start-3 row-start-4')}
          {slot('pants', 'col-start-2 row-start-5')}
          {slot('shoes', 'col-start-2 row-start-6')}
          {picking && (
            <Picker
              slot={picking.slot}
              items={items}
              chosen={outfit[picking.slot]}
              place={picking.place}
              onPick={(s, id) => { onPick(s, id); setPicking(null); }}
              onUpload={(s, files) => { onUpload(s, files); setPicking(null); }}
              onClose={() => setPicking(null)}
            />
          )}
        </section>
      )}
    </div>
  );
}
