import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { MessageCircle, Send, X } from 'lucide-react';
import { sendJamMessage } from '../../services/cloudStore.js';

const MAX_LENGTH = 300;
const time = (at) => new Date(at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// Chat de la jam: el botón del escenario, la ventana con todo el historial y, con ella cerrada, los mensajes nuevos
// flotando debajo del botón ("@usuario: texto") hasta que se desvanecen.
export default function JamChat({ messages, floatingTarget }) {
  const [open, setOpen] = useState(false);
  const [top, setTop] = useState(0);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  // Lo que ya había al abrir la sala no flota, solo lo que llegue desde ahora.
  const [since] = useState(() => messages.at(-1)?.id || 0);
  const list = useRef(null);
  const lastId = messages.at(-1)?.id;

  useEffect(() => {
    if (open && list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [open, lastId]);

  function toggle() {
    // La ventana empieza debajo del encabezado, para no taparlo.
    setTop(Math.max(0, document.querySelector('header')?.getBoundingClientRect().bottom || 0));
    setOpen((value) => !value);
  }

  async function send(event) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || sending) return;
    setSending(true);
    setError('');
    try {
      await sendJamMessage(text);
      setDraft('');
    } catch (cause) {
      setError(cause.message);
    } finally {
      setSending(false);
    }
  }

  // El más nuevo arriba (junto al botón); los anteriores se van recorriendo hacia abajo.
  const floating = messages.filter((message) => message.fresh && message.id > since).slice(-4).reverse();

  return (
    <>
      <button className="stage-share-button jam-icon-button" type="button" aria-label="Open chat" title="Chat" aria-expanded={open} onClick={toggle}>
        <MessageCircle size={16} />
      </button>

      {floatingTarget && createPortal(
        // Con la ventana abierta se ocultan (no se desmontan, para que no vuelvan a aparecer al cerrarla).
        <div className="jam-floating" aria-live="polite" style={open ? { visibility: 'hidden' } : undefined}>
          {floating.map((message) => (
            <p key={message.id}><strong>@{message.username || message.name}:</strong> {message.text}</p>
          ))}
        </div>,
        floatingTarget,
      )}

      {createPortal(
        <div
          className={`jam-backdrop jam-chat-backdrop${open ? ' is-open' : ''}`}
          style={{ top }}
          aria-hidden={!open}
          inert={!open}
          onMouseDown={(event) => { if (event.target === event.currentTarget) setOpen(false); }}
          onKeyDown={(event) => { if (event.key === 'Escape') setOpen(false); }}
        >
          <aside className="jam-panel jam-chat" aria-label="Jam chat">
            <div className="jam-panel-head">
              <h2>Chat</h2>
              <button className="icon-button" type="button" aria-label="Close chat" onClick={() => setOpen(false)}><X size={17} /></button>
            </div>
            <ol className="jam-chat-list" ref={list}>
              {messages.map((message) => (
                <li key={message.id} className={message.you ? 'is-you' : undefined}>
                  <div className="jam-chat-meta">
                    <strong>{message.you ? 'Tú' : message.name}</strong>
                    <time dateTime={new Date(message.at).toISOString()}>{time(message.at)}</time>
                  </div>
                  <p>{message.text}</p>
                </li>
              ))}
              {messages.length === 0 && <li className="jam-chat-empty">No messages yet. Say hi!</li>}
            </ol>
            {error && <p className="inline-notice error-notice" role="alert">{error}</p>}
            <form className="jam-chat-form" onSubmit={send}>
              <input
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                maxLength={MAX_LENGTH}
                placeholder="Write a message"
                aria-label="Message"
                enterKeyHint="send"
                autoComplete="off"
              />
              <button className="icon-button" type="submit" aria-label="Send message" disabled={!draft.trim() || sending}><Send size={17} /></button>
            </form>
          </aside>
        </div>,
        document.body,
      )}
    </>
  );
}
