<script>
  // Reloj de arena: se vacía en cada vuelta, gira y vuelve a empezar. Después de N vueltas termina la ronda.
  import { t } from '../lib/idioma.svelte.js';
  import { tiempo } from '../lib/tiempo.svelte.js';

  let { inicio, fin, vueltas, segundos } = $props();

  const transcurrido = $derived(Math.max(0, tiempo.ahora - inicio));
  const vuelta = $derived(Math.min(Math.floor(transcurrido / segundos) + 1, vueltas));
  const fraccion = $derived(Math.min((transcurrido - (vuelta - 1) * segundos) / segundos, 1));
  const ultima = $derived(vuelta === vueltas);
  const arena = $derived(ultima ? '#e06c5a' : '#e8c07a');

  // triángulo de arriba: se vacía desde arriba; el de abajo se llena desde la base
  const arriba = $derived(1 - fraccion);
</script>

<div class="reloj">
  {#key vuelta}
    <svg viewBox="0 0 80 120" class="girando" role="img" aria-label={t('vuelta', { n: vuelta, total: vueltas })}>
      <defs>
        <clipPath id="vidrio-arriba"><path d="M12 10 H68 L42 58 H38 Z" /></clipPath>
        <clipPath id="vidrio-abajo"><path d="M38 62 H42 L68 110 H12 Z" /></clipPath>
      </defs>
      <rect x="6" y="4" width="68" height="7" rx="2" fill="#7a5638" />
      <rect x="6" y="109" width="68" height="7" rx="2" fill="#7a5638" />
      <g clip-path="url(#vidrio-arriba)">
        <rect x="0" y={58 - 48 * arriba} width="80" height={48 * arriba} fill={arena} />
      </g>
      <g clip-path="url(#vidrio-abajo)">
        <rect x="0" y={110 - 48 * Math.sqrt(fraccion)} width="80" height="48" fill={arena} />
      </g>
      {#if fraccion < 1}<line x1="40" y1="58" x2="40" y2="108" stroke={arena} stroke-width="1.5" stroke-dasharray="2 3" class="chorro" />{/if}
      <path d="M12 10 H68 L42 58 V62 L68 110 H12 L38 62 V58 Z" fill="rgb(255 255 255 / 0.15)" stroke="#5a6a8f" stroke-width="2" />
    </svg>
  {/key}
  <p class="a-mano">{t('vuelta', { n: vuelta, total: vueltas })}</p>
  {#if fin < inicio + vueltas * segundos - 0.5}
    <p class="corte">{Math.max(0, Math.ceil(fin - tiempo.ahora))}</p>
  {/if}
</div>

<style>
  .reloj {
    display: grid;
    justify-items: center;
    gap: 2px;
  }
  svg {
    width: 70px;
    height: 105px;
    filter: drop-shadow(0 4px 6px rgb(0 0 0 / 0.3));
  }
  .girando {
    animation: girar 0.7s ease-in-out;
  }
  @keyframes girar {
    from {
      transform: rotate(-180deg);
    }
    to {
      transform: rotate(0);
    }
  }
  .chorro {
    animation: caer 0.4s linear infinite;
  }
  @keyframes caer {
    to {
      stroke-dashoffset: -5;
    }
  }
  p {
    margin: 0;
    color: var(--papel);
    font-size: 1.1rem;
    text-shadow: 0 1px 2px rgb(0 0 0 / 0.5);
  }
  .corte {
    font-family: var(--f-sello);
    font-size: 2.6rem;
    color: var(--amarillo);
    line-height: 1;
  }
</style>
