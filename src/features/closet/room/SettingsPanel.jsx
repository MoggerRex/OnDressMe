import { useState } from 'react';
import { HexColorInput, HexColorPicker } from 'react-colorful';
import { ChevronLeft, ChevronRight, Lightbulb, LightbulbOff, Settings, SquarePlus, Type, X } from 'lucide-react';
import { SIGN_FONTS } from './WallSign';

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
export default function SettingsPanel({ settings, onChange, onUpload, onClose }) {
  const [view, setView] = useState('menu'); // 'menu' | 'type' | 'light'
  const set = (patch) => onChange((cur) => ({ ...cur, ...patch })); // siempre sobre el valor más reciente
  const title = { menu: 'Opciones', type: 'Tipografía de las paredes', light: 'Iluminación' }[view];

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
          </div>
        )}

        {view === 'type' && (
          <div className="space-y-4">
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
