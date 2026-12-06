// Las rondas anteriores de mi hoja (para dibujarlas arriba, como en el papel). Quedan en el navegador.
const clave = (codigo) => `tf-hojas-${codigo}`;

export function rondasAnteriores(codigo) {
  try {
    return JSON.parse(localStorage.getItem(clave(codigo))) || [];
  } catch {
    return [];
  }
}

export function guardarRonda(codigo, ronda) {
  const rondas = rondasAnteriores(codigo).filter((r) => r.ronda !== ronda.ronda && r.ronda < ronda.ronda);
  rondas.push(ronda);
  localStorage.setItem(clave(codigo), JSON.stringify(rondas));
}

export function borrarRondas(codigo) {
  localStorage.removeItem(clave(codigo));
}
