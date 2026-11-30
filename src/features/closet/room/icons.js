import { createLucideIcon, Shirt } from 'lucide-react';

// Íconos de las paredes del closet, en el mismo estilo que lucide (24x24, trazo 2, puntas redondas).
// Jacket y Cap vienen de lucide 1.84 (licencia ISC), que este proyecto aún no usa (tiene la 1.66).
// Se copian aquí para no cambiar la dependencia, que comparte el probador.
export const Jacket = createLucideIcon('jacket', [
  ['path', { d: 'M11 2a3 3 0 00-3 3c0 2.6 4 4.4 4 7 0-2.6 4-4.4 4-7a3 3 0 00-3-3', key: '14jn4o' }],
  ['path', { d: 'M12 12v10', key: '1nesaz' }],
  ['path', { d: 'M18 10v10a2 2 0 01-2 2H8a2 2 0 01-2-2V10', key: 'spbmxu' }],
  ['path', { d: 'M18 17h-2', key: '1f2lds' }],
  ['path', { d: 'M18 20h3a1 1 0 001-1V9a7 7 0 00-7-7H9a7 7 0 00-7 7v10a1 1 0 001 1h3', key: '1v3167' }],
  ['path', { d: 'M6 17h2', key: '1xtwvf' }],
]);

export const Cap = createLucideIcon('cap', [
  ['path', { d: 'M11.04 4.017a12 12 0 00-2.631 11.101', key: '1v582w' }],
  ['path', {
    d: 'M5 16c3.298 0 6-3 10-3a8 8 0 016.81 3.799 1.33 1.33 0 01.19.701.5.5 0 01-.5.5c-.732.001-2.04-1.004-3.5-1-3.005.008-5.197 2.982-8 3-2.761 0-5-1.79-5-4-1.5 0-2.543-.664-2.713-1.3A8.5 8.5 0 1119 12.5a8.6 8.6 0 01-.131 1.496',
    key: '1hbig7',
  }],
]);

// Pantalón (lucide no tiene): pretina, bolsas, bragueta y dos piernas rectas, como el ícono de referencia.
export const Pants = createLucideIcon('pants', [
  ['path', { d: 'M7 3h10a1 1 0 011 1l1 16a1 1 0 01-1 1h-3.5a1 1 0 01-1-.9L12 10l-1.5 10.1a1 1 0 01-1 .9H6a1 1 0 01-1-1l1-16a1 1 0 011-1z', key: 'outline' }],
  ['path', { d: 'M6.2 6.5h11.6', key: 'waist' }],
  ['path', { d: 'M12 6.5V10', key: 'fly' }],
  ['path', { d: 'M8.6 6.5c0 1.4-.9 2.4-2.3 2.8', key: 'pocket-l' }],
  ['path', { d: 'M15.4 6.5c0 1.4.9 2.4 2.3 2.8', key: 'pocket-r' }],
]);

// Ícono de cada pared (mismo orden que WALLS y RAILS)
export const WALL_ICONS = [Shirt, Jacket, Cap, Pants];

// Cinto (lucide no tiene): la correa a los lados y la hebilla al centro con su pasador.
export const Belt = createLucideIcon('belt', [
  ['path', { d: 'M2 9h6M2 15h6M16 9h6M16 15h6', key: 'strap' }],
  ['rect', { x: '8', y: '6', width: '8', height: '12', rx: '1.5', key: 'buckle' }],
  ['path', { d: 'M11 12h5', key: 'prong' }],
]);

// Persona con los brazos abiertos en un círculo (lucide 1.84, licencia ISC; este proyecto tiene la 1.66).
export const CirclePersonArmsSpread = createLucideIcon('circle-person-arms-spread', [
  ['path', { d: 'm15 17-3-3', key: 'leg-r' }],
  ['path', { d: 'M8 10s2 1 4 1 4-1 4-1', key: 'arms' }],
  ['path', { d: 'm9 17 3-3v-3', key: 'body' }],
  ['circle', { cx: '12', cy: '12', r: '10', key: 'ring' }],
  ['circle', { cx: '12', cy: '7', r: '.5', fill: 'currentColor', key: 'head' }],
]);
