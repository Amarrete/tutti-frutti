<script>
  // Draft: todos eligen a la vez; la primera persona que toca una categoría se la queda.
  import { nombreCategoria, t } from '../lib/idioma.svelte.js';
  import { enviar } from '../lib/juego.svelte.js';

  let { e } = $props();

  const d = $derived(e.draft);
  const nombres = $derived(Object.fromEntries(e.jugadores.map((j) => [j.id, j.nombre])));
  const mias = $derived(Object.values(d.elegidas).filter((j) => j === e.yo).length);
  const elegidas = $derived(Object.keys(d.elegidas).length);
</script>

<section class="papel carpeta draft">
  <h2>{t('draft_titulo')}</h2>
  <p class="nota">{t('draft_ayuda')}</p>
  <p class="a-mano estado">
    {#if d.puedo_elegir}
      {t('te_quedan', { n: d.cupo - mias })}
    {:else}
      {t('ya_elegiste')}
    {/if}
    <span class="progreso">{t('progreso_draft', { n: elegidas, total: d.objetivo })}</span>
  </p>
  <div class="banco">
    {#each d.banco as c (c.id)}
      {@const duenio = d.elegidas[c.id]}
      <button
        class="categoria"
        class:mia={duenio === e.yo}
        class:ajena={duenio && duenio !== e.yo}
        disabled={!!duenio || !d.puedo_elegir}
        onclick={() => enviar('elegir', { categoria: c.id })}
      >
        <span class="nombre">{nombreCategoria(c)}</span>
        {#if duenio}<small>{nombres[duenio]}</small>{/if}
      </button>
    {/each}
  </div>
</section>

<style>
  .draft {
    display: grid;
    gap: 10px;
  }
  h2,
  p {
    margin: 0;
  }
  .estado {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
    font-size: 1.3rem;
  }
  .progreso {
    color: var(--tinta-suave);
  }
  .banco {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 10px;
  }
  .categoria {
    display: grid;
    min-height: 64px;
    place-content: center;
    padding: 6px 10px;
    border: 2px dashed var(--tinta-suave);
    border-radius: 6px;
    background: rgb(255 255 255 / 0.5);
    font-family: var(--f-mano);
    color: var(--tinta);
    transition: transform 0.1s;
  }
  .categoria:not(:disabled):hover {
    transform: rotate(-1.5deg) scale(1.04);
    border-style: solid;
  }
  .nombre {
    font-size: 1.2rem;
    font-weight: 700;
  }
  .categoria.mia {
    border-style: solid;
    border-color: var(--verde);
    background: rgb(46 125 79 / 0.12);
  }
  .categoria.ajena {
    opacity: 0.6;
    text-decoration: line-through;
    text-decoration-color: var(--margen);
  }
  .categoria:disabled {
    cursor: default;
  }
  small {
    font-size: 0.9rem;
    color: var(--tinta-suave);
    text-decoration: none;
  }
</style>
