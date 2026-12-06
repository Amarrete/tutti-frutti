<script>
  // Tarjetita con los jugadores, sus puntos y cómo van en la ronda.
  import { t } from '../lib/idioma.svelte.js';

  let { e } = $props();

  const ordenados = $derived(
    e.fase === 'espera' ? e.jugadores : [...e.jugadores].sort((a, b) => b.total - a.total || a.nombre.localeCompare(b.nombre)),
  );
  const escribiendo = $derived(e.fase === 'escritura' || e.fase === 'sorteo');
</script>

<section class="tarjeta">
  <h3>{t('jugadores')}</h3>
  <ol>
    {#each ordenados as j (j.id)}
      <li class:yo={j.id === e.yo} class:desconectado={!j.conectado}>
        <span class="punto" title={j.conectado ? 'online' : 'offline'}></span>
        <span class="nombre">
          {j.nombre}
          {#if j.es_gm}<small>({t('game_master')})</small>{/if}
          {#if !j.juega}<small>({t('no_juega')})</small>{/if}
          {#if escribiendo && e.basta_por === j.id}<span class="basta">¡Basta!</span>{/if}
        </span>
        {#if escribiendo && j.juega && e.completadas}
          <span class="avance">{t('completadas', { n: e.completadas[j.id] ?? 0, total: e.categorias.length })}</span>
        {:else if e.fase !== 'espera' && j.juega}
          <span class="total">{j.total}</span>
        {/if}
        {#if e.fase === 'validacion' && e.listos?.includes(j.id)}<span class="listo">✓</span>{/if}
      </li>
    {/each}
  </ol>
</section>

<style>
  .tarjeta {
    padding: 12px 14px;
    background: #fff8c9;
    box-shadow: 0 6px 14px rgb(0 0 0 / 0.3);
    transform: rotate(1deg);
  }
  h3 {
    margin: 0 0 6px;
    font-size: 1.3rem;
  }
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
    display: grid;
    gap: 4px;
  }
  li {
    display: flex;
    align-items: center;
    gap: 8px;
    font-family: var(--f-mano);
    font-size: 1.15rem;
    color: var(--tinta);
  }
  li.yo .nombre {
    font-weight: 700;
    text-decoration: underline;
    text-decoration-style: wavy;
    text-decoration-color: var(--margen);
  }
  li.desconectado {
    opacity: 0.5;
  }
  .punto {
    flex: none;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--verde);
  }
  .desconectado .punto {
    background: #999;
  }
  .nombre {
    flex: 1;
    min-width: 0;
  }
  small {
    font-size: 0.8rem;
    color: var(--tinta-suave);
  }
  .total,
  .avance {
    font-weight: 700;
  }
  .avance {
    font-size: 0.95rem;
    color: var(--tinta-suave);
  }
  .basta {
    margin-left: 4px;
    font-family: var(--f-sello);
    font-size: 0.85rem;
    color: var(--rojo);
  }
  .listo {
    color: var(--verde);
    font-weight: 700;
  }
</style>
