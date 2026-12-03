import { useRef } from 'react';
import { RotateCcw } from 'lucide-react';
import './BannerColorPicker.css';

// Paleta cromática rectangular (saturación y brillo) con una barra de tono, sin dependencias.
function hexToHsv(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const d = max - min;
  let h = 0;
  if (d) {
    if (max === r) h = ((g - b) / d) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return { h, s: max ? d / max : 0, v: max };
}

function hsvToHex({ h, s, v }) {
  const f = (n) => {
    const k = (n + h / 60) % 6;
    return v - v * s * Math.max(0, Math.min(k, 4 - k, 1));
  };
  return `#${[f(5), f(3), f(1)].map((c) => Math.round(c * 255).toString(16).padStart(2, '0')).join('')}`;
}

const clamp01 = (n) => Math.max(0, Math.min(1, n));

export default function BannerColorPicker({ color, onChange, onReset }) {
  const hsvRef = useRef(null);
  // Si el color guardado es un gris sin tono, se conserva el último tono elegido para que la barra no salte a rojo.
  const current = color ? hexToHsv(color) : { h: hsvRef.current?.h ?? 280, s: 0.55, v: 0.85 };
  if (color && current.s > 0.02) hsvRef.current = { h: current.h };
  const hue = color && current.s <= 0.02 ? hsvRef.current?.h ?? 0 : current.h;

  const dragArea = (event) => {
    const rect = event.currentTarget.getBoundingClientRect();
    onChange(hsvToHex({ h: hue, s: clamp01((event.clientX - rect.left) / rect.width), v: 1 - clamp01((event.clientY - rect.top) / rect.height) }));
  };
  const onAreaDown = (event) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    dragArea(event);
  };
  const onAreaMove = (event) => {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) dragArea(event);
  };

  const onHue = (event) => {
    const h = Number(event.target.value);
    hsvRef.current = { h };
    onChange(hsvToHex({ h, s: color ? current.s || 0.55 : 0.55, v: color ? current.v : 0.85 }));
  };

  const onKey = (event) => {
    const step = event.shiftKey ? 0.1 : 0.02;
    const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    const move = moves[event.key];
    if (!move) return;
    event.preventDefault();
    onChange(hsvToHex({ h: hue, s: clamp01(current.s + move[0]), v: clamp01(current.v + move[1]) }));
  };

  return (
    <div className="bcp">
      <div
        className="bcp-area"
        role="slider"
        tabIndex={0}
        aria-label="Color: saturation and brightness"
        aria-valuetext={color || 'Default gray'}
        style={{ backgroundColor: `hsl(${hue} 100% 50%)` }}
        onPointerDown={onAreaDown}
        onPointerMove={onAreaMove}
        onKeyDown={onKey}
      >
        {color && <span className="bcp-handle" style={{ left: `${current.s * 100}%`, top: `${(1 - current.v) * 100}%`, backgroundColor: color }} />}
      </div>
      <input className="bcp-hue" type="range" min="0" max="360" step="1" value={Math.round(hue)} onChange={onHue} aria-label="Hue" />
      <div className="bcp-footer">
        <span className="bcp-swatch" style={{ backgroundColor: color || '#424242' }} />
        <code>{(color || 'Default gray').toUpperCase()}</code>
        <button type="button" className="bcp-reset" onClick={onReset}>
          <RotateCcw size={13} /> Default gray
        </button>
      </div>
    </div>
  );
}
