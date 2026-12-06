<script>
  // Rueda de letras: gira y frena en la letra que sorteó el servidor, a la vez en todas las pantallas.
  import { onMount } from 'svelte';
  import { ahora } from '../lib/juego.svelte.js';

  let { letras, letra, usadas = [], inicio, tamanio = 280 } = $props();

  const paso = $derived(360 / letras.length);
  const indice = $derived(Math.max(letras.indexOf(letra), 0));
  // la letra elegida queda arriba, debajo del puntero
  const destino = $derived(360 * 6 - indice * paso);

  let giro = $state(0);
  let duracion = $state(0);

  onMount(() => {
    const falta = inicio - ahora();
    if (falta <= 0.2) {
      giro = destino;
      return;
    }
    duracion = falta;
    requestAnimationFrame(() => requestAnimationFrame(() => (giro = destino)));
  });

  const radio = 100;
  const colores = ['#f3d36b', '#f2a65a', '#e06c5a', '#8cc084', '#7fb3d5', '#c39bd3'];
  function sector(i) {
    const a0 = ((i * paso - paso / 2 - 90) * Math.PI) / 180;
    const a1 = (((i + 1) * paso - paso / 2 - 90) * Math.PI) / 180;
    return `M0 0 L${radio * Math.cos(a0)} ${radio * Math.sin(a0)} A${radio} ${radio} 0 0 1 ${radio * Math.cos(a1)} ${radio * Math.sin(a1)} Z`;
  }
  const yaSalio = (l) => usadas.includes(l) && l !== letra;
</script>

<div class="rueda" style:width="{tamanio}px" style:height="{tamanio}px">
  <svg viewBox="-110 -118 220 228" role="img" aria-label={letra}>
    <g style:transform="rotate({giro}deg)" style:transition="transform {duracion}s cubic-bezier(0.12, 0.6, 0.12, 1)">
      {#each letras as l, i (l)}
        <path d={sector(i)} fill={colores[i % colores.length]} stroke="#fbf7ea" stroke-width="1.2" />
        <g transform="rotate({i * paso}) translate(0 -80)">
          <text
            text-anchor="middle"
            dominant-baseline="central"
            class:tachada={yaSalio(l)}
            font-size={letras.length > 24 ? 13 : 15}>{l}</text
          >
          {#if yaSalio(l)}<line x1="-7" y1="-7" x2="7" y2="7" stroke="#c0392b" stroke-width="2" />{/if}
        </g>
      {/each}
      <circle r="18" fill="#fbf7ea" stroke="#27407a" stroke-width="2" />
    </g>
    <path d="M-9 -116 L9 -116 L0 -96 Z" fill="#c0392b" stroke="#7d1f19" stroke-width="1.5" />
  </svg>
</div>

<style>
  .rueda {
    filter: drop-shadow(0 6px 10px rgb(0 0 0 / 0.35));
  }
  svg {
    width: 100%;
    height: 100%;
    overflow: visible;
  }
  text {
    font-family: var(--f-mano);
    font-weight: 700;
    fill: var(--tinta);
  }
  text.tachada {
    opacity: 0.35;
  }
</style>
