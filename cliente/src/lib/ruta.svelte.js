// Ruteo mínimo por hash: #/ (inicio), #/sala/CODIGO, #/unirse/CODIGO, #/admin
function leer() {
  const partes = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
  return { pagina: partes[0] || 'inicio', codigo: (partes[1] || '').toUpperCase() || null };
}

export const ruta = $state(leer());

window.addEventListener('hashchange', () => Object.assign(ruta, leer()));

export function ir(destino) {
  location.hash = destino;
}
