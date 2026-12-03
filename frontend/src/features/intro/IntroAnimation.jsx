import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { HANGER_PATH, LOGO_HOLE, LOGO_SIZE, N_PATH, O_PATH } from './logoPaths.js';
import './IntroAnimation.css';

// Animación de entrada: el gancho está quieto; la O y la N caen desde arriba, cuelgan y se balancean hasta detenerse.
// Luego la cámara se acerca al logo y lo atraviesa por el hueco de debajo del gancho, como si cruzara una máscara, y la
// página aparece por ese hueco. En tema oscuro los colores se invierten. Corre una vez por cada carga de la página
// (un toque o una tecla acortan el viaje). Todo es vectorial, así que se mantiene nítido al acercarse.
const FALL_AT = 800; // ms: el gancho se ve solo antes de que caigan las letras
const SETTLE_AT = FALL_AT + 2800; // caída (~0.8 s) + balanceo (~2 s)
const ZOOM_MS = 1700;
const SKIP_MS = 650;

let played = false;

const easeInQuad = (t) => t * t;
const smooth = (t) => t * t * (3 - 2 * t);
const clamp01 = (t) => Math.max(0, Math.min(1, t));

export default function IntroAnimation() {
  const [phase, setPhase] = useState(played ? 'done' : 'float'); // float -> fall -> zoom -> done
  const [dark] = useState(() => localStorage.getItem('ondressme-theme') === 'dark');
  const svgRef = useRef(null);
  const holeRef = useRef(null);
  const frameRef = useRef(0);
  const zoomingRef = useRef(false);

  const reduceMotion = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  // Cámara: ventana (viewBox) centrada en el logo; al acercarla se encoge hasta el hueco.
  function applyCamera(progress, viewport) {
    const svg = svgRef.current;
    const hole = holeRef.current;
    if (!svg || !hole) return;
    const { vw, vh } = viewport;
    const aspect = vh / vw;
    const logoPx = Math.min(Math.max(150, vw * 0.46), 230);
    const startW = vw / (logoPx / LOGO_SIZE.width);
    // Ancho final: la ventana (con su diagonal) cabe dentro del hueco, así no queda nada del logo a la vista.
    const finalW = (2 * LOGO_HOLE.radius * 0.8) / Math.sqrt(1 + aspect * aspect);
    const e = easeInQuad(progress); // la cámara acelera al acercarse
    const w = startW * Math.exp(Math.log(finalW / startW) * e);
    const h = w * aspect;
    const startC = { x: LOGO_SIZE.width / 2, y: LOGO_SIZE.height / 2 };
    const move = smooth(clamp01(progress / 0.8)); // se desliza hacia el hueco mientras se acerca
    const cx = startC.x + (LOGO_HOLE.x - startC.x) * move;
    const cy = startC.y + (LOGO_HOLE.y - startC.y) * move;
    svg.setAttribute('viewBox', `${cx - w / 2} ${cy - h / 2} ${w} ${h}`);
    // El hueco de la máscara se abre en el centro del hueco del logo mientras la cámara se acerca.
    hole.setAttribute('r', String(LOGO_HOLE.radius * 0.9 * smooth(clamp01((progress - 0.12) / 0.4))));
  }

  useLayoutEffect(() => {
    if (phase === 'done') return;
    applyCamera(0, { vw: window.innerWidth, vh: window.innerHeight });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (phase === 'done') return undefined;
    if (reduceMotion) {
      played = true;
      setPhase('done');
      return undefined;
    }
    const timers = [setTimeout(() => setPhase('fall'), FALL_AT), setTimeout(() => startZoom(ZOOM_MS), SETTLE_AT)];
    const skip = () => startZoom(SKIP_MS);
    window.addEventListener('pointerdown', skip, { once: true });
    window.addEventListener('keydown', skip, { once: true });
    const onResize = () => !zoomingRef.current && applyCamera(0, { vw: window.innerWidth, vh: window.innerHeight });
    window.addEventListener('resize', onResize);
    return () => {
      timers.forEach(clearTimeout);
      cancelAnimationFrame(frameRef.current);
      window.removeEventListener('pointerdown', skip);
      window.removeEventListener('keydown', skip);
      window.removeEventListener('resize', onResize);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function startZoom(duration) {
    if (zoomingRef.current) return;
    zoomingRef.current = true;
    setPhase('zoom');
    const viewport = { vw: window.innerWidth, vh: window.innerHeight };
    const t0 = performance.now();
    const tick = (now) => {
      const progress = clamp01((now - t0) / duration);
      applyCamera(progress, viewport);
      if (progress < 1) {
        frameRef.current = requestAnimationFrame(tick);
      } else {
        played = true;
        setPhase('done');
      }
    };
    frameRef.current = requestAnimationFrame(tick);
  }

  if (phase === 'done') return null;

  const bg = dark ? '#000000' : '#ffffff';
  const ink = dark ? '#ffffff' : '#000000';
  const falling = phase !== 'float';

  return (
    <div className={`intro intro-${phase}`} aria-hidden="true">
      <svg ref={svgRef} className="intro-svg" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid meet">
        <defs>
          {/* La máscara deja pasar la página por el hueco del logo */}
          <mask id="intro-hole" maskUnits="userSpaceOnUse" x="-20000" y="-20000" width="40000" height="40000">
            <rect x="-20000" y="-20000" width="40000" height="40000" fill="#fff" />
            <circle ref={holeRef} cx={LOGO_HOLE.x} cy={LOGO_HOLE.y} r="0" fill="#000" />
          </mask>
        </defs>
        <rect x="-20000" y="-20000" width="40000" height="40000" fill={bg} mask="url(#intro-hole)" />
        <g fill={ink} fillRule="evenodd">
          <path d={HANGER_PATH} />
          <path className={`intro-letter intro-o${falling ? ' is-falling' : ''}`} d={O_PATH} />
          <path className={`intro-letter intro-n${falling ? ' is-falling' : ''}`} d={N_PATH} />
        </g>
      </svg>
    </div>
  );
}
