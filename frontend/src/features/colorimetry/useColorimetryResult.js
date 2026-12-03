import { useEffect, useState } from 'react';

// El resultado de colorimetría se guarda en este navegador (por ahora no hay perfil en el servidor) y se avisa con un
// evento para que otras partes de la app (p. ej. el acceso en Profile) se actualicen sin recargar.
const KEY = 'ondressme.colorimetry.v1';
const EVENT = 'ondressme:colorimetry';

export function readColorimetryResult() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || 'null');
    return saved && typeof saved.result?.season === 'string' ? saved : null;
  } catch {
    return null;
  }
}

export function saveColorimetryResult(result) {
  localStorage.setItem(KEY, JSON.stringify({ result, savedAt: new Date().toISOString() }));
  window.dispatchEvent(new Event(EVENT));
}

// { result, savedAt } o null si todavía no se hace el análisis.
export function useColorimetryResult() {
  const [saved, setSaved] = useState(readColorimetryResult);
  useEffect(() => {
    const refresh = () => setSaved(readColorimetryResult());
    window.addEventListener(EVENT, refresh);
    window.addEventListener('storage', refresh);
    return () => {
      window.removeEventListener(EVENT, refresh);
      window.removeEventListener('storage', refresh);
    };
  }, []);
  return saved;
}

// Texto corto para el acceso de Profile: "Autumn · Warm undertone" o "Neutral · closest to Autumn".
export function colorimetrySummary(result) {
  if (!result) return 'Not analyzed yet · Find your colors';
  return (result.balanced ?? result.neutral)
    ? `Neutral · closest to ${result.variant_name || result.season_name}`
    : `${result.variant_name || result.season_name} · ${result.undertone_name} undertone`;
}
