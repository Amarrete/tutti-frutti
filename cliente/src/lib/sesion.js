// El token de cada sala en la que entré, para volver si se recarga la página.
const CLAVE = 'tf-salas';

function todas() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE)) || {};
  } catch {
    return {};
  }
}

export function guardarSesion(codigo, jugador, token) {
  const salas = todas();
  salas[codigo] = { jugador, token, cuando: Date.now() };
  localStorage.setItem(CLAVE, JSON.stringify(salas));
}

export function sesionDe(codigo) {
  return todas()[codigo] || null;
}

export function olvidar(codigo) {
  const salas = todas();
  delete salas[codigo];
  localStorage.setItem(CLAVE, JSON.stringify(salas));
}

export function recordarNombre(nombre) {
  localStorage.setItem('tf-nombre', nombre);
}

export function ultimoNombre() {
  return localStorage.getItem('tf-nombre') || '';
}
