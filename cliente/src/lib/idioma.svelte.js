// Idioma de la pantalla: lo elige cada jugador para sí mismo (EN / ES) y se recuerda en el navegador.
import { TEXTOS } from './textos.js';

function inicial() {
  const guardado = localStorage.getItem('tf-idioma');
  if (guardado === 'es' || guardado === 'en') return guardado;
  return navigator.language?.toLowerCase().startsWith('es') ? 'es' : 'en';
}

export const pantalla = $state({ idioma: inicial() });

export function cambiarIdioma(idioma) {
  pantalla.idioma = idioma;
  localStorage.setItem('tf-idioma', idioma);
  document.documentElement.lang = idioma;
}

document.documentElement.lang = pantalla.idioma;

/** Texto traducido. Los {nombres} se reemplazan con `datos`. */
export function t(clave, datos = {}) {
  const texto = TEXTOS[pantalla.idioma][clave] ?? TEXTOS.es[clave] ?? clave;
  return texto.replace(/\{(\w+)\}/g, (_, k) => datos[k] ?? '');
}

/** Nombre de una categoría en el idioma de la pantalla. */
export function nombreCategoria(categoria) {
  return pantalla.idioma === 'en' ? categoria.en : categoria.es;
}
