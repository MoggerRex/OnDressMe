// Cuentas reales en la base de datos (base de datos/api). La sesión es una cookie httpOnly que pone la
// API; aquí solo se guarda una copia de los datos de la cuenta para pintar la página al abrirla,
// y se confirma con la API (refreshSession).
import {
  loginRequest, logoutRequest, meRequest, registerRequest, updateMeRequest,
} from './cloudStore.js';

const SESSION_KEY = 'ondressme.session';

function remember(account) {
  localStorage.setItem(SESSION_KEY, JSON.stringify(account));
  return account;
}

export function getCurrentSession() {
  try {
    const account = JSON.parse(localStorage.getItem(SESSION_KEY) || 'null');
    return account && typeof account.id === 'string' && account.email ? account : null;
  } catch {
    return null;
  }
}

// La cuenta de la cookie, o null si la sesión venció o se cerró en otro lado.
export async function refreshSession() {
  try {
    return remember(await meRequest());
  } catch (error) {
    if (error.status === 401) {
      localStorage.removeItem(SESSION_KEY);
      return null;
    }
    throw error; // sin conexión: se sigue con la copia guardada
  }
}

export async function registerAccount({ name, email, phone, role, password, username, birthDate, heightCm }) {
  const personal = role === 'personal';
  return remember(await registerRequest({
    role,
    name,
    email,
    phone,
    password,
    username: personal ? username : null,
    birth_date: personal ? birthDate : null,
    height_cm: personal ? Number(heightCm) : null,
  }));
}

export async function signIn({ email, password }) {
  if (!email?.trim() || !password) throw new Error('Enter your email and password.');
  return remember(await loginRequest({ email, password }));
}

export async function updateAccountProfile({ name, email, phone, username }) {
  return remember(await updateMeRequest({ name, email, phone, username }));
}

export async function signOut() {
  localStorage.removeItem(SESSION_KEY);
  await logoutRequest().catch(() => {}); // sin conexión la cookie vence sola
}
