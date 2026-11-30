import { useEffect, useRef, useState } from 'react';
import { HexColorInput, HexColorPicker } from 'react-colorful';
import { ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Lightbulb, LightbulbOff, List, Settings, SquarePlus, Trash2, Type, X } from 'lucide-react';
import { SIGN_FONTS, paintSign } from './WallSign';
import { CUTS, WALLS, WALL_SIGNS } from './cuts';
import { WALL_ICONS } from './icons';

export const DEFAULT_SETTINGS = { font: 'sans', color: '#a855f7', finish: 'neon', lightOn: true, lightColor: '#ffffff' };

// Selector de color tipo Photoshop: cuadro de saturación/brillo + barra de tono, y el código hexadecimal.
function ColorField({ color, onChange }) {
  return (
    <div className="space-y-2">
      <HexColorPicker color={color} onChange={onChange} style={{ width: '100%', height: 170 }} />
      <label className="flex items-center gap-2 text-xs text-slate-400">
        <span className="size-6 shrink-0 rounded-md border border-slate-600" style={{ background: color }} />
        #
        <HexColorInput color={color} onChange={onChange} className="w-24 rounded-md border border-slate-700 bg-slate-800 px-2 py-1 font-mono text-sm uppercase text-slate-100 outline-none focus:border-violet-500" />
      </label>
    </div>
  );
}

// Vista previa del letrero tal como se dibuja en la pared (mismo lienzo), sobre un tono de pared iluminada o a oscuras.
function SignPreview({ text, settings }) {
  const canvas = useRef();
  useEffect(() => {
    paintSign(canvas.current, text, settings.font, settings.color, settings.finish);
  }, [text, settings.font, settings.color, settings.finish]);
  const dark = !settings.lightOn;
  return (
    <div
      className="overflow-hidden rounded-lg border border-slate-700"
      style={{ background: dark ? '#141218' : `linear-gradient(180deg, #e9e4dc, #cfc8bc)` }}
    >
      {/* el metal no brilla: a oscuras se ve apagado, igual que en el cuarto */}
      <canvas
        ref={canvas}
        aria-label={`Vista previa: ${text}`}
        className="block h-auto w-full"
        style={{ filter: dark && settings.finish === 'metal' ? 'brightness(0.15)' : undefined }}
      />
    </div>
  );
}

// Orden de la lista de prendas: Camisas, Pantalones, Chaquetas, Accesorios (índices de pared)
const LIST_ORDER = [0, 3, 1, 2];

function Row({ Icon, label, hint, onClick }) {
  return (
    <button type="button" onClick={onClick} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-slate-800">
      <Icon size={20} className="shrink-0 text-violet-300" />
      <span className="flex-1">
        <span className="block text-sm font-medium">{label}</span>
        {hint && <span className="block text-xs text-slate-400">{hint}</span>}
      </span>
      <ChevronRight size={16} className="text-slate-500" />
    </button>
  );
}

// Pop-up de opciones del closet (botón de engrane del header).
export default function SettingsPanel({ settings, onChange, items, wall, onUpload, onRemove, onClose }) {
  const [view, setView] = useState('menu'); // 'menu' | 'type' | 'light' | 'list'
  const [closed, setClosed] = useState([]); // categorías plegadas en la lista de prendas (todas abiertas al inicio)
  const toggle = (w) => setClosed((cur) => (cur.includes(w) ? cur.filter((x) => x !== w) : [...cur, w]));
  const set = (patch) => onChange((cur) => ({ ...cur, ...patch })); // siempre sobre el valor más reciente
  const title = { menu: 'Opciones', type: 'Tipografía de las paredes', light: 'Iluminación', list: 'Lista de prendas' }[view];

  return (
    <div
      className="fixed inset-0 z-20 flex items-center justify-center bg-slate-950/70 p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose(); } }}
    >
      <section role="dialog" aria-modal="true" aria-label={title} className="max-h-full w-full max-w-sm overflow-auto rounded-xl border border-slate-700 bg-slate-900 p-4 shadow-2xl">
        <div className="mb-3 flex items-center gap-2">
          {view === 'menu'
            ? <Settings size={18} className="text-slate-300" />
            : (
              <button type="button" aria-label="Regresar" onClick={() => setView('menu')} className="-ml-1 rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100">
                <ChevronLeft size={18} />
              </button>
            )}
          <h2 className="flex-1 font-semibold">{title}</h2>
          <button type="button" aria-label="Cerrar" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100">
            <X size={18} />
          </button>
        </div>

        {view === 'menu' && (
          <div className="space-y-1">
            <Row Icon={SquarePlus} label="Subir una prenda" hint="Archivos .glb u .obj" onClick={onUpload} />
            <Row Icon={Type} label="Cambiar tipografía" hint="Letra, acabado y color de las palabras de las paredes" onClick={() => setView('type')} />
            <Row Icon={Lightbulb} label="Cambiar iluminación" hint={settings.lightOn ? 'Encendida' : 'Apagada'} onClick={() => setView('light')} />
            <Row Icon={List} label="Lista de prendas" hint={`${items.length} ${items.length === 1 ? 'prenda' : 'prendas'} por categoría`} onClick={() => setView('list')} />
          </div>
        )}

        {view === 'type' && (
          <div className="space-y-4">
            <SignPreview text={WALL_SIGNS[wall] ?? WALL_SIGNS[0]} settings={settings} />
            <div>
              <p className="mb-1.5 text-xs text-slate-400">Letra</p>
              <div className="grid grid-cols-2 gap-1.5">
                {Object.entries(SIGN_FONTS).map(([key, f]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => set({ font: key })}
                    aria-pressed={settings.font === key}
                    style={{ fontFamily: f.family, fontWeight: f.weight }}
                    className={`truncate rounded-lg border px-3 py-2 text-left text-base ${settings.font === key ? 'border-violet-500 bg-violet-600/20' : 'border-slate-700 hover:bg-slate-800'}`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1.5 text-xs text-slate-400">Acabado</p>
              <div className="grid grid-cols-2 gap-1.5 text-sm">
                {[['neon', 'Neón'], ['metal', 'Metálico']].map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => set({ finish: key })}
                    aria-pressed={settings.finish === key}
                    className={`rounded-lg border px-3 py-2 ${settings.finish === key ? 'border-violet-500 bg-violet-600/20' : 'border-slate-700 hover:bg-slate-800'}`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1.5 text-xs text-slate-400">Color</p>
              <ColorField color={settings.color} onChange={(color) => set({ color })} />
            </div>
            <button type="button" onClick={() => set({ font: DEFAULT_SETTINGS.font, color: DEFAULT_SETTINGS.color, finish: DEFAULT_SETTINGS.finish })} className="text-xs text-slate-400 underline-offset-2 hover:text-slate-100 hover:underline">
              Restablecer (neón morado)
            </button>
          </div>
        )}

        {view === 'list' && (
          <div className="space-y-4">
            {LIST_ORDER.map((w) => {
              const WallIcon = WALL_ICONS[w];
              const mine = items.filter((i) => i.slot.rail === w);
              const open = !closed.includes(w);
              return (
                <div key={w}>
                  <h3 className="mb-1.5 flex items-center gap-2 text-sm font-semibold text-slate-200">
                    <WallIcon size={17} className="text-violet-300" /> {WALL_SIGNS[w]}
                    <span className="flex-1 text-xs font-normal text-slate-500">{mine.length}</span>
                    <button
                      type="button"
                      aria-expanded={open}
                      aria-label={`${open ? 'Cerrar' : 'Abrir'} lista de ${WALL_SIGNS[w].toLowerCase()}`}
                      onClick={() => toggle(w)}
                      className="-mr-1 rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                    >
                      {open ? <ChevronUp size={17} /> : <ChevronDown size={17} />}
                    </button>
                  </h3>
                  {open && (
                  <ul className="space-y-1">
                    {mine.map((i) => (
                      <li key={i.id} className="flex items-center gap-2 rounded-lg bg-slate-800/70 px-3 py-1.5">
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm">{i.name}</span>
                          <span className="block truncate text-xs text-slate-400">{CUTS[i.cut]?.label}</span>
                        </span>
                        <button type="button" aria-label={`Eliminar ${i.name}`} onClick={() => onRemove(i.id)} className="shrink-0 rounded-md p-1.5 text-slate-400 hover:bg-slate-700 hover:text-red-300">
                          <Trash2 size={15} />
                        </button>
                      </li>
                    ))}
                    {!mine.length && <li className="px-1 text-xs text-slate-500">Sin prendas en {WALLS[w].toLowerCase()}.</li>}
                  </ul>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {view === 'light' && (
          <div className="space-y-4">
            <button
              type="button"
              role="switch"
              aria-checked={settings.lightOn}
              onClick={() => set({ lightOn: !settings.lightOn })}
              className="flex w-full items-center gap-3 rounded-lg border border-slate-700 px-3 py-2.5 text-left hover:bg-slate-800"
            >
              {settings.lightOn ? <Lightbulb size={20} className="text-amber-300" /> : <LightbulbOff size={20} className="text-slate-500" />}
              <span className="flex-1 text-sm">{settings.lightOn ? 'Luz encendida' : 'Luz apagada'}</span>
              <span className={`relative h-6 w-11 rounded-full transition-colors ${settings.lightOn ? 'bg-violet-600' : 'bg-slate-700'}`}>
                <span className={`absolute top-0.5 size-5 rounded-full bg-white transition-all ${settings.lightOn ? 'left-[22px]' : 'left-0.5'}`} />
              </span>
            </button>
            {settings.lightOn && (
              <div>
                <p className="mb-1.5 text-xs text-slate-400">Color de la luz</p>
                <ColorField color={settings.lightColor} onChange={(lightColor) => set({ lightColor })} />
                <button type="button" onClick={() => set({ lightColor: DEFAULT_SETTINGS.lightColor })} className="mt-3 text-xs text-slate-400 underline-offset-2 hover:text-slate-100 hover:underline">
                  Restablecer (luz blanca)
                </button>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
