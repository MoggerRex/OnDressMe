const ACCOUNTS_KEY = 'ondressme.demo.accounts';
const SESSION_KEY = 'ondressme.demo.session';

function isDemoAccount(account) {
  return account
    && typeof account.id === 'string'
    && typeof account.name === 'string'
    && typeof account.email === 'string'
    && (account.phone === undefined || typeof account.phone === 'string')
    && (account.role === 'personal' || account.role === 'store');
}

function normalizePhone(phone) {
  if (typeof phone !== 'string') {
    throw new Error('Enter a phone number with its country code.');
  }
  const normalizedPhone = phone.trim().replace(/[\s().-]/g, '');
  if (!/^\+[1-9]\d{7,14}$/.test(normalizedPhone)) {
    throw new Error('Enter a valid international phone number, including its country code.');
  }
  return normalizedPhone;
}

function readAccounts() {
  const rawAccounts = sessionStorage.getItem(ACCOUNTS_KEY);
  if (!rawAccounts) return [];

  const accounts = JSON.parse(rawAccounts);
  if (!Array.isArray(accounts) || accounts.some((account) => !isDemoAccount(account))) {
    throw new Error("Demo account data is invalid. Clear this tab's session storage and try again.");
  }
  return accounts.map((account) => ({ ...account, phone: account.phone || '' }));
}

function saveSession(account) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(account));
  return account;
}

export function getCurrentSession() {
  const rawSession = sessionStorage.getItem(SESSION_KEY);
  if (!rawSession) return null;

  const session = JSON.parse(rawSession);
  if (!isDemoAccount(session)) {
    throw new Error("Demo session data is invalid. Clear this tab's session storage and try again.");
  }
  return { ...session, phone: session.phone || '' };
}

export function registerAccount({ name, email, phone, role, password }) {
  if (typeof name !== 'string' || typeof email !== 'string' || typeof password !== 'string') {
    throw new Error('Enter your name, email, phone number, and password.');
  }
  const normalizedName = name.trim();
  const normalizedEmail = email.trim().toLowerCase();
  const normalizedPhone = normalizePhone(phone);
  if (!normalizedName || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail) || password.length < 8) {
    throw new Error('Enter a name, valid email, and password with at least 8 characters.');
  }
  if (role !== 'personal' && role !== 'store') {
    throw new Error('Choose a personal or store account.');
  }

  const accounts = readAccounts();
  if (accounts.some((account) => account.email === normalizedEmail)) {
    throw new Error('An account with this email already exists in this tab.');
  }

  const account = {
    id: `demo-${Date.now()}`,
    name: normalizedName,
    email: normalizedEmail,
    phone: normalizedPhone,
    role,
  };
  sessionStorage.setItem(ACCOUNTS_KEY, JSON.stringify([...accounts, account]));
  return saveSession(account);
}

export function signIn({ email, password }) {
  if (typeof email !== 'string' || typeof password !== 'string' || !email.trim() || !password) {
    throw new Error('Enter your email and password.');
  }

  const account = readAccounts().find((savedAccount) => (
    savedAccount.email === email.trim().toLowerCase()
  ));
  if (!account) {
    throw new Error('No demo account was found for this email. Create an account first.');
  }
  return saveSession(account);
}

export function updateAccountProfile({ name, email, phone }) {
  if (typeof name !== 'string' || typeof email !== 'string') {
    throw new Error('Enter a name, email address, and phone number.');
  }
  const normalizedName = name.trim();
  const normalizedEmail = email.trim().toLowerCase();
  const normalizedPhone = normalizePhone(phone);
  if (!normalizedName || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
    throw new Error('Enter a name and valid email address.');
  }

  const currentSession = getCurrentSession();
  if (!currentSession) {
    throw new Error('Sign in before updating your profile.');
  }

  const accounts = readAccounts();
  if (!accounts.some((account) => account.id === currentSession.id)) {
    throw new Error('The active demo account could not be found.');
  }
  if (accounts.some((account) => account.id !== currentSession.id && account.email === normalizedEmail)) {
    throw new Error('An account with this email already exists in this tab.');
  }

  const updatedAccount = { ...currentSession, name: normalizedName, email: normalizedEmail, phone: normalizedPhone };
  sessionStorage.setItem(ACCOUNTS_KEY, JSON.stringify(
    accounts.map((account) => (account.id === currentSession.id ? updatedAccount : account)),
  ));
  return saveSession(updatedAccount);
}

export function signOut() {
  sessionStorage.removeItem(SESSION_KEY);
}
