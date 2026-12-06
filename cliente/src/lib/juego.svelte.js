// La conexión con la sala: recibe el estado de la partida y manda las jugadas.
import { olvidar } from './sesion.js';

export const juego = $state({
  estado: null, // la última vista que mandó el servidor
  conectado: false,
  error: null, // el último error de una jugada
  perdida: false, // la sala no existe o el token no sirve
});

let ws = null;
let codigoActual = null;
let tokenActual = null;
let reintento = null;
let espera = 500;
let desfase = 0; // reloj del servidor − reloj local, en segundos

/** Segundos del reloj del servidor, ahora. */
export function ahora() {
  return Date.now() / 1000 + desfase;
}

export function conectar(codigo, token) {
  desconectar();
  codigoActual = codigo;
  tokenActual = token;
  juego.estado = null;
  juego.perdida = false;
  abrir();
}

function abrir() {
  const protocolo = location.protocol === 'https:' ? 'wss' : 'ws';
  const socket = new WebSocket(`${protocolo}://${location.host}/ws/${codigoActual}?token=${encodeURIComponent(tokenActual)}`);
  ws = socket;
  socket.onopen = () => {
    juego.conectado = true;
    espera = 500;
  };
  socket.onmessage = (e) => {
    const mensaje = JSON.parse(e.data);
    if (mensaje.tipo === 'estado') {
      desfase = mensaje.ahora - Date.now() / 1000;
      juego.estado = mensaje;
    } else if (mensaje.tipo === 'error') {
      juego.error = mensaje.mensaje;
      clearTimeout(limpiarError);
      limpiarError = setTimeout(() => (juego.error = null), 4000);
    }
  };
  socket.onclose = (e) => {
    if (ws !== socket) return;
    juego.conectado = false;
    if (e.code === 4404) {
      juego.perdida = true;
      olvidar(codigoActual);
      return;
    }
    reintento = setTimeout(abrir, espera);
    espera = Math.min(espera * 2, 8000);
  };
}

let limpiarError = null;

export function desconectar() {
  clearTimeout(reintento);
  if (ws) {
    const viejo = ws;
    ws = null;
    viejo.close();
  }
  juego.conectado = false;
}

export function enviar(tipo, datos = {}) {
  if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ tipo, ...datos }));
}
