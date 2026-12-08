import { useCallback, useEffect, useState } from 'react';
import { LogOut, Pause, Play, Plus, RefreshCw, Server, Trash2 } from 'lucide-react';
import { addWorker, checkWorkers, listWorkers, removeWorker, setWorkerActive } from '../../services/cloudStore.js';
import './AdminScreen.css';

const STATUS_LABEL = { online: 'Connected', offline: 'Offline', unknown: 'Checking…', paused: 'Paused' };

function timeAgo(iso) {
  if (!iso) return 'Never';
  const seconds = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
}

function LoadBar({ active, max }) {
  const percent = Math.min(100, Math.round((active / Math.max(max, 1)) * 100));
  return (
    <span className="admin-load" title={`${active} of ${max} jobs running`}>
      <span className="admin-load-track"><span className="admin-load-fill" style={{ width: `${percent}%` }} /></span>
      <span>{active}/{max}</span>
    </span>
  );
}

export default function AdminScreen({ account, onSignOut }) {
  const [data, setData] = useState(null);
  const [host, setHost] = useState('');
  const [port, setPort] = useState('8000');
  const [label, setLabel] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setData(await listWorkers());
      setError('');
    } catch (loadError) {
      if (loadError.status === 401) onSignOut();
      else setError(loadError.message);
    }
  }, [onSignOut]);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 5000); // la central comprueba a los workers sola; aquí solo se relee
    return () => clearInterval(timer);
  }, [refresh]);

  async function act(task) {
    setBusy(true);
    setError('');
    try {
      const result = await task();
      if (result) setData(result);
      else await refresh();
    } catch (actionError) {
      setError(actionError.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleAdd(event) {
    event.preventDefault();
    await act(async () => {
      const result = await addWorker({ host, port: Number(port) || 8000, label });
      setHost('');
      setLabel('');
      return result;
    });
  }

  const central = data?.central;
  return (
    <main className="admin-page">
      <header className="admin-topbar">
        <div className="auth-brand">
          <span className="auth-brand-icon"><Server size={18} /></span>
          <span>OnDressMe</span>
        </div>
        <div className="admin-topbar-account">
          <span>{account.name}</span>
          <button className="button button-outline admin-small-button" type="button" onClick={onSignOut}>
            <LogOut size={14} /> Sign out
          </button>
        </div>
      </header>

      <section className="admin-content" aria-labelledby="admin-title">
        <div className="page-heading">
          <div>
            <p className="eyebrow">ADMINISTRATION</p>
            <h1 id="admin-title">Workers</h1>
            <p className="page-description">
              Computers on the private network that generate avatars and garments for the central computer.
            </p>
          </div>
          <div className="admin-alive" aria-live="polite">
            <strong>{data ? data.alive : '–'}</strong>
            <span>of {data ? data.total : '–'} connected</span>
          </div>
        </div>

        {data && data.mode !== 'central' && (
          <p className="admin-notice">
            Local mode: every job runs on this computer. Start the data API with <code>ONDRESSME_MODE=central</code> to
            share jobs with the workers below.
          </p>
        )}
        {error && <p className="auth-error" role="alert">{error}</p>}

        <form className="admin-add" onSubmit={handleAdd}>
          <label className="auth-field">
            Tailscale IP
            <input
              type="text" inputMode="decimal" required value={host} placeholder="100.x.x.x"
              pattern="[0-9]{1,3}(\.[0-9]{1,3}){3}" title="An IPv4 address like 100.82.214.123"
              onChange={(event) => setHost(event.target.value)}
            />
          </label>
          <label className="auth-field admin-add-port">
            Port
            <input type="number" min={1} max={65535} required value={port} onChange={(event) => setPort(event.target.value)} />
          </label>
          <label className="auth-field">
            Name (optional)
            <input type="text" maxLength={80} value={label} placeholder="e.g. Gaming laptop" onChange={(event) => setLabel(event.target.value)} />
          </label>
          <button className="button button-dark" type="submit" disabled={busy}>
            <Plus size={15} /> Add worker
          </button>
        </form>

        <div className="admin-table-head">
          <h2>{data ? `${data.total} ${data.total === 1 ? 'worker' : 'workers'}` : 'Workers'}</h2>
          <button className="button button-outline admin-small-button" type="button" disabled={busy} onClick={() => act(checkWorkers)}>
            <RefreshCw size={14} /> Check now
          </button>
        </div>

        <ul className="admin-list">
          {central && (
            <li className="admin-row admin-row-central">
              <span className={`admin-dot is-${central.status}`} aria-hidden="true" />
              <div className="admin-row-main">
                <strong>This computer (central)</strong>
                <small>Runs the jobs itself when no worker is connected{central.gpu ? ` · ${central.gpu}` : ''}</small>
              </div>
              <span className={`admin-status is-${central.status}`}>{STATUS_LABEL[central.status]}</span>
              <LoadBar active={central.load.active} max={central.load.max} />
              <span className="admin-row-actions" />
            </li>
          )}
          {data && data.workers.length === 0 && (
            <li className="admin-empty">No workers yet. Add the Tailscale IP of a computer running the 3D server in worker mode.</li>
          )}
          {data?.workers.map((worker) => (
            <li key={worker.id} className={`admin-row${worker.status === 'paused' ? ' is-paused' : ''}`}>
              <span className={`admin-dot is-${worker.status}`} aria-hidden="true" />
              <div className="admin-row-main">
                <strong>{worker.label || worker.host}</strong>
                <small>
                  {worker.host}:{worker.port}
                  {worker.gpu ? ` · ${worker.gpu}` : ''}
                  {' · '}seen {timeAgo(worker.lastSeenAt)}
                  {worker.status === 'offline' && worker.error ? ` · ${worker.error}` : ''}
                </small>
              </div>
              <span className={`admin-status is-${worker.status}`}>{STATUS_LABEL[worker.status]}</span>
              <LoadBar active={worker.load.active} max={worker.load.max} />
              <span className="admin-row-actions">
                <button
                  className="icon-button admin-icon-button" type="button" disabled={busy}
                  aria-label={worker.active ? `Pause ${worker.label || worker.host}` : `Resume ${worker.label || worker.host}`}
                  title={worker.active ? 'Pause: stop sending jobs to it' : 'Resume'}
                  onClick={() => act(() => setWorkerActive(worker.id, !worker.active))}
                >
                  {worker.active ? <Pause size={15} /> : <Play size={15} />}
                </button>
                <button
                  className="icon-button admin-icon-button" type="button" disabled={busy}
                  aria-label={`Remove ${worker.label || worker.host}`} title="Remove"
                  onClick={() => {
                    if (window.confirm(`Remove ${worker.label || worker.host} (${worker.host}) from the workers?`)) {
                      act(async () => { await removeWorker(worker.id); });
                    }
                  }}
                >
                  <Trash2 size={15} />
                </button>
              </span>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
