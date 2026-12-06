<script>
  import { onDestroy, onMount } from 'svelte';
  import { t } from '../lib/idioma.svelte.js';
  import { conectar, desconectar, juego } from '../lib/juego.svelte.js';
  import { ir } from '../lib/ruta.svelte.js';
  import { sesionDe } from '../lib/sesion.js';
  import Draft from './Draft.svelte';
  import Espera from './Espera.svelte';
  import Final from './Final.svelte';
  import Jugadores from './Jugadores.svelte';
  import Ronda from './Ronda.svelte';
  import Resultados from './Resultados.svelte';
  import Validacion from './Validacion.svelte';

  let { codigo } = $props();

  onMount(() => {
    const sesion = sesionDe(codigo);
    if (!sesion) return ir(`/unirse/${codigo}`);
    conectar(codigo, sesion.token);
  });
  onDestroy(desconectar);

  const e = $derived(juego.estado);
  const yo = $derived(e?.jugadores.find((j) => j.id === e.yo));
</script>

{#if juego.perdida}
  <section class="papel aviso">
    <p class="error">{t('sala_no_existe')}</p>
    <a class="boton" href="#/">{t('salir')}</a>
  </section>
{:else if !e}
  <p class="cargando a-mano">…</p>
{:else}
  {#if !juego.conectado}<p class="banda" role="status">{t('reconectando')}</p>{/if}
  {#if juego.error}<p class="banda error-banda" role="alert">{juego.error}</p>{/if}

  <div class="sala">
    <div class="principal">
      {#if e.fase === 'espera'}
        <Espera {e} {yo} {codigo} />
      {:else if e.fase === 'draft'}
        <Draft {e} />
      {:else if e.fase === 'sorteo' || e.fase === 'escritura'}
        <Ronda {e} {yo} {codigo} />
      {:else if e.fase === 'validacion'}
        <Validacion {e} {yo} />
      {:else if e.fase === 'resultados'}
        <Resultados {e} {yo} {codigo} />
      {:else if e.fase === 'final'}
        <Final {e} {yo} />
      {/if}
    </div>
    <aside>
      <Jugadores {e} />
    </aside>
  </div>
{/if}

<style>
  .sala {
    display: grid;
    gap: 20px;
    grid-template-columns: minmax(0, 1fr) 240px;
    align-items: start;
  }
  @media (max-width: 860px) {
    .sala {
      grid-template-columns: minmax(0, 1fr);
    }
    aside {
      order: -1;
    }
  }
  .principal {
    min-width: 0;
  }
  .banda {
    position: sticky;
    top: 0;
    z-index: 20;
    margin: 0 0 10px;
    padding: 8px 14px;
    background: var(--amarillo);
    color: var(--texto);
    font-weight: 700;
    border-radius: 4px;
    box-shadow: 0 3px 8px rgb(0 0 0 / 0.3);
  }
  .error-banda {
    background: #f6d1cc;
    color: var(--rojo);
  }
  .cargando {
    color: var(--papel);
    font-size: 3rem;
    text-align: center;
  }
  .aviso {
    max-width: 520px;
    margin: 40px auto;
    display: grid;
    gap: 14px;
    justify-items: start;
  }
</style>
