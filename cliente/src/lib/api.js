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
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map((x) => x.msg).join('; ') : `error ${r.status}`);
  }
  return cuerpo;
}

export const api = {
  estado: () => pedir('GET', '/api/estado'),
  categorias: () => pedir('GET', '/api/categorias'),
  crearSala: (nombre, config) => pedir('POST', '/api/salas', { nombre, config }),
  verSala: (codigo) => pedir('GET', `/api/salas/${encodeURIComponent(codigo)}`),
  unirse: (codigo, nombre) => pedir('POST', `/api/salas/${encodeURIComponent(codigo)}/jugadores`, { nombre }),
};
