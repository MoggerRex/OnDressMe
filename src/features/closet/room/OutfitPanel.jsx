import { Footprints, Gem, Glasses, PanelRightClose, PanelRightOpen, Shirt, Watch } from 'lucide-react';
import { Belt, Cap, Jacket, Pants } from './icons';

// Contenedor del outfit: grande (prenda principal) o chico (accesorio, solo el ícono).
function Slot({ Icon, label, small = false, className = '' }) {
  return (
    <div
      role="group"
      aria-label={label}
      title={label}
      className={`flex flex-col items-center justify-center gap-1 rounded-lg border border-dashed border-slate-600 bg-slate-800/40 text-slate-400 ${small ? 'size-7 self-center justify-self-center' : 'min-h-0 min-w-0 p-1'} ${className}`}
    >
      <Icon size={small ? 15 : 22} className="shrink-0" />
      {!small && <span className="w-full truncate text-center text-[11px] leading-tight">{label}</span>}
    </div>
  );
}

// Panel del outfit (vista lejana): una pestaña en la orilla derecha lo abre y ocupa la mitad derecha de la pantalla
// (en la izquierda queda el body). Contenedores de arriba a abajo como el cuerpo: gorra, camisa | chaqueta, pantalón y
// calzado; los chicos (accesorios) a los lados, a la altura donde se usan.
export default function OutfitPanel({ open, onToggle }) {
  return (
    <div
      className="pointer-events-none absolute inset-y-0 right-0 flex items-center"
      style={{ width: open ? 'calc(50% + 1.75rem)' : undefined }}
      onPointerDown={(e) => e.stopPropagation()}
    >
      <button
        type="button"
        aria-expanded={open}
        aria-controls="outfit-panel"
        aria-label={open ? 'Cerrar panel del outfit' : 'Abrir panel del outfit'}
        onClick={onToggle}
        className="pointer-events-auto flex h-14 w-7 shrink-0 items-center justify-center rounded-l-lg border border-r-0 border-slate-700 bg-slate-900/90 text-slate-200 shadow-lg backdrop-blur hover:text-white"
      >
        {open ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
      </button>
      {open && (
        <section
          id="outfit-panel"
          aria-label="Outfit"
          className="pointer-events-auto grid h-full min-w-0 flex-1 grid-cols-[1.75rem_minmax(0,1fr)_minmax(0,1fr)_1.75rem] grid-rows-[1fr_auto_1.4fr_auto_1.4fr_0.8fr] gap-1 border-l border-slate-700 bg-slate-900/90 p-2 backdrop-blur"
        >
          <Slot Icon={Cap} label="Gorra / sombrero" className="col-span-2 col-start-2 row-start-1" />
          <Slot Icon={Glasses} label="Lentes" small className="col-start-4 row-start-1" />
          <Slot Icon={Gem} label="Collar" small className="col-start-1 row-start-2" />
          <Slot Icon={Watch} label="Pulsera (izquierda)" small className="col-start-1 row-start-3" />
          <Slot Icon={Shirt} label="Camisa" className="col-start-2 row-start-3" />
          <Slot Icon={Jacket} label="Chaqueta" className="col-start-3 row-start-3" />
          <Slot Icon={Watch} label="Pulsera (derecha)" small className="col-start-4 row-start-3" />
          <Slot Icon={Belt} label="Cinto" small className="col-start-4 row-start-4" />
          <Slot Icon={Pants} label="Pantalón" className="col-span-2 col-start-2 row-start-5" />
          <Slot Icon={Footprints} label="Tenis / zapatos" className="col-span-2 col-start-2 row-start-6" />
        </section>
      )}
    </div>
  );
}
