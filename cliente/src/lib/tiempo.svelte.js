// Un reloj compartido (en segundos del servidor) que se actualiza 10 veces por segundo.
import { ahora } from './juego.svelte.js';

export const tiempo = $state({ ahora: ahora() });

setInterval(() => (tiempo.ahora = ahora()), 100);
