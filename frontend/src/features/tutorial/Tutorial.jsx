import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowRight, X } from 'lucide-react';
import './Tutorial.css';

// Recorrido rápido de la app. Cada paso: sección a mostrar, elemento a resaltar (selector CSS) y el texto.
export const TUTORIAL_STEPS = [
  { section: 'studio', target: '.studio-stage', title: 'Your fitting room', text: 'This is the Studio. Here you see your mannequin wearing whatever you pick.' },
  { section: 'studio', target: '.studio-wardrobe', title: 'Pick your clothes', text: 'Choose pieces from your closet below the mannequin and filter them by category or by color with the palette button.' },
  { section: 'studio', target: '.studio-save-button', title: 'Share or save your look', text: 'Happy with the outfit? Save it to your profile, or use the share button on the mannequin to send a picture of it.' },
  { section: 'studio', target: '.mobile-nav, .desktop-nav', title: 'Move around', text: 'Use this bar to jump between sections. Let’s visit the next one: your closet.' },
  { section: 'closet', target: '.closet-page .page-heading', title: 'My closet', text: 'All your pieces live here. You can filter them the same way as in the Studio.' },
  { section: 'closet', target: '.closet-add-button', title: 'Add a piece', text: 'Tap the plus button to upload a new piece to your closet.' },
  { section: 'closet', target: '.closet-page .search-toggle', title: 'Search', text: 'Use the magnifier to find a piece by name.' },
  { section: 'closet', target: '[aria-label="Edit closet clothes"]', title: 'Edit your clothes', text: 'Tap here to select pieces and edit or delete them.' },
  { section: 'marketplace', target: '.marketplace-page .community-page-heading', title: 'Marketplace', text: 'Sell your own pieces or find pieces from other people and stores inside OnDressMe. You can filter and search just like in your closet.' },
  { section: 'marketplace', target: '.market-fav-toggle', title: 'Favorites', text: 'Tap the heart on any piece to save it, then use this button to see only your favorites.' },
  { section: 'marketplace', target: '[aria-label="Publish a listing"]', title: 'Sell a piece', text: 'List one of the pieces you already have in your closet.' },
  { section: 'marketplace', target: '[aria-label="Sellers you follow"]', title: 'Sellers you follow', text: 'Open the accounts you follow from here.' },
  { section: 'marketplace', target: '.marketplace-tabs', title: 'Your listings', text: 'The “My listings” tab shows everything you have published.' },
  { section: 'profile', target: '.profile-theme-button', title: 'Light or dark', text: 'Switch the theme of the whole app with this button.' },
  { section: 'profile', target: '.profile-banner-change', title: 'Your banner', text: 'Change your banner and profile picture to make the page yours.' },
  { section: 'profile', target: '.color-profile-link', title: 'Colorimetry', text: 'Answer a short form to discover which colors suit you best.' },
  { section: 'profile', target: '.device-reset-button', title: 'Temporary reset', text: 'This deletes your mannequin and your closet so you can start over.' },
  { section: 'profile', target: '[aria-label="Edit profile"]', title: 'Settings', text: 'Change your details here. This is also where you generate your body (your mannequin) from a full-body photo.' },
  { section: 'studio', target: '[aria-label="Go to Lobby"]', title: 'Community', text: 'Back in the Studio, this button takes you to Community. Let’s take a look.' },
  { section: 'lobby', target: '[data-lobby-block="Friends"]', title: 'Friends and invitations', text: 'See your friends here and receive invitations to join shared closets. The envelope shows your requests.' },
  { section: 'lobby', target: '.jam-lobby-enter', title: 'Shared closet', text: 'Create a shared closet, invite your friends and dress up together live. Use the leave button in the Studio header to exit whenever you want.' },
  { section: 'lobby', target: '[data-lobby-block="Outfits"]', title: 'Shared outfits', text: 'Plan outfits with friends and join the plans others create.' },
  { section: 'lobby', target: '[data-lobby-block="People"]', title: 'Find people', text: 'Search for people on OnDressMe and send them a request. That’s the tour. Enjoy OnDressMe!' },
];

function findVisible(selector) {
  return [...document.querySelectorAll(selector)].find((el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }) || null;
}

export default function Tutorial({ steps = TUTORIAL_STEPS, onNavigate, onFinish }) {
  const [index, setIndex] = useState(-1); // -1: pantalla inicial
  const [rect, setRect] = useState(null);
  const cardRef = useRef(null);
  const [cardPos, setCardPos] = useState({ top: 0, left: 16 });
  const step = index >= 0 ? steps[index] : null;

  // Muestra la sección del paso y espera a que aparezca el elemento (con scroll automático hasta él).
  useEffect(() => {
    if (!step) return undefined;
    let cancelled = false;
    let timer;
    onNavigate(step.section); // el resaltado y la tarjeta se quedan donde estaban y se deslizan al nuevo elemento
    let tries = 0;
    const seek = () => {
      if (cancelled) return;
      const el = findVisible(step.target);
      if (el) {
        setRect(el.getBoundingClientRect()); // empieza a moverse ya; el scroll lo va corrigiendo mientras se desplaza
        el.scrollIntoView({ block: 'center', behavior: 'smooth' });
        timer = setTimeout(() => { const again = findVisible(step.target); if (!cancelled && again) setRect(again.getBoundingClientRect()); }, 350); // por si la página aún se asentaba
        return;
      }
      if (++tries < 20) timer = setTimeout(seek, 150);
    };
    timer = setTimeout(seek, 120);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [index]); // eslint-disable-line react-hooks/exhaustive-deps

  // Mantiene el resaltado en su lugar si cambia el tamaño de la ventana o se desplaza la página.
  useEffect(() => {
    if (!step) return undefined;
    const update = () => {
      const el = findVisible(step.target);
      if (el) setRect(el.getBoundingClientRect());
    };
    window.addEventListener('resize', update);
    window.addEventListener('scroll', update, true);
    return () => {
      window.removeEventListener('resize', update);
      window.removeEventListener('scroll', update, true);
    };
  }, [index]); // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => {
    const card = cardRef.current;
    if (!card) return;
    const h = card.offsetHeight;
    if (!rect) { // aún sin elemento: al centro, y de ahí se desliza al primer paso
      setCardPos({ top: (window.innerHeight - h) / 2, left: (window.innerWidth - card.offsetWidth) / 2 });
      return;
    }
    const below = rect.top + rect.height / 2 < window.innerHeight / 2;
    let top = below ? rect.bottom + 14 : rect.top - h - 14;
    top = Math.max(12, Math.min(window.innerHeight - h - 12, top));
    setCardPos({ top, left: Math.max(12, Math.min(window.innerWidth - card.offsetWidth - 12, rect.left + rect.width / 2 - card.offsetWidth / 2)) });
  }, [rect, index]);

  const last = index === steps.length - 1;
  const next = () => (last ? onFinish() : setIndex((i) => i + 1));

  return createPortal(
    index < 0 ? (
      <div className="dialog-backdrop is-centered tutorial-intro-backdrop">
        <section className="profile-dialog body-prompt-dialog" role="dialog" aria-modal="true" aria-labelledby="tutorial-intro-title">
          <h2 id="tutorial-intro-title">Welcome to OnDressMe</h2>
          <p>We’ll take a quick tour of the app and show you how to use it, step by step.</p>
          <div className="dialog-actions body-prompt-actions tutorial-intro-actions">
            <button className="button dialog-button" type="button" onClick={onFinish}>Skip</button>
            <button className="button dialog-button" type="button" autoFocus onClick={() => setIndex(0)}>
              Continue <ArrowRight size={15} />
            </button>
          </div>
        </section>
      </div>
    ) : (
      <div className="tutorial-layer" role="dialog" aria-modal="true" aria-label="App tour">
        <div
          className="tutorial-spot"
          style={rect
            ? { top: rect.top - 6, left: rect.left - 6, width: rect.width + 12, height: rect.height + 12 }
            : { top: window.innerHeight / 2, left: window.innerWidth / 2, width: 0, height: 0 }}
        />
        <div className="tutorial-card" ref={cardRef} style={cardPos}>
          <button className="tutorial-close" type="button" aria-label="Skip tour" onClick={onFinish}><X size={15} /></button>
          <h3>{step.title}</h3>
          <p>{step.text}</p>
          <div className="tutorial-actions">
            <span className="tutorial-count">{index + 1} / {steps.length}</span>
            <button className="button dialog-button" type="button" onClick={onFinish}>Skip</button>
            <button className="button dialog-button" type="button" autoFocus onClick={next}>
              {last ? 'Finish' : 'Next'} {!last && <ArrowRight size={15} />}
            </button>
          </div>
        </div>
      </div>
    ),
    document.body,
  );
}
