import { Footprints, Gem, Glasses, Shirt, Watch } from 'lucide-react';
import { Belt, Cap, Jacket, Pants } from './icons';
import { CUTS } from './cuts';

// tipos de prenda de una pared que cuelgan (no los accesorios del mueble)
const ofWall = (w) => Object.keys(CUTS).filter((k) => CUTS[k].wall === w && !CUTS[k].spot);

// Contenedores del outfit: qué tipos de prenda acepta cada uno. small: accesorio (contenedor chico, solo ícono).
export const OUTFIT_SLOTS = {
  hat: { label: 'Gorra / sombrero', Icon: Cap, cuts: ['cap', 'hat'] },
  glasses: { label: 'Lentes', Icon: Glasses, cuts: ['glasses'], small: true },
  neck: { label: 'Collar', Icon: Gem, cuts: ['jewelry'], small: true },
  wristL: { label: 'Pulsera (izquierda)', Icon: Watch, cuts: ['bracelet', 'watch'], small: true },
  shirt: { label: 'Camisa', Icon: Shirt, cuts: ofWall(0) },
  jacket: { label: 'Chaqueta', Icon: Jacket, cuts: ofWall(1) },
  wristR: { label: 'Pulsera (derecha)', Icon: Watch, cuts: ['bracelet', 'watch'], small: true },
  belt: { label: 'Cinto', Icon: Belt, cuts: ['belt'], small: true },
  pants: { label: 'Pantalón', Icon: Pants, cuts: ofWall(3) },
  shoes: { label: 'Tenis / zapatos', Icon: Footprints, cuts: ['shoes', 'sandals'] },
};
