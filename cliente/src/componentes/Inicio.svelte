<script>
  import { api } from '../lib/api.js';
  import { t } from '../lib/idioma.svelte.js';
  import { ir } from '../lib/ruta.svelte.js';
  import { guardarSesion, recordarNombre, sesionDe, ultimoNombre } from '../lib/sesion.js';
  import Configuracion from './Configuracion.svelte';

  let { codigoInicial = null } = $props();

  let nombre = $state(ultimoNombre());
  let codigo = $state(codigoInicial || '');
  // si la página ya estaba abierta y llega el link de invitación, el código nuevo reemplaza al viejo
  $effect(() => {
    if (codigoInicial) codigo = codigoInicial;
  });
  let config = $state(null);
  let error = $state(null);
  let enviando = $state(false);

  async function crear(e) {
    e.preventDefault();
    error = null;
    enviando = true;
    try {
      const r = await api.crearSala(nombre.trim(), $state.snapshot(config));
      recordarNombre(nombre.trim());
      guardarSesion(r.codigo, r.jugador, r.token);
      ir(`/sala/${r.codigo}`);
    } catch (err) {
      error = err.message;
    } finally {
      enviando = false;
    }
  }

  async function unirse(e) {
    e.preventDefault();
    error = null;
    const c = codigo.trim().toUpperCase();
    if (sesionDe(c)) return ir(`/sala/${c}`); // ya estaba en esa sala
    enviando = true;
    try {
      const r = await api.unirse(c, nombre.trim());
      recordarNombre(nombre.trim());
      guardarSesion(r.codigo, r.jugador, r.token);
      ir(`/sala/${r.codigo}`);
    } catch (err) {
      error = err.message;
    } finally {
      enviando = false;
    }
  }
</script>

<div class="inicio">
  <section class="papel carpeta portada">
    <h1>{t('titulo')}</h1>
    <p class="a-mano subtitulo">{t('subtitulo')}</p>
    <label class="campo">
      <span>{t('tu_nombre')}</span>
      <input type="text" bind:value={nombre} maxlength="24" autocomplete="off" spellcheck="false" />
    </label>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>

  <form class="papel carpeta" onsubmit={unirse}>
    <h2>{t('unirse')}</h2>
    <label class="campo">
      <span>{t('codigo')}</span>
      <input
        type="text"
        class="codigo"
        bind:value={codigo}
        maxlength="4"
        autocomplete="off"
        autocapitalize="characters"
        spellcheck="false"
      />
    </label>
    <button class="boton lleno" disabled={enviando || !nombre.trim() || codigo.trim().length !== 4}>{t('entrar')}</button>
  </form>

  <form class="papel carpeta" onsubmit={crear}>
    <h2>{t('crear_sala')}</h2>
    <p class="nota">{t('soy_gm')}</p>
    <Configuracion bind:config />
    <button class="boton lleno" disabled={enviando || !nombre.trim() || !config}>{t('crear')}</button>
  </form>
</div>

<style>
  .inicio {
    display: grid;
    gap: 22px;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
    align-items: start;
  }
  .portada {
    transform: rotate(-0.6deg);
  }
  form {
    display: grid;
    gap: 14px;
    justify-items: start;
  }
  form > :global(*) {
    width: 100%;
  }
  form > button {
    width: auto;
  }
  h1 {
    margin: 0;
    font-family: var(--f-sello);
    font-weight: 400;
    font-size: 3rem;
    color: var(--rojo);
  }
  h2 {
    margin: 0;
    font-size: 1.7rem;
  }
  .subtitulo {
    margin: 0 0 18px;
    font-size: 1.3rem;
  }
  .codigo {
    text-transform: uppercase;
    letter-spacing: 0.3em;
    font-size: 1.8rem;
    width: 100%;
    max-width: 12rem; /* entran 4 letras anchas (MWMW) con la letra a mano */
  }
</style>
