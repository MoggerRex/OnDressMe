import { useState } from 'react';
import { Shirt, Store, UserRound } from 'lucide-react';
import { registerAccount, signIn } from '../../services/auth.js';

export default function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState('signin');
  const [role, setRole] = useState('personal');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [username, setUsername] = useState('');
  const [birthDate, setBirthDate] = useState('');
  const [heightCm, setHeightCm] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isRegistering = mode === 'signup';

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setIsSubmitting(true);

    try {
      const account = isRegistering
        ? await registerAccount({ name, email, phone, password, role, username, birthDate, heightCm })
        : await signIn({ email, password });
      if (isRegistering && role === 'personal') localStorage.setItem('ondressme.tutorial', 'pending'); // el recorrido sale una sola vez tras registrarse
      onAuthenticated(account);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Unable to continue. Try again.');
    } finally {
      setIsSubmitting(false);
    }
  }

  function changeMode(nextMode) {
    setMode(nextMode);
    setError('');
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="auth-brand">
          <span className="auth-brand-icon"><Shirt size={19} /></span>
          <span>OnDressMe</span>
        </div>
        <div className="auth-heading">
          <p className="eyebrow">YOUR STYLE, YOUR SPACE</p>
          <h1 id="auth-title">{isRegistering ? 'Create your account' : 'Welcome back'}</h1>
          <p>{isRegistering ? 'Join OnDressMe to get started.' : 'Sign in to continue to OnDressMe.'}</p>
        </div>

        <div className="auth-tabs" role="group" aria-label="Account access">
          <button
            className={isRegistering ? 'auth-tab' : 'auth-tab is-active'}
            type="button"
            aria-pressed={!isRegistering}
            onClick={() => changeMode('signin')}
          >
            Sign in
          </button>
          <button
            className={isRegistering ? 'auth-tab is-active' : 'auth-tab'}
            type="button"
            aria-pressed={isRegistering}
            onClick={() => changeMode('signup')}
          >
            Create account
          </button>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          {isRegistering && (
            <>
              <fieldset className="auth-role-picker">
                <legend>Account type</legend>
                <div className="auth-role-options">
                  <label className={`auth-role-option${role === 'personal' ? ' is-selected' : ''}`}>
                    <input
                      type="radio"
                      name="account-role"
                      value="personal"
                      checked={role === 'personal'}
                      onChange={() => setRole('personal')}
                    />
                    <UserRound size={17} />
                    <span><strong>Personal</strong><small>Build your style profile</small></span>
                  </label>
                  <label className={`auth-role-option${role === 'store' ? ' is-selected' : ''}`}>
                    <input
                      type="radio"
                      name="account-role"
                      value="store"
                      checked={role === 'store'}
                      onChange={() => setRole('store')}
                    />
                    <Store size={17} />
                    <span><strong>Clothing store</strong><small>List pieces in Marketplace</small></span>
                  </label>
                </div>
              </fieldset>
              <label className="auth-field">
                {role === 'store' ? 'Store name' : 'Your name'}
                <input
                  type="text"
                  autoComplete="name"
                  required
                  maxLength={80}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder={role === 'store' ? 'e.g. Studio Archive' : 'e.g. Maya Chen'}
                />
              </label>
            </>
          )}
          {isRegistering && role === 'personal' && (
            <>
              <label className="auth-field">
                Username
                <input
                  type="text"
                  autoComplete="username"
                  required
                  minLength={3}
                  maxLength={30}
                  pattern="[a-z0-9._]{3,30}"
                  title="3 to 30 lowercase letters, numbers, dots or underscores"
                  value={username}
                  onChange={(event) => setUsername(event.target.value.toLowerCase())}
                  placeholder="e.g. maya.chen"
                />
              </label>
              <label className="auth-field">
                Birth date
                <input
                  type="date"
                  autoComplete="bday"
                  required
                  max={new Date().toISOString().slice(0, 10)}
                  value={birthDate}
                  onChange={(event) => setBirthDate(event.target.value)}
                />
              </label>
              <label className="auth-field">
                Height (cm)
                <input
                  type="number"
                  inputMode="decimal"
                  required
                  min={100}
                  max={250}
                  step={0.1}
                  value={heightCm}
                  onChange={(event) => setHeightCm(event.target.value)}
                  placeholder="e.g. 168"
                />
              </label>
            </>
          )}
          {isRegistering && (
            <label className="auth-field">
              Phone number (WhatsApp, include country code)
              <input
                type="tel"
                autoComplete="tel"
                required
                value={phone}
                onChange={(event) => setPhone(event.target.value)}
                placeholder="+52 55 1234 5678"
              />
              <small className="auth-field-hint">Used as the WhatsApp contact on your marketplace listings.</small>
            </label>
          )}
          <label className="auth-field">
            {isRegistering ? 'Email' : 'Email or username'}
            <input
              type={isRegistering ? 'email' : 'text'}
              autoComplete={isRegistering ? 'email' : 'username'}
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder={isRegistering ? 'you@example.com' : 'you@example.com or admin'}
            />
          </label>
          <label className="auth-field">
            Password
            <input
              type="password"
              autoComplete={isRegistering ? 'new-password' : 'current-password'}
              minLength={isRegistering ? 8 : undefined}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder={isRegistering ? 'At least 8 characters' : 'Enter your password'}
            />
          </label>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="button button-dark auth-submit" type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Please wait…' : isRegistering ? 'Create account' : 'Sign in'}
          </button>
        </form>

      </section>
    </main>
  );
}
