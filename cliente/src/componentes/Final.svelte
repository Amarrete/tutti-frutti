<script>
  import { t } from '../lib/idioma.svelte.js';
  import { enviar } from '../lib/juego.svelte.js';
  import SalirSala from './SalirSala.svelte';

  let { e, yo, codigo } = $props();

  const ranking = $derived([...e.jugadores].filter((j) => j.juega).sort((a, b) => b.total - a.total));
  const ganadores = $derived(ranking.filter((j) => j.total === ranking[0]?.total));
  const medallas = ['🥇', '🥈', '🥉'];
</script>

<section class="papel carpeta final">
  <h2>{t('final')}</h2>
  <p class="titular">
    {ganadores.length === 1 ? t('gano', { nombre: ganadores[0].nombre }) : t('empate')}
  </p>
  <ol>
    {#each ranking as j, i (j.id)}
      <li class:yo={j.id === e.yo}>
        <span class="medalla">{medallas[i] ?? `${i + 1}.`}</span>
        <span class="nombre">{j.nombre}</span>
        <span class="puntos">{t('puntos', { n: j.total })}</span>
      </li>
    {/each}
  </ol>
  <div class="pie">
    {#if yo?.es_gm}<button class="boton lleno" onclick={() => enviar('revancha')}>{t('revancha')}</button>{/if}
    <SalirSala {yo} {codigo} />
  </div>
</section>

<style>
  .final {
    display: grid;
    gap: 10px;
    max-width: 640px;
  }
  h2 {
    margin: 0;
    font-size: 2rem;
  }
  .titular {
    margin: 0;
    font-family: var(--f-sello);
    font-size: 2.4rem;
    color: var(--rojo);
    transform: rotate(-2deg);
  }
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    align-items: center;
    gap: 12px;
    line-height: var(--alto-renglon);
    font-family: var(--f-mano);
    font-size: 1.4rem;
    color: var(--tinta);
  }
  li.yo .nombre {
    text-decoration: underline wavy var(--margen);
  }
  .nombre {
    flex: 1;
  }
  .puntos {
    font-weight: 700;
  }
  .pie {
    display: flex;
    gap: 12px;
    margin-top: 10px;
  }
</style>
