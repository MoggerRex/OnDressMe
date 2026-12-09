import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Check, UserPlus, UsersRound, X } from 'lucide-react';
import JamStage from './JamStage.jsx';
import { downloadJamAvatar, downloadJamGarment, inviteToJam } from '../../services/cloudStore.js';
import './ClosetJam.css';

// Descarga (una sola vez por versión) el maniquí y las prendas puestas de los demás miembros de la jam.
function useRemoteLooks(members) {
  const cache = useRef({ avatars: new Map(), garments: new Map() });
  const [, bump] = useState(0);
  const others = members.filter((member) => !member.you);
  const signature = others.map((member) => (
    `${member.id}:${member.avatarVersion}:${member.worn.map((item) => item.id).join(',')}`
  )).join('|');

  useEffect(() => {
    let active = true;
    const { avatars, garments } = cache.current;
    const wanted = new Set();
    const avatarTasks = [];
    const garmentTasks = [];
    // Se actualiza la pantalla apenas llega cada archivo (no al final de todos).
    const done = () => { if (active) bump((n) => n + 1); };
    for (const member of members.filter((item) => !item.you)) {
      const avatarKey = `${member.id}:${member.avatarVersion}`;
      wanted.add(avatarKey);
      if (member.avatarVersion && !avatars.has(avatarKey)) {
        avatars.set(avatarKey, null); // pedido en curso
        avatarTasks.push(() => downloadJamAvatar(member.id).then((blob) => avatars.set(avatarKey, blob), () => avatars.delete(avatarKey)).then(done));
      }
      for (const item of member.worn) {
        const key = `${member.id}:${item.id}`;
        wanted.add(key);
        if (!garments.has(key)) {
          garments.set(key, null);
          garmentTasks.push(() => downloadJamGarment(member.id, item.id).then((blob) => garments.set(key, blob), () => garments.delete(key)).then(done));
        }
      }
    }
    // Los avatares viejos se sueltan; las prendas se conservan mientras estés en la jam, así que si alguien se quita
    // una prenda y se la vuelve a poner, aparece al instante sin descargarla otra vez.
    for (const key of avatars.keys()) if (!wanted.has(key)) avatars.delete(key);
    // Primero todos los maniquíes (para ver a la gente ya) y después las prendas, sin competir por el ancho de banda.
    Promise.all(avatarTasks.map((run) => run())).then(() => Promise.all(garmentTasks.map((run) => run())));
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  const { avatars, garments } = cache.current;
  return (member) => ({
    avatarBlob: avatars.get(`${member.id}:${member.avatarVersion}`) || null,
    garments: member.worn
      .map((item) => ({ id: item.id, type: item.type, blob: garments.get(`${member.id}:${item.id}`) }))
      .filter((item) => item.blob),
  });
}

// Sala del closet compartido: hasta 4 avatares lado a lado, tu clóset para vestirte y un panel con tus amigos.
export default function ClosetJam({
  jam, maxMembers, error, friends, avatarUrl, ownGarments, measurements,
  wardrobe, isItemSelected, onToggleItem, renderGarmentCard,
  pageRef, pageClassName, renderWardrobeTabs, lightingMode,
}) {
  const [panelOpen, setPanelOpen] = useState(false);
  const [panelTop, setPanelTop] = useState(0); // el panel arranca justo debajo del header
  const [inviting, setInviting] = useState(null);
  const [inviteNotice, setInviteNotice] = useState('');
  const looks = useRemoteLooks(jam.members);

  // El panel de amigos va en <body> (no dentro de la página): la animación de entrada de la página crea un contexto que
  // dejaba el panel con un margen a la derecha en vez de pegado al borde. Su borde superior es el borde inferior del header.
  useEffect(() => {
    if (!panelOpen) return undefined;
    const place = () => setPanelTop(Math.max(0, Math.round(document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0)));
    place();
    window.addEventListener('resize', place);
    return () => window.removeEventListener('resize', place);
  }, [panelOpen]);
  const memberIds = useMemo(() => new Set(jam.members.map((member) => member.id)), [jam.members]);
  const invited = new Set(jam.invited);
  const full = jam.members.length >= maxMembers;

  async function invite(friend) {
    setInviting(friend.id);
    setInviteNotice('');
    try {
      await inviteToJam(friend.id);
      setInviteNotice(`Invitation sent to ${friend.name}.`);
    } catch (cause) {
      setInviteNotice(cause.message);
    } finally {
      setInviting(null);
    }
  }

  // Misma estructura y clases que el Studio (escenario sin bordes + panel de ropa con barrita y categorías).
  return (
    <section className={`page-content studio-page jam-room${pageClassName}`} aria-labelledby="jam-heading" ref={pageRef}>
      <div className="studio-stage jam-stage" data-lighting={lightingMode} aria-label="Shared closet avatars">
        <div className="stage-topline jam-topline">
          <h1 id="jam-heading" className="sr-only">Shared closet {jam.members.length}/{maxMembers}</h1>
          <button className="stage-share-button jam-icon-button" type="button" aria-label="Invite friends" title="Invite friends" aria-expanded={panelOpen} onClick={() => setPanelOpen((open) => !open)}>
            <UserPlus size={16} />
          </button>
        </div>
        {error && <p className="inline-notice error-notice jam-error" role="alert">{error}</p>}
        <div className="stage-canvas jam-canvas">
          <JamStage
            members={jam.members}
            avatarUrl={avatarUrl}
            ownGarments={ownGarments}
            measurements={measurements}
            looks={looks}
          />
        </div>
      </div>

      <div className="studio-wardrobe">
        <div className="section-heading" />
        {renderWardrobeTabs()}
        <div className="studio-garment-grid">
          {wardrobe.map((item) => renderGarmentCard(item, isItemSelected(item), () => onToggleItem(item)))}
          {wardrobe.length === 0 && <p className="empty-state">No pieces match these filters.</p>}
        </div>
      </div>

      {createPortal(
        <aside className={`jam-panel${panelOpen ? ' is-open' : ''}`} style={{ top: panelTop }} aria-label="Invite friends" aria-hidden={!panelOpen} inert={!panelOpen}>
          <div className="jam-panel-head">
            <h2><UsersRound size={17} /> Friends</h2>
            <button className="icon-button" type="button" aria-label="Close friends panel" onClick={() => setPanelOpen(false)}><X size={17} /></button>
          </div>
          {inviteNotice && <p className="inline-notice" role="status">{inviteNotice}</p>}
          <ul className="jam-friend-list">
            {friends.map((friend) => {
              const inside = memberIds.has(friend.id);
              const pending = invited.has(friend.id);
              return (
                <li key={friend.id}>
                  <div><strong>{friend.name}</strong><span>@{friend.username}</span></div>
                  {inside ? <span className="jam-friend-state"><Check size={14} /> In the jam</span> : (
                    <button
                      className="button button-small"
                      type="button"
                      disabled={full || inviting === friend.id}
                      onClick={() => invite(friend)}
                    >
                      {pending ? 'Invite again' : 'Invite'}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
          {friends.length === 0 && <p className="lobby-empty">You have no connections yet. Add friends in the Lobby.</p>}
          {full && <p className="lobby-empty">The jam is full ({maxMembers} people).</p>}
        </aside>,
        document.body,
      )}
    </section>
  );
}
