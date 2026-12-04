import { useEffect, useState } from 'react';

// Color de fondo de la tarjeta del perfil: gris de base, o uno de los colores de la paleta recomendada que la persona
// elija en el resultado de colorimetría. Se guarda en este navegador y se avisa con un evento, como el resultado.
const KEY = 'ondressme.profile-card-color.v1';
const EVENT = 'ondressme:profile-card-color';

export function readProfileCardColor() {
  try {
    const saved = localStorage.getItem(KEY);
    return /^#[0-9a-f]{6}$/i.test(saved || '') ? saved : null;
  } catch {
    return null;
  }
}

export function saveProfileCardColor(hex) {
  if (hex) localStorage.setItem(KEY, hex);
  else localStorage.removeItem(KEY);
  window.dispatchEvent(new Event(EVENT));
}

// Texto blanco sobre fondos oscuros y casi negro sobre claros (luminancia relativa).
export function readableInk(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.4 ? '#161616' : '#ffffff';
}

// '#rrggbb' o null (gris de base).
export function useProfileCardColor() {
  const [color, setColor] = useState(readProfileCardColor);
  useEffect(() => {
    const refresh = () => setColor(readProfileCardColor());
    window.addEventListener(EVENT, refresh);
    window.addEventListener('storage', refresh);
    return () => {
      window.removeEventListener(EVENT, refresh);
      window.removeEventListener('storage', refresh);
    };
  }, []);
  return color;
}

// Variables CSS para la tarjeta; sin color elegido no se pone nada y queda el gris.
export function profileCardStyle(color) {
  return color ? { '--profile-card-color': color, '--profile-card-ink': readableInk(color) } : {};
}
