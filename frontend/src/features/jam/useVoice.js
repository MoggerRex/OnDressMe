// Voz de la jam: audio directo entre navegadores (WebRTC), una conexión por cada par de personas (máximo 3).
// La API solo pasa la oferta y la respuesta para conectarlos. El micrófono se enciende o apaga cambiando la pista
// que se envía, sin volver a conectar.
import { useCallback, useEffect, useRef, useState } from 'react';
import { sendJamSignal, setJamMic } from '../../services/cloudStore.js';

// STUN: cada navegador averigua su dirección pública. No hay TURN (relevo), así que en algunas redes móviles
// o de empresa dos personas pueden no lograr conectarse.
const ICE = { iceServers: [{ urls: 'stun:stun.cloudflare.com:3478' }] };
const GATHER_MS = 2500;
const RETRY_MS = 15000;

// Se espera a tener todas las rutas posibles para mandarlas juntas (así bastan dos mensajes por conexión).
function gathered(pc) {
  return new Promise((resolve) => {
    if (pc.iceGatheringState === 'complete') { resolve(); return; }
    pc.addEventListener('icegatheringstatechange', () => { if (pc.iceGatheringState === 'complete') resolve(); });
    setTimeout(resolve, GATHER_MS);
  });
}

async function sendDescription(personId, pc) {
  await gathered(pc);
  if (pc.signalingState !== 'closed') await sendJamSignal(personId, pc.localDescription.type, pc.localDescription.sdp);
}

export default function useVoice(jam) {
  const [micOn, setMicOn] = useState(false);
  const [error, setError] = useState('');
  const peers = useRef(new Map()); // persona -> { pc, audio, started }
  const track = useRef(null); // la pista de tu micrófono, si está encendido
  const jamId = jam?.id;

  const close = useCallback((personId) => {
    const peer = peers.current.get(personId);
    if (!peer) return;
    peers.current.delete(personId);
    peer.pc.close();
    peer.audio.srcObject = null;
  }, []);

  const open = useCallback((personId) => {
    close(personId);
    const pc = new RTCPeerConnection(ICE);
    const audio = new Audio();
    audio.autoplay = true;
    pc.ontrack = (event) => {
      audio.srcObject = new MediaStream([event.track]);
      audio.play().catch(() => {}); // si el navegador lo bloquea, suena con el siguiente toque (abajo)
    };
    peers.current.set(personId, { pc, audio, started: Date.now() });
    return pc;
  }, [close]);

  const call = useCallback(async (personId) => {
    const pc = open(personId);
    const transceiver = pc.addTransceiver('audio', { direction: 'sendrecv' });
    await transceiver.sender.replaceTrack(track.current);
    await pc.setLocalDescription(await pc.createOffer());
    await sendDescription(personId, pc);
  }, [open]);

  const receive = useCallback(async ({ from, type, sdp }) => {
    try {
      if (type === 'offer') {
        const pc = open(from);
        await pc.setRemoteDescription({ type, sdp });
        const [transceiver] = pc.getTransceivers();
        transceiver.direction = 'sendrecv';
        await transceiver.sender.replaceTrack(track.current);
        await pc.setLocalDescription(await pc.createAnswer());
        await sendDescription(from, pc);
      } else {
        const pc = peers.current.get(from)?.pc;
        if (pc?.signalingState === 'have-local-offer') await pc.setRemoteDescription({ type, sdp });
      }
    } catch {
      close(from); // se reintenta solo
    }
  }, [open, close]);

  // Con cada consulta de la jam: suelta a quien se fue y conecta (o reintenta) a quien haga falta.
  useEffect(() => {
    const me = jam?.members.find((member) => member.you);
    const others = jam?.members.filter((member) => !member.you) || [];
    for (const personId of peers.current.keys()) {
      if (!others.some((member) => member.id === personId)) close(personId);
    }
    for (const other of others) {
      // Solo si alguno de los dos habla; llama siempre el de id menor, para que no llamen los dos a la vez.
      if (!me || me.id > other.id || !(micOn || other.mic)) continue;
      const peer = peers.current.get(other.id);
      const stuck = peer && peer.pc.connectionState !== 'connected' && Date.now() - peer.started > RETRY_MS;
      if (!peer || peer.pc.connectionState === 'failed' || stuck) call(other.id).catch(() => close(other.id));
    }
  }, [jam, micOn, call, close]);

  useEffect(() => {
    if (jamId) setJamMic(micOn).catch(() => {});
  }, [jamId, micOn]);

  // Al salir de la jam se apaga el micrófono y se cierran las conexiones.
  useEffect(() => {
    if (!jamId) return undefined;
    const connections = peers.current;
    return () => {
      track.current?.stop();
      track.current = null;
      setMicOn(false);
      setError('');
      for (const personId of [...connections.keys()]) close(personId);
    };
  }, [jamId, close]);

  // Algunos navegadores (Safari en iPhone) no dejan sonar audio hasta que tocas la pantalla.
  useEffect(() => {
    const resume = () => {
      for (const { audio } of peers.current.values()) if (audio.srcObject && audio.paused) audio.play().catch(() => {});
    };
    document.addEventListener('pointerdown', resume);
    return () => document.removeEventListener('pointerdown', resume);
  }, []);

  const send = (nextTrack) => {
    track.current = nextTrack;
    for (const { pc } of peers.current.values()) pc.getTransceivers()[0]?.sender.replaceTrack(nextTrack).catch(() => {});
    setMicOn(Boolean(nextTrack));
  };

  const toggle = async () => {
    setError('');
    if (track.current) {
      track.current.stop(); // suelta el micrófono de verdad (se apaga el indicador del navegador)
      send(null);
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError('The microphone only works over HTTPS.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      send(stream.getAudioTracks()[0]);
    } catch {
      setError('Could not use your microphone. Check the browser permission.');
    }
  };

  return { micOn, error, toggle, receive };
}
