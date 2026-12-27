// Pedidos a la API REST del servidor.
async function pedir(metodo, ruta, datos) {
  let r;
  try {
    r = await fetch(ruta, {
      method: metodo,
      headers: { 'Content-Type': 'application/json' },
      body: datos === undefined ? undefined : JSON.stringify(datos),
    });
  } catch {
    throw new Error('No hay conexión con el servidor.');
  }
  const cuerpo = await r.json().catch(() => null);
  if (!r.ok) {
    const d = cuerpo?.detail;
    const error = new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => x.msg).join('; ') : `error ${r.status}`);
    error.estado = r.status;
    throw error;
  }
  return cuerpo;
}

export const api = {
  estado: () => pedir('GET', '/api/estado'),
  categorias: () => pedir('GET', '/api/categorias'),
  crearSala: (nombre, config) => pedir('POST', '/api/salas', { nombre, config }),
  verSala: (codigo) => pedir('GET', `/api/salas/${encodeURIComponent(codigo)}`),
  unirse: (codigo, nombre) => pedir('POST', `/api/salas/${encodeURIComponent(codigo)}/jugadores`, { nombre }),
  servidor: () => pedir('GET', '/api/servidor'),
  // solo para administradores
  admin: () => pedir('GET', '/api/admin'),
  estadisticas: (periodo, tz, offset) =>
    pedir('GET', `/api/admin/estadisticas?${new URLSearchParams({ periodo, tz, offset })}`),
  palabras: (buscar, filtro) => pedir('GET', `/api/admin/palabras?${new URLSearchParams({ buscar, filtro })}`),
  /** accion: olvidar, bloquear o desbloquear */
  cambiarPalabras: (accion, palabras) => pedir('POST', `/api/admin/palabras/${accion}`, { palabras }),
  pedirReinicio: (actualizar, ya = false) => pedir('POST', '/api/admin/reinicio', { actualizar, ya }),
  cancelarReinicio: () => pedir('DELETE', '/api/admin/reinicio'),
};
