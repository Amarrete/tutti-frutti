<script>
  import { onDestroy, onMount } from 'svelte';
  import { t } from '../lib/idioma.svelte.js';
  import { conectar, desconectar, enviar, juego } from '../lib/juego.svelte.js';
  import { ir } from '../lib/ruta.svelte.js';
  import { sesionDe } from '../lib/sesion.js';
  import Draft from './Draft.svelte';
  import Espera from './Espera.svelte';
  import Final from './Final.svelte';
  import Jugadores from './Jugadores.svelte';
  import Marcador from './Marcador.svelte';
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
  const enCurso = $derived(e && e.fase !== 'espera' && e.fase !== 'final');
  const enRonda = $derived(enCurso && e.fase !== 'draft');
  let confirmando = $state(false);
  $effect(() => {
    if (!enCurso) confirmando = false;
  });
  function terminar() {
    confirmando = false;
    enviar('terminar');
  }
</script>

{#if juego.perdida}
  <section class="papel aviso">
    <p class="error">{t('sala_no_existe')}</p>
    <a class="boton" href="#/">{t('salir')}</a>
  </section>
{:else if !e}
  <p class="cargando a-mano">…</p>
{:else}
  <div class="fijo">
    {#if !juego.conectado}<p class="banda" role="status">{t('reconectando')}</p>{/if}
    {#if juego.error}<p class="banda error-banda" role="alert">{juego.error}</p>{/if}
    {#if enRonda}<Marcador {e} />{/if}
  </div>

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
        <Final {e} {yo} {codigo} />
      {/if}
    </div>
    <aside>
      <Jugadores {e} />
      {#if yo?.es_gm && enCurso}
        <div class="papel terminar">
          {#if confirmando}
            <p>{t('terminar_seguro')}</p>
            <button class="boton lleno" onclick={terminar}>{t('terminar_si')}</button>
            <button class="boton plano" onclick={() => (confirmando = false)}>{t('terminar_no')}</button>
          {:else}
            <button class="boton plano" onclick={() => (confirmando = true)}>{t('terminar')}</button>
          {/if}
        </div>
      {/if}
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
  aside {
    display: grid;
    gap: 14px;
  }
  .terminar {
    display: grid;
    gap: 8px;
    justify-items: start;
  }
  .terminar p {
    margin: 0;
  }
  .principal {
    min-width: 0;
  }
  .fijo {
    position: sticky;
    top: 0;
    z-index: 20;
    display: grid;
    gap: 6px;
  }
  .fijo:not(:empty) {
    margin-bottom: 14px;
  }
  .banda {
    margin: 0;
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
