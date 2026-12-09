import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal, flushSync } from 'react-dom';
import Tutorial from '../features/tutorial/Tutorial.jsx';
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronRight,
  Download,
  Heart,
  Mail,
  MessageCircle,
  Moon,
  Plus,
  RotateCcw,
  Rotate3d,
  Search,
  Share2,
  Settings,
  Shirt,
  Palette,
  ShoppingBag,
  Sparkles,
  SquarePen,
  Sun,
  Trash2,
  Upload,
  UserMinus,
  UserPlus,
  UserRound,
  UserRoundCheck,
  UserRoundPlus,
  UserRoundStar,
  UsersRoundCollaboration,
  LogOut,
  UserGroup,
  X,
} from 'lucide-react';
import MannequinScene from '../features/mannequin/MannequinScene.jsx';
import { priorityOf } from '../features/mannequin/layers.js';
import AuthScreen from '../features/auth/AuthScreen.jsx';
import AdminScreen from '../features/admin/AdminScreen.jsx';
import { getCurrentSession, refreshSession, signOut as signOutAccount, updateAccountProfile } from '../services/auth.js';
import ColorimetryFlow from '../features/colorimetry/ColorimetryFlow.jsx';
import { colorimetrySummary, useColorimetryResult } from '../features/colorimetry/useColorimetryResult.js';

// Lucide "person" and "person-height" (the installed lucide-react predates them)
function LucideGlyph({ size = 18, children }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  );
}

function Person({ size }) {
  return (
    <LucideGlyph size={size}>
      <path d="M12 8v6" />
      <path d="m15 21-.578-1.734A26.6 26.6 0 0 0 12 14a26.6 26.6 0 0 0-2.422 5.266L9 21" />
      <path d="M7 13s2.415-5 5-5 5 5 5 5" />
      <circle cx="12" cy="4" r="1" fill="currentColor" />
    </LucideGlyph>
  );
}

function PersonHeight({ size }) {
  return (
    <LucideGlyph size={size}>
      <path d="m11 21-.578-1.734A26.6 26.6 0 0 0 8 14a26.6 26.6 0 0 0-2.422 5.266L5 21" />
      <path d="M21 12h-4" />
      <path d="M21 16h-2" />
      <path d="M21 20h-4" />
      <path d="M21 4h-4" />
      <path d="M21 8h-2" />
      <path d="M3 13s2.415-5 5-5 5 5 5 5" />
      <path d="M8 8v6" />
      <circle cx="8" cy="4" r="1" fill="currentColor" />
    </LucideGlyph>
  );
}
import { profileCardStyle, saveProfileCardColor, useProfileCardColor } from '../features/profile-card/profileCardColor.js';
import ClosetJam from '../features/jam/ClosetJam.jsx';
import useJam from '../features/jam/useJam.js';
import BannerColorPicker from '../features/profile-card/BannerColorPicker.jsx';
import useObjectUrl from '../hooks/useObjectUrl.js';
import {
  adjustAvatar,
  createGarmentFromPhotos,
  generateAvatar,
  generateGarment,
  getAvatarState,
  deleteGarmentModel,
  getGarmentModel,
  listWardrobe,
  restoreAvatar,
} from '../services/ondressmeApi.js';
import {
  adoptLegacyDevice,
  bodyKeyOf,
  clearDevice,
  deleteGarment,
  deleteGarmentsOtherThan,
  loadAvatar,
  loadGarments,
  saveAvatar,
  saveGarment,
  selectDeviceAccount,
} from '../services/deviceStore.js';
import {
  acceptConnection,
  createCloudOutfit,
  declineConnection,
  deleteCloudAvatar,
  deleteCloudGarment,
  deleteCloudOutfit,
  downloadCloudAvatar,
  downloadCloudGarment,
  getCloudAvatar,
  getConnections,
  listCloudGarments,
  listCloudOutfits,
  deleteListing,
  listMarketplace,
  listMyListings,
  listingPhotoUrl,
  outfitImageUrl,
  publishListing,
  removeConnection,
  renameCloudOutfit,
  requestConnection,
  searchPeople,
  setListingStatus,
  uploadCloudAvatar,
  uploadCloudGarment,
} from '../services/cloudStore.js';

// Ícono del clóset (ropero de dos puertas), dibujado con el mismo estilo de trazo que los de lucide
function WardrobeIcon({ size = 24, strokeWidth = 2, ...props }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      <rect x="3" y="2" width="18" height="20" rx="2.5" />
      <path d="M12 2v20" />
      <path d="M9 9.5v3" />
      <path d="M15 9.5v3" />
    </svg>
  );
}

// Ícono rectangle-horizontal-plus (no viene en la versión instalada de lucide-react)
function RectangleHorizontalPlus({ size = 24, ...props }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <rect width="20" height="12" x="2" y="6" rx="2" />
      <path d="M12 9v6" />
      <path d="M9 12h6" />
    </svg>
  );
}

// Ícono question-mark (solo el signo; no viene en la versión instalada de lucide-react)
function QuestionMark({ size = 24, ...props }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      <path d="M9.1 8.5a3 3 0 0 1 5.8 1c0 2.2-2.9 2.7-2.9 4.5" />
      <path d="M12 18.5h.01" />
    </svg>
  );
}

const SECTIONS = [
  { id: 'studio', label: 'Studio', icon: Shirt },
  { id: 'closet', label: 'My closet', icon: WardrobeIcon },
  { id: 'marketplace', label: 'Marketplace', icon: ShoppingBag },
  { id: 'profile', label: 'Your profile', icon: UserRound },
];

const CATEGORIES = ['All', 'Tops', 'Bottoms', 'Outerwear', 'Shoes', 'Accessories'];
// Generador 3D (backend-sam3d): la opción del formulario → su tipo, y cómo se muestra cada tipo en el clóset.
const GARMENT_TYPE_IDS = {
  'Short-sleeve T-shirt': 'tshirt',
  'Sleeveless T-shirt': 'tank',
  'Long-sleeve shirt': 'longsleeve',
  Jacket: 'jacket',
  Blazer: 'blazer',
  Pants: 'pants',
  Shorts: 'shorts',
  Skirt: 'skirt',
  Shoes: 'shoes',
};
const GARMENT_3D_INFO = {
  tshirt: { name: 'T-shirt', category: 'Tops', kind: 'knit' },
  tank: { name: 'Sleeveless T-shirt', category: 'Tops', kind: 'knit' },
  longsleeve: { name: 'Long-sleeve shirt', category: 'Tops', kind: 'shirt' },
  jacket: { name: 'Jacket', category: 'Outerwear', kind: 'blazer' },
  blazer: { name: 'Blazer', category: 'Outerwear', kind: 'blazer' },
  pants: { name: 'Pants', category: 'Bottoms', kind: 'trousers' },
  shorts: { name: 'Shorts', category: 'Bottoms', kind: 'trousers' },
  skirt: { name: 'Skirt', category: 'Bottoms', kind: 'skirt' },
  shoes: { name: 'Shoes', category: 'Shoes', kind: 'loafers' },
};
const SIZE_OPTIONS = ['S', 'M', 'L', 'XL'];
const FIT_OR_SIZE_OPTIONS = ['Tight fit', 'Regular fit', 'Relaxed fit', 'Loose fit', 'Size S', 'Size M', 'Size L', 'Size XL', 'One size'];
const FIT_3D_OPTIONS = { Tight: 'tight', Regular: 'regular', Loose: 'loose' };
const JACKET_FRONT_OPTIONS = ['Open', 'Closed'];
const EMPTY_CLOSET_DRAFT = { file: null, backFile: null, meshFile: null, garmentType: '', size: 'M', fit: 'Regular', front: 'Open' };
// Complexión del maniquí SAM 3D: mismos límites que el backend (services/body_shape.py).
const BODY_SHAPE_CONTROLS = [
  { key: 'chest', label: 'Chest and back', min: 0.85, max: 1.4 },
  { key: 'bust', label: 'Bust (cm)', min: 0, max: 11 },
  { key: 'waist', label: 'Waist', min: 0.8, max: 1.35 },
  { key: 'hips', label: 'Hips', min: 0.85, max: 1.4 },
  { key: 'arms', label: 'Arms', min: 0.8, max: 1.7 },
  { key: 'legs', label: 'Legs', min: 0.8, max: 1.5 },
];
const LONG_PRESS_MS = 3000; // mantener presionada una prenda del clóset para que salga su basura
const JOB_DONE_MS = 1800; // la palomita verde se ve un momento y el círculo se va
const RECOVER_EVERY_MS = 5000; // si el celular cortó la espera, se pregunta a la compu por la prenda cada 5 s
const RECOVER_FOR_MS = 20 * 60 * 1000; // … hasta 20 min

// Respuestas del túnel/proxy que cortó la espera (Cloudflare corta a los 100 s): la compu sigue trabajando.
const GATEWAY_STATUSES = new Set([502, 503, 504, 524]);
const SENT_AFTER_MS = 10000; // un corte de red antes de esto: la prenda no llegó a la compu

// La compu sigue haciendo la prenda aunque el celular haya cortado la conexión (pantalla bloqueada, otra app,
// túnel): se espera a que aparezca en su biblioteca una prenda nueva de ese tipo y se descarga.
async function recoverGarment(avatarId, knownIds, garmentType, signal) {
  const deadline = Date.now() + RECOVER_FOR_MS;
  while (Date.now() < deadline && !signal?.aborted) {
    await new Promise((resolve) => { setTimeout(resolve, RECOVER_EVERY_MS); });
    if (signal?.aborted) break;
    try {
      const item = (await listWardrobe(avatarId)).find((candidate) => (
        !knownIds.has(candidate.id)
        && candidate.garment_type === garmentType
        && (garmentType === 'shoes' || candidate.source_filename.endsWith('_foto.glb')) // la versión con fotos
      ));
      if (item) return { item, glb: await getGarmentModel(avatarId, item.id) };
    } catch {
      // sin conexión todavía: se vuelve a intentar
    }
  }
  throw new Error('The connection was lost and the piece did not arrive. Keep the screen on and try again.');
}

// Copia en memoria de un archivo elegido: el navegador no sube un archivo que cambió en disco después de
// elegirlo (OneDrive lo sincroniza, la galería lo mueve) y fetch fallaría sin llegar a enviarlo.
async function inMemory(file) {
  return new File([await file.arrayBuffer()], file.name, { type: file.type, lastModified: file.lastModified });
}

// Miniatura JPEG de la foto frontal: la tarjeta de la prenda la muestra.
async function photoThumbnail(file, side = 320) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, side / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  return canvas.toDataURL('image/jpeg', 0.82);
}

// Las prendas guardadas en el dispositivo para este cuerpo, como tarjetas del clóset (lo más nuevo primero).
// Une la copia del dispositivo con la base de datos: sube lo que solo está aquí (hecho sin conexión o
// de antes de las cuentas), baja lo que se hizo en otro dispositivo y quita lo que se borró en otro lado.
// Para que un dispositivo nuevo no espere a bajarlo todo: `onAvatar` avisa en cuanto el maniquí está listo, y las prendas
// bajan después una por una (primero las que llevaba puestas) avisando con `onGarments` cada vez que llega una.
async function syncWithDatabase(wornIds = [], { onAvatar, onGarments } = {}) {
  let avatar = await loadAvatar();
  let downloaded = false;
  const remote = await getCloudAvatar();
  if (remote && (!avatar || (avatar.synced && avatar.synced !== remote.version))) {
    const files = await downloadCloudAvatar(); // hecho o ajustado en otro dispositivo
    avatar = { ...files, shape: remote.shape, source: remote.source, baseKey: remote.baseKey, synced: remote.version };
    await deleteGarmentsOtherThan(avatar.baseKey);
    await saveAvatar(avatar);
    downloaded = true;
  } else if (avatar && !avatar.synced) {
    const saved = await uploadCloudAvatar(avatar, bodyKeyOf(avatar.baseKey, avatar.shape));
    avatar = { ...avatar, synced: saved.version };
    await saveAvatar(avatar);
  } else if (!remote && avatar) {
    await clearDevice(); // se borró desde otro dispositivo (Borrado temporal)
    return { avatar: null, garments: [], downloaded: true };
  }

  if (avatar) onAvatar?.(avatar, downloaded);

  const remoteGarments = avatar ? await listCloudGarments() : [];
  const remoteIds = new Set(remoteGarments.map((garment) => garment.id));
  for (const record of await loadGarments()) {
    if (record.remoteId && !remoteIds.has(record.remoteId)) {
      await deleteGarment(record.garmentId); // borrada en otro dispositivo
    } else if (!record.remoteId && avatar && record.bodyKey.startsWith(`${avatar.baseKey}|`)) {
      const saved = await uploadCloudGarment(record);
      await saveGarment({ ...record, remoteId: saved.id });
    }
  }
  const known = new Set((await loadGarments()).map((record) => record.remoteId));
  const pending = remoteGarments.filter((item) => !known.has(item.id))
    .sort((a, b) => Number(wornIds.includes(b.id)) - Number(wornIds.includes(a.id))); // lo puesto, primero
  for (const garment of pending) {
    const files = await downloadCloudGarment(garment);
    await saveGarment({
      garmentId: garment.id,
      remoteId: garment.id,
      sam3dId: garment.sam3dId || null,
      bodyKey: garment.bodyKey,
      garmentType: garment.garmentType,
      name: garment.name,
      detail: garment.detail,
      category: garment.category,
      size: garment.size,
      fit: garment.fit,
      image: files.image,
      glb: files.glb,
      createdAt: Date.parse(garment.createdAt),
    });
    onGarments?.(await loadGarments());
  }
  return { avatar, garments: await loadGarments(), downloaded };
}

// Outfit guardado en la cuenta -> tarjeta de "Saved outfits". Sus prendas son ids de la base (remoteId).
function lookFromOutfit(outfit) {
  const count = outfit.garmentIds.length;
  return {
    id: outfit.id,
    title: outfit.name,
    image: outfit.hasImage ? outfitImageUrl(outfit.id) : null,
    detail: `${count} ${count === 1 ? 'piece' : 'pieces'}`,
    garmentIds: outfit.garmentIds,
    colors: [],
  };
}

// Ids de las prendas 3D que llevaba puestas el maniquí de esta cuenta.
const WORN_KEY = 'ondressme.worn';
function readWornIds(accountId) {
  try {
    const ids = JSON.parse(localStorage.getItem(`${WORN_KEY}.${accountId}`) || '[]');
    return Array.isArray(ids) ? ids : [];
  } catch {
    return [];
  }
}

function closetItemsFrom(records, previous) {
  return [...records]
    .sort((a, b) => b.createdAt - a.createdAt)
    .map((record) => {
      const info = GARMENT_3D_INFO[record.garmentType] || { name: 'Garment', category: 'Tops', kind: 'shirt' };
      const old = previous.get(record.garmentId);
      return {
        id: `3d-${record.garmentId}`,
        garmentId: record.garmentId,
        garmentType: record.garmentType,
        name: old?.name || record.name || info.name,
        detail: old?.detail || record.detail || `${info.category} · 3D`,
        category: old?.category || info.category,
        kind: info.kind,
        type: 'garment3d',
        color: '#8e8d77',
        colorTone: 'Neutral',
        seasons: ['Autumn', 'Spring', 'Summer', 'Winter'],
        styles: ['Classic', 'Relaxed', 'Minimal'],
        image: record.image,
        isFavorite: old?.isFavorite,
      };
    });
}
const WARDROBE_CATEGORIES = [...CATEGORIES, 'Favorites'];
const MARKETPLACE_CONDITIONS = {
  new_with_tags: 'New with tags', like_new: 'Like new', very_good: 'Very good', good: 'Good', fair: 'Fair',
};
const MARKETPLACE_SIZES = ['XS', 'S', 'M', 'L', 'XL', 'XXL'];
const MARKETPLACE_SHOE_SIZES = Array.from({ length: 17 }, (_, index) => String(22 + index * 0.5));
const LISTING_STATUSES = [
  { id: 'available', label: 'Available' },
  { id: 'paused', label: 'Paused' },
  { id: 'sold', label: 'Sold' },
];
const EMPTY_LISTING_DRAFT = { garmentId: '', name: '', price: '', size: '', condition: '', description: '' };
const CATEGORY_ART = {
  Tops: { kind: 'knit', color: '#9b9b72' },
  Bottoms: { kind: 'trousers', color: '#c4b8a5' },
  Outerwear: { kind: 'blazer', color: '#765746' },
  Shoes: { kind: 'loafers', color: '#654632' },
  Accessories: { kind: 'hat', color: '#4d5140' },
};
const CATEGORY_ITEM_TYPES = {
  Tops: 'shirt',
  Bottoms: 'pants',
  Outerwear: 'shirt',
  Shoes: 'shoes',
  Accessories: 'accessory',
};

// Quién vende una prenda: el vendedor viene de la API de datos (seller.id).
const sellerKeyOf = (listing) => listing.seller?.id;
const FOLLOWING_STORAGE_KEY = 'ondressme-market-following';

// Conexiones: personas reales de la base de datos. Cada una con sus iniciales y un tono fijo de la paleta.
const MEMBER_ACCENTS = ['#9b7464', '#75806b', '#6f7d8b', '#8e8d77', '#765746', '#727b51'];
const NO_CONNECTIONS = { friends: [], incoming: [], outgoing: [] };
const CONNECTIONS_POLL_MS = 15000;

function memberInitials(name) {
  const words = (name || '?').trim().split(/\s+/);
  return ((words[0]?.[0] || '') + (words.length > 1 ? words[words.length - 1][0] : '')).toUpperCase();
}

function memberAccent(username) {
  let hash = 0;
  for (const char of username || '') hash = (hash * 31 + char.charCodeAt(0)) % 9973;
  return MEMBER_ACCENTS[hash % MEMBER_ACCENTS.length];
}

function connectedSince(value) {
  if (!value) return 'Connected';
  return `Connected since ${new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' }).format(new Date(value))}`;
}

const SHARED_OUTFIT_SEED = [
  { id: 'plan-gallery-opening', title: 'Gallery opening', lookName: 'City neutrals', date: 'Tonight · 7:00 PM', host: 'Amara Lee', members: ['Amara Lee', 'Naomi Brooks'], colors: ['#765746', '#c4b8a5', '#654632'] },
  { id: 'plan-weekend-market', title: 'Weekend market', lookName: 'The olive edit', date: 'Saturday · 11:30 AM', host: 'Luca Moretti', members: ['Luca Moretti'], colors: ['#9b9b72', '#727b51', '#654632'] },
];

const SEED_WARDROBE = [
  { id: 'chocolate-blazer', name: 'Chocolate blazer', detail: 'Outerwear · Relaxed fit', category: 'Outerwear', kind: 'blazer', type: 'shirt', color: '#765746', colorTone: 'Warm', seasons: ['Autumn', 'Winter'], styles: ['Classic', 'Relaxed'] },
  { id: 'wide-leg-trouser', name: 'Wide-leg trouser', detail: 'Bottoms · Regular fit', category: 'Bottoms', kind: 'trousers', type: 'pants', color: '#c4b8a5', colorTone: 'Neutral', seasons: ['Autumn', 'Spring'], styles: ['Classic', 'Relaxed'] },
  { id: 'everyday-knit', name: 'Everyday knit', detail: 'Tops · Relaxed fit', category: 'Tops', kind: 'knit', type: 'shirt', color: '#9b9b72', colorTone: 'Warm', seasons: ['Autumn', 'Spring'], styles: ['Relaxed', 'Minimal'] },
  { id: 'leather-loafers', name: 'Leather loafers', detail: 'Shoes · Size 38', category: 'Shoes', kind: 'loafers', type: 'shoes', color: '#654632', colorTone: 'Warm', seasons: ['Autumn', 'Winter'], styles: ['Classic'] },
  { id: 'ivory-shirt', name: 'Warm white shirt', detail: 'Tops · Relaxed fit', category: 'Tops', kind: 'shirt', type: 'shirt', color: '#e8dfce', colorTone: 'Neutral', seasons: ['Spring', 'Autumn'], styles: ['Classic', 'Minimal'] },
  { id: 'olive-trouser', name: 'Olive trousers', detail: 'Bottoms · Regular fit', category: 'Bottoms', kind: 'trousers', type: 'pants', color: '#727b51', colorTone: 'Warm', seasons: ['Autumn', 'Spring'], styles: ['Relaxed', 'Classic'] },
  { id: 'soft-blue-knit', name: 'Soft blue knit', detail: 'Tops · Regular fit', category: 'Tops', kind: 'knit', type: 'shirt', color: '#8094a0', colorTone: 'Cool', seasons: ['Summer', 'Winter'], styles: ['Minimal', 'Relaxed'] },
  { id: 'gold-earrings', name: 'Gold hoops', detail: 'Accessories · One size', category: 'Accessories', kind: 'earrings', type: 'accessory', color: '#b88e4e', colorTone: 'Warm', seasons: ['Autumn', 'Spring'], styles: ['Classic'] },
  { id: 'soft-cap', name: 'Soft cap', detail: 'Accessories · One size', category: 'Accessories', kind: 'hat', type: 'hat', color: '#4d5140', colorTone: 'Neutral', seasons: ['Autumn', 'Winter'], styles: ['Minimal', 'Relaxed'] },
];

const SAVED_LOOKS = [
  {
    id: 'city-neutrals',
    title: 'City neutrals',
    detail: 'Work · 3 pieces',
    pieces: { shirt: 'chocolate-blazer', pants: 'wide-leg-trouser', shoes: 'leather-loafers' },
    colors: ['#765746', '#c4b8a5', '#654632'],
  },
  {
    id: 'olive-edit',
    title: 'The olive edit',
    detail: 'Weekend · 3 pieces',
    pieces: { shirt: 'everyday-knit', pants: 'olive-trouser', shoes: 'leather-loafers' },
    colors: ['#9b9b72', '#727b51', '#654632'],
  },
];

const DEFAULT_MEASUREMENTS = {
  height: 168,
  weight: 61,
  chest: 86,
  waist: 68,
  hips: 94,
  shoulders: 39,
  bodyFat: 24,
  muscle: 34,
  complexion: 52,
};

const PROFILE_BODY_ADJUSTMENTS = [
  { label: 'Chest and back', min: 70, max: 130, value: 100, output: '100 %' },
  { label: 'Bust (cm)', min: 0, max: 140, value: 0, output: '0.0' },
  { label: 'Waist', min: 70, max: 130, value: 105, output: '105 %' },
  { label: 'Hips', min: 70, max: 130, value: 102, output: '102 %' },
  { label: 'Arms', min: 70, max: 130, value: 109, output: '109 %' },
  { label: 'Legs', min: 70, max: 130, value: 111, output: '111 %' },
];

function getWhatsAppLink(phone, itemName) {
  const phoneDigits = phone.replace(/\D/g, '');
  const message = `Hi, I'm interested in ${itemName}. Is it still available?`;
  return `https://wa.me/${phoneDigits}?text=${encodeURIComponent(message)}`;
}

function GarmentArt({ item }) {
  if (item.image) {
    return <img className="garment-photo" src={item.image} alt="" />;
  }

  return (
    <svg className={`garment-illustration garment-${item.kind}`} viewBox="0 0 160 150" role="img" aria-label={item.name}>
      <ellipse cx="80" cy="135" rx="47" ry="7" fill="#22251f" opacity=".08" />
      {item.kind === 'blazer' && (
        <g>
          <path d="M56 25 68 18h24l12 7 22 17-11 20-12-8 7 69H50l7-69-12 8-11-20z" fill={item.color} />
          <path d="m68 18 12 27 12-27-12-7z" fill="#e6ddcd" />
          <path d="m68 18 12 27-9 13-12-28M92 18 80 45l9 13 12-28" fill="none" stroke="#382c25" strokeWidth="2" opacity=".62" />
          <path d="M80 47v71M60 72h13" fill="none" stroke="#f1e8dc" strokeWidth="1.5" opacity=".55" />
          <circle cx="87" cy="73" r="1.5" fill="#eadfcf" />
          <circle cx="87" cy="84" r="1.5" fill="#eadfcf" />
        </g>
      )}
      {item.kind === 'trousers' && (
        <g>
          <path d="M48 22h64l-4 44-4 60H80l-5-51-6 51H46l-2-60z" fill={item.color} />
          <path d="M48 31h63M76 25l4 50" fill="none" stroke="#51483e" strokeWidth="2" opacity=".55" />
          <path d="M49 65h20M90 65h17" fill="none" stroke="#f0e9dd" strokeWidth="1.5" opacity=".6" />
        </g>
      )}
      {item.kind === 'skirt' && (
        <g>
          <path d="M54 30h52l22 84H32z" fill={item.color} />
          <path d="M55 40h50M68 41l-8 72M80 41v73M92 41l8 72" fill="none" stroke="#51483e" strokeWidth="2" opacity=".45" />
        </g>
      )}
      {item.kind === 'knit' && (
        <g>
          <path d="m57 28 15-10h16l15 10 20 17-12 17-12-8 5 62H56l5-62-12 8-12-17z" fill={item.color} />
          <path d="M72 18c0 11 16 11 16 0M80 31v82" fill="none" stroke="#ece7d9" strokeWidth="2" opacity=".65" />
          <path d="M58 97h45" stroke="#43483a" strokeWidth="2" opacity=".25" />
        </g>
      )}
      {item.kind === 'shirt' && (
        <g>
          <path d="m58 27 14-9h16l14 9 20 17-12 17-12-8 5 62H57l5-62-12 8-12-17z" fill={item.color} />
          <path d="m72 18 8 15 8-15M80 33v79" fill="none" stroke="#867c6d" strokeWidth="2" opacity=".6" />
          <circle cx="84" cy="53" r="1.5" fill="#70685e" />
          <circle cx="84" cy="66" r="1.5" fill="#70685e" />
        </g>
      )}
      {item.kind === 'loafers' && (
        <g>
          <path d="M30 90c15 0 27-16 37-24l22 4 15 24c8 2 17 6 22 14l-2 10H34c-8 0-13-5-13-12 0-7 3-13 9-16z" fill={item.color} />
          <path d="M34 111h89M62 78l13 11M83 76l11 15" fill="none" stroke="#ead7bd" strokeWidth="3" strokeLinecap="round" />
        </g>
      )}
      {item.kind === 'earrings' && (
        <g fill="none" stroke={item.color} strokeWidth="8">
          <circle cx="61" cy="70" r="20" />
          <circle cx="99" cy="70" r="20" />
          <path d="M61 42v8M99 42v8" strokeWidth="5" />
        </g>
      )}
      {item.kind === 'hat' && (
        <g>
          <path d="M45 77c4-26 19-43 39-43s35 17 39 43l-2 10H45z" fill={item.color} />
          <path d="M30 86c10-8 35-12 55-12 24 0 44 5 48 13-9 10-29 15-53 15-22 0-40-5-50-16z" fill={item.color} />
          <path d="M49 82h69" stroke="#f0e9dc" strokeWidth="3" opacity=".35" />
        </g>
      )}
    </svg>
  );
}

// Fila de categorías con la píldora gris que se desliza hasta la categoría elegida (como la barra de abajo)
function CategoryTabs({ categories, active, onSelect }) {
  const rowRef = useRef(null);
  const [pill, setPill] = useState(null);

  useLayoutEffect(() => {
    const row = rowRef.current;
    if (!row) return undefined;
    const measure = () => {
      const tab = row.querySelector('.category-tab.is-active');
      if (tab) setPill({ left: tab.offsetLeft, width: tab.offsetWidth, height: tab.offsetHeight, top: tab.offsetTop });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(row);
    return () => observer.disconnect();
  }, [active, categories]);

  return (
    <div className="category-tabs" role="tablist" aria-label="Wardrobe categories" ref={rowRef}>
      {pill && (
        <span
          className="category-tab-pill"
          aria-hidden="true"
          style={{ width: pill.width, height: pill.height, transform: `translate(${pill.left}px, ${pill.top}px)` }}
        />
      )}
      {categories.map((category) => (
        <button
          key={category}
          className={active === category ? 'category-tab is-active' : 'category-tab'}
          type="button"
          role="tab"
          aria-selected={active === category}
          onClick={() => onSelect(category)}
        >
          <span>{category}</span>
        </button>
      ))}
    </div>
  );
}

function GarmentCard({
  item,
  selected,
  onClick,
  onToggleFavorite,
  editMode = false,
  editSelected = false,
  draft,
  onDraft,
  closetMode = false,
  onPressStart,
  onPressEnd,
  showTrash = false,
  onTrash,
}) {
  const cardContent = (
    <>
      <span className="garment-card-art">
        <GarmentArt item={item} />
        {item.tag && <span className="garment-tag">{item.tag}</span>}
        {selected && <span className="garment-check"><Check size={14} strokeWidth={2.5} /></span>}
      </span>
      <span className="garment-card-copy">
        <span className="garment-card-name">{item.name}</span>
        <span className="garment-card-detail">{closetMode ? item.detail : item.category}</span>
      </span>
    </>
  );

  if (closetMode && editMode && draft) {
    // Modo edición: la tarjeta se selecciona (círculo, como en Saved outfits) y su nombre, categoría y fit/size se editan ahí mismo.
    return (
      <div className={`garment-card closet-garment-card is-editing${editSelected ? ' is-edit-selected' : ''}`}>
        <button
          className="saved-look-open"
          type="button"
          onClick={onClick}
          aria-pressed={editSelected}
          aria-label={`Select ${item.name}`}
        />
        <span className="garment-card-art closet-edit-art">
          <GarmentArt item={item} />
          <span className="saved-look-check" aria-hidden="true">{editSelected && <Check size={13} strokeWidth={3} />}</span>
        </span>
        <span className="garment-card-copy closet-edit-copy">
          <input
            className="saved-look-name-input"
            aria-label={`Name of ${item.name}`}
            value={draft.name}
            onChange={(event) => onDraft({ name: event.target.value })}
          />
          <FormSelect
            label={`Category of ${item.name}`}
            placeholder="Category"
            value={draft.category}
            options={CATEGORIES.filter((category) => category !== 'All')}
            onChange={(category) => onDraft({ category })}
          />
          <FormSelect
            label={`Fit or size of ${item.name}`}
            placeholder="Fit or size"
            value={draft.fitOrSize}
            options={FIT_OR_SIZE_OPTIONS.includes(draft.fitOrSize) || !draft.fitOrSize ? FIT_OR_SIZE_OPTIONS : [draft.fitOrSize, ...FIT_OR_SIZE_OPTIONS]}
            onChange={(fitOrSize) => onDraft({ fitOrSize })}
          />
        </span>
      </div>
    );
  }

  if (closetMode) {
    return (
      <div className={`garment-card closet-garment-card${selected ? ' is-selected' : ''}`}>
        <button
          className="closet-garment-select"
          type="button"
          onClick={onClick}
          aria-pressed={selected}
          onPointerDown={onPressStart}
          onPointerUp={onPressEnd}
          onPointerLeave={onPressEnd}
          onPointerCancel={onPressEnd}
          onContextMenu={(event) => event.preventDefault()}
        >
          {cardContent}
        </button>
        {showTrash && (
          <button
            className="garment-favorite garment-trash"
            type="button"
            aria-label={`Delete ${item.name} from your closet and this device`}
            onClick={onTrash}
          >
            <Trash2 size={15} />
          </button>
        )}
        <button
          className={`garment-favorite${item.isFavorite ? ' is-favorite' : ''}`}
          type="button"
          aria-label={`${item.isFavorite ? 'Remove from' : 'Add to'} favorites: ${item.name}`}
          aria-pressed={Boolean(item.isFavorite)}
          onClick={onToggleFavorite}
        >
          <Heart size={15} fill={item.isFavorite ? 'currentColor' : 'none'} />
        </button>
      </div>
    );
  }

  return (
    <button
      className={`garment-card${selected ? ' is-selected' : ''}`}
      type="button"
      onClick={onClick}
      aria-pressed={selected}
    >
      {cardContent}
    </button>
  );
}

// Posición (0 = primera sección, puede ser fraccionaria) de la bolita del navbar bajo el dedo, en el centro de la bolita.
function navPositionAt(nav, clientX, sectionCount = SECTIONS.length) {
  const box = nav.getBoundingClientRect();
  const style = getComputedStyle(nav);
  const pad = parseFloat(style.paddingLeft) || 0;
  const gap = parseFloat(style.columnGap) || 0;
  const count = sectionCount;
  const itemWidth = (box.width - pad * 2 - gap * (count - 1)) / count;
  const position = (clientX - box.left - pad - itemWidth / 2) / (itemWidth + gap);
  return Math.min(count - 1, Math.max(0, position));
}

// Familias de color para filtrar: cada código hex cae en una familia según su tono, saturación y luminosidad
const COLOR_FAMILIES = [
  { id: 'Black', hex: '#161616' }, { id: 'White', hex: '#ffffff' }, { id: 'Gray', hex: '#9a9a9a' },
  { id: 'Beige', hex: '#d8c7a8' }, { id: 'Brown', hex: '#7a5a3a' }, { id: 'Red', hex: '#d03a35' },
  { id: 'Orange', hex: '#e8872f' }, { id: 'Yellow', hex: '#eccb3c' }, { id: 'Green', hex: '#5d9a53' },
  { id: 'Teal', hex: '#2f9a96' }, { id: 'Blue', hex: '#3d6fc4' }, { id: 'Purple', hex: '#8450b8' },
  { id: 'Pink', hex: '#e68cb5' },
];

function colorFamilyOf(hex) {
  const match = /^#?([0-9a-f]{6})$/i.exec(String(hex || '').trim());
  if (!match) return null;
  const value = parseInt(match[1], 16);
  const r = ((value >> 16) & 255) / 255;
  const g = ((value >> 8) & 255) / 255;
  const b = (value & 255) / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  const d = max - min;
  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  let h = 0;
  if (d !== 0) {
    if (max === r) h = ((g - b) / d) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h = (h * 60 + 360) % 360;
  }
  if (l < 0.13) return 'Black';
  if (l > 0.92 && s < 0.5) return 'White';
  if (s < 0.1) return l > 0.85 ? 'White' : 'Gray';
  if (h >= 20 && h < 55 && s < 0.45 && l >= 0.62) return 'Beige';
  if (h >= 8 && h < 55 && l < 0.5) return 'Brown';
  if (h >= 40 && h < 75 && s < 0.4) return l >= 0.62 ? 'Beige' : 'Green';
  if (h < 15 || h >= 345) return l > 0.72 ? 'Pink' : 'Red';
  if (h < 40) return 'Orange';
  if (h < 70) return 'Yellow';
  if (h < 165) return 'Green';
  if (h < 195) return 'Teal';
  if (h < 255) return 'Blue';
  if (h < 295) return 'Purple';
  return 'Pink';
}

// Color dominante de la foto de una prenda: la familia más frecuente en el centro de la imagen y el promedio de esos píxeles
function dominantColorOfImage(src) {
  return new Promise((resolve) => {
    const image = new Image();
    if (!src.startsWith('data:') && !src.startsWith('blob:')) image.crossOrigin = 'anonymous';
    image.onload = () => {
      try {
        const size = 32;
        const canvas = document.createElement('canvas');
        canvas.width = size;
        canvas.height = size;
        const context = canvas.getContext('2d', { willReadFrequently: true });
        context.drawImage(image, 0, 0, size, size);
        const { data } = context.getImageData(0, 0, size, size);
        const buckets = {};
        for (let y = 8; y < 24; y += 1) {
          for (let x = 8; x < 24; x += 1) {
            const i = (y * size + x) * 4;
            if (data[i + 3] < 128) continue;
            const hex = `#${[data[i], data[i + 1], data[i + 2]].map((v) => v.toString(16).padStart(2, '0')).join('')}`;
            const family = colorFamilyOf(hex);
            const bucket = buckets[family] || (buckets[family] = { n: 0, r: 0, g: 0, b: 0 });
            bucket.n += 1;
            bucket.r += data[i];
            bucket.g += data[i + 1];
            bucket.b += data[i + 2];
          }
        }
        const best = Object.values(buckets).sort((a, b) => b.n - a.n)[0];
        if (!best) return resolve(null);
        resolve(`#${[best.r, best.g, best.b].map((v) => Math.round(v / best.n).toString(16).padStart(2, '0')).join('')}`);
      } catch {
        resolve(null);
      }
    };
    image.onerror = () => resolve(null);
    image.src = src;
  });
}

function FilterSelect({ label, value, options, onChange }) {
  const [isOpen, setIsOpen] = useState(false);
  const selectRef = useRef(null);
  const triggerRef = useRef(null);
  const optionRefs = useRef([]);
  const selectedIndex = Math.max(options.indexOf(value), 0);

  useEffect(() => {
    if (!isOpen) return undefined;

    function closeOnOutsideClick(event) {
      if (!selectRef.current?.contains(event.target)) setIsOpen(false);
    }

    document.addEventListener('pointerdown', closeOnOutsideClick);
    return () => document.removeEventListener('pointerdown', closeOnOutsideClick);
  }, [isOpen]);

  function focusOption(index) {
    requestAnimationFrame(() => optionRefs.current[index]?.focus());
  }

  function handleTriggerKeyDown(event) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    setIsOpen(true);
    focusOption(selectedIndex);
  }

  function handleOptionKeyDown(event, index) {
    if (event.key === 'Escape') {
      event.preventDefault();
      setIsOpen(false);
      triggerRef.current?.focus();
      return;
    }

    const nextIndex = event.key === 'ArrowDown'
      ? (index + 1) % options.length
      : event.key === 'ArrowUp'
        ? (index - 1 + options.length) % options.length
        : event.key === 'Home'
          ? 0
          : event.key === 'End'
            ? options.length - 1
            : null;

    if (nextIndex === null) return;
    event.preventDefault();
    focusOption(nextIndex);
  }

  return (
    <div
      className="filter-select"
      ref={selectRef}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setIsOpen(false);
      }}
    >
      <button
        ref={triggerRef}
        className="filter-select-trigger"
        type="button"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((open) => !open)}
        onKeyDown={handleTriggerKeyDown}
      >
        <span>{value}</span>
        <ChevronDown size={14} aria-hidden="true" />
      </button>
      {isOpen && (
        <div className="filter-select-menu" role="listbox" aria-label={label}>
          {options.map((option, index) => (
            <button
              key={option}
              ref={(element) => { optionRefs.current[index] = element; }}
              className="filter-select-option"
              type="button"
              role="option"
              aria-selected={value === option}
              onClick={() => {
                onChange(option);
                setIsOpen(false);
                triggerRef.current?.focus();
              }}
              onKeyDown={(event) => handleOptionKeyDown(event, index)}
            >
              <span>{option}</span>
              {value === option && <Check size={13} aria-hidden="true" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// Lista desplegable de los formularios: la de HTML la dibuja el sistema y se sale de la pantalla; esta se queda dentro,
// con su propio scroll, y se abre hacia arriba si abajo no hay espacio.
function FormSelect({ label, value, placeholder, options, onChange }) {
  const [menu, setMenu] = useState(null); // { top, left, width, maxHeight } mientras está abierta
  const rootRef = useRef(null);
  const triggerRef = useRef(null);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!menu) return undefined;
    const close = (event) => {
      if (event.type === 'keydown'
        ? event.key === 'Escape'
        : !rootRef.current?.contains(event.target) && !menuRef.current?.contains(event.target)) setMenu(null);
    };
    const closeOnMove = (event) => {
      if (event.type === 'scroll' && menuRef.current?.contains(event.target)) return; // el scroll de la propia lista
      setMenu(null);
    };
    document.addEventListener('pointerdown', close);
    document.addEventListener('keydown', close);
    window.addEventListener('resize', closeOnMove);
    window.addEventListener('scroll', closeOnMove, true);
    return () => {
      document.removeEventListener('pointerdown', close);
      document.removeEventListener('keydown', close);
      window.removeEventListener('resize', closeOnMove);
      window.removeEventListener('scroll', closeOnMove, true);
    };
  }, [menu]);

  function toggle() {
    if (menu) {
      setMenu(null);
      return;
    }
    const rect = triggerRef.current.getBoundingClientRect();
    const below = window.innerHeight - rect.bottom - 12;
    const above = rect.top - 12;
    const wanted = Math.min(options.length * 38 + 10, 260);
    const openUp = below < Math.min(wanted, 170) && above > below;
    const maxHeight = Math.max(110, Math.min(wanted, openUp ? above : below));
    setMenu({ left: rect.left, width: rect.width, maxHeight, ...(openUp ? { bottom: window.innerHeight - rect.top + 4 } : { top: rect.bottom + 4 }) });
  }

  return (
    <div className="form-select" ref={rootRef}>
      <button
        ref={triggerRef}
        className="form-select-trigger"
        type="button"
        aria-haspopup="listbox"
        aria-expanded={Boolean(menu)}
        aria-label={label}
        onClick={toggle}
      >
        <span className={value ? '' : 'is-placeholder'}>{value || placeholder}</span>
        <ChevronDown size={14} aria-hidden="true" />
      </button>
      {menu && createPortal(
        <div ref={menuRef} className="form-select-menu" role="listbox" aria-label={label} style={menu}>
          {options.map((option) => (
            <button
              key={option}
              className="form-select-option"
              type="button"
              role="option"
              aria-selected={value === option}
              onClick={() => {
                onChange(option);
                setMenu(null);
                triggerRef.current?.focus();
              }}
            >
              <span>{option}</span>
              {value === option && <Check size={13} aria-hidden="true" />}
            </button>
          ))}
        </div>,
        document.body,
      )}
    </div>
  );
}

function ProfileAvatar({ photo, name }) {
  return (
    <div className="profile-avatar" aria-label={`${name}'s profile photo`}>
      {photo ? (
        <img src={photo} alt="" />
      ) : (
        <span className="avatar-illustration" aria-hidden="true">
          <span className="avatar-hair" />
          <span className="avatar-face" />
          <span className="avatar-neck" />
          <span className="avatar-shirt" />
        </span>
      )}
      
    </div>
  );
}

// Outfit guardado: picarlo lo viste en Studio. En modo edición (lápiz junto a "Saved outfits") picarlo lo selecciona
// y su nombre se vuelve un campo editable.
function SavedLookCard({ look, onClick, editing = false, draftName, onDraftName, selected = false }) {
  return (
    <div className={`saved-look-card${editing ? ' is-editing' : ''}${selected ? ' is-selected' : ''}`}>
      <button
        className="saved-look-open"
        type="button"
        onClick={onClick}
        aria-pressed={editing ? selected : undefined}
        aria-label={editing ? `Select ${look.title}` : `Wear ${look.title}`}
      />
      <span className="saved-look-art">
        {look.image ? <img className="saved-look-shot" src={look.image} alt="" /> : (
          <>
            <span className="saved-look-person">
              {look.colors.map((color) => <span key={color} style={{ backgroundColor: color }} />)}
            </span>
            <span className="saved-look-heart"><Heart size={15} /></span>
          </>
        )}
        {editing && <span className="saved-look-check" aria-hidden="true">{selected && <Check size={13} strokeWidth={3} />}</span>}
      </span>
      <span className="saved-look-copy">
        {editing ? (
          <input
            className="saved-look-name-input"
            aria-label={`Name of ${look.title}`}
            value={draftName}
            onChange={(event) => onDraftName(event.target.value)}
          />
        ) : <span className="saved-look-title">{look.title}</span>}
        <span className="saved-look-detail">{look.detail}</span>
      </span>
      {!editing && <ChevronRight className="saved-look-arrow" size={17} />}
    </div>
  );
}

export default function Main() {
  const [authUser, setAuthUser] = useState(getCurrentSession);
  const [activeSection, setActiveSection] = useState(() => (
    authUser?.role === 'store' ? 'marketplace' : 'studio'
  ));
  const [isMobileNavVisible, setIsMobileNavVisible] = useState(true);
  const [isDarkMode, setIsDarkMode] = useState(() => localStorage.getItem('ondressme-theme') === 'dark');
  const [wardrobe, setWardrobe] = useState(SEED_WARDROBE);
  const [selectedIds, setSelectedIds] = useState(SAVED_LOOKS[0].pieces);
  const [savedLooks, setSavedLooks] = useState([]); // outfits de la cuenta (base de datos)
  const [lookNotice, setLookNotice] = useState('');
  const [activeCategory, setActiveCategory] = useState('All');
  const [colorFilters, setColorFilters] = useState([]); // familias de color elegidas en el probador y el clóset
  const [itemColors, setItemColors] = useState({}); // color dominante calculado desde la foto: { clave: '#rrggbb' }
  const [wardrobeFiltersOpen, setWardrobeFiltersOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [lightingMode, setLightingMode] = useState('neutral');
  const [lightingPickerOpen, setLightingPickerOpen] = useState(false);
  const [mannequinResetKey, setMannequinResetKey] = useState(0);
  const [profile, setProfile] = useState({ name: authUser?.name || 'Maya Chen', fit: 'Relaxed', style: 'Quiet luxury' });
  const [measurements, setMeasurements] = useState(DEFAULT_MEASUREMENTS);
  const [profilePhoto, setProfilePhoto] = useState(null);
  const profileCardColor = useProfileCardColor();
  const [bannerMenu, setBannerMenu] = useState(null); // null | 'menu' | 'color'
  const bannerActionsRef = useRef(null);
  const [profileBanner, setProfileBanner] = useState(null);
  const [profileBannerError, setProfileBannerError] = useState('');
  const [profileEditorOpen, setProfileEditorOpen] = useState(false);
  const [storeProfileEditorOpen, setStoreProfileEditorOpen] = useState(false);
  const [storeProfileDraft, setStoreProfileDraft] = useState(null);
  const [storeProfileError, setStoreProfileError] = useState('');
  const [colorimetryOpen, setColorimetryOpen] = useState(false);
  const [profileScreenDirection, setProfileScreenDirection] = useState('');
  const [profileDraft, setProfileDraft] = useState(null);
  const [profileError, setProfileError] = useState('');
  const colorimetry = useColorimetryResult(); // resultado del análisis de colorimetría (null hasta que se haga)
  const [closetNotice, setClosetNotice] = useState('');
  const [closetAddOpen, setClosetAddOpen] = useState(false);
  const [closetDraft, setClosetDraft] = useState(EMPTY_CLOSET_DRAFT);
  const [closetAddError, setClosetAddError] = useState('');
  // Prendas que se están haciendo en segundo plano: { id, image, status: 'working' | 'done' | 'error', message }
  const [garmentJobs, setGarmentJobs] = useState([]);
  const closetCreating = garmentJobs.some((job) => job.status === 'working');
  // Maniquí SAM 3D y su clóset 3D: se guardan en el dispositivo (deviceStore); backend-sam3d solo los procesa.
  // avatar: { blob (GLB), state (cuerpo para restaurarlo en el backend), shape, source, baseKey }
  const [avatar, setAvatar] = useState({ blob: null, state: null, shape: null, source: null, baseKey: null });
  const avatarIdRef = useRef(null); // id del cuerpo en el backend; null si aún no se le ha dado (o se reinició)
  const avatarUrl = useObjectUrl(avatar.blob);
  const [avatarPhoto, setAvatarPhoto] = useState(null);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const [avatarMessage, setAvatarMessage] = useState('');
  const [shapeDraft, setShapeDraft] = useState(null);
  const [closet3d, setCloset3d] = useState([]); // prendas del dispositivo hechas para este cuerpo (con su GLB)
  const [wornModels, setWornModels] = useState({}); // { garmentId: GLB }: lo que lleva puesto el maniquí
  const wornReadyRef = useRef(false); // no guardar lo puesto hasta haber leído lo que había guardado
  const [trashItemId, setTrashItemId] = useState(null); // prenda del clóset que muestra su basura
  const [deviceResetOpen, setDeviceResetOpen] = useState(false);
  const avatarPhotoInputRef = useRef(null);
  const uploadMeshInputRef = useRef(null);
  const longPressRef = useRef(null); // { timer, fired }
  // Lo último del clóset y del cuerpo, para las prendas que terminan en segundo plano.
  const closet3dRef = useRef([]);
  const bodyKeyRef = useRef(null);
  useEffect(() => {
    closet3dRef.current = closet3d;
    bodyKeyRef.current = avatar.baseKey ? bodyKeyOf(avatar.baseKey, avatar.shape) : null;
  }, [avatar, closet3d]);
  const [closetEditMode, setClosetEditMode] = useState(false);
  const [closetDrafts, setClosetDrafts] = useState({}); // { id: { name, category, fitOrSize } } mientras se edita el clóset
  const [selectedClosetIds, setSelectedClosetIds] = useState([]);
  const [confirmDeleteCloset, setConfirmDeleteCloset] = useState(false);
  const [savedNotice, setSavedNotice] = useState('');
  const [marketplaceListings, setMarketplaceListings] = useState([]);
  const [myListings, setMyListings] = useState([]);
  const [marketplaceTab, setMarketplaceTab] = useState('browse'); // browse | mine
  const [marketplaceLoading, setMarketplaceLoading] = useState(false);
  const [marketplaceBusy, setMarketplaceBusy] = useState(false);
  const [listingToDelete, setListingToDelete] = useState(null);
  const [garmentPickerOpen, setGarmentPickerOpen] = useState(false);
  const [garmentPickerCategory, setGarmentPickerCategory] = useState('All');
  const [garmentPickerQuery, setGarmentPickerQuery] = useState('');
  const [savedSignature, setSavedSignature] = useState(null); // prendas del último look guardado: si cambian, vuelve "Save look"
  const [wardrobeCollapsed, setWardrobeCollapsed] = useState(false); // panel de ropa oculto (celular): el maniquí ocupa la pantalla
  const wardrobeHandleRef = useRef(null);
  const studioPageRef = useRef(null);
  const collapseRef = useRef(0); // 0 = panel abierto, 1 = oculto (se anima entre los dos)
  const collapseFrameRef = useRef(0);
  const liftRef = useRef(0); // 0 = normal, 1 = panel de ropa subido (el maniquí se encoge para dejarle más espacio)
  const collapseScrollRef = useRef(0); // scroll de la página al abrir el gesto: se recorre a 0 al ocultar y se restaura al abrir
  const [tutorialConfirmOpen, setTutorialConfirmOpen] = useState(false); // ¿volver a ver el tutorial?
  const [tutorialOpen, setTutorialOpen] = useState(false); // recorrido inicial tras registrarse (una sola vez)
  const [bodyPromptOpen, setBodyPromptOpen] = useState(false); // primera vez: pide la foto de cuerpo completo
  const [marketplaceQuery, setMarketplaceQuery] = useState('');
  const [marketSearchOpen, setMarketSearchOpen] = useState(false);
  const [marketFavoritesOnly, setMarketFavoritesOnly] = useState(false); // el catálogo solo muestra las prendas con corazón
  const [followingOpen, setFollowingOpen] = useState(false); // panel lateral con los vendedores que sigues en el Marketplace
  const [followedSellers, setFollowedSellers] = useState(() => { // [{ key, name }]: solo del Marketplace, aparte de las conexiones del Lobby
    try { return JSON.parse(localStorage.getItem(FOLLOWING_STORAGE_KEY)) || []; } catch { return []; }
  });
  const [marketSeller, setMarketSeller] = useState(null); // clave del vendedor cuyas prendas se muestran
  const [followingQuery, setFollowingQuery] = useState('');
  const [followingClosing, setFollowingClosing] = useState(false);
  // categoría y filtros del Marketplace (aparte de los del clóset)
  const [marketCategory, setMarketCategory] = useState('All');
  const [marketColors, setMarketColors] = useState([]);
  const [savedMarketplaceIds, setSavedMarketplaceIds] = useState([]);
  const [selectedMarketplaceListing, setSelectedMarketplaceListing] = useState(null);
  const [marketplaceSellFormOpen, setMarketplaceSellFormOpen] = useState(false);
  const [marketplaceDraft, setMarketplaceDraft] = useState(EMPTY_LISTING_DRAFT);
  const [marketplaceNotice, setMarketplaceNotice] = useState('');
  // El marketplace vive en la base de datos: se carga al abrir la sección y se refresca cada 20 s mientras está abierta.
  useEffect(() => {
    if (!authUser || activeSection !== 'marketplace') return undefined;
    refreshMarketplace({ quiet: false });
    const timer = setInterval(refreshMarketplace, 20000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authUser?.id, activeSection]);
  const [connections, setConnections] = useState(NO_CONNECTIONS); // amigos y solicitudes (base de datos)
  const [peopleQuery, setPeopleQuery] = useState('');
  const [peopleResults, setPeopleResults] = useState([]);
  const [peopleSearching, setPeopleSearching] = useState(false);
  const [connectionBusyId, setConnectionBusyId] = useState(null);
  const [connectionToast, setConnectionToast] = useState(null); // aviso de solicitud nueva
  const [toastPlace, setToastPlace] = useState(null); // { top, right }: debajo de "Save look"
  const [friendToRemove, setFriendToRemove] = useState(null); // amigo por quitar (pide confirmación)
  const notifiedRequestsRef = useRef(new Set());
  const [mobilePeopleSearchOpen, setMobilePeopleSearchOpen] = useState(false);
  const connectionRequestsRef = useRef(null);
  const mobileNotificationsRef = useRef(null);
  const [mobileNotificationsOpen, setMobileNotificationsOpen] = useState(false);
  const [connectionsOpen, setConnectionsOpen] = useState(false);
  const [peopleOpen, setPeopleOpen] = useState(false); // paneles plegables de Community (todos cerrados al inicio)
  const [outfitsOpen, setOutfitsOpen] = useState(false);
  const lobbyStackRef = useRef(null);
  const lobbyRectsRef = useRef({});
  const [communityScope, setCommunityScope] = useState('People'); // qué se busca en Community: Friends, People u Outfits
  const [sharedOutfits, setSharedOutfits] = useState(SHARED_OUTFIT_SEED);
  const [joinedOutfitIds, setJoinedOutfitIds] = useState([]);
  const [showPlanForm, setShowPlanForm] = useState(false);
  const [planDraft, setPlanDraft] = useState({ title: '', lookId: '', date: '' });
  const [lobbyNotice, setLobbyNotice] = useState('');
  const uploadInputRef = useRef(null);
  const uploadBackInputRef = useRef(null);
  const profileAvatarInputRef = useRef(null);
  const profilePhotoInputRef = useRef(null);
  const profileBannerInputRef = useRef(null);
  const previousScrollYRef = useRef(0);
  const mobileNavRef = useRef(null);
  // bolita del navbar: se desliza entre secciones y se puede arrastrar con el dedo (navDrag: posición mientras se arrastra)
  const [navDrag, setNavDrag] = useState(null);
  const navGesture = useRef(null);
  const mobileNavOffsetRef = useRef(0);
  const objectUrlsRef = useRef(new Set());
  const lightingControlRef = useRef(null);
  const studioStageRef = useRef(null);
  const wardrobeFiltersRef = useRef(null);
  const wardrobePullGestureRef = useRef(null);
  const suppressWardrobeClickRef = useRef(false);
  const wardrobeFiltersTriggerRef = useRef(null);
  const [shareImage, setShareImage] = useState(null); // captura del maniquí para compartir (data URL)
  const [savePrompt, setSavePrompt] = useState(null); // { image, name }: panel de guardar look
  const [editingLooks, setEditingLooks] = useState(false); // modo edición de Saved outfits (Profile)
  const [lookDrafts, setLookDrafts] = useState({}); // { id: nombre } mientras se edita
  const [selectedLookIds, setSelectedLookIds] = useState([]);
  const [confirmDeleteLooks, setConfirmDeleteLooks] = useState(false);
  const lightingTriggerRef = useRef(null);
  const lightingHoldTimerRef = useRef(null);

  // La sesión guardada se confirma con la base de datos (pudo vencer o cerrarse en otro dispositivo).
  useEffect(() => {
    if (!getCurrentSession()) return;
    refreshSession().then((account) => setAuthUser(account)).catch(() => {}); // sin conexión: sigue la copia
  }, []);

  // Al entrar a una cuenta: primero el maniquí y la ropa que guarda el dispositivo (abre al instante), luego
  // se ponen al día con la base de datos (lo hecho en otros dispositivos baja, lo hecho aquí sube).
  const accountId = authUser?.role === 'personal' ? authUser.id : null;
  // Closet compartido: lo que llevo puesto (ids de la base) se publica a la jam mientras estoy en una.
  const wornRemoteIds = Object.keys(wornModels)
    .map((id) => closet3d.find((record) => record.garmentId === id)?.remoteId)
    .filter(Boolean)
    .sort();
  const jam = useJam(Boolean(accountId), wornRemoteIds);
  // La jam hace las veces de la pestaña Studio: al entrar a una (o al abrir la página estando en una) se muestra ahí.
  const jamId = jam.jam?.id;
  // Salir de la jam (o que te saquen) siempre regresa a Community (el Lobby).
  const wasInJamRef = useRef(false);
  useEffect(() => {
    if (wasInJamRef.current && !jamId) navigateTo('lobby');
    wasInJamRef.current = Boolean(jamId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jamId]);
  function leaveJam() {
    navigateTo('lobby');
    jam.leave();
  }
  useEffect(() => {
    if (jamId) navigateTo('studio');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jamId]);
  useEffect(() => {
    if (!accountId) return undefined;
    let active = true;
    selectDeviceAccount(accountId);
    const wornApplied = new Set(); // prendas puestas que ya se vistieron (las que llegan después se suman sin pisar lo del usuario)
    function show(saved, records) {
      if (!active || !saved?.glb) return;
      const bodyKey = bodyKeyOf(saved.baseKey, saved.shape);
      const own = records.filter((record) => record.bodyKey === bodyKey);
      setAvatar({ blob: saved.glb, state: saved.state, shape: saved.shape, source: saved.source, baseKey: saved.baseKey });
      setShapeDraft(saved.shape);
      showCloset3d(own);
      // Vuelve a vestir lo que llevaba puesto antes de recargar (si esas prendas siguen en el clóset).
      wearSaved(own);
      wornReadyRef.current = true;
    }
    function wearSaved(own) {
      const worn = readWornIds(accountId);
      const arrived = own.filter((record) => worn.includes(record.garmentId) && !wornApplied.has(record.garmentId));
      arrived.forEach((record) => wornApplied.add(record.garmentId));
      if (arrived.length) {
        setWornModels((current) => ({ ...current, ...Object.fromEntries(arrived.map((record) => [record.garmentId, record.glb])) }));
      }
    }
    (async () => {
      await adoptLegacyDevice();
      show(await loadAvatar(), await loadGarments());
      // Durante la descarga no se guarda lo puesto: aún faltan prendas por llegar y se perdería su registro.
      wornReadyRef.current = false;
      const outfits = listCloudOutfits().then((list) => { if (active) setSavedLooks(list.map(lookFromOutfit)); });
      let ownBody = null;
      const own = (records) => records.filter((record) => record.bodyKey === ownBody);
      const synced = await syncWithDatabase(readWornIds(accountId), {
        onAvatar(saved, downloaded) { // el maniquí aparece ya; las prendas llegan después
          if (!active) return;
          if (downloaded) {
            avatarIdRef.current = null; // otro cuerpo: el servidor 3D lo recibe de nuevo
            wornApplied.clear();
            setWornModels({}); // la ropa puesta era del cuerpo anterior
          }
          ownBody = bodyKeyOf(saved.baseKey, saved.shape);
          setAvatar({ blob: saved.glb, state: saved.state, shape: saved.shape, source: saved.source, baseKey: saved.baseKey });
          setShapeDraft(saved.shape);
        },
        onGarments(records) {
          if (!active || ownBody === null) return;
          showCloset3d(own(records));
          wearSaved(own(records));
        },
      });
      if (!active) return;
      if (synced.downloaded) avatarIdRef.current = null;
      if (synced.avatar) {
        show(synced.avatar, synced.garments);
        const ownIds = new Set(synced.garments
          .filter((record) => record.bodyKey === bodyKeyOf(synced.avatar.baseKey, synced.avatar.shape))
          .map((record) => record.garmentId));
        // Ya está todo: se quita lo puesto que ya no existe y, al cambiar el estado, se guarda lo puesto.
        setWornModels((current) => Object.fromEntries(Object.entries(current).filter(([id]) => ownIds.has(id))));
      } else {
        forgetMannequin();
        setBodyPromptOpen(true); // primera vez: aún no hay cuerpo cargado
      }
      await outfits;
    })().catch((error) => {
      if (!active) return;
      if (error.status === 401) setAuthUser(null);
      else setClosetNotice(`Your closet could not be synced with your account: ${error.message}`);
    });
    return () => {
      active = false;
      setSavedLooks([]); // otra cuenta (o ninguna): sus outfits no son de esta
    };
  }, [accountId]);

  // Conexiones: se consultan al entrar y cada pocos segundos; una solicitud nueva llega como notificación.
  useEffect(() => {
    if (!accountId) {
      setConnections(NO_CONNECTIONS);
      notifiedRequestsRef.current = new Set();
      return undefined;
    }
    let active = true;
    const refresh = () => getConnections()
      .then((data) => { if (active) applyConnections(data); })
      .catch(() => {}); // sin conexión: se intenta en la siguiente vuelta
    refresh();
    const timer = setInterval(refresh, CONNECTIONS_POLL_MS);
    window.addEventListener('focus', refresh);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener('focus', refresh);
    };
  }, [accountId]);

  useEffect(() => {
    if (!connectionToast) return undefined;
    const timer = setTimeout(() => setConnectionToast(null), 9000);
    return () => clearTimeout(timer);
  }, [connectionToast]);

  useEffect(() => {
    if (!mobileNotificationsOpen) return undefined;

    function closeNotifications(event) {
      if (event.type === 'keydown'
        ? event.key === 'Escape'
        : false) {
        setMobileNotificationsOpen(false);
      }
    }

    document.addEventListener('pointerdown', closeNotifications);
    document.addEventListener('keydown', closeNotifications);
    return () => {
      document.removeEventListener('pointerdown', closeNotifications);
      document.removeEventListener('keydown', closeNotifications);
    };
  }, [mobileNotificationsOpen]);

  // La notificación se acomoda justo debajo del botón "Save look" (en otras secciones queda en su lugar por CSS).
  useLayoutEffect(() => {
    if (!connectionToast) return undefined;
    const place = () => {
      const button = document.querySelector('.studio-save-button')?.getBoundingClientRect();
      setToastPlace(button?.width && button.bottom > 0 // si se desplazó fuera de la vista, queda arriba a la derecha
        ? { top: Math.round(button.bottom + 10), right: Math.round(document.documentElement.clientWidth - button.right) }
        : null);
    };
    place();
    window.addEventListener('resize', place);
    window.addEventListener('scroll', place, { passive: true });
    return () => {
      window.removeEventListener('resize', place);
      window.removeEventListener('scroll', place);
    };
  }, [connectionToast, activeSection]);

  // Buscar personas mientras se escribe (desde 2 letras).
  useEffect(() => {
    const query = peopleQuery.trim();
    if (!accountId || query.replace(/^@/, '').length < 2) {
      setPeopleResults([]);
      setPeopleSearching(false);
      return undefined;
    }
    let active = true;
    setPeopleSearching(true);
    const timer = setTimeout(() => {
      searchPeople(query)
        .then((people) => { if (active) setPeopleResults(people); })
        .catch((error) => { if (active) setLobbyNotice(error.message); })
        .finally(() => { if (active) setPeopleSearching(false); });
    }, 300);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [accountId, peopleQuery]);

  // Lo que lleva puesto el maniquí se recuerda en este dispositivo (por cuenta) para que siga puesto al recargar.
  useEffect(() => {
    if (accountId && wornReadyRef.current) {
      localStorage.setItem(`${WORN_KEY}.${accountId}`, JSON.stringify(Object.keys(wornModels)));
    }
  }, [accountId, wornModels]);

  useEffect(() => {
    document.documentElement.dataset.theme = isDarkMode ? 'dark' : 'light';
    localStorage.setItem('ondressme-theme', isDarkMode ? 'dark' : 'light');
  }, [isDarkMode]);

  useEffect(() => {
    if (colorimetryOpen && activeSection === 'profile') {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, [activeSection, colorimetryOpen]);

  useEffect(() => {
    previousScrollYRef.current = window.scrollY;

    function updateMobileNavVisibility() {
      const currentScrollY = window.scrollY;
      const mobileNav = mobileNavRef.current;
      if (!mobileNav) return;

      const maxOffset = mobileNav.offsetHeight;
      const scrollDelta = currentScrollY - previousScrollYRef.current;
      const nextOffset = window.innerWidth > 640 || currentScrollY <= 16
        ? 0
        : Math.max(0, Math.min(maxOffset, mobileNavOffsetRef.current + scrollDelta));

      mobileNavOffsetRef.current = nextOffset;
      mobileNav.style.setProperty('--mobile-nav-offset', `${nextOffset}px`);
      // el desenfoque de abajo (al buscar) baja y sube con el navbar: mismo avance, de 0 (visible) a 1 (escondido)
      document.documentElement.style.setProperty('--mobile-nav-progress', String(maxOffset ? nextOffset / maxOffset : 0));
      setIsMobileNavVisible(nextOffset < maxOffset);
      previousScrollYRef.current = currentScrollY;
    }

    window.addEventListener('scroll', updateMobileNavVisibility, { passive: true });
    window.addEventListener('resize', updateMobileNavVisibility);
    updateMobileNavVisibility();
    return () => {
      window.removeEventListener('scroll', updateMobileNavVisibility);
      window.removeEventListener('resize', updateMobileNavVisibility);
    };
  }, []);

  useEffect(() => {
    localStorage.setItem(FOLLOWING_STORAGE_KEY, JSON.stringify(followedSellers));
  }, [followedSellers]);

  useEffect(() => () => {
    if (lightingHoldTimerRef.current) clearTimeout(lightingHoldTimerRef.current);
    objectUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
  }, []);

  useEffect(() => {
    if (!lightingPickerOpen) return undefined;

    function closePickerOnOutsideClick(event) {
      if (!lightingControlRef.current?.contains(event.target)) {
        setLightingPickerOpen(false);
      }
    }

    function closePickerOnEscape(event) {
      if (event.key === 'Escape') {
        setLightingPickerOpen(false);
        lightingTriggerRef.current?.focus();
      }
    }

    document.addEventListener('pointerdown', closePickerOnOutsideClick);
    document.addEventListener('keydown', closePickerOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closePickerOnOutsideClick);
      document.removeEventListener('keydown', closePickerOnEscape);
    };
  }, [lightingPickerOpen]);

  useEffect(() => {
    if (!wardrobeFiltersOpen) return undefined;

    function closeFiltersOnEscape(event) {
      if (event.key === 'Escape') {
        setWardrobeFiltersOpen(false);
        wardrobeFiltersTriggerRef.current?.focus();
      }
    }

    document.addEventListener('keydown', closeFiltersOnEscape);
    return () => {
      document.removeEventListener('keydown', closeFiltersOnEscape);
    };
  }, [wardrobeFiltersOpen]);

  const selectedGarments = useMemo(() => ({
    shirt: wardrobe.find((item) => item.id === selectedIds.shirt),
    pants: wardrobe.find((item) => item.id === selectedIds.pants),
    shoes: wardrobe.find((item) => item.id === selectedIds.shoes),
    accessory: wardrobe.find((item) => item.id === selectedIds.accessory),
    hat: wardrobe.find((item) => item.id === selectedIds.hat),
  }), [wardrobe, selectedIds]);
  const sceneGarments = useMemo(() => Object.entries(wornModels).map(([id, blob]) => ({
    id,
    blob,
    type: closet3d.find((record) => record.garmentId === id)?.garmentType,
  })), [closet3d, wornModels]);
  const wornItems = wardrobe.filter((item) => item.garmentId && wornModels[item.garmentId]);
  const isItemSelected = (item) => (
    item.garmentId ? Boolean(wornModels[item.garmentId]) : Object.values(selectedIds).includes(item.id)
  );
  // "Saved" mientras las prendas puestas sean las del último look guardado; al cambiar una vuelve a "Save look".
  const lookSignature = wornItems.map((item) => item.garmentId).sort().join('|');
  const lookIsSaved = savedSignature !== null && savedSignature === lookSignature;
  const profilePreviewMeasurements = profileDraft
    ? { ...measurements, height: Number(profileDraft.height) || measurements.height }
    : measurements;

  const filteredWardrobe = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return wardrobe.filter((item) => {
      const matchesCategory = activeCategory === 'All'
        || (activeCategory === 'Favorites' ? item.isFavorite : item.category === activeCategory);
      const matchesSearch = !query || `${item.name} ${item.detail}`.toLowerCase().includes(query);
      const matchesColor = colorFilters.length === 0
        || colorFilters.includes(colorFamilyOf(itemColors[item.id] || item.color));
      return matchesCategory && matchesSearch && matchesColor;
    });
  }, [activeCategory, colorFilters, itemColors, searchQuery, wardrobe]);

  // Calcula el color de las prendas con foto (clóset y Marketplace) para poder filtrar por familia de color
  useEffect(() => {
    const sources = [
      ...wardrobe.filter((item) => item.image).map((item) => [item.id, item.image]),
      ...marketplaceListings.filter((listing) => listing.hasPhoto).map((listing) => [`market-${listing.id}`, listingPhotoUrl(listing.id)]),
    ].filter(([key]) => !(key in itemColors));
    if (sources.length === 0) return undefined;
    let cancelled = false;
    Promise.all(sources.map(async ([key, src]) => [key, await dominantColorOfImage(src)])).then((entries) => {
      if (cancelled) return;
      setItemColors((current) => {
        const next = { ...current };
        entries.forEach(([key, hex]) => { next[key] = hex || ''; });
        return next;
      });
    });
    return () => { cancelled = true; };
  }, [wardrobe, marketplaceListings, itemColors]);

  // Buscar en celular: la barra de búsqueda (junto al título) sube suave hasta el lugar del encabezado y baja al cerrarla
  const searchActive = (activeSection === 'closet' && searchOpen)
    || (activeSection === 'marketplace' && marketSearchOpen)
    || (activeSection === 'lobby' && mobilePeopleSearchOpen);
  useLayoutEffect(() => {
    const heading = document.querySelector('.closet-page .page-heading, .marketplace-page .community-page-heading, .lobby-heading');
    if (!heading) return;
    if (searchActive && window.matchMedia('(max-width: 640px)').matches) {
      heading.style.marginTop = `${-(heading.getBoundingClientRect().top + window.scrollY - 8)}px`;
    } else {
      heading.style.marginTop = '';
    }
  }, [searchActive, activeSection]);

  // Community: al buscar, el bloque de la pestaña elegida sube al inicio y los demás se acomodan; todo se anima (FLIP) y al
  // cerrar la búsqueda cada bloque regresa suave a su lugar
  useLayoutEffect(() => {
    const stack = lobbyStackRef.current;
    if (!stack) {
      lobbyRectsRef.current = {};
      return;
    }
    const blocks = [...stack.querySelectorAll('[data-lobby-block]')];
    blocks.forEach((el) => { el.style.transition = 'none'; el.style.transform = ''; });
    const base = stack.getBoundingClientRect().top;
    const next = {};
    blocks.forEach((el) => {
      const key = el.dataset.lobbyBlock;
      if (el.offsetParent === null) { next[key] = null; return; }
      const top = el.getBoundingClientRect().top - base;
      next[key] = top;
      const prev = lobbyRectsRef.current[key];
      if (typeof prev === 'number' && Math.abs(prev - top) > 1 && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        el.style.transform = `translateY(${prev - top}px)`;
        requestAnimationFrame(() => requestAnimationFrame(() => {
          el.style.transition = 'transform .38s cubic-bezier(.2, .8, .2, 1)';
          el.style.transform = '';
        }));
      }
    });
    lobbyRectsRef.current = next;
  }, [communityScope, mobilePeopleSearchOpen, activeSection]);

  const visibleSections = authUser?.role === 'store'
    ? SECTIONS.filter(({ id }) => id === 'marketplace' || id === 'profile')
    : SECTIONS;

  useEffect(() => {
    if (authUser?.role === 'personal' && localStorage.getItem('ondressme.tutorial') === 'pending') setTutorialOpen(true);
  }, [authUser]);

  function finishTutorial() {
    localStorage.removeItem('ondressme.tutorial');
    setTutorialOpen(false);
    navigateTo('studio');
  }

  function navigateTo(section) {
    collapseScrollRef.current = 0;
    setActiveSection(section);
    setColorimetryOpen(false);
    setProfileScreenDirection('');
    setEditingLooks(false); // salir de Profile cancela la edición de outfits
    setClosetEditMode(false); // salir del clóset cancela la edición
    setMarketSearchOpen(false);
    setFollowingOpen(false);
    setFollowingClosing(false);
    setMarketSeller(null);
    setSelectedClosetIds([]);
    setWardrobeFiltersOpen(false);
    setClosetNotice('');
    setSavedNotice('');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function handleAuthentication(account) {
    setAuthUser(account);
    setProfile((current) => ({ ...current, name: account.name }));
    setProfileBanner(null);
    setProfileBannerError('');
    setActiveSection(account.role === 'store' ? 'marketplace' : 'studio');
    setColorimetryOpen(false);
    setProfileScreenDirection('');
  }

  function handleSignOut() {
    signOutAccount();
    setAuthUser(null);
    setSavedSignature(null);
    setBodyPromptOpen(false);
    forgetMannequin(); // el maniquí es de esa cuenta
    setGarmentJobs([]);
    setProfileBanner(null);
    setProfileBannerError('');
    setActiveSection('studio');
    setColorimetryOpen(false);
    setProfileScreenDirection('');
  }

  function openStoreProfileEditor() {
    setStoreProfileDraft({ name: authUser.name, email: authUser.email, phone: authUser.phone || '' });
    setStoreProfileError('');
    setStoreProfileEditorOpen(true);
  }

  async function saveStoreProfile(event) {
    event.preventDefault();
    try {
      const account = await updateAccountProfile(storeProfileDraft);
      setAuthUser(account);
      setProfile((current) => ({ ...current, name: account.name }));
      setStoreProfileEditorOpen(false);
    } catch (error) {
      setStoreProfileError(error instanceof Error ? error.message : 'Unable to update your profile.');
    }
  }

  // Clóset 3D: las prendas del dispositivo para este cuerpo; las prendas de muestra salen.
  function showCloset3d(records) {
    setCloset3d(records);
    setWardrobe((current) => {
      const previous = new Map(current.filter((item) => item.garmentId).map((item) => [item.garmentId, item]));
      return closetItemsFrom(records, previous);
    });
  }

  // El backend solo guarda el cuerpo en memoria: si se reinició, se le devuelve el que guarda el dispositivo.
  async function reconnectAvatar() {
    if (!avatar.state) throw new Error('Create your mannequin first (Your profile → Edit profile → Your mannequin).');
    avatarIdRef.current = (await restoreAvatar(avatar.state, avatar.shape)).avatarId;
  }

  async function withBackendAvatar(task) {
    if (!avatarIdRef.current) await reconnectAvatar();
    try {
      return await task(avatarIdRef.current);
    } catch (error) {
      if (error.status !== 404) throw error;
      await reconnectAvatar();
      return task(avatarIdRef.current);
    }
  }

  // Guarda el maniquí en el dispositivo y muestra la ropa que ya tiene hecha para ese cuerpo.
  async function keepAvatar(record) {
    record = { ...record, synced: null }; // aún no está en la base de datos
    await saveAvatar(record);
    shareAvatar(record);
    const bodyKey = bodyKeyOf(record.baseKey, record.shape);
    const records = (await loadGarments()).filter((garment) => garment.bodyKey === bodyKey);
    setAvatar({ blob: record.glb, state: record.state, shape: record.shape, source: record.source, baseKey: record.baseKey });
    setShapeDraft(record.shape);
    setWornModels({}); // la ropa puesta estaba ajustada al cuerpo anterior
    showCloset3d(records);
  }

  // Sube el maniquí a la cuenta sin hacer esperar a la página. Sin conexión se queda pendiente y se sube
  // en la próxima sincronización.
  function shareAvatar(record) {
    const bodyKey = bodyKeyOf(record.baseKey, record.shape);
    uploadCloudAvatar(record, bodyKey)
      .then(async (saved) => {
        const latest = await loadAvatar(); // si mientras subía se cambió otra vez, ese cambio sube después
        if (latest && bodyKeyOf(latest.baseKey, latest.shape) === bodyKey) await saveAvatar({ ...latest, synced: saved.version });
      })
      .catch((error) => setAvatarMessage(`Saved on this device; it will be uploaded to your account later (${error.message})`));
  }

  // Sube la prenda a la cuenta en segundo plano (misma idea que shareAvatar).
  function shareGarment(record) {
    uploadCloudGarment(record)
      .then(async (saved) => {
        const current = (await loadGarments()).find((garment) => garment.garmentId === record.garmentId);
        if (!current) {
          await deleteCloudGarment(saved.id); // la borraron mientras subía
          return;
        }
        await saveGarment({ ...current, remoteId: saved.id });
        setCloset3d((records) => records.map((garment) => (
          garment.garmentId === record.garmentId ? { ...garment, remoteId: saved.id } : garment
        )));
      })
      .catch((error) => setClosetNotice(`Saved on this device; it will be uploaded to your account later (${error.message})`));
  }

  // Vestir / quitar una prenda 3D (tanto en Studio como en My closet): su GLB ya está en el dispositivo.
  function toggleWear(item) {
    const record = closet3d.find((garment) => garment.garmentId === item.garmentId);
    setWornModels((current) => {
      if (current[item.garmentId]) {
        const next = { ...current };
        delete next[item.garmentId];
        return next;
      }
      return record ? putOn(current, record.garmentId, record.glb, record.garmentType) : current;
    });
  }

  // Una sola prenda por capa: la nueva reemplaza a la de su misma prioridad
  // (una camisa quita a la otra camisa o a la playera). Un tipo sin capa solo
  // reemplaza a otro de su mismo tipo.
  function putOn(current, garmentId, glb, garmentType) {
    const mine = priorityOf(garmentType);
    const sameLayer = (type) => (mine === undefined ? type === garmentType : priorityOf(type) === mine);
    return {
      ...Object.fromEntries(Object.entries(current).filter(([id]) => (
        !sameLayer(closet3dRef.current.find((other) => other.garmentId === id)?.garmentType)
      ))),
      [garmentId]: glb,
    };
  }

  async function handleGenerateAvatar() {
    if (!avatarPhoto || avatarBusy) return;
    setAvatarBusy(true);
    setAvatarMessage('Generating your mannequin… this can take a few minutes.');
    try {
      const result = await generateAvatar(avatarPhoto);
      if (!result.avatarId) throw new Error('The 3D server needs a restart to link garments to the new mannequin.');
      const state = await getAvatarState(result.avatarId);
      avatarIdRef.current = result.avatarId;
      const baseKey = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
      await deleteGarmentsOtherThan(baseKey); // otra persona: la ropa del maniquí anterior ya no le queda
      await keepAvatar({ glb: result.blob, state, shape: result.shape, source: result.shapeSource, baseKey });
      setAvatarMessage('Your mannequin is ready and saved to your account.');
    } catch (error) {
      setAvatarMessage(error.message);
    } finally {
      setAvatarBusy(false);
    }
  }

  async function handleAdjustAvatar() {
    if (!avatar.state || !shapeDraft || avatarBusy) return;
    setAvatarBusy(true);
    setAvatarMessage('Applying your measurements…');
    try {
      const result = await withBackendAvatar((id) => adjustAvatar(id, shapeDraft));
      avatarIdRef.current = result.avatarId;
      await keepAvatar({ ...avatar, glb: result.blob, shape: result.shape, source: result.shapeSource });
      setAvatarMessage('Measurements applied.');
    } catch (error) {
      setAvatarMessage(error.message);
    } finally {
      setAvatarBusy(false);
    }
  }

  // Quita la prenda del clóset y la borra del dispositivo.
  function deleteCloset3dItem(item) {
    setTrashItemId(null);
    removeClosetItem(item);
  }

  // Borrado temporal: la cuenta (base de datos y este dispositivo) olvida el maniquí y su ropa; se puede
  // generar todo de cero.
  async function resetDevice() {
    setDeviceResetOpen(false);
    await deleteCloudAvatar();
    await clearDevice();
    forgetMannequin();
  }

  // La página deja de mostrar un maniquí (borrado, o se cerró la sesión de su dueño).
  function forgetMannequin() {
    avatarIdRef.current = null;
    wornReadyRef.current = false; // al cerrar sesión se conserva lo que tenía puesto para la próxima vez
    setAvatar({ blob: null, state: null, shape: null, source: null, baseKey: null });
    setShapeDraft(null);
    setAvatarPhoto(null);
    setAvatarMessage('');
    setCloset3d([]);
    setWornModels({});
    setTrashItemId(null);
    setWardrobe(SEED_WARDROBE);
    setSelectedIds(SAVED_LOOKS[0].pieces);
    setClosetNotice('');
  }

  // Mantener presionada una prenda del clóset 3 s: sale su basura. El clic que suelta no la viste.
  function startLongPress(item) {
    clearTimeout(longPressRef.current?.timer);
    longPressRef.current = {
      fired: false,
      timer: setTimeout(() => {
        longPressRef.current.fired = true;
        setTrashItemId(item.id);
      }, LONG_PRESS_MS),
    };
  }

  function cancelLongPress() {
    clearTimeout(longPressRef.current?.timer);
  }

  function pressedClosetItem(item) {
    if (longPressRef.current?.fired) {
      longPressRef.current.fired = false;
      return;
    }
    setTrashItemId(null);
    selectGarment(item);
  }

  function selectGarment(item) {
    if (item.garmentId) {
      toggleWear(item);
      return;
    }
    if (!item.type) return;
    setSelectedIds((current) => {
      if (current[item.type] === item.id) {
        const next = { ...current };
        delete next[item.type];
        return next;
      }
      return { ...current, [item.type]: item.id };
    });
    setSavedNotice('');
  }

  function startLightingHold() {
    if (lightingHoldTimerRef.current) clearTimeout(lightingHoldTimerRef.current);
    lightingHoldTimerRef.current = setTimeout(() => {
      setLightingPickerOpen(true);
      lightingHoldTimerRef.current = null;
    }, 450);
  }

  function cancelLightingHold() {
    if (!lightingHoldTimerRef.current) return;
    clearTimeout(lightingHoldTimerRef.current);
    lightingHoldTimerRef.current = null;
  }

  function resetWardrobeFilters() {
    setActiveCategory('All');
    setColorFilters([]);
    setSearchQuery('');
  }

  // Ponerse un outfit guardado: el maniquí lleva exactamente sus prendas (las que tiene el clóset).
  function applySavedLook(look) {
    const records = look.garmentIds
      .map((id) => closet3d.find((record) => record.remoteId === id))
      .filter(Boolean);
    if (!records.length) {
      setLookNotice(`"${look.title}" has no garments left in your closet.`);
      return;
    }
    setLookNotice(records.length < look.garmentIds.length
      ? `Some garments of "${look.title}" are not in your closet anymore.`
      : '');
    resetWardrobeFilters();
    setWornModels(Object.fromEntries(records.map((record) => [record.garmentId, record.glb])));
    navigateTo('studio');
  }

  // Guardar look: primero sale el panel con el nombre (Outfit N), la captura del maniquí y las prendas puestas.
  function openSaveLook() {
    captureStudioStage((image) => setSavePrompt({ image, name: `Outfit ${savedLooks.length + 1}`, error: '', saving: false }));
  }

  // Modo edición de Saved outfits (como la galería del iPhone): nombres editables, selección y borrar.
  function startEditingLooks() {
    setLookDrafts(Object.fromEntries(savedLooks.map((look) => [look.id, look.title])));
    setSelectedLookIds([]);
    setEditingLooks(true);
  }

  function finishEditingLooks() {
    savedLooks.forEach((look) => {
      const title = lookDrafts[look.id]?.trim().slice(0, 80);
      if (!title || title === look.title) return;
      setSavedLooks((current) => current.map((other) => (other.id === look.id ? { ...other, title } : other)));
      renameCloudOutfit(look.id, title).catch((error) => {
        setLookNotice(`"${title}" could not be renamed: ${error.message}`);
        setSavedLooks((current) => current.map((other) => (other.id === look.id ? { ...other, title: look.title } : other)));
      });
    });
    setEditingLooks(false);
    setSelectedLookIds([]);
  }

  function toggleLookSelection(id) {
    setSelectedLookIds((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));
  }

  function deleteSelectedLooks() {
    const removed = savedLooks.filter((look) => selectedLookIds.includes(look.id));
    setSavedLooks((current) => current.filter((look) => !selectedLookIds.includes(look.id)));
    removed.forEach((look) => deleteCloudOutfit(look.id).catch((error) => {
      setLookNotice(`"${look.title}" could not be deleted: ${error.message}`);
      setSavedLooks((current) => [look, ...current]);
    }));
    setSelectedLookIds([]);
    setConfirmDeleteLooks(false);
  }

  // Guarda el outfit en la cuenta: las prendas 3D que lleva puestas (como referencias) y la captura.
  async function saveCurrentLook(title, image) {
    const remoteIds = wornItems.map((item) => closet3d.find((record) => record.garmentId === item.garmentId)?.remoteId);
    if (!remoteIds.length) throw new Error('Put on garments from your closet first.');
    if (remoteIds.some((id) => !id)) {
      throw new Error('Some garments are still being uploaded to your account. Try again in a moment.');
    }
    const outfit = await createCloudOutfit(title, remoteIds, image);
    setSavedLooks((current) => [lookFromOutfit(outfit), ...current]);
    setSavedSignature(lookSignature);
    setSavedNotice('Look saved to your profile.');
  }

  function openProfileEditor() {
    setProfileDraft({
      name: profile.name,
      email: authUser.email,
      phone: authUser.phone || '',
      username: authUser.username || '',
      fit: profile.fit,
      style: profile.style,
      height: measurements.height,
      weight: measurements.weight,
    });
    setProfileError('');
    setProfileEditorOpen(true);
  }

  async function saveProfile(event) {
    event.preventDefault();
    const name = profileDraft.name.trim();
    const nextMeasurements = {
      ...measurements,
      height: Number(profileDraft.height),
      weight: Number(profileDraft.weight),
    };
    if (!name) {
      setProfileError('Please enter your name.');
      return;
    }
    if (Object.values(nextMeasurements).some((value) => !Number.isFinite(value) || value <= 0)) {
      setProfileError('Enter a valid value for each measurement.');
      return;
    }
    try {
      const account = await updateAccountProfile({
        name,
        email: profileDraft.email,
        phone: profileDraft.phone,
        username: authUser.username ? profileDraft.username : undefined,
      });
      setAuthUser(account);
      setProfile({ name, fit: profileDraft.fit, style: profileDraft.style });
      setMeasurements(nextMeasurements);
      setProfileEditorOpen(false);
    } catch (error) {
      setProfileError(error instanceof Error ? error.message : 'Unable to update your profile.');
    }
  }

  // side: 'file' (foto frontal) o 'backFile' (foto trasera); la conversión a 3D va a necesitar las dos.
  function handlePhotoUpload(event, side = 'file') {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (side === 'meshFile') { // zapatos: su modelo 3D en vez de fotos
      const isModel = /\.(glb|obj)$/i.test(file.name);
      setClosetDraft((current) => ({ ...current, meshFile: isModel ? file : null }));
      setClosetAddError(isModel ? '' : 'Choose a GLB or OBJ 3D model.');
      return;
    }
    if (!file.type.startsWith('image/')) {
      setClosetDraft((current) => ({ ...current, [side]: null }));
      setClosetAddError('Choose an image file to add an item.');
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setClosetDraft((current) => ({ ...current, [side]: null }));
      setClosetAddError('Choose an image smaller than 15 MB.');
      return;
    }
    setClosetDraft((current) => ({ ...current, [side]: file }));
    setClosetAddError('');
  }

  // "+" del clóset: crea la prenda 3D desde sus dos fotos (o, los zapatos, desde su modelo GLB), la cose en el
  // maniquí, la guarda en su clóset y se la pone.
  async function addClosetItem(event) {
    event.preventDefault();
    const { file, backFile, meshFile, garmentType: typeLabel, size, fit, front } = closetDraft;
    const garmentType = GARMENT_TYPE_IDS[typeLabel];
    const shoes = garmentType === 'shoes';
    if (!avatar.state) {
      setClosetAddError('Create your mannequin first (Your profile → Edit profile → Your mannequin).');
      return;
    }
    if (!garmentType) {
      setClosetAddError('Choose the garment type.');
      return;
    }
    if (shoes ? !meshFile : !file) {
      setClosetAddError(shoes ? 'Upload the 3D model (GLB) of the shoes.' : 'Upload the front photo of this item.');
      return;
    }
    if (!shoes && !backFile) {
      setClosetAddError('Upload the back photo of this item.');
      return;
    }

    let uploads;
    try {
      uploads = await Promise.all((shoes ? [meshFile] : [file, backFile]).map(inMemory));
    } catch {
      setClosetAddError('The selected file could not be read. Choose it again.');
      return;
    }
    const [frontUpload, backUpload] = uploads;

    // Se procesa en segundo plano: el formulario se cierra y un círculo con la foto muestra el avance.
    const jobId = `job-${Date.now()}`;
    const bodyKey = bodyKeyOf(avatar.baseKey, avatar.shape);
    setClosetAddError('');
    setClosetNotice('');
    setClosetDraft(EMPTY_CLOSET_DRAFT);
    setClosetAddOpen(false);
    const image = shoes ? null : await photoThumbnail(frontUpload).catch(() => null);
    setGarmentJobs((current) => [...current, { id: jobId, image, status: 'working' }]);

    // Pide la prenda y, a la vez, la busca en la biblioteca de la compu: en el celular la petición larga
    // puede quedarse colgada sin respuesta ni error; gana lo que llegue primero.
    async function make(id, request) {
      const knownIds = new Set((await listWardrobe(id)).map((item) => item.id));
      const polling = new AbortController();
      const recovered = recoverGarment(id, knownIds, garmentType, polling.signal);
      recovered.catch(() => {}); // si la petición gana, la búsqueda se cancela sin ruido
      const started = Date.now();
      const requested = request().catch((error) => {
        // Un fallo de red inmediato es que la petición ni salió: no hay nada que esperar en la compu.
        const lostWhileWaiting = error.network && Date.now() - started > SENT_AFTER_MS;
        if (lostWhileWaiting || GATEWAY_STATUSES.has(error.status)) return recovered;
        throw error;
      });
      try {
        return await Promise.race([requested, recovered]);
      } finally {
        polling.abort();
      }
    }

    try {
      const info = GARMENT_3D_INFO[garmentType];
      let record;
      if (shoes) {
        const result = await withBackendAvatar((id) => make(id, async () => {
          const made = await generateGarment(frontUpload, id, 'shoes', 'regular');
          return { item: { id: made.garmentId }, glb: made.blob };
        }));
        record = { garmentId: result.item.id, glb: result.glb, name: info.name, detail: `${info.category} · 3D` };
      } else {
        const result = await withBackendAvatar((id) => make(id, async () => {
          const made = await createGarmentFromPhotos(id, {
            front: frontUpload,
            back: backUpload,
            garmentType,
            size,
            fit: FIT_3D_OPTIONS[fit],
            openFront: garmentType !== 'jacket' || front === 'Open',
          });
          return { ...made, glb: await getGarmentModel(id, made.item.id) };
        }));
        record = {
          garmentId: result.item.id,
          glb: result.glb,
          image,
          name: info.name,
          detail: `${info.category} · Size ${size} · ${fit} fit` + (garmentType === 'jacket' ? ` · ${front}` : ''),
        };
        if (result.notice) setClosetNotice(result.notice);
      }
      // Al dispositivo: la prenda queda en el clóset aunque se cierre la app o se reinicie el backend.
      record = {
        ...record,
        garmentType,
        bodyKey,
        category: info.category,
        size: shoes ? '' : size,
        fit: shoes ? 'regular' : FIT_3D_OPTIONS[fit],
        remoteId: null,
        createdAt: Date.now(),
      };
      await saveGarment(record);
      shareGarment(record);
      // Mientras se hacía pudo cambiar el maniquí (borrado temporal, otras medidas): entonces no se muestra.
      if (bodyKeyRef.current === bodyKey) {
        const item = closetItemsFrom([record], new Map())[0];
        setCloset3d((current) => [record, ...current.filter((other) => other.garmentId !== record.garmentId)]);
        setWardrobe((current) => [item, ...current.filter((other) => other.id !== item.id)]);
        // La prenda nueva reemplaza a la de su misma capa que llevaba puesta.
        setWornModels((current) => putOn(current, record.garmentId, record.glb, garmentType));
      }
      setGarmentJobs((current) => current.map((job) => (job.id === jobId ? { ...job, status: 'done' } : job)));
      setTimeout(() => {
        setGarmentJobs((current) => current.filter((job) => job.id !== jobId));
      }, JOB_DONE_MS);
    } catch (error) {
      setGarmentJobs((current) => current.map((job) => (
        job.id === jobId ? { ...job, status: 'error', message: error.message } : job
      )));
    }
  }

  function closeClosetAdd() {
    setClosetAddOpen(false);
    setClosetDraft(EMPTY_CLOSET_DRAFT);
    setClosetAddError('');
  }

  // Modo edición del clóset (como Saved outfits del perfil): nombre, categoría y fit/size editables en cada tarjeta,
  // selección y borrado de varias prendas.
  function closetDraftOf(item) {
    return closetDrafts[item.id] ?? {
      name: item.name,
      category: item.category,
      fitOrSize: item.detail.split(' · ').slice(1).join(' · '),
    };
  }

  function startEditingCloset() {
    setClosetDrafts({});
    setSelectedClosetIds([]);
    setClosetEditMode(true);
  }

  function finishEditingCloset() {
    const edits = [];
    wardrobe.forEach((item) => {
      if (!closetDrafts[item.id]) return;
      const draft = closetDraftOf(item);
      const name = draft.name.trim().slice(0, 80) || item.name;
      const fitOrSize = draft.fitOrSize.trim() || item.detail.split(' · ').slice(1).join(' · ');
      const category = CATEGORIES.includes(draft.category) && draft.category !== 'All' ? draft.category : item.category;
      const detail = fitOrSize ? `${category} · ${fitOrSize}` : category;
      if (name === item.name && category === item.category && detail === item.detail) return;
      edits.push({ item, name, category, detail });
    });
    if (edits.length) {
      setWardrobe((current) => current.map((item) => {
        const edit = edits.find((other) => other.item.id === item.id);
        if (!edit) return item;
        return {
          ...item,
          name: edit.name,
          category: edit.category,
          detail: edit.detail,
          type: edit.category === item.category ? item.type : CATEGORY_ITEM_TYPES[edit.category],
          kind: edit.category !== item.category && item.kind !== 'photo' ? CATEGORY_ART[edit.category].kind : item.kind,
        };
      }));
      edits.forEach(({ item, category }) => {
        if (category === item.category) return;
        const type = CATEGORY_ITEM_TYPES[category];
        setSelectedIds((current) => {
          if (!item.type || item.type === type || current[item.type] !== item.id) return current;
          const next = { ...current };
          delete next[item.type];
          if (!next[type]) next[type] = item.id;
          return next;
        });
      });
      setClosetNotice(edits.length === 1 ? `Updated ${edits[0].name} in your closet.` : `Updated ${edits.length} pieces in your closet.`);
    }
    setClosetEditMode(false);
    setClosetDrafts({});
    setSelectedClosetIds([]);
  }

  function toggleClosetSelection(id) {
    setSelectedClosetIds((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));
  }

  function deleteSelectedClosetItems() {
    const items = wardrobe.filter((item) => selectedClosetIds.includes(item.id));
    items.forEach(removeClosetItem);
    setClosetNotice(items.length === 1 ? `Removed ${items[0].name} from your closet.` : `Removed ${items.length} pieces from your closet.`);
    setSelectedClosetIds([]);
    setConfirmDeleteCloset(false);
  }

  function removeClosetItem(item) {
    setWardrobe((current) => current.filter((wardrobeItem) => wardrobeItem.id !== item.id));
    if (item.garmentId) { // prenda 3D: también se borra del dispositivo y de la cuenta
      const record = closet3dRef.current.find((other) => other.garmentId === item.garmentId);
      deleteGarment(item.garmentId).catch((error) => setClosetNotice(error.message));
      if (record?.remoteId) deleteCloudGarment(record.remoteId).catch((error) => setClosetNotice(error.message));
      // También su caché del servidor 3D: al volver a subirla se procesa desde cero.
      // (Las hechas aquí usan el id del servidor 3D; las bajadas de la cuenta lo traen en sam3dId.)
      const sam3dId = record?.sam3dId || (/^[0-9a-f]{32}$/.test(item.garmentId) ? item.garmentId : null);
      if (sam3dId && avatar) {
        withBackendAvatar((id) => deleteGarmentModel(id, sam3dId))
          .catch((error) => setClosetNotice(`Removed from your closet, but the 3D server kept its copy (${error.message})`));
      }
      setCloset3d((current) => current.filter((record) => record.garmentId !== item.garmentId));
      setWornModels((current) => Object.fromEntries(
        Object.entries(current).filter(([id]) => id !== item.garmentId),
      ));
    }
    setSelectedIds((current) => Object.fromEntries(
      Object.entries(current).filter(([, selectedId]) => selectedId !== item.id),
    ));
    if (item.image && objectUrlsRef.current.has(item.image)) {
      URL.revokeObjectURL(item.image);
      objectUrlsRef.current.delete(item.image);
    }
  }

  // Prendas del armario que se pueden publicar: 3D y ya guardadas en la cuenta (tienen id en la base de datos).
  function sellableGarments() {
    return wardrobe
      .filter((item) => item.garmentId)
      .map((item) => {
        const record = closet3d.find((garment) => garment.garmentId === item.garmentId);
        return record?.remoteId ? { item, remoteId: record.remoteId, size: record.size, garmentType: record.garmentType } : null;
      })
      .filter(Boolean);
  }

  async function refreshMarketplace({ quiet = true } = {}) {
    if (!quiet) setMarketplaceLoading(true);
    try {
      const [publicListings, mine] = await Promise.all([
        listMarketplace(),
        authUser?.role === 'personal' ? listMyListings() : Promise.resolve([]),
      ]);
      setMarketplaceListings(publicListings);
      setMyListings(mine);
    } catch (error) {
      if (!quiet) setMarketplaceNotice(error instanceof Error ? error.message : 'Unable to load the marketplace.');
    } finally {
      setMarketplaceLoading(false);
    }
  }

  function chooseListingGarment(entry) {
    const sizes = entry.garmentType === 'shoes' ? MARKETPLACE_SHOE_SIZES : MARKETPLACE_SIZES;
    setMarketplaceDraft((current) => ({
      ...current,
      garmentId: entry.remoteId,
      name: current.name || entry.item.name,
      size: sizes.includes(current.size) ? current.size : (sizes.includes(entry.size) ? entry.size : ''),
    }));
    setMarketplaceNotice('');
    setGarmentPickerOpen(false);
  }

  async function createMarketplaceListing(event) {
    event.preventDefault();
    const entry = sellableGarments().find((garment) => garment.remoteId === marketplaceDraft.garmentId);
    const price = Number(marketplaceDraft.price);
    if (!entry) return setMarketplaceNotice('Choose a garment from your closet.');
    if (!marketplaceDraft.name.trim()) return setMarketplaceNotice('Add an item name.');
    if (!Number.isFinite(price) || price <= 0) return setMarketplaceNotice('Add a valid price.');
    if (!marketplaceDraft.size) return setMarketplaceNotice('Choose a size.');
    if (!MARKETPLACE_CONDITIONS[marketplaceDraft.condition]) return setMarketplaceNotice('Choose a condition.');
    if (!marketplaceDraft.description.trim()) return setMarketplaceNotice('Add a description for your listing.');
    setMarketplaceBusy(true);
    try {
      await publishListing({
        garment_id: marketplaceDraft.garmentId,
        title: marketplaceDraft.name.trim(),
        price: String(marketplaceDraft.price).trim(),
        size: marketplaceDraft.size,
        condition: marketplaceDraft.condition,
        description: marketplaceDraft.description.trim(),
      });
      setMarketplaceDraft(EMPTY_LISTING_DRAFT);
      setMarketplaceNotice('');
      setMarketplaceSellFormOpen(false);
      setMarketplaceTab('mine');
      await refreshMarketplace();
    } catch (error) {
      setMarketplaceNotice(error instanceof Error ? error.message : 'Unable to publish your listing.');
    } finally {
      setMarketplaceBusy(false);
    }
  }

  async function removeListing(listing) {
    setMarketplaceBusy(true);
    try {
      await deleteListing(listing.id);
      setListingToDelete(null);
      await refreshMarketplace();
    } catch (error) {
      setMarketplaceNotice(error instanceof Error ? error.message : 'Unable to delete the listing.');
    } finally {
      setMarketplaceBusy(false);
    }
  }

  async function changeListingStatus(listing, status) {
    if (listing.status === status) return;
    setMarketplaceBusy(true);
    try {
      await setListingStatus(listing.id, status);
      await refreshMarketplace();
    } catch (error) {
      setMarketplaceNotice(error instanceof Error ? error.message : 'Unable to update the listing.');
    } finally {
      setMarketplaceBusy(false);
    }
  }

  function toggleMarketplaceSaved(listingId) {
    setSavedMarketplaceIds((current) => (
      current.includes(listingId)
        ? current.filter((id) => id !== listingId)
        : [...current, listingId]
    ));
  }

  function applyConnections(data) {
    const fresh = data.incoming.filter((person) => !notifiedRequestsRef.current.has(person.id));
    fresh.forEach((person) => notifiedRequestsRef.current.add(person.id));
    if (fresh.length) {
      setConnectionToast(fresh.length === 1
        ? `${fresh[0].name} wants to connect with you.`
        : `You have ${fresh.length} new connection requests.`);
    }
    setConnections(data);
  }

  // Conectar, aceptar, rechazar o cancelar: se guarda en la base y se actualizan la lista y la búsqueda.
  async function changeConnection(person, action) {
    const calls = {
      request: requestConnection,
      accept: acceptConnection,
      decline: declineConnection,
      cancel: async (id) => { await removeConnection(id); return { relation: 'none' }; },
      remove: async (id) => { await removeConnection(id); return { relation: 'none' }; },
    };
    setConnectionBusyId(person.id);
    setLobbyNotice('');
    try {
      const { relation } = await calls[action](person.id);
      setPeopleResults((current) => current.map((other) => (other.id === person.id ? { ...other, relation } : other)));
      if (relation === 'friends') setLobbyNotice(`You and ${person.name} are now connected.`);
      if (action === 'remove') setLobbyNotice(`${person.name} was removed from your connections.`);
      applyConnections(await getConnections());
    } catch (error) {
      setLobbyNotice(error.message);
    } finally {
      setConnectionBusyId(null);
    }
  }

  function createSharedOutfit(event) {
    event.preventDefault();
    const title = planDraft.title.trim();
    const look = savedLooks.find((savedLook) => savedLook.id === (planDraft.lookId || savedLooks[0]?.id));
    if (!title || !planDraft.date || !look) {
      setLobbyNotice('Add a name, choose a saved look, and set a date.');
      return;
    }

    const date = new Date(planDraft.date);
    const dateLabel = new Intl.DateTimeFormat('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    }).format(date);
    setSharedOutfits((current) => [{
      id: `shared-${Date.now()}`,
      title,
      lookName: look.title,
      date: dateLabel,
      host: profile.name,
      members: connections.friends.map((friend) => friend.name),
      colors: look.colors,
    }, ...current]);
    setPlanDraft({ title: '', lookId: savedLooks[0]?.id || '', date: '' });
    setLobbyNotice('Shared outfit plan created in this preview.');
    setShowPlanForm(false);
  }

  function toggleOutfitJoin(outfitId) {
    setJoinedOutfitIds((current) => (
      current.includes(outfitId)
        ? current.filter((id) => id !== outfitId)
        : [...current, outfitId]
    ));
  }

  function handleProfilePhotoUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setProfileError('Choose an image file for your profile photo.');
      setProfileBannerError('Choose an image file for your profile photo.');
      return;
    }
    setProfileBannerError('');
    const image = URL.createObjectURL(file);
    objectUrlsRef.current.add(image);
    setProfilePhoto(image);
  }

  function handleProfileBannerUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setProfileBannerError('Choose an image file for your profile banner.');
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setProfileBannerError('Choose a banner image smaller than 15 MB.');
      return;
    }

    const image = URL.createObjectURL(file);
    objectUrlsRef.current.add(image);
    setProfileBanner(image);
    setProfileBannerError('');
  }

  function tryRecommendedLook() {
    resetWardrobeFilters();
    setSelectedIds((current) => ({
      ...current,
      shirt: 'everyday-knit',
      pants: 'olive-trouser',
      shoes: 'leather-loafers',
    }));
    navigateTo('studio');
  }

  function chooseItemFromColors() {
    resetWardrobeFilters();
    navigateTo('closet');
  }

  // Barra de acciones arriba del contenido (solo My closet la usa). Sin texto de encabezado: el contenido de cada
  // sección empieza a la misma altura bajo el header.
  // Captura del panel del maniquí tal como se ve (ángulo, luz y fondo). El lienzo 3D se lee en el cuadro siguiente,
  // justo después de que se dibuja (antes de que el navegador lo limpie), sobre el color de fondo del panel.
  function captureStudioStage(onShot = setShareImage) {
    const stage = studioStageRef.current;
    const canvas = stage?.querySelector('canvas');
    if (!canvas) return;
    requestAnimationFrame(() => {
      const stageBox = stage.getBoundingClientRect();
      const canvasBox = canvas.getBoundingClientRect();
      const scale = canvas.width / canvasBox.width;
      const shot = document.createElement('canvas');
      shot.width = Math.round(stageBox.width * scale);
      shot.height = Math.round(stageBox.height * scale);
      const context = shot.getContext('2d');
      context.fillStyle = getComputedStyle(stage).backgroundColor;
      context.fillRect(0, 0, shot.width, shot.height);
      context.drawImage(
        canvas,
        (canvasBox.left - stageBox.left) * scale,
        (canvasBox.top - stageBox.top) * scale,
        canvasBox.width * scale,
        canvasBox.height * scale,
      );
      onShot(shot.toDataURL('image/png'));
    });
  }

  function renderPageHeading(trailing) {
    return <div className="page-heading">{trailing}</div>;
  }

  function renderColorFilterDialog(market = false) {
    const selected = market ? marketColors : colorFilters;
    const setSelected = market ? setMarketColors : setColorFilters;
    const close = () => setWardrobeFiltersOpen(false);
    return createPortal(
      <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
        if (event.target === event.currentTarget) close();
      }}>
        <section className="profile-dialog closet-add-dialog color-filter-dialog" role="dialog" aria-modal="true" aria-labelledby="color-filter-title">
          <div className="dialog-heading">
            <h2 id="color-filter-title">Filter by color</h2>
            <button className="icon-button" type="button" onClick={close} aria-label="Close color filter">
              <X size={19} />
            </button>
          </div>
          <div className="color-filter-grid">
            {COLOR_FAMILIES.map((family) => {
              const active = selected.includes(family.id);
              return (
                <button
                  key={family.id}
                  className={`color-filter-option${active ? ' is-active' : ''}`}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSelected((current) => (
                    current.includes(family.id) ? current.filter((id) => id !== family.id) : [...current, family.id]
                  ))}
                >
                  <span className="color-filter-swatch" style={{ backgroundColor: family.hex }}>
                    {active && <Check size={16} />}
                  </span>
                  <span>{family.id}</span>
                </button>
              );
            })}
          </div>
          <div className="dialog-actions">
            <button className="button dialog-button" type="button" disabled={selected.length === 0} onClick={() => setSelected([])}>Clear</button>
            <button className="button dialog-button" type="button" onClick={close}>Done</button>
          </div>
        </section>
      </div>,
      document.body,
    );
  }

  function startWardrobePull(event) {
    if (event.button !== 0 || wardrobeFiltersOpen) return;
    wardrobePullGestureRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      isDragging: false,
    };
  }

  function moveWardrobePull(event) {
    const gesture = wardrobePullGestureRef.current;
    if (!gesture || gesture.pointerId !== event.pointerId) return;

    const deltaY = gesture.startY - event.clientY;
    const deltaX = event.clientX - gesture.startX;
    if (deltaY <= 5 || deltaY <= Math.abs(deltaX)) return;

    const controls = event.currentTarget;
    if (!gesture.isDragging) {
      gesture.isDragging = true;
      controls.classList.add('is-pulling');
      controls.setPointerCapture(event.pointerId);
    }

    const pullOffset = -Math.min(20, (deltaY - 5) * 0.25);
    controls.style.setProperty('--wardrobe-pull-offset', `${pullOffset}px`);
  }

  function finishWardrobePull(event) {
    const gesture = wardrobePullGestureRef.current;
    if (!gesture || gesture.pointerId !== event.pointerId) return;

    wardrobePullGestureRef.current = null;
    if (gesture.isDragging) {
      suppressWardrobeClickRef.current = true;
      window.setTimeout(() => {
        suppressWardrobeClickRef.current = false;
      }, 0);
    }

    const controls = wardrobeFiltersRef.current;
    controls?.classList.remove('is-pulling');
    controls?.style.setProperty('--wardrobe-pull-offset', '0px');
  }

  function suppressWardrobeClick(event) {
    if (!suppressWardrobeClickRef.current) return;
    suppressWardrobeClickRef.current = false;
    event.preventDefault();
    event.stopPropagation();
  }

  // Barrita tipo iPhone del panel de ropa (celular). --collapse (0 = panel abierto, 1 = oculto) mueve el panel y agranda o
  // aleja al maniquí a la vez; sigue al dedo al arrastrar y se anima solo al tocar o soltar.
  const LIFT_MAX = 0.55; // el panel solo sube hasta el 55% del recorrido posible
  const COLLAPSE_PEEK = 87; // px que el panel queda asomando (la barrita) sobre la barra de navegación
  function setCollapse(value) {
    collapseRef.current = value;
    studioPageRef.current?.style.setProperty('--collapse', String(value));
    if (collapseScrollRef.current > 0) window.scrollTo({ top: collapseScrollRef.current * (1 - value), behavior: 'instant' });
  }

  // Alto del escenario con el panel a media altura: igual que --stage-open en App.css (se recorta en pantallas bajas para que
  // la primera fila de prendas quede completa sobre la barra de navegación)
  function stageOpenPx() {
    const width = window.innerWidth;
    return Math.max(300, Math.min(Math.min(width * 1.1, 435) + 24, window.innerHeight - 218 - width * 0.43));
  }

  function liftTravel() {
    return Math.max(60, stageOpenPx() - 154);
  }

  function setLift(value) {
    liftRef.current = value;
    studioPageRef.current?.style.setProperty('--lift', String(value));
    // Panel subido: la página no se desplaza (solo la cuadrícula de prendas, por dentro), así el panel no se mueve más
    if (value > 0 && window.scrollY > 0) window.scrollTo({ top: 0, behavior: 'instant' });
    studioPageRef.current?.classList.toggle('is-wardrobe-lifted', value > 0);
  }

  function animateLift(target) {
    cancelAnimationFrame(collapseFrameRef.current);
    const from = liftRef.current;
    const duration = 120 + 260 * Math.abs(target - from);
    const t0 = performance.now();
    const tick = (now) => {
      const progress = Math.min(1, (now - t0) / duration);
      setLift(from + (target - from) * (1 - (1 - progress) ** 3));
      if (progress < 1) collapseFrameRef.current = requestAnimationFrame(tick);
      else studioPageRef.current?.classList.remove('is-wardrobe-moving');
    };
    collapseFrameRef.current = requestAnimationFrame(tick);
  }

  function collapseTravel() {
    const expandedStage = stageOpenPx();
    return Math.max(80, window.innerHeight - 72 - expandedStage - COLLAPSE_PEEK);
  }

  function animateCollapse(target) {
    cancelAnimationFrame(collapseFrameRef.current);
    const from = collapseRef.current;
    if (from === 0) collapseScrollRef.current = window.scrollY;
    const duration = 120 + 300 * Math.abs(target - from);
    const t0 = performance.now();
    const tick = (now) => {
      const progress = Math.min(1, (now - t0) / duration);
      setCollapse(from + (target - from) * (1 - (1 - progress) ** 3));
      if (progress < 1) {
        collapseFrameRef.current = requestAnimationFrame(tick);
      } else {
        // El estado de reposo se aplica de golpe y la marca de movimiento se quita después: sin un cuadro con el panel
        // oculto a medias (parpadeo).
        flushSync(() => setWardrobeCollapsed(target === 1));
        studioPageRef.current?.classList.remove('is-wardrobe-moving');
      }
    };
    studioPageRef.current?.classList.add('is-wardrobe-moving');
    collapseFrameRef.current = requestAnimationFrame(tick);
  }

  function renderWardrobeHandle() {
    return (
      <div
        className="wardrobe-handle"
        role="button"
        tabIndex={0}
        aria-label={wardrobeCollapsed ? 'Show wardrobe panel' : 'Hide wardrobe panel'}
        aria-expanded={!wardrobeCollapsed}
        onPointerDown={(event) => {
          event.stopPropagation();
          cancelAnimationFrame(collapseFrameRef.current);
          if (collapseRef.current === 0) collapseScrollRef.current = window.scrollY;
          studioPageRef.current?.classList.add('is-wardrobe-moving');
          wardrobeHandleRef.current = {
            pointerId: event.pointerId,
            startY: event.clientY,
            startCollapse: collapseRef.current - liftRef.current, // negativo = panel subido
            travel: collapseTravel(),
            lastY: event.clientY,
            lastT: performance.now(),
            velocity: 0,
          };
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={(event) => {
          const gesture = wardrobeHandleRef.current;
          if (!gesture || gesture.pointerId !== event.pointerId) return;
          const now = performance.now();
          gesture.velocity = (event.clientY - gesture.lastY) / Math.max(1, now - gesture.lastT);
          gesture.lastY = event.clientY;
          gesture.lastT = now;
          const next = gesture.startCollapse + (event.clientY - gesture.startY) / gesture.travel;
          setCollapse(Math.min(1, Math.max(0, next)));
          setLift(Math.min(LIFT_MAX, Math.max(0, -next * gesture.travel / liftTravel())));
        }}
        onPointerUp={(event) => {
          const gesture = wardrobeHandleRef.current;
          if (!gesture || gesture.pointerId !== event.pointerId) return;
          wardrobeHandleRef.current = null;
          const moved = Math.abs(event.clientY - gesture.startY);
          if (liftRef.current > 0) {
            // panel subido: se queda arriba si se subió más de la mitad (o rápido); si no, vuelve
            const keep = moved >= 6 && (gesture.velocity < -0.5 || (liftRef.current > LIFT_MAX / 2 && gesture.velocity < 0.5));
            // Si venía oculto (marcado como colapsado) y de un solo gesto se subió, el panel ya no está oculto: sin esto
            // el contenido seguía con visibility:hidden y la página sin scroll (panel en blanco).
            if (wardrobeCollapsed) flushSync(() => setWardrobeCollapsed(false));
            animateLift(keep ? LIFT_MAX : 0);
            return;
          }
          let target;
          if (moved < 6) target = gesture.startCollapse > 0.5 ? 0 : 1; // toque: alterna
          else if (Math.abs(gesture.velocity) > 0.5) target = gesture.velocity > 0 ? 1 : 0; // deslizó rápido
          else target = collapseRef.current > 0.5 ? 1 : 0;
          animateCollapse(target);
        }}
        onPointerCancel={() => {
          wardrobeHandleRef.current = null;
          animateCollapse(collapseRef.current > 0.5 ? 1 : 0);
        }}
        onKeyDown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            animateCollapse(collapseRef.current > 0.5 ? 0 : 1);
          }
        }}
      >
        <span className="wardrobe-handle-shell" />
        <span className="wardrobe-handle-bar" />
      </div>
    );
  }

  function renderCategoryTabs(withHandle = false, market = false) {
    return (
      <div
        className={`wardrobe-controls${withHandle ? ' has-handle' : ''}`}
        ref={wardrobeFiltersRef}
        style={{ touchAction: wardrobeFiltersOpen ? 'auto' : 'pan-x' }}
        onPointerDown={startWardrobePull}
        onPointerMove={moveWardrobePull}
        onPointerUp={finishWardrobePull}
        onPointerCancel={finishWardrobePull}
        onClickCapture={suppressWardrobeClick}
      >
        {withHandle && renderWardrobeHandle()}
        <CategoryTabs categories={market ? CATEGORIES : WARDROBE_CATEGORIES} active={market ? marketCategory : activeCategory} onSelect={market ? setMarketCategory : setActiveCategory} />
        <button
          ref={wardrobeFiltersTriggerRef}
          className={`icon-button wardrobe-filter-toggle${(market ? marketColors : colorFilters).length > 0 ? ' is-active' : ''}`}
          type="button"
          aria-label="Filter by color"
          aria-haspopup="dialog"
          onClick={() => setWardrobeFiltersOpen(true)}
        >
          <Palette size={19} />
        </button>
        {wardrobeFiltersOpen && renderColorFilterDialog(market)}
      </div>
    );
  }

  function renderStudio() {
    const top = selectedGarments.shirt;
    const bottoms = selectedGarments.pants;
    const shoes = selectedGarments.shoes;

    return (
      <section
        className={`page-content studio-page${wardrobeCollapsed ? ' is-wardrobe-collapsed' : ''}`}
        aria-labelledby="studio-heading"
        ref={(element) => {
          studioPageRef.current = element;
          element?.style.setProperty('--collapse', String(collapseRef.current));
        }}
      >
        <div className="studio-stage" data-lighting={lightingMode} ref={studioStageRef}>
          <div className="stage-topline">
            <div className="stage-left-actions">
              <button type="button" className="stage-share-button" aria-label="Share your look" onClick={() => captureStudioStage()}>
                <Share2 size={16} />
              </button>
              <div className="stage-actions">
                <div className="lighting-control" ref={lightingControlRef}>
                  <button
                    className="stage-action-button"
                    ref={lightingTriggerRef}
                    type="button"
                    aria-haspopup="menu"
                    aria-expanded={lightingPickerOpen}
                    aria-label="Lighting options"
                    title="Lighting options"
                    onPointerDown={startLightingHold}
                    onPointerUp={cancelLightingHold}
                    onPointerLeave={cancelLightingHold}
                    onPointerCancel={cancelLightingHold}
                    onContextMenu={(event) => event.preventDefault()}
                    onClick={() => setLightingPickerOpen(true)}
                  >
                    <Sun size={16} />
                  </button>
                  {lightingPickerOpen && (
                    <div className="lighting-menu" role="menu" aria-label="Choose studio lighting">
                      {[
                        { id: 'warm', label: 'Warm' },
                        { id: 'cold', label: 'Cold' },
                        { id: 'neutral', label: 'Neutral' },
                      ].map((option, index) => (
                        <button
                          key={option.id}
                          className={`lighting-option is-${option.id}${lightingMode === option.id ? ' is-active' : ''}`}
                          type="button"
                          role="menuitemradio"
                          aria-checked={lightingMode === option.id}
                          aria-label={option.label}
                          title={option.label}
                          style={{ animationDelay: `${index * 45}ms` }}
                          onClick={() => {
                            setLightingMode(option.id);
                            setLightingPickerOpen(false);
                          }}
                        >
                          <span className="sr-only">{option.label}</span>
                          {lightingMode === option.id && <Check size={14} />}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <button
                  className="stage-action-button"
                  type="button"
                  aria-label="Reset pose"
                  title="Reset pose"
                  onClick={() => setMannequinResetKey((key) => key + 1)}
                >
                  <RotateCcw size={16} />
                </button>
              </div>
            </div>
            <button className="button dialog-button studio-save-button" type="button" onClick={openSaveLook}>
              <Heart size={14} className={lookIsSaved ? 'is-saved' : undefined} />
              {lookIsSaved ? 'Saved' : 'Save look'}
            </button>
            {savedNotice && <span className="sr-only" role="status">{savedNotice}</span>}
          </div>
          <div className="stage-canvas">
            <MannequinScene
              key={mannequinResetKey}
              shirtColor={top?.color}
              pantsColor={bottoms?.color}
              shoesColor={shoes?.color}
              accessoryColor={selectedGarments.accessory?.color}
              hatColor={selectedGarments.hat?.color}
              bodyMetrics={measurements}
              lightingMode={lightingMode}
              avatarUrl={avatarUrl}
              garments={sceneGarments}
            />
          </div>
        </div>

        <div className="studio-wardrobe">
          <div className="section-heading">

          </div>
          {renderCategoryTabs(true)}
          <div className="studio-garment-grid">
            {filteredWardrobe.map((item) => (
              <GarmentCard
                key={item.id}
                item={item}
                selected={isItemSelected(item)}
                onClick={() => selectGarment(item)}
              />
            ))}
            {filteredWardrobe.length === 0 && <p className="empty-state">No pieces match these filters.</p>}
          </div>
        </div>
      </section>
    );
  }

  function renderCloset() {
    const trailing = (
      <div className="closet-toolbar-actions">
        <button className="button button-outline button-small" type="button" onClick={() => navigateTo('studio')}>
          View in 3D <ArrowRight size={14} />
        </button>
        <div className="search-control">
          {searchOpen && (
            <label className="search-field">
              <Search size={17} />
              <input
                autoFocus
                type="search"
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') {
                    event.preventDefault();
                    setSearchOpen(false);
                  }
                }}
                placeholder="Search closet"
              />
            </label>
          )}
          <button
            className="icon-button search-toggle"
            type="button"
            aria-label={searchOpen ? 'Close search' : 'Search closet'}
            onClick={() => {
              setSearchOpen((open) => !open);
              setSearchQuery('');
            }}
          >
            {searchOpen ? <X size={19} /> : <Search size={19} />}
          </button>
        </div>
      </div>
    );

    return (
      <>
      <section className={`page-content closet-page${searchOpen ? ' is-search-open' : ''}`} aria-labelledby="my-closet-heading">
        {renderPageHeading(trailing)}

        {renderCategoryTabs()}
        <div className="closet-garment-grid">
          {filteredWardrobe.map((item) => (
            <GarmentCard
              key={item.id}
              item={item}
              selected={isItemSelected(item)}
              closetMode
              editMode={closetEditMode}
              editSelected={selectedClosetIds.includes(item.id)}
              draft={closetEditMode ? closetDraftOf(item) : undefined}
              onDraft={(patch) => setClosetDrafts((current) => ({ ...current, [item.id]: { ...closetDraftOf(item), ...patch } }))}
              onClick={() => (closetEditMode ? toggleClosetSelection(item.id) : pressedClosetItem(item))}
              onPressStart={() => startLongPress(item)}
              onPressEnd={cancelLongPress}
              showTrash={trashItemId === item.id}
              onTrash={() => deleteCloset3dItem(item)}
              onToggleFavorite={() => setWardrobe((current) => current.map((wardrobeItem) => (
                wardrobeItem.id === item.id
                  ? { ...wardrobeItem, isFavorite: !wardrobeItem.isFavorite }
                  : wardrobeItem
              )))}
            />
          ))}
          {filteredWardrobe.length === 0 && (
            <p className="empty-state">
              {activeCategory === 'Favorites' ? 'No favorite pieces yet.' : 'No pieces match your search.'}
            </p>
          )}
        </div>
        {closetNotice && <p className="inline-notice" role="status">{closetNotice}</p>}
      </section>
      {!closetEditMode && <div className="closet-add-row">
        <button
          className="button button-dark closet-add-button"
          type="button"
          aria-label="Add item"
          aria-haspopup="dialog"
          onClick={() => {
            setClosetDraft(EMPTY_CLOSET_DRAFT);
            setClosetAddError('');
            setClosetAddOpen(true);
          }}
        >
          <Plus size={27} />
        </button>
      </div>}
      {closetAddOpen && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) closeClosetAdd();
        }}>
          <section className="profile-dialog closet-add-dialog" role="dialog" aria-modal="true" aria-labelledby="add-closet-item-title">
            <div className="dialog-heading">
              <h2 id="add-closet-item-title">Add a piece to your closet</h2>
              <button className="icon-button" type="button" onClick={closeClosetAdd} aria-label="Close add item form">
                <X size={19} />
              </button>
            </div>
            <form onSubmit={addClosetItem}>
              <div className="form-field">
                <span>Garment type</span>
                <FormSelect
                  label="Garment type"
                  placeholder="Choose the garment type"
                  value={closetDraft.garmentType}
                  options={Object.keys(GARMENT_TYPE_IDS)}
                  onChange={(garmentType) => setClosetDraft((current) => ({ ...current, garmentType }))}
                />
              </div>
              {closetDraft.garmentType === 'Shoes' ? (
                <div className="dialog-photo-pair">
                  <div className="dialog-photo-slot">
                    <input
                      ref={uploadMeshInputRef}
                      className="sr-only"
                      type="file"
                      accept=".glb,.obj,model/gltf-binary,model/obj"
                      aria-label="Choose the 3D model of the shoes"
                      onChange={(event) => handlePhotoUpload(event, 'meshFile')}
                    />
                    <button className="button button-outline" type="button" onClick={() => uploadMeshInputRef.current?.click()}>
                      <Upload size={15} /> {closetDraft.meshFile ? '3D model selected' : 'Upload 3D model (GLB)'}
                    </button>
                    {closetDraft.meshFile && <span>{closetDraft.meshFile.name}</span>}
                  </div>
                </div>
              ) : (
              <div className="dialog-photo-pair">
                {[
                  { side: 'file', label: 'front', ref: uploadInputRef },
                  { side: 'backFile', label: 'back', ref: uploadBackInputRef },
                ].map(({ side, label, ref }) => (
                  <div className="dialog-photo-slot" key={side}>
                    <input
                      ref={ref}
                      className="sr-only"
                      type="file"
                      accept="image/*"
                      aria-label={`Choose the ${label} photo of the item`}
                      onChange={(event) => handlePhotoUpload(event, side)}
                    />
                    <button className="button button-outline" type="button" onClick={() => ref.current?.click()}>
                      <Upload size={15} /> {closetDraft[side] ? `${label === 'front' ? 'Front' : 'Back'} photo selected` : `Upload ${label} photo`}
                    </button>
                    {closetDraft[side] && <span>{closetDraft[side].name}</span>}
                  </div>
                ))}
              </div>
              )}
              {closetDraft.garmentType !== 'Shoes' && (
                <>
                  <div className="form-field">
                    <span>Size</span>
                    <FormSelect
                      label="Size"
                      placeholder="Choose a size"
                      value={closetDraft.size}
                      options={SIZE_OPTIONS}
                      onChange={(size) => setClosetDraft((current) => ({ ...current, size }))}
                    />
                  </div>
                  <div className="form-field">
                    <span>Fit</span>
                    <FormSelect
                      label="Fit"
                      placeholder="Choose a fit"
                      value={closetDraft.fit}
                      options={Object.keys(FIT_3D_OPTIONS)}
                      onChange={(fit) => setClosetDraft((current) => ({ ...current, fit }))}
                    />
                  </div>
                </>
              )}
              {closetDraft.garmentType === 'Jacket' && (
                <div className="form-field">
                  <span>Front</span>
                  <FormSelect
                    label="Front"
                    placeholder="Open or closed"
                    value={closetDraft.front}
                    options={JACKET_FRONT_OPTIONS}
                    onChange={(front) => setClosetDraft((current) => ({ ...current, front }))}
                  />
                </div>
              )}
              {closetAddError && <p className="inline-notice error-notice" role="alert">{closetAddError}</p>}
              <div className="dialog-actions">
                <button className="button dialog-button" type="button" onClick={closeClosetAdd}>Cancel</button>
                <button className="button dialog-button" type="submit">
                  Add to closet <Plus size={15} />
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
      </>
    );
  }

  function renderListingArt(listing) {
    return listing.hasPhoto
      ? <img src={listingPhotoUrl(listing.id)} alt="" />
      : <GarmentArt item={{ ...CATEGORY_ART[listing.category], name: listing.name }} />;
  }

  function renderMarketplace() {
    const query = marketplaceQuery.trim().toLowerCase();
    const visibleListings = marketplaceListings.filter((listing) => (
      (marketCategory === 'All' || listing.category === marketCategory)
      && (!marketFavoritesOnly || savedMarketplaceIds.includes(listing.id))
      && (!marketSeller || sellerKeyOf(listing) === marketSeller)
      && `${listing.name} ${listing.category} ${listing.seller.name}`.toLowerCase().includes(query)
      && (marketColors.length === 0
        || marketColors.includes(colorFamilyOf(itemColors[`market-${listing.id}`] || CATEGORY_ART[listing.category]?.color)))
    ));
    const canSell = authUser.role === 'personal';
    const garments = marketplaceSellFormOpen ? sellableGarments() : [];
    const draftGarment = garments.find((garment) => garment.remoteId === marketplaceDraft.garmentId);
    const draftSizes = draftGarment?.garmentType === 'shoes' ? MARKETPLACE_SHOE_SIZES : MARKETPLACE_SIZES;

    return (
      <>
      <section className={`page-content marketplace-page${marketSearchOpen ? ' is-search-open' : ''}`} aria-labelledby="marketplace-heading">
        <div className="community-page-heading">
          <div className="marketplace-title">
            <h1 id="marketplace-heading">Marketplace</h1>
          </div>
          <button
            className={`community-stat market-fav-toggle${marketFavoritesOnly ? ' is-active' : ''}`}
            type="button"
            aria-pressed={marketFavoritesOnly}
            aria-label={marketFavoritesOnly ? 'Show all pieces' : `Show only your ${savedMarketplaceIds.length} favorite pieces`}
            onClick={() => setMarketFavoritesOnly((only) => !only)}
          >
            <Heart size={16} fill={marketFavoritesOnly ? 'currentColor' : 'none'} /> {savedMarketplaceIds.length}
          </button>
          <div className="search-control">
            {marketSearchOpen && (
              <label className="search-field">
                <Search size={17} />
                <input
                  autoFocus
                  type="search"
                  aria-label="Search marketplace listings"
                  value={marketplaceQuery}
                  onChange={(event) => setMarketplaceQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      event.preventDefault();
                      setMarketSearchOpen(false);
                    }
                  }}
                  placeholder="Search pieces"
                />
              </label>
            )}
            <button
              className="icon-button search-toggle"
              type="button"
              aria-label={marketSearchOpen ? 'Close search' : 'Search marketplace'}
              onClick={() => {
                setMarketSearchOpen((open) => !open);
                setMarketplaceQuery('');
              }}
            >
              {marketSearchOpen ? <X size={19} /> : <Search size={19} />}
            </button>
          </div>
        </div>

        {canSell && (
          <div className="marketplace-tabs" role="tablist" aria-label="Marketplace sections">
            <button className={`marketplace-tab${marketplaceTab === 'browse' ? ' is-active' : ''}`} role="tab" type="button" aria-selected={marketplaceTab === 'browse'} onClick={() => setMarketplaceTab('browse')}>Marketplace</button>
            <button className={`marketplace-tab${marketplaceTab === 'mine' ? ' is-active' : ''}`} role="tab" type="button" aria-selected={marketplaceTab === 'mine'} onClick={() => setMarketplaceTab('mine')}>My listings ({myListings.length})</button>
          </div>
        )}

        {marketplaceTab === 'browse' || !canSell ? (
          <>

        {renderCategoryTabs(false, true)}
        {marketSeller && (
          <p className="market-seller-chip">
            Pieces from {followedSellers.find((seller) => seller.key === marketSeller)?.name || marketSeller}
            <button type="button" aria-label="Show pieces from everyone" onClick={() => setMarketSeller(null)}><X size={13} /></button>
          </p>
        )}

        <div className="marketplace-grid">
          {visibleListings.map((listing) => {
            const isSaved = savedMarketplaceIds.includes(listing.id);
            return (
              <article className="marketplace-card" key={listing.id}>
                <button
                  className="marketplace-card-open"
                  type="button"
                  aria-label={`View details for ${listing.name}`}
                  onClick={() => setSelectedMarketplaceListing(listing)}
                >
                  <div className="marketplace-item-art">
                    {renderListingArt(listing)}
                    <span className="marketplace-condition">{MARKETPLACE_CONDITIONS[listing.condition]}</span>
                  </div>
                  <div className="marketplace-card-copy">
                    <div className="marketplace-card-title">
                      <h3>{listing.name}</h3>
                      <strong>${Number(listing.price).toFixed(0)}</strong>
                    </div>
                    <p>Category: {listing.category} <span>·</span> Size: {listing.size}</p>
                    <div className="marketplace-seller">
                      <span>Listed by {listing.mine ? 'you' : listing.seller.name}</span>
                    </div>
                  </div>
                </button>
                <button
                  className={`marketplace-save-button${isSaved ? ' is-saved' : ''}`}
                  type="button"
                  aria-label={`${isSaved ? 'Remove' : 'Save'} ${listing.name}`}
                  aria-pressed={isSaved}
                  onClick={() => toggleMarketplaceSaved(listing.id)}
                >
                  <Heart size={16} fill={isSaved ? 'currentColor' : 'none'} />
                </button>
                {!listing.mine && (
                  <button
                    className={`marketplace-follow-button${isFollowing(listing) ? ' is-following' : ''}`}
                    type="button"
                    aria-pressed={isFollowing(listing)}
                    aria-label={`${isFollowing(listing) ? 'Unfollow' : 'Follow'} ${listing.seller}`}
                    onClick={() => toggleFollowSeller(listing)}
                  >
                    {isFollowing(listing) ? <UserRoundCheck size={13} /> : <UserRoundPlus size={13} />}
                  </button>
                )}
              </article>
            );
          })}
          {visibleListings.length === 0 && (
            <p className="empty-state">
              {marketplaceLoading ? 'Loading listings…' : (marketFavoritesOnly && !savedMarketplaceIds.length ? 'No favorite pieces yet.' : (marketplaceListings.length === 0 ? 'Nothing is listed yet. Be the first to publish a piece.' : 'No listings match your search.'))}
            </p>
          )}
        </div>
          </>
        ) : (
          <div className="my-listings" aria-labelledby="my-listings-heading">
            <h2 id="my-listings-heading" className="sr-only">My listings</h2>
            {myListings.length === 0 && (
              <p className="empty-state">You haven’t listed anything yet. Use the + button to list a piece from your closet.</p>
            )}
            {myListings.map((listing) => (
              <article className={`my-listing is-${listing.status}`} key={listing.id}>
                <div className="my-listing-art">{renderListingArt(listing)}</div>
                <div className="my-listing-copy">
                  <h3>{listing.name}</h3>
                  <p>${Number(listing.price).toFixed(2)} {listing.currency} <span>·</span> {listing.category} <span>·</span> Size: {listing.size}</p>
                  <p className="my-listing-hint">
                    {listing.status === 'available' && 'Visible to everyone in the marketplace.'}
                    {listing.status === 'paused' && 'Hidden from the marketplace until you set it to Available.'}
                    {listing.status === 'sold' && 'Sold: no longer shown in the marketplace.'}
                  </p>
                </div>
                <div className="my-listing-status" role="group" aria-label={`Status of ${listing.name}`}>
                  {LISTING_STATUSES.map((option) => (
                    <button
                      key={option.id}
                      className={`my-listing-status-button${listing.status === option.id ? ' is-active' : ''}`}
                      type="button"
                      aria-pressed={listing.status === option.id}
                      disabled={marketplaceBusy}
                      onClick={() => changeListingStatus(listing, option.id)}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
                <button
                  className="icon-button my-listing-delete"
                  type="button"
                  aria-label={`Delete listing ${listing.name}`}
                  title="Delete listing"
                  disabled={marketplaceBusy}
                  onClick={() => setListingToDelete(listing)}
                >
                  <Trash2 size={16} />
                </button>
              </article>
            ))}
          </div>
        )}
        {marketplaceNotice && !marketplaceSellFormOpen && <p className="inline-notice" role="status">{marketplaceNotice}</p>}
        {!canSell && <p className="community-demo-note">Store accounts can browse the marketplace; listing pieces requires a personal account with a closet.</p>}
      </section>
      {followingOpen && (
        <div
          className={`following-backdrop${followingClosing ? ' is-closing' : ''}`}
          onMouseDown={(event) => { if (event.target === event.currentTarget) closeFollowing(); }}
        >
          <section className="following-panel" role="dialog" aria-modal="true" aria-labelledby="following-title">
            <div className="following-heading">
              <h2 id="following-title">Following</h2>
              <button className="icon-button" type="button" onClick={closeFollowing} aria-label="Close following panel">
                <X size={19} />
              </button>
            </div>
            <label className="search-field following-search">
              <Search size={17} />
              <input
                type="search"
                aria-label="Search people you follow"
                placeholder="Search sellers"
                value={followingQuery}
                onChange={(event) => setFollowingQuery(event.target.value)}
              />
            </label>
            <div className="community-member-list">
              {followedSellers
                .filter((seller) => seller.name.toLowerCase().includes(followingQuery.trim().toLowerCase()))
                .map((seller) => {
                  const pieces = marketplaceListings.filter((listing) => sellerKeyOf(listing) === seller.key).length;
                  return (
                    <article className="community-member-card" key={seller.key}>
                      <button
                        className="following-row-open"
                        type="button"
                        onClick={() => { setMarketSeller(seller.key); setMarketCategory('All'); closeFollowing(); }}
                      >
                        <span className="community-member-avatar" style={{ '--member-accent': memberAccent(seller.name) }} aria-hidden="true">
                          {memberInitials(seller.name)}
                        </span>
                        <span className="community-member-copy">
                          <strong>{seller.name}</strong>
                          <small>{pieces} {pieces === 1 ? 'piece' : 'pieces'} listed</small>
                        </span>
                      </button>
                      <button
                        className="button community-connect-button community-decline-button"
                        type="button"
                        aria-label={`Unfollow ${seller.name}`}
                        title="Unfollow"
                        onClick={() => {
                          setFollowedSellers((current) => current.filter((other) => other.key !== seller.key));
                          if (marketSeller === seller.key) setMarketSeller(null);
                        }}
                      >
                        <UserRoundCheck size={14} />
                      </button>
                    </article>
                  );
                })}
            </div>
            {followedSellers.length === 0 && (
              <p className="lobby-empty">You are not following any seller yet. Tap the follow button on a piece to find their items here faster.</p>
            )}
            {followedSellers.length > 0 && !followedSellers.some((seller) => seller.name.toLowerCase().includes(followingQuery.trim().toLowerCase())) && (
              <p className="lobby-empty">No sellers match your search.</p>
            )}
          </section>
        </div>
      )}
      {marketplaceSellFormOpen && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setMarketplaceSellFormOpen(false);
        }}>
          <form
            id="marketplace-sell-form"
            className="marketplace-sell-card marketplace-sell-dialog profile-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="marketplace-sell-title"
            onSubmit={createMarketplaceListing}
          >
            <div className="marketplace-sell-heading dialog-heading">
              <div>
                <p className="eyebrow">YOUR NEXT LISTING</p>
                <h2 id="marketplace-sell-title">Give a good piece a new home</h2>
              </div>
              <button className="icon-button" type="button" onClick={() => setMarketplaceSellFormOpen(false)} aria-label="Close listing dialog">
                <X size={19} />
              </button>
            </div>
            <div className="marketplace-garment-picker">
              <p className="marketplace-garment-label">Garment from your closet (required)</p>
              <button
                className={`marketplace-garment-choose${draftGarment ? ' has-garment' : ''}`}
                type="button"
                aria-haspopup="dialog"
                onClick={() => { setGarmentPickerCategory('All'); setGarmentPickerQuery(''); setGarmentPickerOpen(true); }}
              >
                {draftGarment
                  ? (
                    <>
                      <span className="marketplace-garment-art"><GarmentArt item={draftGarment.item} /></span>
                      <span className="marketplace-garment-choose-copy">
                        <strong>{draftGarment.item.name}</strong>
                        <span>{draftGarment.item.category} · Change garment</span>
                      </span>
                    </>
                  )
                  : <><Shirt size={18} /> Choose a garment from your closet</>}
              </button>
            </div>
            <div className="marketplace-sell-fields">
              <label className="form-field">
                <span>Item name</span>
                <input
                  type="text"
                  maxLength={80}
                  placeholder="e.g. Linen blazer"
                  value={marketplaceDraft.name}
                  onChange={(event) => setMarketplaceDraft((current) => ({ ...current, name: event.target.value }))}
                />
              </label>
              <label className="form-field">
                <span>Price (MXN)</span>
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  inputMode="decimal"
                  placeholder="450"
                  value={marketplaceDraft.price}
                  onChange={(event) => setMarketplaceDraft((current) => ({ ...current, price: event.target.value }))}
                />
              </label>
              <label className="form-field">
                <span>Size</span>
                <select
                  value={marketplaceDraft.size}
                  onChange={(event) => setMarketplaceDraft((current) => ({ ...current, size: event.target.value }))}
                >
                  <option value="" disabled>Choose a size</option>
                  {draftSizes.map((size) => <option key={size}>{size}</option>)}
                </select>
              </label>
              <label className="form-field">
                <span>Condition</span>
                <select
                  value={marketplaceDraft.condition}
                  onChange={(event) => setMarketplaceDraft((current) => ({ ...current, condition: event.target.value }))}
                >
                  <option value="" disabled>Choose a condition</option>
                  {Object.entries(MARKETPLACE_CONDITIONS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
              <label className="form-field marketplace-description-field">
                <span>Description</span>
                <textarea
                  rows={4}
                  maxLength={1000}
                  placeholder="Share details about the piece and what makes it special."
                  value={marketplaceDraft.description}
                  onChange={(event) => setMarketplaceDraft((current) => ({ ...current, description: event.target.value }))}
                />
              </label>
            </div>
            <div className="dialog-actions">
              <button className="button dialog-button" type="button" onClick={() => setMarketplaceSellFormOpen(false)}>Cancel</button>
              <button className="button dialog-button" type="submit" disabled={marketplaceBusy}><Plus size={15} /> Publish listing</button>
            </div>
            {marketplaceNotice && <p className="inline-notice" role="status">{marketplaceNotice}</p>}
          </form>
        </div>
      )}
      {marketplaceSellFormOpen && garmentPickerOpen && (
        <div className="dialog-backdrop is-centered garment-picker-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setGarmentPickerOpen(false);
        }}>
          <section className="profile-dialog garment-picker-dialog" role="dialog" aria-modal="true" aria-labelledby="garment-picker-title">
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">YOUR CLOSET</p>
                <h2 id="garment-picker-title">Choose a garment</h2>
              </div>
              <button className="icon-button" type="button" onClick={() => setGarmentPickerOpen(false)} aria-label="Close garment picker"><X size={19} /></button>
            </div>
            <div className="marketplace-tabs garment-picker-tabs" role="tablist" aria-label="Garment categories">
              {CATEGORIES.map((category) => (
                <button
                  key={category}
                  className={`marketplace-tab${garmentPickerCategory === category ? ' is-active' : ''}`}
                  role="tab"
                  type="button"
                  aria-selected={garmentPickerCategory === category}
                  onClick={() => setGarmentPickerCategory(category)}
                >
                  {category}
                </button>
              ))}
            </div>
            <label className="marketplace-search garment-picker-search">
              <Search size={16} aria-hidden="true" />
              <input
                type="search"
                aria-label="Search your closet"
                placeholder="Search your closet"
                value={garmentPickerQuery}
                onChange={(event) => setGarmentPickerQuery(event.target.value)}
              />
            </label>
            {(() => {
              const term = garmentPickerQuery.trim().toLowerCase();
              const shown = sellableGarments().filter((entry) => (
                (garmentPickerCategory === 'All' || entry.item.category === garmentPickerCategory)
                && entry.item.name.toLowerCase().includes(term)
              ));
              if (shown.length === 0) return <p className="empty-state">No garments match. Only garments already saved to your account can be sold.</p>;
              return (
                <div className="marketplace-garment-grid garment-picker-grid" role="radiogroup" aria-label="Garments">
                  {shown.map((entry) => (
                    <button
                      key={entry.remoteId}
                      className={`marketplace-garment-option${marketplaceDraft.garmentId === entry.remoteId ? ' is-selected' : ''}`}
                      type="button"
                      role="radio"
                      aria-checked={marketplaceDraft.garmentId === entry.remoteId}
                      onClick={() => chooseListingGarment(entry)}
                    >
                      <span className="marketplace-garment-art"><GarmentArt item={entry.item} /></span>
                      <span className="marketplace-garment-name">{entry.item.name}</span>
                    </button>
                  ))}
                </div>
              );
            })()}
          </section>
        </div>
      )}
      {listingToDelete && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setListingToDelete(null);
        }}>
          <section className="profile-dialog confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-listing-title">
            <h2 id="delete-listing-title" className="confirm-dialog-title">
              Delete the listing “{listingToDelete.name}”? This can’t be undone.
            </h2>
            <div className="confirm-dialog-actions">
              <button className="button confirm-cancel" type="button" autoFocus disabled={marketplaceBusy} onClick={() => setListingToDelete(null)}>
                <X size={15} /> Cancel
              </button>
              <button className="button confirm-delete" type="button" disabled={marketplaceBusy} onClick={() => removeListing(listingToDelete)}>
                <Trash2 size={15} /> Delete
              </button>
            </div>
          </section>
        </div>
      )}
      {canSell && (
        <div className="closet-add-row">
          <button
            className="button button-dark closet-add-button"
            type="button"
            aria-label={marketplaceSellFormOpen ? 'Close listing form' : 'Publish a listing'}
            aria-expanded={marketplaceSellFormOpen}
            aria-haspopup="dialog"
            aria-controls={marketplaceSellFormOpen ? 'marketplace-sell-form' : undefined}
            onClick={() => { setMarketplaceNotice(''); setMarketplaceSellFormOpen((open) => !open); }}
          >
            {marketplaceSellFormOpen ? <X size={27} /> : <Plus size={27} />}
          </button>
        </div>
      )}
      </>
    );
  }

  function isFollowing(listing) {
    return followedSellers.some((seller) => seller.key === sellerKeyOf(listing));
  }

  function toggleFollowSeller(listing) {
    const key = sellerKeyOf(listing);
    setFollowedSellers((current) => (
      current.some((seller) => seller.key === key)
        ? current.filter((seller) => seller.key !== key)
        : [...current, { key, name: listing.seller.name }]
    ));
  }

  function closeFollowing() {
    setFollowingQuery('');
    setFollowingClosing(true);
    setTimeout(() => { setFollowingOpen(false); setFollowingClosing(false); }, 220);
  }

  function renderMemberCard(person, note, actions) {
    return (
      <article className="community-member-card" key={person.id}>
        <div className="community-member-avatar" style={{ '--member-accent': memberAccent(person.username) }} aria-hidden="true">
          {memberInitials(person.name)}
        </div>
        <div className="community-member-copy">
          <strong>{person.name}</strong>
          <span>@{person.username}</span>
          {note && <small>{note}</small>}
        </div>
        {actions}
      </article>
    );
  }

  function renderConnectionActions(person) {
    const busy = connectionBusyId === person.id;
    if (person.relation === 'received') {
      return (
        <div className="community-member-actions">
          <button className="button community-connect-button is-connected" type="button" disabled={busy} onClick={() => changeConnection(person, 'accept')}>
            <Check size={14} /> Accept
          </button>
          <button className="button community-connect-button community-decline-button" type="button" disabled={busy} aria-label={`Decline ${person.name}`} title="Decline" onClick={() => changeConnection(person, 'decline')}>
            <X size={14} />
          </button>
        </div>
      );
    }
    if (person.relation === 'friends') {
      return (
        <span className="button community-connect-button is-connected" aria-label={`Connected with ${person.name}`}>
          <Check size={14} /> Connected
        </span>
      );
    }
    if (person.relation === 'sent') {
      return (
        <button className="button community-connect-button is-pending" type="button" disabled={busy} title="Cancel request" onClick={() => changeConnection(person, 'cancel')}>
          <Check size={14} /> Requested
        </button>
      );
    }
    return (
      <button className="button community-connect-button" type="button" disabled={busy} onClick={() => changeConnection(person, 'request')}>
        <UserPlus size={14} /> Connect
      </button>
    );
  }

  function renderLobby() {
    const searching = communityScope === 'People' && peopleQuery.trim().replace(/^@/, '').length >= 2;
    const searchTerm = mobilePeopleSearchOpen ? peopleQuery.trim().replace(/^@/, '').toLowerCase() : '';
    const friendsOpen = connectionsOpen || (mobilePeopleSearchOpen && communityScope === 'Friends');
    const peoplePanelOpen = peopleOpen || (mobilePeopleSearchOpen && communityScope === 'People');
    const outfitsPanelOpen = outfitsOpen || (mobilePeopleSearchOpen && communityScope === 'Outfits');
    const shownFriends = communityScope === 'Friends' && searchTerm
      ? connections.friends.filter((friend) => `${friend.name} ${friend.username || ''}`.toLowerCase().includes(searchTerm))
      : connections.friends;
    const shownOutfits = communityScope === 'Outfits' && searchTerm
      ? sharedOutfits.filter((outfit) => `${outfit.title} ${outfit.lookName} ${outfit.host}`.toLowerCase().includes(searchTerm))
      : sharedOutfits;
    return (
      <section className="page-content lobby-page" aria-labelledby="lobby-heading">
        <div className={`community-page-heading lobby-heading${mobilePeopleSearchOpen ? ' is-search-open' : ''}`}>
          <h1 id="lobby-heading">Community</h1>
          <div className={`search-control lobby-search-control${mobilePeopleSearchOpen ? ' is-open' : ''}`}>
            {mobilePeopleSearchOpen && (
              <label className="search-field">
                <Search size={17} aria-hidden="true" />
                <input
                  autoFocus
                  type="search"
                  aria-label={`Search ${communityScope.toLowerCase()}`}
                  placeholder={`Search ${communityScope.toLowerCase()}`}
                  value={peopleQuery}
                  onChange={(event) => setPeopleQuery(event.target.value)}
                />
              </label>
            )}
            <button
              className="icon-button search-toggle"
              type="button"
              aria-label={mobilePeopleSearchOpen ? 'Close search' : 'Search people'}
              onClick={() => {
                setMobilePeopleSearchOpen((open) => !open);
                setPeopleQuery('');
              }}
            >
              {mobilePeopleSearchOpen ? <X size={19} /> : <Search size={19} />}
            </button>
          </div>
          <button
            className="icon-button header-context-action community-heading-back-action"
            type="button"
            aria-label="Return to 3D view"
            title="3D view"
            onClick={() => navigateTo('studio')}
          >
            <ArrowLeft size={19} />
          </button>
        </div>

        {mobilePeopleSearchOpen && (
          <div className="marketplace-tabs lobby-scope-tabs" role="tablist" aria-label="What to search">
            {['Friends', 'People', 'Outfits'].map((scope) => (
              <button
                key={scope}
                className={`marketplace-tab${communityScope === scope ? ' is-active' : ''}`}
                role="tab"
                type="button"
                aria-selected={communityScope === scope}
                onClick={() => setCommunityScope(scope)}
              >
                {scope}
              </button>
            ))}
          </div>
        )}

        <div className="lobby-stack" ref={lobbyStackRef}>
        <div className={`lobby-block ${mobilePeopleSearchOpen && communityScope === 'Friends' ? ' is-top' : ''}`} data-lobby-block="Friends">
        <div className="lobby-connections-row">
          <button
            className={`lobby-connections-bar${friendsOpen ? ' is-open' : ''}`}
            type="button"
            aria-expanded={friendsOpen}
            aria-controls="your-connections-list"
            onClick={() => setConnectionsOpen((open) => !open)}
          >
            <span className="lobby-connections-title">Your connections</span>
            <span className="lobby-connections-count">{connections.friends.length} {connections.friends.length === 1 ? 'friend' : 'friends'}</span>
            <ChevronDown className="lobby-connections-chevron" size={16} aria-hidden="true" />
          </button>
          <button
            className="button button-outline lobby-mobile-action lobby-mobile-requests"
            type="button"
            aria-label={`Notifications: ${connections.incoming.length} pending invitations`}
            title="Notifications"
            onClick={() => {
              setConnectionToast(null);
              setMobileNotificationsOpen(true);
            }}
          >
            <Mail size={18} />
            {connections.incoming.length > 0 && <span className="lobby-mobile-action-badge">{connections.incoming.length}</span>}
          </button>
        </div>

        {friendsOpen && (
          <section className="lobby-panel lobby-connections-list" id="your-connections-list" aria-label="Your connections">
            <div className="community-member-list">
              {shownFriends.map((friend) => renderMemberCard(
                friend,
                connectedSince(friend.since),
                <div className="community-member-actions">
                  {renderConnectionActions({ ...friend, relation: 'friends' })}
                  <button
                    className="button community-connect-button community-decline-button"
                    type="button"
                    disabled={connectionBusyId === friend.id}
                    aria-label={`Remove ${friend.name} from your connections`}
                    title="Remove connection"
                    onClick={() => setFriendToRemove(friend)}
                  >
                    <UserMinus size={14} />
                  </button>
                </div>,
              ))}
            </div>
            {connections.friends.length > 0 && shownFriends.length === 0 && (
              <p className="lobby-empty">No friends match “{peopleQuery.trim()}”.</p>
            )}
            {connections.friends.length === 0 && (
              <p className="lobby-empty">
                {connections.outgoing.length
                  ? `Waiting for ${connections.outgoing.length} ${connections.outgoing.length === 1 ? 'person' : 'people'} to accept your request.`
                  : 'Search for people and send them a request. Once they accept, they appear here.'}
              </p>
            )}
          </section>
        )}
        </div>

        {mobileNotificationsOpen && createPortal(
          <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
            if (event.target === event.currentTarget) setMobileNotificationsOpen(false);
          }}>
            <section className="profile-dialog closet-add-dialog lobby-notifications-dialog" role="dialog" aria-modal="true" aria-labelledby="notifications-title" ref={mobileNotificationsRef}>
              <div className="dialog-heading">
                <h2 id="notifications-title">Notifications</h2>
                <button className="icon-button" type="button" aria-label="Close notifications" onClick={() => setMobileNotificationsOpen(false)}>
                  <X size={18} />
                </button>
              </div>
              {connections.incoming.length > 0 ? (
                <div className="community-member-list">
                  {connections.incoming.map((person) => renderMemberCard(
                    person,
                    'Wants to connect with you',
                    renderConnectionActions({ ...person, relation: 'received' }),
                  ))}
                </div>
              ) : (
                <p className="lobby-empty">You’re all caught up.</p>
              )}
            </section>
          </div>
        , document.body)}

        {lobbyNotice && <p className="inline-notice lobby-notice" role="status">{lobbyNotice}</p>}

        {accountId && (
          <section className="lobby-panel jam-lobby-panel" aria-labelledby="jam-lobby-heading">
            <h2 id="jam-lobby-heading" className="jam-lobby-title">Shared closet</h2>
            <p className="jam-lobby-text">Dress up with up to {jam.maxMembers} friends in the same room and see each other's outfits live.</p>
            {jam.error && <p className="inline-notice error-notice" role="alert">{jam.error}</p>}
            {jam.invites.map((invite) => (
              <div className="jam-invite" key={invite.jamId}>
                <span><strong>{invite.from.name}</strong> invited you to a shared closet ({invite.members}/{jam.maxMembers}).</span>
                <span className="community-member-actions">
                  <button className="button community-connect-button is-connected" type="button" disabled={jam.busy} onClick={() => jam.join(invite.jamId)}>
                    <Check size={14} /> Join
                  </button>
                  <button className="button community-connect-button community-decline-button" type="button" disabled={jam.busy} aria-label="Decline invitation" onClick={() => jam.decline(invite.jamId)}>
                    <X size={14} />
                  </button>
                </span>
              </div>
            ))}
            <button className="button jam-lobby-enter" type="button" disabled={jam.busy} onClick={jam.enter}>
              <UsersRoundCollaboration size={16} /> Enter shared closet
            </button>
          </section>
        )}

        <div className="lobby-layout">
          <div className="lobby-column">
            {connections.incoming.length > 0 && (
              <section ref={connectionRequestsRef} className="lobby-panel lobby-requests-panel" aria-labelledby="connection-requests-heading">
                <div className="lobby-panel-heading">
                  <div>
                    <h2 id="connection-requests-heading">Connection requests</h2>
                  </div>
                  <span>{connections.incoming.length} pending</span>
                </div>
                <div className="community-member-list">
                  {connections.incoming.map((person) => renderMemberCard(
                    person,
                    'Wants to connect with you',
                    renderConnectionActions({ ...person, relation: 'received' }),
                  ))}
                </div>
              </section>
            )}

          </div>

          <div className="lobby-column">
          <div data-lobby-block="Outfits" className={`lobby-fold lobby-block${mobilePeopleSearchOpen && communityScope === 'Outfits' ? ' is-top' : ''}`}>
          <div className="lobby-connections-row">
            <button
              className={`lobby-connections-bar${outfitsPanelOpen ? ' is-open' : ''}`}
              type="button"
              aria-expanded={outfitsPanelOpen}
              aria-controls="shared-outfits-panel"
              onClick={() => setOutfitsOpen((open) => !open)}
            >
              <span className="lobby-connections-title" id="shared-outfits-heading">Shared outfits</span>
              <span className="lobby-connections-count">{shownOutfits.length}</span>
              <ChevronDown className="lobby-connections-chevron" size={16} aria-hidden="true" />
            </button>
            <button
              className="button button-outline lobby-mobile-action"
              type="button"
              aria-label={showPlanForm ? 'Cancel planning an outfit' : 'Plan an outfit'}
              title={showPlanForm ? 'Cancel' : 'Plan an outfit'}
              aria-expanded={showPlanForm}
              onClick={() => {
                if (!showPlanForm) setOutfitsOpen(true);
                setShowPlanForm(!showPlanForm);
                setLobbyNotice('');
              }}
            >
              {showPlanForm ? <X size={18} /> : <Plus size={18} />}
            </button>
          </div>
          {outfitsPanelOpen && (
          <section className="lobby-panel shared-outfits-panel" id="shared-outfits-panel" aria-labelledby="shared-outfits-heading">
            {showPlanForm && (
              <form className="shared-plan-form" onSubmit={createSharedOutfit}>
                <label className="form-field">
                  Plan name
                  <input
                    type="text"
                    required
                    maxLength={60}
                    value={planDraft.title}
                    onChange={(event) => setPlanDraft((current) => ({ ...current, title: event.target.value }))}
                    placeholder="e.g. Dinner downtown"
                  />
                </label>
                <label className="form-field">
                  Start with a saved look
                  <select
                    required
                    value={planDraft.lookId || savedLooks[0]?.id || ''}
                    onChange={(event) => setPlanDraft((current) => ({ ...current, lookId: event.target.value }))}
                  >
                    {savedLooks.map((look) => <option key={look.id} value={look.id}>{look.title}</option>)}
                  </select>
                </label>
                <label className="form-field">
                  Date and time
                  <input
                    type="datetime-local"
                    required
                    value={planDraft.date}
                    onChange={(event) => setPlanDraft((current) => ({ ...current, date: event.target.value }))}
                  />
                </label>
                <button className="button button-dark button-small" type="submit"><CalendarDays size={14} /> Create shared plan</button>
              </form>
            )}
            <div className="shared-plan-list">
              {shownOutfits.map((outfit) => {
                const hasJoined = joinedOutfitIds.includes(outfit.id);
                return (
                  <article className="shared-plan-card" key={outfit.id}>
                    <div className="shared-plan-art" aria-hidden="true">
                      {outfit.colors.map((color) => <span key={color} style={{ backgroundColor: color }} />)}
                    </div>
                    <div className="shared-plan-copy">
                      <div className="shared-plan-title">
                        <div>
                          <h3>{outfit.title}</h3>
                          <span>{outfit.lookName}</span>
                        </div>
                        <button
                          className={`shared-plan-join${hasJoined ? ' is-joined' : ''}`}
                          type="button"
                          aria-pressed={hasJoined}
                          onClick={() => toggleOutfitJoin(outfit.id)}
                        >
                          {hasJoined ? 'Joined' : 'Join'}
                        </button>
                      </div>
                      <p><CalendarDays size={13} /> {outfit.date}</p>
                      <small>Hosted by {outfit.host} · {outfit.members.length + 1} people</small>
                    </div>
                  </article>
                );
              })}
            </div>
            {shownOutfits.length === 0 && <p className="lobby-empty">No outfits match “{peopleQuery.trim()}”.</p>}
          </section>
          )}
          </div>
          <div data-lobby-block="People" className={`lobby-fold lobby-block${mobilePeopleSearchOpen && communityScope === 'People' ? ' is-top' : ''}`}>
            <button
              className={`lobby-connections-bar${peoplePanelOpen ? ' is-open' : ''}`}
              type="button"
              aria-expanded={peoplePanelOpen}
              aria-controls="community-people-panel"
              onClick={() => setPeopleOpen((open) => !open)}
            >
              <span className="lobby-connections-title" id="community-members-heading">People</span>
              {searching && !peopleSearching && <span className="lobby-connections-count">{peopleResults.length} found</span>}
              <ChevronDown className="lobby-connections-chevron" size={16} aria-hidden="true" />
            </button>
            {peoplePanelOpen && (
              <section className="lobby-panel lobby-search-results-panel is-searching" id="community-people-panel" aria-labelledby="community-members-heading">
                {!searching && (
                  <p className="lobby-empty">Use the search to find people on OnDressMe by name or @username.</p>
                )}
                {searching && peopleSearching && <p className="lobby-empty">Searching…</p>}
                <div className="community-member-list">
                  {searching && peopleResults.map((person) => renderMemberCard(
                    person,
                    person.relation === 'received' ? 'Wants to connect with you' : null,
                    renderConnectionActions(person),
                  ))}
                </div>
                {searching && !peopleSearching && peopleResults.length === 0 && (
                  <p className="lobby-empty">No one matches “{peopleQuery.trim()}”.</p>
                )}
              </section>
            )}
          </div>
          </div>
        </div>
        </div>

        {friendToRemove && (
          <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
            if (event.target === event.currentTarget) setFriendToRemove(null);
          }}>
            <section className="profile-dialog confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="remove-friend-title">
              <h2 id="remove-friend-title" className="confirm-dialog-title">
                Remove {friendToRemove.name} from your connections?
              </h2>
              <div className="confirm-dialog-actions">
                <button className="button confirm-cancel" type="button" autoFocus onClick={() => setFriendToRemove(null)}>
                  <X size={15} /> Cancel
                </button>
                <button
                  className="button confirm-delete"
                  type="button"
                  onClick={() => {
                    changeConnection(friendToRemove, 'remove');
                    setFriendToRemove(null);
                  }}
                >
                  <UserMinus size={15} /> Remove
                </button>
              </div>
            </section>
          </div>
        )}
      </section>
    );
  }

  function renderColorimetry() {
    return (
      <section
        className={`page-content colors-page${profileScreenDirection === 'forward' ? ' profile-slide-forward' : ''}`}
        aria-labelledby="colorimetry-heading"
      >
        <div className="page-heading">
          <div>
            <p className="eyebrow">YOUR PROFILE</p>
            <h1 id="colorimetry-heading">Colorimetry</h1>
          </div>
        </div>
        <ColorimetryFlow
          onTryInStudio={tryRecommendedLook}
          onFindInCloset={chooseItemFromColors}
        />
      </section>
    );
  }

  useEffect(() => {
    if (!bannerMenu) return undefined;
    const close = (event) => {
      if (event.type === 'keydown' ? event.key === 'Escape' : !bannerActionsRef.current?.contains(event.target)) setBannerMenu(null);
    };
    document.addEventListener('pointerdown', close);
    document.addEventListener('keydown', close);
    return () => {
      document.removeEventListener('pointerdown', close);
      document.removeEventListener('keydown', close);
    };
  }, [bannerMenu]);

  function renderProfileBannerActions() {
    return (
      <div className="profile-banner-actions" ref={bannerActionsRef}>
        <button
          className="button button-light profile-banner-change"
          type="button"
          aria-haspopup="menu"
          aria-expanded={Boolean(bannerMenu)}
          onClick={() => setBannerMenu((open) => (open ? null : 'menu'))}
        >
          <Upload size={14} /> Customize
        </button>
        {bannerMenu && (
          <div className="banner-menu" role="menu" aria-label="Banner options">
            {bannerMenu === 'menu' ? (
              <>
                <button className="banner-menu-item" type="button" role="menuitem" onClick={() => { setBannerMenu(null); profileAvatarInputRef.current?.click(); }}>
                  <UserRound size={15} /> Upload profile photo
                </button>
                <button className="banner-menu-item" type="button" role="menuitem" onClick={() => { setBannerMenu(null); profileBannerInputRef.current?.click(); }}>
                  <RectangleHorizontalPlus size={15} /> Upload banner photo
                </button>
                <button className="banner-menu-item" type="button" role="menuitem" onClick={() => setBannerMenu('color')}>
                  <Palette size={15} /> Change color
                </button>
              </>
            ) : (
              <>
                <button className="banner-menu-back" type="button" onClick={() => setBannerMenu('menu')}>
                  <ArrowLeft size={14} /> Change color
                </button>
                <BannerColorPicker
                  color={profileCardColor}
                  onChange={(hex) => { setProfileBanner(null); saveProfileCardColor(hex); }}
                  onReset={() => saveProfileCardColor(null)}
                />
              </>
            )}
          </div>
        )}
        {profileBanner && (
          <button
            className="button button-light profile-banner-remove"
            type="button"
            aria-label="Remove banner"
            title="Remove banner"
            onClick={() => {
              setProfileBanner(null);
              setProfileBannerError('');
            }}
          >
            <Trash2 size={14} />
          </button>
        )}
        <input
          ref={profileAvatarInputRef}
          className="sr-only"
          type="file"
          accept="image/*"
          aria-label="Upload profile photo"
          onChange={handleProfilePhotoUpload}
        />
        <input
          ref={profileBannerInputRef}
          className="sr-only"
          type="file"
          accept="image/*"
          aria-label="Upload profile banner"
          onChange={handleProfileBannerUpload}
        />
      </div>
    );
  }

  function renderStoreProfile() {
    return (
      <section className="page-content profile-page" aria-labelledby="store-profile-heading">
        <div
          className={`profile-hero-card${profileBanner ? ' has-profile-banner' : ''}`}
          style={{ ...profileCardStyle(profileCardColor), ...(profileBanner ? { '--profile-banner-image': `url("${profileBanner}")` } : {}) }}
        >
          <div className="profile-identity">
            <ProfileAvatar photo={null} name={authUser.name} />
            <div className="profile-identity-copy">
              <span className="profile-membership">STORE ACCOUNT</span>
              <h2 id="store-profile-heading">{authUser.name}</h2>
              <p>{authUser.email}</p>
              <p>{authUser.phone || 'Add a phone number to enable WhatsApp contact.'}</p>
            </div>
          </div>
          <div className="profile-hero-actions">
            {renderProfileBannerActions()}
            <button className="button button-light" type="button" onClick={handleSignOut}>Sign out</button>
          </div>
        </div>
        {profileBannerError && <p className="inline-notice error-notice" role="alert">{profileBannerError}</p>}
        <div className="profile-content-grid">
          <article className="profile-panel">
            <div className="panel-heading"><h2>Store profile</h2></div>
            <p>Your store account can browse the pieces listed in Marketplace.</p>
            <button className="text-link" type="button" onClick={() => navigateTo('marketplace')}>
              Go to Marketplace <ArrowRight size={15} />
            </button>
          </article>
        </div>
      </section>
    );
  }

  function renderProfile() {
    return (
      <section
        className={`page-content profile-page${profileScreenDirection === 'backward' ? ' profile-slide-backward' : ''}`}
        aria-labelledby="your-profile-heading"
      >
        <div
          className={`profile-hero-card profile-own-hero${profileBanner ? ' has-profile-banner' : ''}`}
          style={{ ...profileCardStyle(profileCardColor), ...(profileBanner ? { '--profile-banner-image': `url("${profileBanner}")` } : {}) }}
        >
          <button
            className="profile-theme-button"
            type="button"
            onClick={() => setIsDarkMode((current) => !current)}
            aria-label={isDarkMode ? 'Switch to light mode' : 'Switch to dark mode'}
            aria-pressed={isDarkMode}
            title={isDarkMode ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            {isDarkMode ? <Sun size={15} /> : <Moon size={15} />}
          </button>
          <div className="profile-identity">
            <ProfileAvatar photo={profilePhoto} name={profile.name} />
            <div className="profile-identity-copy">
             
              <h2 className={authUser.username ? 'profile-handle' : undefined}>{authUser.username ? `@${authUser.username}` : profile.name}</h2>
              {authUser.username && <p className="profile-username">{profile.name}</p>}
              <p>Finding your fit, one look at a time.</p>
            </div>
          </div>
          {renderProfileBannerActions()}
        </div>
        {profileBannerError && <p className="inline-notice error-notice" role="alert">{profileBannerError}</p>}
   <button
          className="color-profile-link"
          type="button"
          onClick={() => {
            setProfileScreenDirection('forward');
            setColorimetryOpen(true);
          }}
        >
          <span className="color-link-icon"><Palette size={19} /></span>
          <span><strong>Your color recommendations</strong><small>{colorimetrySummary(colorimetry?.result)}</small></span>
          <ChevronRight size={18} />
        </button>
        
        <div className="saved-looks-section">
          <div className="section-heading">
            <div>
              <h2>
                Saved outfits <span className="saved-count">{savedLooks.length}</span>
                {!editingLooks && savedLooks.length > 0 && (
                  <button className="saved-looks-edit" type="button" onClick={startEditingLooks} aria-label="Edit saved outfits">
                    <SquarePen size={16} />
                  </button>
                )}
              </h2>
            </div>
            <button className="text-link" type="button" onClick={() => navigateTo('closet')}>My closet <ArrowRight size={15} /></button>
          </div>
          <div className="saved-look-grid">
            {savedLooks.map((look) => (
              <SavedLookCard
                key={look.id}
                look={look}
                editing={editingLooks}
                selected={selectedLookIds.includes(look.id)}
                draftName={lookDrafts[look.id] ?? look.title}
                onDraftName={(name) => setLookDrafts((current) => ({ ...current, [look.id]: name }))}
                onClick={() => (editingLooks ? toggleLookSelection(look.id) : applySavedLook(look))}
              />
            ))}
          </div>
          {lookNotice && <p className="inline-notice" role="status">{lookNotice}</p>}
          <button
            className="button button-outline device-reset-button"
            type="button"
            onClick={() => setDeviceResetOpen(true)}
          >
            <Trash2 size={15} /> Temporary reset
          </button>
        </div>

        {createPortal(
        <div className="closet-add-row">
          <button
            className="button button-dark closet-add-button"
            type="button"
            aria-label="Replay the tutorial"
            title="Replay the tutorial"
            onClick={() => setTutorialConfirmOpen(true)}
          >
            <QuestionMark size={29} />
          </button>
        </div>,
          document.body,
        )}

      </section>
    );
  }

  if (!authUser) {
    return <AuthScreen onAuthenticated={handleAuthentication} />;
  }

  // La cuenta admin no es personal ni de tienda: no tiene maniquí ni clóset, solo administra los workers.
  if (authUser.role === 'admin') {
    return <AdminScreen account={authUser} onSignOut={handleSignOut} />;
  }

  return (
    <div
      className={`app-shell${searchActive ? ' is-searching' : ''}`}
      onClickCapture={(event) => {
        // buscando en el closet, el header y el navbar quedan desenfocados: picarlos solo cierra la búsqueda
        if (!(searchOpen && activeSection === 'closet') || !event.target.closest('.site-header, .mobile-nav')) return;
        event.preventDefault();
        event.stopPropagation();
        setSearchOpen(false);
        setSearchQuery('');
      }}
    >
      <header className="site-header">
        <button className="wordmark" type="button" onClick={() => navigateTo(authUser.role === 'store' ? 'marketplace' : 'studio')} aria-label="OnDressMe home">
          <img className="wordmark-image" src="/ondressme-logo2.png" alt="" />
          <span className="wordmark-name">OnDressMe</span>
        </button>
        <nav className={`desktop-nav${authUser.role === 'store' ? ' is-store-nav' : ''}`} aria-label="Main navigation">
          {visibleSections.map(({ id, label, icon: Icon }) => (
            <button key={id} type="button" className={activeSection === id ? 'desktop-nav-item is-active' : 'desktop-nav-item'} onClick={() => navigateTo(id)} aria-label={label} title={label}>
              <Icon size={16} /><span className="desktop-nav-label">{label}</span>
            </button>
          ))}
        </nav>
        <div className="header-context-slot">
          {activeSection === 'studio' && jam.jam && (
            <button
              className="icon-button header-context-action"
              type="button"
              aria-label="Leave jam"
              title="Leave jam"
              disabled={jam.busy}
              onClick={leaveJam}
            >
              <LogOut size={19} />
            </button>
          )}
          {activeSection === 'studio' && !jam.jam && (
            <button
              className="icon-button header-context-action"
              type="button"
              aria-label="Go to Lobby"
              title="Lobby"
              onClick={() => navigateTo('lobby')}
            >
              <UserGroup size={19} />
              {connections.incoming.length + jam.invites.length > 0 && (
                <span className="header-badge" aria-label={`${connections.incoming.length + jam.invites.length} notifications`}>
                {connections.incoming.length + jam.invites.length}
                </span>
              )}
            </button>
          )}
          {activeSection === 'lobby' && (
            <button
              className="icon-button header-context-action lobby-header-back-action"
              type="button"
              aria-label="Return to 3D view"
              title="3D view"
              onClick={() => navigateTo('studio')}
            >
              <ArrowLeft size={19} />
            </button>
          )}
          {activeSection === 'closet' && (
            <button
              className={`icon-button header-context-action${closetEditMode ? ' is-active' : ''}`}
              type="button"
              aria-pressed={closetEditMode}
              aria-label={closetEditMode ? 'Finish editing closet' : 'Edit closet clothes'}
              title={closetEditMode ? 'Done' : 'Edit clothes'}
              onClick={closetEditMode ? finishEditingCloset : startEditingCloset}
            >
              {closetEditMode ? <Check size={19} /> : <SquarePen size={19} />}
            </button>
          )}
          {activeSection === 'marketplace' && (
            <button
              className="icon-button header-context-action"
              type="button"
              aria-label="Sellers you follow"
              aria-haspopup="dialog"
              title="Following"
              onClick={() => { setFollowingClosing(false); setFollowingOpen(true); }}
            >
              <UserRoundStar size={19} />
            </button>
          )}
          {activeSection === 'profile' && colorimetryOpen && (
            <button
              className="icon-button header-context-action"
              type="button"
              aria-label="Back to profile"
              title="Back to profile"
              onClick={() => {
                setProfileScreenDirection('backward');
                setColorimetryOpen(false);
              }}
            >
              <ArrowLeft size={19} />
            </button>
          )}
          {activeSection === 'profile' && !colorimetryOpen && (
            <button
              className="icon-button header-context-action"
              type="button"
              aria-label="Edit profile"
              title="Edit profile"
              onClick={authUser.role === 'store' ? openStoreProfileEditor : openProfileEditor}
            >
              <Settings size={19} />
            </button>
          )}
        </div>
        <button className="header-avatar-button" type="button" onClick={() => navigateTo('profile')} aria-label="Open your profile">
          <ProfileAvatar photo={profilePhoto} name={profile.name} />
        </button>
      </header>

      <main className="app-main">
        {jam.jam && activeSection === 'studio' && (
          <ClosetJam
            jam={jam.jam}
            maxMembers={jam.maxMembers}
            error={jam.error}
            busy={jam.busy}
            friends={connections.friends}
            avatarUrl={avatarUrl}
            ownGarments={sceneGarments}
            measurements={measurements}
            wardrobe={filteredWardrobe.filter((item) => item.garmentId)}
            pageRef={(element) => {
              studioPageRef.current = element;
              element?.style.setProperty('--collapse', String(collapseRef.current));
            }}
            pageClassName={wardrobeCollapsed ? ' is-wardrobe-collapsed' : ''}
            renderWardrobeTabs={() => renderCategoryTabs(true)}
            lightingMode={lightingMode}
            isItemSelected={isItemSelected}
            onToggleItem={selectGarment}
            renderGarmentCard={(item, selected, onClick) => (
              <GarmentCard key={item.id} item={item} selected={selected} onClick={onClick} />
            )}
          />
        )}
        {!jam.jam && activeSection === 'studio' && renderStudio()}
        {activeSection === 'closet' && renderCloset()}
        {activeSection === 'marketplace' && renderMarketplace()}
        {activeSection === 'lobby' && renderLobby()}
        {activeSection === 'profile' && (authUser.role === 'store'
          ? renderStoreProfile()
          : colorimetryOpen ? renderColorimetry() : renderProfile())}
      </main>

      <nav
        ref={mobileNavRef}
        className={`mobile-nav${isMobileNavVisible && !editingLooks && !closetEditMode ? '' : ' is-hidden'}${navDrag !== null ? ' is-dragging' : ''}`}
        aria-label="Main navigation"
        aria-hidden={!isMobileNavVisible}
        style={{
          '--nav-pos': navDrag ?? Math.max(0, visibleSections.findIndex(({ id }) => id === activeSection)),
          '--nav-count': visibleSections.length,
        }}
        onPointerDown={(event) => {
          navGesture.current = { id: event.pointerId, x: event.clientX, dragging: false };
        }}
        onPointerMove={(event) => {
          const gesture = navGesture.current;
          if (!gesture || gesture.id !== event.pointerId) return;
          if (!gesture.dragging && Math.abs(event.clientX - gesture.x) < 6) return;
          if (!gesture.dragging) {
            gesture.dragging = true;
            event.currentTarget.setPointerCapture(event.pointerId);
          }
          setNavDrag(navPositionAt(event.currentTarget, event.clientX, visibleSections.length));
        }}
        onPointerUp={(event) => {
          const gesture = navGesture.current;
          navGesture.current = null;
          if (!gesture?.dragging) return;
          // al soltar, la bolita se acomoda en la sección más cercana y se abre esa sección
          gesture.suppressClick = true;
          navGesture.current = gesture;
          setTimeout(() => { if (navGesture.current === gesture) navGesture.current = null; }, 0); // por si no llega el clic
          setNavDrag(null);
          navigateTo(visibleSections[Math.round(navPositionAt(event.currentTarget, event.clientX, visibleSections.length))].id);
        }}
        onPointerCancel={() => { navGesture.current = null; setNavDrag(null); }}
        onClickCapture={(event) => {
          // el clic que llega al soltar un arrastre no cuenta como picar una sección
          if (navGesture.current?.suppressClick) {
            event.preventDefault();
            event.stopPropagation();
            navGesture.current = null;
          }
        }}
      >
        <span className="mobile-nav-indicator" aria-hidden="true" />
        {visibleSections.map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" className={`mobile-nav-item${activeSection === id ? ' is-active' : ''}${id === 'profile' ? ' is-profile' : ''}`} onClick={() => navigateTo(id)} aria-current={activeSection === id ? 'page' : undefined}>
            <Icon size={20} strokeWidth={activeSection === id ? 2.2 : 1.7} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      {(editingLooks || closetEditMode) && (
        // en lugar del navbar: guardar cambios (check), cuántos hay seleccionados y borrar (trash)
        <div className="look-edit-bar" role="toolbar" aria-label={editingLooks ? 'Edit saved outfits' : 'Edit closet pieces'}>
          <button className="look-edit-button" type="button" onClick={editingLooks ? finishEditingLooks : finishEditingCloset} aria-label="Save changes">
            <Check size={22} />
          </button>
          <span className="look-edit-count" role="status">
            {editingLooks ? selectedLookIds.length : selectedClosetIds.length} {(editingLooks ? selectedLookIds.length : selectedClosetIds.length) === 1 ? 'seleccionado' : 'seleccionados'}
          </span>
          <button
            className="look-edit-button"
            type="button"
            onClick={() => (editingLooks ? setConfirmDeleteLooks(true) : setConfirmDeleteCloset(true))}
            disabled={!(editingLooks ? selectedLookIds.length : selectedClosetIds.length)}
            aria-label={editingLooks ? 'Delete selected outfits' : 'Delete selected pieces'}
          >
            <Trash2 size={21} />
          </button>
        </div>
      )}

      {confirmDeleteCloset && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setConfirmDeleteCloset(false);
        }}>
          <section className="profile-dialog confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-closet-title">
            <h2 id="delete-closet-title" className="confirm-dialog-title">
              Delete {selectedClosetIds.length} {selectedClosetIds.length === 1 ? 'piece' : 'pieces'}?
            </h2>
            <div className="confirm-dialog-actions">
              <button className="button confirm-cancel" type="button" autoFocus onClick={() => setConfirmDeleteCloset(false)}>
                <X size={15} /> Cancel
              </button>
              <button className="button confirm-delete" type="button" onClick={deleteSelectedClosetItems}>
                <Trash2 size={15} /> Yes, delete
              </button>
            </div>
          </section>
        </div>
      )}

      {confirmDeleteLooks && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setConfirmDeleteLooks(false);
        }}>
          <section className="profile-dialog confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-looks-title">
            <h2 id="delete-looks-title" className="confirm-dialog-title">
              Delete {selectedLookIds.length} {selectedLookIds.length === 1 ? 'outfit' : 'outfits'}?
            </h2>
            <div className="confirm-dialog-actions">
              <button className="button confirm-cancel" type="button" autoFocus onClick={() => setConfirmDeleteLooks(false)}>
                <X size={15} /> Cancel
              </button>
              <button className="button confirm-delete" type="button" onClick={deleteSelectedLooks}>
                <Trash2 size={15} /> Yes, delete
              </button>
            </div>
          </section>
        </div>
      )}

      {connectionToast && (
        <div className="connection-toast" role="status" style={toastPlace || undefined}>
          <UserPlus size={16} aria-hidden="true" />
          <span>{connectionToast}</span>
          {activeSection !== 'lobby' && (
            <button type="button" className="text-link" onClick={() => { navigateTo('lobby'); setConnectionToast(null); }}>View</button>
          )}
          <button type="button" className="connection-toast-close" aria-label="Dismiss" onClick={() => setConnectionToast(null)}>
            <X size={14} />
          </button>
        </div>
      )}

      {garmentJobs.length > 0 && (
        <div className="garment-jobs" aria-live="polite">
          {garmentJobs.map((job) => (
            <button
              key={job.id}
              type="button"
              className={`garment-job is-${job.status}`}
              aria-label={job.status === 'working' ? 'Creating your piece'
                : job.status === 'done' ? 'Your piece is ready' : `Your piece failed: ${job.message} (tap to close)`}
              onClick={() => {
                if (job.status === 'error') setGarmentJobs((current) => current.filter((other) => other.id !== job.id));
              }}
            >
              {job.image ? <img src={job.image} alt="" /> : <Shirt size={20} />}
              {job.status === 'done' && <span className="garment-job-badge"><Check size={22} strokeWidth={3} /></span>}
              {job.status === 'error' && <span className="garment-job-badge">!</span>}
              {job.status === 'error' && <span className="garment-job-message">{job.message}</span>}
            </button>
          ))}
        </div>
      )}

      {deviceResetOpen && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setDeviceResetOpen(false);
        }}>
          <section className="profile-dialog confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="device-reset-title">
            <h2 id="device-reset-title" className="confirm-dialog-title">
              Delete your mannequin and all its clothes from your account and this device?
            </h2>
            <div className="confirm-dialog-actions">
              <button className="button confirm-cancel" type="button" autoFocus onClick={() => setDeviceResetOpen(false)}>
                <X size={15} /> Cancel
              </button>
              <button
                className="button confirm-delete"
                type="button"
                onClick={() => resetDevice().catch((error) => setClosetNotice(error.message))}
              >
                <Trash2 size={15} /> Yes, delete
              </button>
            </div>
          </section>
        </div>
      )}

      {selectedMarketplaceListing && (
        <div className="dialog-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setSelectedMarketplaceListing(null);
        }}>
          <section className="profile-dialog listing-detail-dialog" role="dialog" aria-modal="true" aria-labelledby="listing-detail-title">
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">MARKETPLACE LISTING</p>
                <h2 id="listing-detail-title">{selectedMarketplaceListing.name}</h2>
              </div>
              <button className="icon-button" type="button" onClick={() => setSelectedMarketplaceListing(null)} aria-label="Close listing details"><X size={19} /></button>
            </div>
            <div className="listing-detail-layout">
              <div className="listing-detail-image">
                {renderListingArt(selectedMarketplaceListing)}
              </div>
              <div className="listing-detail-copy">
                <strong className="listing-detail-price">${Number(selectedMarketplaceListing.price).toFixed(2)} {selectedMarketplaceListing.currency}</strong>
                <h3>Description</h3>
                <p className="listing-detail-description">{selectedMarketplaceListing.description || 'No description provided.'}</p>
                <dl className="listing-detail-facts">
                  <div><dt>Category</dt><dd>{selectedMarketplaceListing.category}</dd></div>
                  <div><dt>Size</dt><dd>{selectedMarketplaceListing.size}</dd></div>
                  <div><dt>Condition</dt><dd>{MARKETPLACE_CONDITIONS[selectedMarketplaceListing.condition]}</dd></div>
                </dl>
                <div className="listing-seller-contact">
                  <p className="eyebrow">SELLER</p>
                  <strong>{selectedMarketplaceListing.seller.name}{selectedMarketplaceListing.seller.username ? ` · @${selectedMarketplaceListing.seller.username}` : ''}</strong>
                  {selectedMarketplaceListing.mine && <p className="listing-contact-unavailable">This is your listing.</p>}
                  {!selectedMarketplaceListing.mine && (
                    <button
                      className="button button-outline button-small listing-follow-button"
                      type="button"
                      aria-pressed={isFollowing(selectedMarketplaceListing)}
                      onClick={() => toggleFollowSeller(selectedMarketplaceListing)}
                    >
                      {isFollowing(selectedMarketplaceListing) ? <><UserRoundCheck size={14} /> Following</> : <><UserRoundPlus size={14} /> Follow seller</>}
                    </button>
                  )}
                  {!selectedMarketplaceListing.mine && selectedMarketplaceListing.seller.phone && (
                    <>
                      <a
                        className="button button-dark"
                        href={getWhatsAppLink(selectedMarketplaceListing.seller.phone, selectedMarketplaceListing.name)}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        <MessageCircle size={15} /> Contact on WhatsApp
                      </a>
                      <span>{selectedMarketplaceListing.seller.phone}</span>
                    </>
                  )}
                  {!selectedMarketplaceListing.mine && selectedMarketplaceListing.seller.email && (
                    <a
                      className="button button-outline"
                      href={`mailto:${selectedMarketplaceListing.seller.email}?subject=${encodeURIComponent(selectedMarketplaceListing.name)}`}
                    >
                      Send an email
                    </a>
                  )}
                  {!selectedMarketplaceListing.mine && !selectedMarketplaceListing.seller.phone && !selectedMarketplaceListing.seller.email && (
                    <p className="listing-contact-unavailable">The seller has no contact method available.</p>
                  )}
                </div>
              </div>
            </div>
          </section>
        </div>
      )}

      {tutorialConfirmOpen && createPortal(
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setTutorialConfirmOpen(false);
        }}>
          <section className="profile-dialog confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="tutorial-confirm-title">
            <h2 id="tutorial-confirm-title" className="confirm-dialog-title">Do you want to watch the tutorial again?</h2>
            <div className="confirm-dialog-actions">
              <button className="button confirm-cancel" type="button" autoFocus onClick={() => setTutorialConfirmOpen(false)}>
                <X size={15} /> Cancel
              </button>
              <button
                className="button confirm-delete"
                type="button"
                onClick={() => {
                  setTutorialConfirmOpen(false);
                  navigateTo('studio');
                  setTutorialOpen(true);
                }}
              >
                <Check size={15} /> Yes, continue
              </button>
            </div>
          </section>
        </div>,
        document.body,
      )}

      {tutorialOpen && <Tutorial onNavigate={navigateTo} onFinish={finishTutorial} />}

      {bodyPromptOpen && !tutorialOpen && !profileEditorOpen && (
        <div className="dialog-backdrop body-prompt-backdrop is-centered">
          <section className="profile-dialog body-prompt-dialog" role="dialog" aria-modal="true" aria-labelledby="body-prompt-title">
            <span className="body-prompt-icon"><UserRound size={26} /></span>
            <h2 id="body-prompt-title">Let's build your mannequin</h2>
            <p>
              Before you continue, we need a full-body photo of you standing up. We use it to create the 3D body of your
              mannequin, so every outfit fits you.
            </p>
            <div className="dialog-actions body-prompt-actions">
              <button
                className="button dialog-button"
                type="button"
                autoFocus
                onClick={() => {
                  setBodyPromptOpen(false);
                  setActiveSection('profile');
                  setColorimetryOpen(false);
                  setProfileScreenDirection('');
                  openProfileEditor();
                  // Abre el editor ya en la parte del maniquí y la foto de cuerpo completo.
                  // Solo se desplaza el cuadro del editor (con scrollIntoView también se corría el fondo del cuadro y quedaba
                  // un hueco transparente abajo).
                  setTimeout(() => {
                    const target = document.getElementById('profile-editor-mannequin');
                    const dialog = target?.closest('.profile-editor-dialog');
                    if (!target || !dialog) return;
                    dialog.scrollTo({
                      top: target.getBoundingClientRect().top - dialog.getBoundingClientRect().top + dialog.scrollTop - (dialog.querySelector('.dialog-heading')?.offsetHeight || 0) - 12,
                      behavior: 'instant',
                    });
                  }, 60);
                }}
              >
                Continue to settings <ArrowRight size={15} />
              </button>
            </div>
          </section>
        </div>
      )}

      {savePrompt && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setSavePrompt(null);
        }}>
          <section className="profile-dialog share-dialog" role="dialog" aria-modal="true" aria-labelledby="save-look-title">
            <div className="dialog-heading">
              <h2 id="save-look-title">Save look</h2>
              <button className="icon-button" type="button" onClick={() => setSavePrompt(null)} aria-label="Close save look"><X size={19} /></button>
            </div>
            <form onSubmit={(event) => {
              event.preventDefault();
              if (savePrompt.saving) return;
              setSavePrompt((current) => ({ ...current, saving: true, error: '' }));
              saveCurrentLook((savePrompt.name.trim() || `Outfit ${savedLooks.length + 1}`).slice(0, 80), savePrompt.image)
                .then(() => setSavePrompt(null))
                .catch((error) => setSavePrompt((current) => current && { ...current, saving: false, error: error.message }));
            }}>
              <label className="form-field">
                Outfit name
                <input
                  type="text"
                  autoFocus
                  value={savePrompt.name}
                  onFocus={(event) => event.target.select()}
                  onChange={(event) => setSavePrompt((current) => ({ ...current, name: event.target.value }))}
                />
              </label>
              <img className="share-preview save-look-preview" src={savePrompt.image} alt="Preview of your outfit" />
              <p className="save-look-label">Pieces</p>
              <ul className="save-look-pieces">
                {wornItems.map((item) => (
                  <li key={item.id}>
                    <span className="save-look-piece-art"><GarmentArt item={item} /></span>
                    <span className="save-look-piece-name">{item.name}</span>
                  </li>
                ))}
              </ul>
              {!wornItems.length && <p className="inline-notice" role="status">Put on garments from your closet first.</p>}
              {savePrompt.error && <p className="inline-notice" role="alert">{savePrompt.error}</p>}
              <div className="dialog-actions">
                <button className="button dialog-button" type="button" onClick={() => setSavePrompt(null)}>Cancel</button>
                <button className="button dialog-button" type="submit" disabled={savePrompt.saving || !wornItems.length}>
                  {savePrompt.saving ? 'Saving…' : 'Save look'} <Check size={15} />
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {shareImage && (
        <div className="dialog-backdrop is-centered" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setShareImage(null);
        }}>
          <section className="profile-dialog share-dialog" role="dialog" aria-modal="true" aria-labelledby="share-dialog-title">
            <div className="dialog-heading">
              <h2 id="share-dialog-title">Share your look</h2>
              <button className="icon-button" type="button" onClick={() => setShareImage(null)} aria-label="Close share preview"><X size={19} /></button>
            </div>
            <img className="share-preview" src={shareImage} alt="Preview of your look" />
            <div className="dialog-actions">
              <button className="button dialog-button" type="button" onClick={() => setShareImage(null)}>Cancel</button>
              <a className="button dialog-button" href={shareImage} download="ondressme-look.png" onClick={() => setShareImage(null)}>
                Download <Download size={15} />
              </a>
            </div>
          </section>
        </div>
      )}

      {profileEditorOpen && profileDraft && (
        <div className="dialog-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setProfileEditorOpen(false);
        }}>
          <section className="profile-dialog profile-editor-dialog" role="dialog" aria-modal="true" aria-labelledby="profile-dialog-title">
            <div className="dialog-heading">
              <div>
                <h2 id="profile-dialog-title">Edit profile</h2>
              </div>
              <div className="profile-editor-header-actions">
                <button
                  className="button button-outline profile-editor-sign-out"
                  type="button"
                  onClick={() => {
                    setProfileEditorOpen(false);
                    handleSignOut();
                  }}
                >
                  Sign out
                </button>
                <button className="icon-button" type="button" onClick={() => setProfileEditorOpen(false)} aria-label="Close profile editor"><X size={19} /></button>
              </div>
            </div>
            <form className="profile-editor-form" onSubmit={saveProfile}>
              <section className="profile-editor-section profile-editor-profile-details">
                <div className="profile-editor-section-heading">
                  <UserRound size={18} />
                  <h3>Profile details</h3>
                </div>
                <div className="dialog-photo-row">
                  <ProfileAvatar photo={profilePhoto} name={profile.name} />
                  <button className="text-link" type="button" onClick={() => profilePhotoInputRef.current?.click()}><Upload size={14} /> Change photo</button>
                  <input ref={profilePhotoInputRef} className="sr-only" type="file" accept="image/*" onChange={handleProfilePhotoUpload} />
                </div>
                <div className="profile-editor-account-fields">
                  <label className="form-field">Name
                    <input type="text" value={profileDraft.name} onChange={(event) => setProfileDraft({ ...profileDraft, name: event.target.value })} required />
                  </label>
                  {authUser.username && (
                    <label className="form-field">Username
                      <span className="username-field">
                        <span aria-hidden="true">@</span>
                        <input
                          type="text"
                          autoComplete="username"
                          autoCapitalize="none"
                          spellCheck={false}
                          minLength={3}
                          maxLength={30}
                          pattern="@?[A-Za-z0-9._]{3,30}"
                          title="3 to 30 letters, numbers, dots or underscores"
                          value={profileDraft.username}
                          onChange={(event) => setProfileDraft({ ...profileDraft, username: event.target.value.toLowerCase() })}
                          required
                        />
                      </span>
                    </label>
                  )}
                  <label className="form-field">Email
                    <input
                      type="email"
                      autoComplete="email"
                      value={profileDraft.email}
                      onChange={(event) => setProfileDraft({ ...profileDraft, email: event.target.value })}
                      required
                    />
                  </label>
                  <label className="form-field">WhatsApp phone number
                    <input
                      type="tel"
                      autoComplete="tel"
                      value={profileDraft.phone}
                      onChange={(event) => setProfileDraft({ ...profileDraft, phone: event.target.value })}
                      placeholder="+52 55 1234 5678"
                      required
                    />
                  </label>
                </div>
              </section>

              <div className="profile-editor-layout" id="profile-editor-mannequin">
                <div className="profile-editor-viewer">
                  <div className="profile-editor-viewer-heading"><Rotate3d size={15} /> 3D view</div>
                  <div className="profile-editor-canvas">
                    <MannequinScene
                      shirtColor={selectedGarments.shirt?.color}
                      pantsColor={selectedGarments.pants?.color}
                      shoesColor={selectedGarments.shoes?.color}
                      accessoryColor={selectedGarments.accessory?.color}
                      hatColor={selectedGarments.hat?.color}
                      bodyMetrics={profilePreviewMeasurements}
                      lightingMode={lightingMode}
                      avatarUrl={avatarUrl}
                      garments={sceneGarments}
                    />
                  </div>
                  <p className="profile-editor-viewer-help">Drag the model to rotate it.</p>
                </div>

                <div className="profile-editor-panel">
                  <section className="profile-editor-section">
                    <div className="profile-editor-section-heading">
                      <Person size={18} />
                      <h3>Your mannequin</h3>
                    </div>
                    <p className="profile-editor-description">Select a full-body photo.</p>
                    <div className="profile-editor-upload-row">
                      <input
                        ref={avatarPhotoInputRef}
                        className="sr-only"
                        type="file"
                        accept="image/*"
                        aria-label="Choose a full-body photo"
                        onChange={(event) => {
                          const file = event.target.files?.[0] || null;
                          event.target.value = '';
                          setAvatarPhoto(file);
                          setAvatarMessage('');
                        }}
                      />
                      <button
                        className="button button-outline"
                        type="button"
                        disabled={avatarBusy}
                        onClick={() => avatarPhotoInputRef.current?.click()}
                      >
                        <Upload size={14} /> Choose file
                      </button>
                      <span>{avatarPhoto ? avatarPhoto.name : 'No file selected'}</span>
                    </div>
                    <button
                      className="button button-dark profile-editor-generate"
                      type="button"
                      disabled={!avatarPhoto || avatarBusy || closetCreating}
                      onClick={handleGenerateAvatar}
                    >
                      <Sparkles size={15} /> {avatarBusy ? 'Generating…' : 'Generate with SAM 3D Body'}
                    </button>
                    {avatarMessage && <p className="profile-editor-unavailable" role="status">{avatarMessage}</p>}
                    <div className="profile-editor-divider" />
                    <div className="profile-editor-section-heading profile-editor-measures-heading">
                      <PersonHeight size={18} />
                      <h3>Body measurements</h3>
                    </div>
                    <p className="profile-editor-description">Measured from your photo. Adjust for anything hidden by clothing or pose.</p>
                    <label className="form-field">Height (cm)
                      <input type="number" min="1" step="1" value={profileDraft.height} onChange={(event) => setProfileDraft({ ...profileDraft, height: event.target.value })} required />
                    </label>
                    <div className="profile-editor-adjustments">
                      {shapeDraft ? BODY_SHAPE_CONTROLS.map(({ key, label, min, max }) => (
                        <label className="profile-editor-adjustment" key={key}>
                          <span>{label}</span>
                          <input
                            type="range"
                            min={min}
                            max={max}
                            step={key === 'bust' ? 0.5 : 0.01}
                            value={shapeDraft[key]}
                            aria-label={label}
                            disabled={avatarBusy}
                            onChange={(event) => setShapeDraft((current) => ({ ...current, [key]: Number(event.target.value) }))}
                          />
                          <output>{key === 'bust' ? shapeDraft[key].toFixed(1) : `${Math.round(shapeDraft[key] * 100)} %`}</output>
                        </label>
                      )) : PROFILE_BODY_ADJUSTMENTS.map(({ label, min, max, value, output }) => (
                        <label className="profile-editor-adjustment" key={label}>
                          <span>{label}</span>
                          <input type="range" min={min} max={max} defaultValue={value} aria-label={label} disabled />
                          <output>{output}</output>
                        </label>
                      ))}
                    </div>
                    <button
                      className="button button-outline profile-editor-apply"
                      type="button"
                      disabled={!shapeDraft || avatarBusy || closetCreating
                        || BODY_SHAPE_CONTROLS.every(({ key }) => shapeDraft[key] === avatar.shape?.[key])}
                      onClick={handleAdjustAvatar}
                    >
                      Apply measurements
                    </button>
                  </section>

                </div>
              </div>
              {profileError && <p className="inline-notice error-notice" role="alert">{profileError}</p>}
              <div className="dialog-actions profile-editor-actions">
                <button className="button dialog-button" type="button" onClick={() => setProfileEditorOpen(false)}>Cancel</button>
                <button className="button dialog-button" type="submit">Save changes <Check size={15} /></button>
              </div>
            </form>
          </section>
        </div>
      )}
      {storeProfileEditorOpen && storeProfileDraft && (
        <div className="dialog-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setStoreProfileEditorOpen(false);
        }}>
          <section className="profile-dialog" role="dialog" aria-modal="true" aria-labelledby="store-profile-dialog-title">
            <div className="dialog-heading">
              <h2 id="store-profile-dialog-title">Edit store profile</h2>
              <button className="icon-button" type="button" onClick={() => setStoreProfileEditorOpen(false)} aria-label="Close store profile editor"><X size={19} /></button>
            </div>
            <form onSubmit={saveStoreProfile}>
              <label className="form-field">Store name
                <input
                  type="text"
                  autoComplete="organization"
                  maxLength={80}
                  value={storeProfileDraft.name}
                  onChange={(event) => setStoreProfileDraft({ ...storeProfileDraft, name: event.target.value })}
                  required
                />
              </label>
              <label className="form-field">Phone number for WhatsApp
                <input
                  type="tel"
                  autoComplete="tel"
                  value={storeProfileDraft.phone}
                  onChange={(event) => setStoreProfileDraft({ ...storeProfileDraft, phone: event.target.value })}
                  placeholder="+52 55 1234 5678"
                  required
                />
              </label>
              <label className="form-field">Email
                <input
                  type="email"
                  autoComplete="email"
                  value={storeProfileDraft.email}
                  onChange={(event) => setStoreProfileDraft({ ...storeProfileDraft, email: event.target.value })}
                  required
                />
              </label>
              {storeProfileError && <p className="inline-notice error-notice" role="alert">{storeProfileError}</p>}
              <div className="dialog-actions">
                <button className="button dialog-button" type="button" onClick={() => setStoreProfileEditorOpen(false)}>Cancel</button>
                <button className="button dialog-button" type="submit">Save changes <Check size={15} /></button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
