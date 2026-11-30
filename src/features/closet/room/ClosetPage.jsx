import { useEffect, useRef, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { ChevronLeft, PanelBottomClose, PanelBottomOpen, PersonStanding, Search, Settings, Shirt, SquarePen, SquarePlus, Trash2, Upload, X } from 'lucide-react';
import SettingsPanel, { DEFAULT_SETTINGS } from './SettingsPanel';
import WallNavButton from './WallNavButton';
import ClosetRoom, { itemLevel, itemRow } from './ClosetRoom';
import { CUTS, WALLS, guessCut } from './cuts';
import { LEVELS, RAILS, SPACING, START_RAIL, freeSlot, levelOf, placeItems, railRange, rowOf, rowX } from './layout';
import { deleteFile, loadBody, loadItems, saveBody, saveFile, saveMeta } from './storage';
import OutfitPanel from './OutfitPanel';
import { OUTFIT_SLOTS } from './outfitSlots';

// Pistas de teclado (escritorio). En celular se desliza el dedo (ver los gestos en ClosetPage).
// lugar de cada fila del mueble de accesorios, para el panel de datos
const ROW_NAMES = { shoe: 'mueble, abajo', hat: 'mueble, arriba', neck: 'maniquí', top: 'sobre el mueble', belt: 'gancho de cintos' };

const HINTS = {
  mid: '← → o scroll recorre la barra · clic en una prenda para verla · arrástrala para cambiarla de lugar · ↑ acercarse · ↓ / Esc alejarse',
  overview: '← → cambia de pared · ↑ acercarse · arrastra una prenda para cambiarla de lugar · mantén presionado Closet para ir a una pared',
  rail: '← → o scroll recorre la barra · clic en una prenda para verla · arrástrala para cambiarla de lugar · ↓ baja de fila / alejarse · Esc alejarse',
  floor: '← → o scroll recorre los accesorios · clic en uno para verlo · arrástralo para moverlo · ↑ ↓ cambia de fila (cintos, maniquíes, mueble) · Esc alejarse',
  detail: '← → gira la prenda · Esc la devuelve a la barra',
};

const clamp = (v, [a, b]) => Math.min(b, Math.max(a, v));
const SETTINGS_KEY = 'ondressme.closet.settings';
const OUTFIT_KEY = 'ondressme.closet.outfit';
const BODY_ON_KEY = 'ondressme.closet.bodyOn';

// Cambia el nombre de una prenda ya guardada.
function RenamePrompt({ item, onSave, onCancel }) {
  const [name, setName] = useState(item.name);
  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-950/70 p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onCancel(); }}
    >
      <form
        aria-label="Editar nombre"
        className="w-full max-w-80 rounded-xl border border-slate-700 bg-slate-900 p-5"
        onSubmit={(e) => { e.preventDefault(); onSave(name.trim() || item.name); }}
        onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onCancel(); } }}
      >
        <h3 className="flex items-center gap-2 font-semibold"><SquarePen size={17} className="text-violet-300" /> Editar nombre</h3>
        <input
          autoFocus
          aria-label="Nombre de la prenda"
          value={name}
          onChange={(e) => setName(e.target.value)}
          onFocus={(e) => e.target.select()}
          className="mt-3 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm outline-none focus:border-violet-500"
        />
        <div className="mt-4 flex justify-end gap-2 text-sm">
          <button type="button" onClick={onCancel} className="rounded-lg px-3 py-2 text-slate-300 hover:bg-slate-800">Cancelar</button>
          <button type="submit" className="rounded-lg bg-violet-600 px-4 py-2 font-semibold hover:bg-violet-500">Guardar</button>
        </div>
      </form>
    </div>
  );
}

// Pregunta el nombre con el que se guardará la prenda.
// cuts: si se sube desde un contenedor del outfit, los tipos que acepta (el sugerido sale de ahí).
function NamePrompt({ file, cuts, onSave, onCancel }) {
  const [name, setName] = useState(file.name.replace(/\.[^.]+$/, ''));
  const [cut, setCut] = useState(() => {
    const g = guessCut(file.name);
    return !cuts || cuts.includes(g) ? g : cuts[0];
  });
  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-slate-950/70 p-4">
      <form
        className="w-full max-w-80 rounded-xl border border-slate-700 bg-slate-900 p-5"
        onSubmit={(e) => { e.preventDefault(); onSave(name.trim() || file.name, cut); }}
        onKeyDown={(e) => { if (e.key === 'Escape') onCancel(); }}
      >
        <h3 className="font-semibold">¿Cómo se llama esta prenda?</h3>
        <p className="mt-1 truncate text-xs text-slate-400">{file.name}</p>
        <input
          autoFocus
          value={name}
          onChange={(e) => setName(e.target.value)}
          onFocus={(e) => e.target.select()}
          className="mt-3 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm outline-none focus:border-violet-500"
        />
        <label className="mt-3 block text-xs text-slate-400">
          Tipo de prenda
          <select
            value={cut}
            onChange={(e) => setCut(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-slate-100 outline-none focus:border-violet-500"
          >
            {WALLS.map((wall, w) => (
              <optgroup key={wall} label={`Pared ${w + 1} · ${wall}`}>
                {Object.entries(CUTS).filter(([, c]) => c.wall === w).map(([key, c]) => <option key={key} value={key}>{c.label}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        <div className="mt-4 flex justify-end gap-2 text-sm">
          <button type="button" onClick={onCancel} className="rounded-lg px-3 py-2 text-slate-300 hover:bg-slate-800">Cancelar</button>
          <button type="submit" className="rounded-lg bg-violet-600 px-4 py-2 font-semibold hover:bg-violet-500">Guardar</button>
        </div>
      </form>
    </div>
  );
}

// shortcut: las prendas se guardan solo en este navegador (ver storage.js); un backend vendría después.
export default function ClosetPage() {
  const [items, setItems] = useState([]);
  const [loaded, setLoaded] = useState(false); // ya se leyeron las prendas guardadas (antes no se guarda nada encima)
  useEffect(() => {
    let live = true;
    loadItems().then((saved) => {
      if (!live) { saved.forEach((i) => URL.revokeObjectURL(i.url)); return; }
      setItems((cur) => [...saved, ...cur]);
      setLoaded(true);
    });
    return () => { live = false; };
  }, []);
  useEffect(() => { if (loaded) saveMeta(items); }, [items, loaded]);
  const [pending, setPending] = useState([]); // archivos esperando nombre
  const [query, setQuery] = useState('');
  const [hoverId, setHoverId] = useState(null);
  const [panel, setPanel] = useState(false); // pop-up "Mi closet": subir y quitar prendas
  const [sheet, setSheet] = useState(true); // panel de datos abierto u oculto hacia abajo
  const [options, setOptions] = useState(false); // pop-up de opciones (engrane del header)
  const [confirmDel, setConfirmDel] = useState(null); // prenda a punto de borrarse (pide confirmación)
  const [renaming, setRenaming] = useState(null); // prenda a la que se le cambia el nombre
  const [outfitOpen, setOutfitOpen] = useState(false); // panel del outfit (vista lejana) abierto
  // el body se dibuja o no en la vista lejana (apagarlo solo lo oculta); se recuerda en este navegador
  const [bodyOn, setBodyOn] = useState(() => localStorage.getItem(BODY_ON_KEY) !== '0');
  useEffect(() => { localStorage.setItem(BODY_ON_KEY, bodyOn ? '1' : '0'); }, [bodyOn]);
  const [bodyUrl, setBodyUrl] = useState(null); // body de SAM 3D Body, parado en el cuarto en la vista lejana
  // prenda elegida en cada contenedor del panel del outfit ({ contenedor: id }); se recuerda en este navegador
  const [outfit, setOutfit] = useState(() => {
    try { return JSON.parse(localStorage.getItem(OUTFIT_KEY) || '{}'); } catch { return {}; }
  });
  useEffect(() => { localStorage.setItem(OUTFIT_KEY, JSON.stringify(outfit)); }, [outfit]);
  const [outfitTarget, setOutfitTarget] = useState(null); // contenedor al que van las prendas que se están subiendo desde él
  useEffect(() => {
    let live = true, url = null;
    loadBody().then((u) => { url = u; if (live) setBodyUrl(u); else if (u) URL.revokeObjectURL(u); });
    return () => { live = false; if (url) URL.revokeObjectURL(url); };
  }, []);
  // letra/acabado/color de los letreros y luz del cuarto; se recuerdan en este navegador
  const [look, setLook] = useState(() => {
    try { return { ...DEFAULT_SETTINGS, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') }; } catch { return DEFAULT_SETTINGS; }
  });
  useEffect(() => { localStorage.setItem(SETTINGS_KEY, JSON.stringify(look)); }, [look]);
  // rail: pared que se ve (una por categoría, ver WALLS). level: fila de la vista cercana (ver LEVELS): 'hang' (barra),
  // 'top' (maniquíes y lo que va sobre el mueble) o 'floor' (mueble de madera)
  // zoom (en modo 'rail'): 'mid' = vista media (se ve un tramo de la barra) o 'near' = cerca. Al entrar se empieza en la media.
  const [nav, setNav] = useState({ mode: 'rail', zoom: 'mid', rail: START_RAIL, level: 'hang', selected: null, steps: 0 });
  const scroll = useRef({ target: 0, cur: 0 }).current; // posición de la cámara a lo largo de la barra (m)
  const motion = useRef({ vel: 0 }).current;
  const live = useRef({});
  const placed = placeItems(items, itemRow);
  const rangeOf = (rail, level) => railRange(placed, rail, level);
  // en vista media se recorre todo lo de la pared (colgado y en el piso); de cerca, solo la fila que se ve
  const rangeNow = (n) => {
    if (n.zoom !== 'mid') return rangeOf(n.rail, n.level) || [0, 0];
    const rs = LEVELS.map((l) => rangeOf(n.rail, l)).filter(Boolean);
    return rs.length ? [Math.min(...rs.map((r) => r[0])), Math.max(...rs.map((r) => r[1]))] : [0, 0];
  };
  live.current = { nav, rangeOf, range: rangeNow(nav) };

  function savePending(name, cut) {
    const f = pending[0];
    const slot = freeSlot(items, CUTS[cut], itemRow); // se guarda en la pared de su categoría, en su fila
    const id = crypto.randomUUID();
    if (outfitTarget) {
      // subida desde un contenedor del outfit: se queda en la vista lejana y la prenda va a ese contenedor (si es de su tipo)
      if (OUTFIT_SLOTS[outfitTarget].cuts.includes(cut)) setOutfit((o) => ({ ...o, [outfitTarget]: id }));
      if (pending.length === 1) setOutfitTarget(null);
    } else {
      // la cámara va a verla de cerca, en su pared y su fila (si se suben varias, se queda en la última)
      const row = rowOf(CUTS[cut]);
      scroll.target = rowX(row, slot.n);
      if (slot.rail !== nav.rail || nav.mode === 'overview') scroll.cur = scroll.target;
      setNav({ mode: 'rail', zoom: 'near', rail: slot.rail, level: levelOf(row), selected: null, steps: 0 });
    }
    saveFile(id, f).catch(() => {}); // sin espacio o en modo privado: solo dura esta sesión
    setItems((cur) => [...cur, {
      id, name, cut, ext: f.name.slice(-3).toLowerCase(), size: f.size, url: URL.createObjectURL(f),
      slot,
    }]);
    setPending((cur) => cur.slice(1));
  }

  // Prenda soltada en otro lugar: si ahí había otra de su misma fila (colgada / cada lugar del mueble), intercambian lugares.
  function move(id, rail, n) {
    setItems((cur) => {
      const me = cur.find((i) => i.id === id);
      if (!me || (me.slot.rail === rail && me.slot.n === n)) return cur;
      const other = cur.find((i) => i.id !== id && itemRow(i) === itemRow(me) && i.slot.rail === rail && i.slot.n === n);
      return cur.map((i) => (i === me ? { ...i, slot: { rail, n } } : i === other ? { ...i, slot: me.slot } : i));
    });
  }

  function rename(id, name) {
    setItems((cur) => cur.map((i) => (i.id === id ? { ...i, name } : i)));
  }

  function remove(id) {
    const gone = items.find((i) => i.id === id);
    if (gone) URL.revokeObjectURL(gone.url);
    deleteFile(id).catch(() => {});
    setOutfit((o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== id)));
    setItems((cur) => cur.filter((i) => i.id !== id));
    setNav((n) => (n.selected === id ? { ...n, mode: 'rail', selected: null } : n));
  }

  // Lleva la cámara a la prenda y la abre en vista de detalle.
  function goTo(item) {
    const p = placed[items.indexOf(item)];
    scroll.target = p.x;
    if (p.rail !== live.current.nav.rail) scroll.cur = p.x;
    setNav({ mode: 'detail', zoom: 'near', rail: p.rail, level: p.level, selected: item.id, steps: 0 });
    setQuery('');
    document.activeElement?.blur();
  }

  // Ir a una pared (abanico del botón Closet): la cámara gira hacia ella y queda en vista media, centrada en lo que tenga.
  function goWall(w) {
    const r = rangeNow({ rail: w, zoom: 'mid' });
    scroll.target = scroll.cur = (r[0] + r[1]) / 2;
    setNav({ mode: 'rail', zoom: 'mid', rail: w, level: 'hang', selected: null, steps: 0 });
  }

  const results = query.trim()
    ? items.filter((i) => i.name.toLowerCase().includes(query.trim().toLowerCase())).slice(0, 6)
    : [];

  // Teclas y botones táctiles hacen lo mismo: 'left' | 'right' | 'up' | 'down' | 'back'
  const act = useRef(null);
  act.current = (k) => {
    const { nav: n, range, rangeOf } = live.current;
    // entra a una fila de la barra actual (si tiene algo), quedándose lo más cerca posible de donde estaba
    const enter = (level, zoom = 'near') => {
      const r = rangeOf(n.rail, level);
      if (!r) return false;
      scroll.target = scroll.cur = clamp(scroll.cur, r);
      setNav({ ...n, mode: 'rail', level, zoom });
      return true;
    };
    // fila con algo más arriba (-1) o más abajo (+1) que la actual
    const nextLevel = (step) => {
      for (let i = LEVELS.indexOf(n.level) + step; i >= 0 && i < LEVELS.length; i += step) if (rangeOf(n.rail, LEVELS[i])) return LEVELS[i];
      return null;
    };
    const dir = k === 'right' ? 1 : k === 'left' ? -1 : 0;
    if (n.mode === 'overview') {
      if (dir) setNav({ ...n, rail: (n.rail + dir + RAILS.length) % RAILS.length }); // las 4 paredes dan la vuelta
      // lejana -> media (al centro de la barra, aunque esté vacía)
      else if (k === 'up') {
        const r = rangeNow({ rail: n.rail, zoom: 'mid' });
        scroll.target = scroll.cur = (r[0] + r[1]) / 2; // centrada sobre lo que tenga esa pared
        setNav({ ...n, mode: 'rail', level: 'hang', zoom: 'mid' });
      }
    } else if (n.mode === 'rail') {
      // orden de cercanía: lejana <-> media <-> cerca, y de cerca las filas de arriba a abajo (LEVELS): barra,
      // maniquíes, mueble (las dos últimas solo en la pared de accesorios)
      if (dir) scroll.target = clamp(scroll.target + dir * SPACING, range);
      else if (k === 'up') {
        if (n.zoom === 'mid') {
          // de media a cerca: la fila más alta que tenga algo (en una pared vacía, la barra)
          const first = LEVELS.find((l) => rangeOf(n.rail, l)) || 'hang';
          if (!enter(first)) setNav({ ...n, level: 'hang', zoom: 'near' });
        } else if (nextLevel(-1)) enter(nextLevel(-1));
      } else if (k === 'down' && n.zoom === 'near' && nextLevel(1)) enter(nextLevel(1));
      else if ((k === 'down' || k === 'back') && n.zoom === 'near') setNav({ ...n, level: 'hang', zoom: 'mid' });
      else setNav({ ...n, mode: 'overview' }); // desde la vista media
    } else if (dir) {
      setNav({ ...n, steps: n.steps + dir });
    } else if (k === 'back') {
      setNav({ ...n, mode: 'rail', selected: null, level: n.zoom === 'mid' ? 'hang' : n.level });
    }
  };

  useEffect(() => {
    const KEYS = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down', Escape: 'back' };
    function onKey(e) {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return; // escribiendo
      if (!KEYS[e.key]) return;
      e.preventDefault();
      act.current(KEYS[e.key]);
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const labelId = nav.mode === 'detail' ? nav.selected : nav.mode === 'rail' ? hoverId : null;
  const shown = items.find((i) => i.id === labelId);
  const shownPl = placed[items.indexOf(shown)];

  // Gestos con el dedo sobre el cuarto (si el dedo cae sobre una prenda, esa prenda se arrastra; ver ClosetRoom):
  //  - en la barra, deslizar a los lados recorre el carrusel siguiendo al dedo
  //  - en vista general cambia de barra; en detalle gira la prenda
  //  - deslizar hacia abajo avanza (acercarse / volver a las prendas); hacia arriba retrocede (zapatos / alejarse / soltar),
  //    como jalar la vista hacia uno
  const gesture = useRef({ onItem: false }).current;
  const swipe = useRef(null);
  function touchDown(e) {
    if (e.pointerType !== 'touch') return;
    if (gesture.onItem) { gesture.onItem = false; return; }
    // vista media: si el dedo empieza en el piso, deslizar a los lados cambia de pared (no recorre la barra)
    const nv = live.current.nav, box = e.currentTarget.getBoundingClientRect();
    const floor = nv.mode === 'rail' && nv.zoom === 'mid' && gesture.floorY != null && e.clientY - box.top > gesture.floorY * box.height;
    swipe.current = { id: e.pointerId, x: e.clientX, y: e.clientY, target: scroll.target, axis: null, floor };
  }
  function touchMove(e) {
    const g = swipe.current;
    if (!g || e.pointerId !== g.id) return;
    const dx = e.clientX - g.x, dy = e.clientY - g.y;
    if (!g.axis && Math.hypot(dx, dy) > 12) g.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
    // en la vista media se ve más barra: cada pixel recorre más
    const nv = live.current.nav;
    if (g.axis === 'x' && nv.mode === 'rail' && !g.floor) scroll.target = clamp(g.target - dx * (nv.zoom === 'mid' ? 0.008 : 0.004), live.current.range);
  }
  function touchUp(e) {
    const g = swipe.current;
    if (!g || e.pointerId !== g.id) return;
    swipe.current = null;
    const dx = e.clientX - g.x, dy = e.clientY - g.y, mode = live.current.nav.mode;
    // piso de la vista media: de derecha a izquierda gira a la pared de la derecha, y al revés (como en la vista lejana)
    if (g.floor && g.axis === 'x' && Math.abs(dx) > 40) {
      goWall((live.current.nav.rail + (dx < 0 ? 1 : -1) + RAILS.length) % RAILS.length);
      return;
    }
    // detalle: de derecha a izquierda gira a la derecha (como empujar la prenda), al revés que cambiar de barra
    if (g.axis === 'x' && mode !== 'rail' && Math.abs(dx) > 40) act.current((dx < 0) === (mode === 'detail') ? 'left' : 'right');
    if (g.axis === 'y' && Math.abs(dy) > 40) act.current(dy > 0 ? 'up' : mode === 'detail' ? 'back' : 'down');
  }

  return (
    <div className="flex h-[100dvh] flex-col bg-slate-950 text-slate-100">
      <header className="z-10 flex items-center justify-between gap-3 border-b border-slate-800 bg-slate-950/90 px-4 py-3 backdrop-blur sm:px-6">
        <h1 className="shrink-0 bg-gradient-to-r from-pink-400 to-violet-400 bg-clip-text text-xl font-bold text-transparent">
          OnDressMe
        </h1>
        <div className="flex min-w-0 flex-1 items-center justify-end gap-2">
          {/* el buscador toma el espacio libre del header; su lista sale justo debajo, del mismo ancho */}
          <div className="relative min-w-0 max-w-sm flex-1">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && results[0]) goTo(results[0]);
                if (e.key === 'Escape') { setQuery(''); e.target.blur(); }
              }}
              placeholder="Buscar prenda…"
              aria-label="Buscar prenda"
              className="w-full rounded-full border border-slate-700 bg-slate-900 py-1.5 pl-9 pr-3 text-sm outline-none focus:border-violet-500"
            />
            {query.trim() && (
              <ul className="absolute inset-x-0 z-20 mt-2 overflow-hidden rounded-xl border border-slate-700 bg-slate-900 text-sm shadow-xl">
                {results.map((i) => (
                  <li key={i.id}>
                    <button type="button" onClick={() => goTo(i)} className="block w-full truncate px-4 py-2 text-left hover:bg-slate-800">{i.name}</button>
                  </li>
                ))}
                {!results.length && <li className="px-4 py-2 text-slate-400">Sin resultados</li>}
              </ul>
            )}
          </div>
          <button
            type="button"
            aria-label="Opciones"
            onClick={() => setOptions(true)}
            className="shrink-0 rounded-lg p-1.5 text-slate-200 hover:bg-slate-800 hover:text-violet-300"
          >
            <Settings size={24} />
          </button>
        </div>
      </header>

      <main
        className="relative min-h-0 flex-1 touch-none"
        onPointerDown={touchDown}
        onPointerMove={touchMove}
        onPointerUp={touchUp}
        onPointerCancel={() => { swipe.current = null; }}
        onWheel={(e) => {
          if (live.current.nav.mode === 'rail') scroll.target = clamp(scroll.target + (e.deltaX + e.deltaY) * 0.003, live.current.range);
        }}
      >
        <Canvas camera={{ fov: 60, near: 0.05 }}>
          <ClosetRoom
            items={items}
            nav={nav}
            scroll={scroll}
            motion={motion}
            gesture={gesture}
            look={look}
            bodyUrl={bodyOn ? bodyUrl : null}
            onSelect={(id) => setNav((n) => {
              if (n.mode !== 'rail') return n;
              const item = items.find((i) => i.id === id); // en vista media se puede abrir algo del piso o colgado
              return { ...n, mode: 'detail', selected: id, steps: 0, level: item ? itemLevel(item) : 'hang' };
            })}
            onHover={setHoverId}
            onMove={move}
            onGarmentError={remove}
          />
        </Canvas>

        {!items.length && (
          <button
            type="button"
            onClick={() => setPanel(true)}
            className="absolute left-1/2 top-6 flex -translate-x-1/2 items-center gap-2 whitespace-nowrap rounded-full bg-violet-600 px-4 py-2 text-sm font-semibold shadow-lg hover:bg-violet-500"
          >
            <SquarePlus size={16} /> Sube tu primera prenda
          </button>
        )}

        {/* datos: en celular pegados al navbar de abajo (se pueden ocultar); en escritorio arriba a la izquierda */}
        {shown && (sheet ? (
          <section
            onPointerDown={(e) => e.stopPropagation()}
            className="absolute inset-x-0 bottom-0 rounded-t-xl border border-b-0 border-slate-800 bg-slate-900/90 px-4 pb-3 pt-2 backdrop-blur md:inset-x-auto md:bottom-auto md:left-4 md:top-4 md:w-72 md:rounded-xl md:border-b md:p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">Datos de la prenda</h2>
              <button type="button" aria-label="Ocultar datos de la prenda" onClick={() => setSheet(false)} className="-mr-1 rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100">
                <PanelBottomClose size={18} />
              </button>
            </div>
            <p className="break-words font-semibold md:mt-2 md:text-lg">{shown.name}</p>
            <div className="flex items-end gap-2">
            <dl className="mt-1.5 grid flex-1 grid-cols-[auto_1fr] gap-x-4 gap-y-0.5 text-xs md:mt-3 md:gap-y-1.5 md:text-sm">
              <dt className="text-slate-400">Tipo</dt><dd>{CUTS[shown.cut]?.label}</dd>
              <dt className="text-slate-400">Formato</dt><dd>{shown.ext.toUpperCase()} · {(shown.size / 1048576).toFixed(2)} MB</dd>
              <dt className="text-slate-400">Pared</dt><dd>{shownPl.rail + 1} · {WALLS[shownPl.rail]}{ROW_NAMES[shownPl.row] ? ` (${ROW_NAMES[shownPl.row]})` : ''}</dd>
              <dt className="text-slate-400">Posición</dt><dd>{shownPl.n + 1}</dd>
            </dl>
            {/* en detalle: eliminar la prenda abierta (abajo a la derecha del panel) */}
            {nav.mode === 'detail' && (
              <button
                type="button"
                aria-label={`Editar nombre de ${shown.name}`}
                onClick={() => setRenaming(shown)}
                className="-mb-1 shrink-0 rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-violet-300"
              >
                <SquarePen size={18} />
              </button>
            )}
            {nav.mode === 'detail' && (
              <button
                type="button"
                aria-label={`Eliminar ${shown.name}`}
                onClick={() => setConfirmDel(shown)}
                className="-mb-1 -mr-1 shrink-0 rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-red-300"
              >
                <Trash2 size={18} />
              </button>
            )}
            </div>
          </section>
        ) : (
          <button
            type="button"
            aria-label="Mostrar datos de la prenda"
            onPointerDown={(e) => e.stopPropagation()}
            onClick={() => setSheet(true)}
            className="absolute bottom-0 right-3 flex items-center gap-1.5 rounded-t-lg border border-b-0 border-slate-800 bg-slate-900/90 px-3 py-1.5 text-xs text-slate-300 backdrop-blur hover:text-slate-100 md:bottom-auto md:left-4 md:right-auto md:top-4 md:rounded-lg md:border-b"
          >
            <PanelBottomOpen size={18} /> Datos
          </button>
        ))}

        <p className="pointer-events-none absolute bottom-4 left-4 hidden rounded-full bg-slate-900/80 px-4 py-2 text-xs text-slate-300 md:block">
          {HINTS[nav.mode !== 'rail' ? nav.mode : nav.zoom === 'mid' ? 'mid' : nav.level !== 'hang' ? 'floor' : 'rail']}
        </p>

        {/* vista lejana: pestaña del panel del outfit en la orilla derecha */}
        {nav.mode === 'overview' && (
          <OutfitPanel
            open={outfitOpen}
            onToggle={() => setOutfitOpen((o) => !o)}
            bodyOn={bodyOn}
            onToggleBody={() => setBodyOn((b) => !b)}
            items={items}
            outfit={outfit}
            onPick={(s, id) => setOutfit((o) => {
              const next = { ...o };
              if (id) next[s] = id; else delete next[s];
              return next;
            })}
            onUpload={(s, files) => { setOutfitTarget(s); setPending(files); }}
          />
        )}

        {/* en detalle: salir y devolver la prenda a su lugar (igual que Esc) */}
        {nav.mode === 'detail' && (
          <button
            type="button"
            aria-label="Cerrar vista de detalle"
            onPointerDown={(e) => e.stopPropagation()}
            onClick={() => act.current('back')}
            className="absolute right-3 top-3 rounded-full border border-slate-700 bg-slate-900/80 p-2 text-slate-200 shadow-lg backdrop-blur hover:bg-slate-800 hover:text-white"
          >
            <X size={20} />
          </button>
        )}
      </main>

      {/* navegación entre secciones, abajo como en una app */}
      <nav className="z-10 flex border-t border-slate-800 bg-slate-950 pb-[env(safe-area-inset-bottom)]">
        <a href="#" className="flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] text-slate-400 hover:text-slate-100">
          <PersonStanding size={24} /> Probador
        </a>
        <WallNavButton wall={nav.rail} onPick={goWall} onUpload={() => setPanel(true)} />
      </nav>

      {options && (
        <SettingsPanel
          settings={look}
          onChange={setLook}
          items={items}
          wall={nav.rail}
          onUpload={() => { setOptions(false); setPanel(true); }}
          onRemove={(id) => setConfirmDel(items.find((i) => i.id === id))}
          onClose={() => setOptions(false)}
        />
      )}

      {panel && (
        <div
          className="fixed inset-0 z-20 flex items-center justify-center bg-slate-950/70 p-4"
          onClick={(e) => { if (e.target === e.currentTarget) setPanel(false); }}
          onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setPanel(false); } }}
        >
          <section role="dialog" aria-modal="true" aria-label="Mi closet" className="w-full max-w-sm rounded-xl border border-slate-700 bg-slate-900 p-5 shadow-2xl">
            <div className="mb-4 flex items-center gap-2">
              <button type="button" aria-label="Regresar a opciones" onClick={() => { setPanel(false); setOptions(true); }} className="-ml-1 rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100">
                <ChevronLeft size={18} />
              </button>
              <h2 className="flex flex-1 items-center gap-2 font-semibold"><Shirt size={17} /> Mi closet</h2>
              <button type="button" aria-label="Cerrar" onClick={() => setPanel(false)} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100">
                <X size={18} />
              </button>
            </div>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-violet-600 px-4 py-2.5 text-sm font-semibold hover:bg-violet-500">
              <Upload size={16} /> Subir prenda (.glb / .obj)
              <input
                type="file"
                accept=".glb,.obj"
                multiple
                hidden
                onChange={(e) => {
                  setPending([...e.target.files].filter((f) => /\.(glb|obj)$/i.test(f.name)));
                  e.target.value = '';
                  setPanel(false);
                }}
              />
            </label>
            {/* body de SAM 3D Body: por ahora se sube aquí el .glb que se descarga en el Probador */}
            <label className="mt-2 flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-violet-500/70 px-4 py-2.5 text-sm font-semibold text-violet-200 hover:bg-violet-600/20">
              <PersonStanding size={16} /> Generar maniquí
              <input
                type="file"
                accept=".glb"
                hidden
                onChange={(e) => {
                  const f = e.target.files[0];
                  e.target.value = '';
                  if (!f) return;
                  saveBody(f).catch(() => {}); // sin espacio o en modo privado: solo dura esta sesión
                  setBodyUrl((old) => { if (old) URL.revokeObjectURL(old); return URL.createObjectURL(f); });
                  setPanel(false);
                  setBodyOn(true);
                  setNav((n) => ({ ...n, mode: 'overview', rail: START_RAIL, selected: null })); // se ve en la vista lejana de camisas
                }}
              />
            </label>
            <p className="mt-1.5 text-center text-xs text-slate-400">
              {bodyUrl ? 'Ya tienes un maniquí; subir otro lo reemplaza.' : 'Sube el .glb del maniquí que descargas en el Probador.'}
            </p>
          </section>
        </div>
      )}

      {confirmDel && (
        <div
          className="fixed inset-0 z-40 flex items-center justify-center bg-slate-950/70 p-4"
          onClick={(e) => { if (e.target === e.currentTarget) setConfirmDel(null); }}
          onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setConfirmDel(null); } }}
        >
          <section role="alertdialog" aria-modal="true" aria-label="Confirmar borrado" className="w-full max-w-xs rounded-xl border border-slate-700 bg-slate-900 p-5 shadow-2xl">
            <p className="flex items-start gap-2 text-sm">
              <Trash2 size={18} className="mt-0.5 shrink-0 text-red-300" />
              <span>¿Seguro de borrar <strong className="break-words">"{confirmDel.name}"</strong>?</span>
            </p>
            <div className="mt-5 flex justify-end gap-2 text-sm">
              <button type="button" autoFocus onClick={() => setConfirmDel(null)} className="rounded-lg px-3 py-2 text-slate-300 hover:bg-slate-800">
                Cancelar
              </button>
              <button type="button" onClick={() => { remove(confirmDel.id); setConfirmDel(null); }} className="rounded-lg bg-red-600 px-3 py-2 font-semibold hover:bg-red-500">
                Sí, borrar
              </button>
            </div>
          </section>
        </div>
      )}

      {renaming && (
        <RenamePrompt item={renaming} onSave={(name) => { rename(renaming.id, name); setRenaming(null); }} onCancel={() => setRenaming(null)} />
      )}

      {pending[0] && (
        <NamePrompt
          key={pending[0].name + pending.length}
          file={pending[0]}
          cuts={outfitTarget ? OUTFIT_SLOTS[outfitTarget].cuts : null}
          onSave={savePending}
          onCancel={() => { if (pending.length === 1) setOutfitTarget(null); setPending((cur) => cur.slice(1)); }}
        />
      )}
    </div>
  );
}
