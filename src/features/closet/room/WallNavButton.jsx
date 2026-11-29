import { useEffect, useRef, useState } from 'react';
import { WALLS } from './cuts';
import { WALL_ICONS } from './icons';

const DEG = Math.PI / 180;
const HOLD_MS = 380; // mantener presionado para abrir el abanico
// Abanico sobre el botón (como el menú de Pinterest): Pantalones, Camisas, Chaquetas, Accesorios, de izquierda a derecha,
// sobre un arco de círculo con centro en el botón. Ángulos iguales entre botones: todos quedan a la misma distancia
// del vecino (62 px) y del botón; apenas inclinados hacia afuera.
const ORDER = [3, 0, 1, 2];
const RADIUS = 90, STEP = 40; // px, grados entre botones
const SPOTS = [-1.5, -0.5, 0.5, 1.5].map((k) => {
  const a = DEG * k * STEP;
  return { x: RADIUS * Math.sin(a), y: -RADIUS * Math.cos(a) - 6, rot: k * STEP * 0.2 };
});

// Botón "Closet" del navbar: su ícono es el de la pared que se está viendo. Mantenerlo presionado abre el abanico;
// se elige deslizando el dedo hasta una pared y soltando, o tocándola después.
export default function WallNavButton({ wall, onPick }) {
  const [fan, setFan] = useState(null); // centro del abanico en pantalla
  const [shown, setShown] = useState(false); // para animar la salida desde el botón
  const [hot, setHot] = useState(null); // pared bajo el dedo
  const timer = useRef(0);
  const Icon = WALL_ICONS[wall];

  useEffect(() => {
    if (!fan) { setShown(false); return undefined; }
    const id = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(id);
  }, [fan]);
  useEffect(() => () => clearTimeout(timer.current), []);

  function pick(w) {
    setFan(null);
    setHot(null);
    onPick(w);
  }

  function down(e) {
    if (e.button > 0) return;
    const r = e.currentTarget.getBoundingClientRect();
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      // centrado sobre el botón, sin salirse de la pantalla
      const x = Math.min(Math.max(r.left + r.width / 2, 130), window.innerWidth - 130);
      setFan({ x, y: r.top });
    }, HOLD_MS);
    const wallAt = (ev) => {
      const w = document.elementFromPoint(ev.clientX, ev.clientY)?.closest('[data-wall]')?.dataset.wall;
      return w == null ? null : Number(w);
    };
    const move = (ev) => setHot(wallAt(ev));
    const up = (ev) => {
      clearTimeout(timer.current);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      const w = ev.type === 'pointerup' ? wallAt(ev) : null;
      setHot(null);
      if (w != null) pick(w); // soltó sobre una pared; si no, el abanico queda abierto para tocar una
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
  }

  return (
    <>
      <button
        type="button"
        aria-current="page"
        aria-label={`Closet: ${WALLS[wall]}. Mantén presionado para cambiar de pared`}
        onPointerDown={down}
        onContextMenu={(e) => e.preventDefault()}
        style={{ WebkitTouchCallout: 'none' }}
        className="flex flex-1 touch-none select-none flex-col items-center gap-0.5 py-2 text-[11px] font-semibold text-pink-300"
      >
        <Icon size={24} /> Closet
      </button>

      {fan && (
        <div className="fixed inset-0 z-30" onPointerDown={(e) => { if (e.target === e.currentTarget) setFan(null); }}>
          {ORDER.map((w, i) => {
            const { x, y, rot } = SPOTS[i];
            const WallIcon = WALL_ICONS[w];
            const on = hot === w;
            return (
              <button
                key={w}
                type="button"
                data-wall={w}
                aria-label={WALLS[w]}
                onClick={() => pick(w)}
                style={{
                  left: fan.x - 24,
                  top: fan.y - 24,
                  opacity: shown ? 1 : 0,
                  transform: shown ? `translate(${x}px, ${y}px) rotate(${rot}deg) scale(${on ? 1.18 : 1})` : 'translate(0, 0) scale(0.4)',
                  transition: `transform 280ms cubic-bezier(.2,.9,.3,1.25) ${i * 35}ms, opacity 180ms ${i * 35}ms, background-color 120ms`,
                }}
                className={`absolute flex size-12 touch-none select-none items-center justify-center rounded-full border shadow-xl ${
                  on ? 'border-violet-400 bg-violet-600 text-white' : 'border-slate-700 bg-slate-900 text-slate-100'
                } ${w === wall ? 'ring-2 ring-pink-300/70' : ''}`}
              >
                <WallIcon size={22} />
              </button>
            );
          })}
        </div>
      )}
    </>
  );
}
