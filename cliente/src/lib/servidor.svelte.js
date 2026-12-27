// Estado del servidor que ven todos: su versión y si hay un reinicio en camino. Se consulta cada tanto.
import { version } from '../../package.json';
import { api } from './api.js';

export const VERSION = version; // la de esta página; si el servidor tiene otra, hay que recargar

export const servidor = $state({ version: null, reinicio: null, admin: false, anunciado: false, caido: false });

let reloj = null;

export async function consultarServidor() {
  try {
    const r = await api.servidor();
    Object.assign(servidor, { version: r.version, reinicio: r.reinicio, admin: r.admin, caido: false });
    servidor.anunciado = !!r.reinicio;
  } catch {
    // mientras se reinicia no contesta: si estaba anunciado, se avisa que vuelve enseguida
    servidor.caido = true;
  }
}

export function vigilarServidor() {
  consultarServidor();
  clearInterval(reloj);
  reloj = setInterval(() => document.visibilityState === 'visible' && consultarServidor(), 10000);
}
