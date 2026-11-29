import { useEffect, useMemo } from 'react';
import * as THREE from 'three';

const W = 2048, H = 512; // px del lienzo
// Tamaño fijo en todas las vistas: el de "Camisas" llenando la vista media del celular (~2 m de ancho).
const HEIGHT = 1.12; // m de alto del lienzo en la pared (las letras ocupan ~la mitad)
const MAX_W = 2.06; // m: una palabra larga (o una letra ancha) se achica lo justo para caber en ese mismo ancho
const Y = 0.47; // m sobre la barra: centrado entre la barra y el techo (1 m arriba)

// Letras del letrero: fuentes del sistema (sin descargas). En celulares que no tengan una, el navegador usa la de respaldo.
export const SIGN_FONTS = {
  sans: { label: 'Moderna', family: "'Segoe UI', 'Helvetica Neue', Roboto, Arial, sans-serif", weight: 700 },
  rounded: { label: 'Redondeada', family: "'Arial Rounded MT Bold', 'Varela Round', Nunito, 'Segoe UI', sans-serif", weight: 700 },
  serif: { label: 'Clásica', family: "Georgia, 'Times New Roman', serif", weight: 700 },
  impact: { label: 'Impacto', family: "Impact, 'Arial Black', Haettenschweiler, sans-serif", weight: 400 },
  mono: { label: 'Máquina', family: "'Courier New', Consolas, monospace", weight: 700 },
  script: { label: 'Manuscrita', family: "'Brush Script MT', 'Segoe Script', 'Lucida Handwriting', cursive", weight: 400 },
};

// mezcla de dos colores hex: t = 0 -> a, t = 1 -> b
function mix(a, b, t) {
  return `#${new THREE.Color(a).lerp(new THREE.Color(b), t).getHexString()}`;
}
const rgba = (hex, alpha) => {
  const c = new THREE.Color(hex);
  return `rgba(${Math.round(c.r * 255)}, ${Math.round(c.g * 255)}, ${Math.round(c.b * 255)}, ${alpha})`;
};

// Neón: tubo claro al centro, resplandor del color elegido alrededor y una sombra en relieve sobre la pared.
function drawNeon(g, text, x, y, color) {
  g.save();
  g.shadowColor = 'rgba(30, 10, 50, 0.55)';
  g.shadowBlur = 24; g.shadowOffsetX = 10; g.shadowOffsetY = 14;
  g.fillStyle = rgba(mix(color, '#000000', 0.6), 0.35);
  g.fillText(text, x, y);
  g.restore();

  // resplandor, de amplio a cercano (fuerte: la pared es clara)
  g.lineJoin = 'round';
  const halo = mix(color, '#000000', 0.15);
  for (const [blur, alpha, width] of [[110, 0.9, 22], [60, 1, 18], [28, 1, 16]]) {
    g.save();
    g.shadowColor = rgba(halo, alpha);
    g.shadowBlur = blur;
    g.strokeStyle = halo;
    g.lineWidth = width;
    g.strokeText(text, x, y);
    g.restore();
  }
  // el tubo encendido: color, luego más claro y centro blanco
  g.strokeStyle = color; g.lineWidth = 15; g.strokeText(text, x, y);
  g.strokeStyle = mix(color, '#ffffff', 0.55); g.lineWidth = 8; g.strokeText(text, x, y);
  g.strokeStyle = '#ffffff'; g.lineWidth = 3; g.strokeText(text, x, y);
}

// Metálico: letras sólidas con degradado de metal pulido (franja clara y oscura), teñidas del color elegido,
// con borde fino y sombra proyectada sobre la pared, como letras de metal montadas.
function drawMetal(g, text, x, y, color, fontPx) {
  const base = mix('#b8b8b8', color, 0.6); // metal teñido del color elegido
  const top = y - fontPx * 0.4, bottom = y + fontPx * 0.4;
  const grad = g.createLinearGradient(0, top, 0, bottom);
  grad.addColorStop(0, mix(base, '#ffffff', 0.85));
  grad.addColorStop(0.42, mix(base, '#ffffff', 0.45));
  grad.addColorStop(0.5, mix(base, '#000000', 0.25));
  grad.addColorStop(0.62, mix(base, '#ffffff', 0.15));
  grad.addColorStop(1, mix(base, '#ffffff', 0.6));

  g.save();
  g.shadowColor = 'rgba(0, 0, 0, 0.45)';
  g.shadowBlur = 22; g.shadowOffsetX = 12; g.shadowOffsetY = 16;
  g.fillStyle = mix(base, '#000000', 0.4);
  g.fillText(text, x, y);
  g.restore();
  g.fillStyle = grad;
  g.fillText(text, x, y);
  g.lineJoin = 'round';
  g.strokeStyle = mix(base, '#000000', 0.35); g.lineWidth = 3; g.strokeText(text, x, y);
}

// Dibuja el letrero en un lienzo de 2048x512 (también lo usa la vista previa de Opciones). Devuelve qué fracción del
// ancho ocupan las letras.
export function paintSign(c, text, fontKey, color, finish) {
  const f = SIGN_FONTS[fontKey] || SIGN_FONTS.sans;
  const fontPx = 250;
  c.width = W; c.height = H;
  const g = c.getContext('2d');
  g.clearRect(0, 0, W, H);
  g.font = `${f.weight} ${fontPx}px ${f.family}`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const x = W / 2, y = H / 2;
  if (finish === 'metal') drawMetal(g, text, x, y, color, fontPx);
  else drawNeon(g, text, x, y, color);
  return g.measureText(text).width / W;
}

function drawSign(text, fontKey, color, finish) {
  const c = document.createElement('canvas');
  const frac = paintSign(c, text, fontKey, color, finish);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return { tex, frac };
}

// Letrero centrado sobre la barra, pegado a la pared (en el marco local de la barra: la pared está a 30 cm detrás).
// light: color de la luz del cuarto, o null si está apagada. El neón brilla solo; el metal se ve con la luz que le llega.
export default function WallSign({ text, font = 'sans', color = '#a855f7', finish = 'neon', light = '#ffffff' }) {
  const { tex, frac } = useMemo(() => drawSign(text, font, color, finish), [text, font, color, finish]);
  useEffect(() => () => tex.dispose(), [tex]);
  const k = Math.min(1, MAX_W / (frac * HEIGHT * (W / H)));
  return (
    <group position={[0, Y, -0.28]} scale={k}>
      <mesh renderOrder={1}>
        <planeGeometry args={[HEIGHT * (W / H), HEIGHT]} />
        <meshBasicMaterial map={tex} color={finish === 'metal' ? light || '#141414' : '#ffffff'} transparent depthWrite={false} toneMapped={false} />
      </mesh>
      {/* el neón echa un poco de su luz sobre la pared y la barra; el metal no brilla (la luz se queda en 0 en vez de
          quitarse: cambiar el número de luces obliga a recompilar los materiales de toda la escena) */}
      <pointLight position={[0, 0, 0.25]} color={color} intensity={finish === 'neon' ? 0.9 : 0} distance={2.2} decay={2} />
    </group>
  );
}
