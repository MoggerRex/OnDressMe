import * as tshirt from './tshirt';
import * as longSleeve from './longSleeve';
import * as buttonShirt from './buttonShirt';
import * as sleeveless from './sleeveless';
import * as tankTop from './tankTop';
import * as jacket from './jacket';
import * as hoodie from './hoodie';
import * as blazer from './blazer';
import * as shoes from './shoes';
import * as sandals from './sandals';
import * as cap from './cap';
import * as hat from './hat';
import * as glasses from './glasses';
import * as watch from './watch';
import * as jewelry from './jewelry';
import * as bracelet from './bracelet';
import * as belt from './belt';
import * as pants from './pants';
import * as jeans from './jeans';
import * as leggings from './leggings';

// Un archivo por tipo de prenda: cada uno decide cómo cuelga (mangas, hombros, etc.) o, si tiene `spot`, en qué lugar
// del mueble de accesorios va (estático).
// `wall` es la pared del closet donde se guarda (ver WALLS).
export const CUTS = {
  tshirt, longSleeve, buttonShirt, sleeveless, tankTop,
  jacket, hoodie, blazer,
  shoes, sandals, cap, hat, glasses, watch, jewelry, bracelet, belt,
  pants, jeans, leggings,
};

// Paredes del closet, numeradas como reloj desde la que se ve al entrar (índice = barra en layout.RAILS)
export const WALLS = ['Camisas y playeras', 'Chaquetas y sudaderas', 'Accesorios y calzado', 'Pantalones'];
// Letrero de neón sobre cada barra
export const WALL_SIGNS = ['Camisas', 'Chaquetas', 'Accesorios', 'Pantalones'];

// Tipo sugerido por el nombre del archivo (el usuario lo puede cambiar al subirlo)
const GUESS = [
  [/tenis|zapat|shoe|sneaker|bota/i, 'shoes'], [/sandal|chancla/i, 'sandals'], [/gorra|(^|[\W_])cap/i, 'cap'],
  [/sombrero|(^|[\W_])hat/i, 'hat'], [/lente|gafa|glasses|sunglass/i, 'glasses'], [/reloj|watch/i, 'watch'],
  [/pulsera|brazalete|bracelet/i, 'bracelet'], [/collar|anillo|joya|arete|necklace/i, 'jewelry'], [/cintur|cinto|belt/i, 'belt'],
  [/legging|licra/i, 'leggings'], [/jean|mezclilla/i, 'jeans'], [/pantal|pant/i, 'pants'],
  [/chaqueta|chamarra|jacket/i, 'jacket'], [/sudadera|hoodie/i, 'hoodie'], [/saco|blazer/i, 'blazer'],
  [/boton|button/i, 'buttonShirt'], [/tirante|tank/i, 'tankTop'], [/sin_?\s?manga|sleeveless/i, 'sleeveless'],
  [/larga|long/i, 'longSleeve'],
];
export const guessCut = (fileName) => GUESS.find(([re]) => re.test(fileName))?.[1] ?? 'tshirt';
