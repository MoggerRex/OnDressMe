import { useEffect, useMemo } from 'react';
import * as THREE from 'three';

const W = 2048, H = 512; // px del lienzo
// Tamaño fijo en todas las vistas: el de "Camisas" llenando la vista media del celular (~2 m de ancho).
const HEIGHT = 1.12; // m de alto del lienzo en la pared (las letras ocupan ~la mitad)
const MAX_W = 2.06; // m: una palabra larga se achica lo justo para caber en ese mismo ancho
const Y = 0.47; // m sobre la barra: centrado entre la barra y el techo (1 m arriba)
const FONT = "700 250px 'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

// Letras sobre la pared como un letrero de neón morado (color de OnDressMe): tubo claro al centro, resplandor morado
// alrededor y una sombra en relieve sobre la pared, como letras montadas. Se dibuja en un lienzo: sin fuentes externas.
function drawSign(text) {
  const c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d');
  g.font = FONT;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const x = W / 2, y = H / 2;

  // relieve: sombra de las letras sobre la pared (abajo a la derecha, difusa)
  g.save();
  g.shadowColor = 'rgba(30, 10, 50, 0.55)';
  g.shadowBlur = 24; g.shadowOffsetX = 10; g.shadowOffsetY = 14;
  g.fillStyle = 'rgba(60, 20, 90, 0.35)';
  g.fillText(text, x, y);
  g.restore();

  // resplandor morado, de amplio a cercano (fuerte: la pared es clara)
  g.lineJoin = 'round';
  for (const [blur, alpha, width] of [[110, 0.9, 22], [60, 1, 18], [28, 1, 16]]) {
    g.save();
    g.shadowColor = `rgba(147, 51, 234, ${alpha})`; // purple-600
    g.shadowBlur = blur;
    g.strokeStyle = '#9333ea';
    g.lineWidth = width;
    g.strokeText(text, x, y);
    g.restore();
  }
  // tubo de neón: morado saturado, luego lila y centro blanco (el tubo encendido)
  g.strokeStyle = '#a855f7'; g.lineWidth = 15; g.strokeText(text, x, y); // purple-500
  g.strokeStyle = '#d8b4fe'; g.lineWidth = 8; g.strokeText(text, x, y); // purple-300
  g.strokeStyle = '#ffffff'; g.lineWidth = 3; g.strokeText(text, x, y);

  // ancho real de las letras, como fracción del lienzo (para saber cuánto escalarlo)
  const frac = g.measureText(text).width / W;
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return { tex, frac };
}

// Letrero centrado sobre la barra, pegado a la pared (en el marco local de la barra: la pared está a 30 cm detrás).
export default function WallSign({ text }) {
  const { tex, frac } = useMemo(() => drawSign(text), [text]);
  useEffect(() => () => tex.dispose(), [tex]);
  const k = Math.min(1, MAX_W / (frac * HEIGHT * (W / H)));
  return (
    <group position={[0, Y, -0.28]} scale={k}>
      <mesh renderOrder={1}>
        <planeGeometry args={[HEIGHT * (W / H), HEIGHT]} />
        <meshBasicMaterial map={tex} transparent depthWrite={false} toneMapped={false} />
      </mesh>
      {/* un poco de luz morada que el neón echa sobre la pared y la barra */}
      <pointLight position={[0, 0, 0.25]} color="#a855f7" intensity={0.9} distance={2.2} decay={2} />
    </group>
  );
}
