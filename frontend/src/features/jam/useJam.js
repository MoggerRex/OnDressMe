import { useCallback, useEffect, useRef, useState } from 'react';
import {
  declineJamInvite, enterJam, getJam, joinJam, leaveJam, setJamOutfit,
} from '../../services/cloudStore.js';

const IN_JAM_MS = 1500; // en la sala: así se ven en vivo los cambios de los demás
const IDLE_MS = 5000; // fuera de la sala: solo para enterarse de invitaciones
const NO_JAM = { jam: null, invites: [], maxMembers: 4 };

// El estado del closet compartido de la cuenta (consulta periódica a la API de datos) y sus acciones.
// `outfit` son los ids (de la base) de las prendas que lleva puestas; se publican al entrar y cada vez que cambian.
export default function useJam(enabled, outfit) {
  const [state, setState] = useState(NO_JAM);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const inJam = Boolean(state.jam);
  const outfitKey = outfit.join('|');
  const publishedRef = useRef(null);

  const refresh = useCallback(async () => {
    try {
      setState(await getJam());
      setError('');
    } catch (cause) {
      if (cause.status === 401) setState(NO_JAM);
      else setError(cause.message);
    }
  }, []);

  useEffect(() => {
    if (!enabled) return undefined;
    refresh(); // eslint-disable-line react-hooks/set-state-in-effect
    const timer = setInterval(refresh, inJam ? IN_JAM_MS : IDLE_MS);
    return () => clearInterval(timer);
  }, [enabled, inJam, refresh]);

  // Publica mi outfit (al entrar a una jam publicadas = null, así que se manda de inmediato).
  const jamId = state.jam?.id;
  useEffect(() => {
    if (!jamId) {
      publishedRef.current = null;
      return;
    }
    if (publishedRef.current === `${jamId}:${outfitKey}`) return;
    publishedRef.current = `${jamId}:${outfitKey}`;
    setJamOutfit(outfitKey ? outfitKey.split('|') : []).then(refresh, (cause) => setError(cause.message));
  }, [jamId, outfitKey, refresh]);

  // Al cerrar la pestaña se avisa que ya no estás (si falla, la API te saca sola tras unos segundos).
  useEffect(() => {
    if (!jamId) return undefined;
    const bye = () => { leaveJam({ keepalive: true }).catch(() => {}); };
    window.addEventListener('pagehide', bye);
    return () => window.removeEventListener('pagehide', bye);
  }, [jamId]);

  const act = useCallback(async (action) => {
    setBusy(true);
    setError('');
    try {
      const next = await action();
      if (next) setState(next);
      else await refresh();
    } catch (cause) {
      setError(cause.message);
      await refresh();
    } finally {
      setBusy(false);
    }
  }, [refresh]);

  return {
    ...(enabled ? state : NO_JAM),
    error,
    busy,
    refresh,
    enter: () => act(enterJam),
    join: (id) => act(() => joinJam(id)),
    decline: (id) => act(async () => { await declineJamInvite(id); return null; }),
    leave: () => act(async () => { await leaveJam(); return NO_JAM; }),
    clearError: () => setError(''),
  };
}
