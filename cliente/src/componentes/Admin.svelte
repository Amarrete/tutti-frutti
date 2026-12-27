<script>
  // Página del administrador: partidas en juego con sus jugadores, estadísticas y reinicio del servidor
  // (con o sin instalar la versión nueva).
  import { onMount } from 'svelte';
  import { api } from '../lib/api.js';
  import { pantalla, t } from '../lib/idioma.svelte.js';
  import { consultarServidor } from '../lib/servidor.svelte.js';
  import Estadisticas from './Estadisticas.svelte';
  import Palabras from './Palabras.svelte';

  let info = $state(null);
  let error = $state(null);
  let prohibido = $state(false);
  let actualizar = $state(true);
  let ocupado = $state(false);
  let confirmarYa = $state(false);
  let reiniciando = $state(false); // se pidió y el servidor dejó de contestar
  let volvio = $state(false);

  async function cargar() {
    try {
      const r = await api.admin();
      if ((reiniciando || info?.reinicio) && !r.reinicio && !ocupado) volvio = true;
      reiniciando = false;
      info = r;
      error = null;
      prohibido = false;
    } catch (e) {
      if (e.estado === 403) prohibido = true;
      else if (info?.reinicio || reiniciando) reiniciando = true;
      else error = e.message;
    }
  }

  onMount(() => {
    cargar();
    const reloj = setInterval(() => document.visibilityState === 'visible' && cargar(), 3000);
    return () => clearInterval(reloj);
  });

  async function hacer(pedido) {
    ocupado = true;
    error = null;
    volvio = false;
    try {
      await pedido();
      await cargar();
      consultarServidor();
    } catch (e) {
      error = e.message;
    } finally {
      ocupado = false;
      confirmarYa = false;
    }
  }

  const jugando = $derived(info?.en_juego.filter((s) => !s.abandonada) ?? []);
  const abandonadas = $derived(info?.en_juego.filter((s) => s.abandonada) ?? []);
  const u = $derived(info?.ultima_actualizacion);
  const fecha = (s) =>
    new Date(s * 1000).toLocaleString(pantalla.idioma === 'en' ? 'en' : 'es-AR', { dateStyle: 'medium', timeStyle: 'short' });
</script>

{#snippet sala(s)}
  <li class="sala">
    <p class="titulo">
      <strong class="codigo">{s.codigo}</strong>
      <span>
        {t(`fase_${s.fase}`)}{#if s.ronda && s.fase !== 'espera'}, {t('ronda', { n: s.ronda, total: s.rondas }).toLowerCase()}{/if}
      </span>
      <small>{t('hace_minutos', { n: s.minutos })}</small>
    </p>
    <ul class="gente">
      {#each s.jugadores as j (j.id)}
        <li class:ausente={!j.conectado}>
          <span class="apodo">{j.nombre}</span>
          <span class="mail">{j.email ?? t('sin_mail')}</span>
          <small>
            {[j.es_gm && t('game_master'), !j.juega && t('no_juega'), !j.conectado && t('desconectado')].filter(Boolean).join(', ')}
          </small>
        </li>
      {/each}
    </ul>
  </li>
{/snippet}

<div class="admin">
  {#if prohibido}
    <section class="papel">
      <h1>{t('admin')}</h1>
      <p>{t('admin_prohibido')}</p>
      <a class="boton" href="#/">{t('volver')}</a>
    </section>
  {:else}
    {#if error}<p class="papel error" role="alert">{error}</p>{/if}
    {#if info}
      <section class="papel">
        <h1>{t('en_juego')}: <span class="cuantas">{jugando.length}</span></h1>
        {#if jugando.length}
          <ul class="salas">{#each jugando as s (s.codigo)}{@render sala(s)}{/each}</ul>
        {:else}
          <p>{t('nadie_jugando')}</p>
        {/if}
        {#if info.esperando.length}
          <h2>{t('salas_esperando')}</h2>
          <ul class="salas">{#each info.esperando as s (s.codigo)}{@render sala(s)}{/each}</ul>
        {/if}
        {#if abandonadas.length}
          <h2>{t('abandonadas')}</h2>
          <ul class="salas">{#each abandonadas as s (s.codigo)}{@render sala(s)}{/each}</ul>
        {/if}
      </section>

      <section class="papel">
        <h2>{t('version_reinicio')}</h2>
        <p>{t('version_instalada')} <strong>{info.version}</strong></p>
        {#if u?.estado === 'sin_instalar'}
          <p class="error">{t('sin_instalar')}</p>
        {:else if u}
          <p>
            {t('ultima_actualizacion')} {fecha(u.fecha)}.
            {#if u.estado !== 'ok'}
              <strong class="error">{t('actualizacion_fallo')}</strong>
            {:else}
              {u.antes === u.despues ? t('ya_al_dia') : t('de_a', { antes: u.antes, despues: u.despues })}
            {/if}
          </p>
          {#if u.detalle}
            <details>
              <summary>{t('detalle_instalacion')}</summary>
              <pre>{u.detalle}</pre>
            </details>
          {/if}
        {/if}

        {#if reiniciando}
          <p class="estado" role="status">{t('reiniciando')}</p>
        {:else if info.reinicio}
          <p class="estado" role="status">
            {info.reinicio.actualizar ? t('pedido_actualizar') : t('pedido_reiniciar')}
            {info.reinicio.esperando ? t('esperando_partidas', { n: info.reinicio.esperando }) : t('reinicia_ya')}
          </p>
          <div class="botones">
            {#if confirmarYa}
              <span>{t('ya_seguro')}</span>
              <button class="boton lleno" disabled={ocupado} onclick={() => hacer(() => api.pedirReinicio(info.reinicio.actualizar, true))}>
                {t('ya_si')}
              </button>
              <button class="boton plano" onclick={() => (confirmarYa = false)}>{t('ya_no')}</button>
            {:else}
              <button class="boton" disabled={ocupado} onclick={() => hacer(api.cancelarReinicio)}>{t('cancelar_reinicio')}</button>
              {#if info.reinicio.esperando}
                <button class="boton plano" onclick={() => (confirmarYa = true)}>{t('ya_sin_esperar')}</button>
              {/if}
            {/if}
          </div>
        {:else}
          {#if volvio}<p class="estado" role="status">{t('volvio', { version: info.version })}</p>{/if}
          {#if info.puede_reiniciar}
            <label class="tilde">
              <input type="checkbox" bind:checked={actualizar} disabled={!info.puede_actualizar} />
              <span>{t('instalar_nueva')}</span>
            </label>
            <button
              class="boton lleno"
              disabled={ocupado}
              onclick={() => hacer(() => api.pedirReinicio(actualizar && info.puede_actualizar))}
            >
              {actualizar && info.puede_actualizar ? t('actualizar_reiniciar') : t('reiniciar')}
            </button>
            <p class="nota">{t('reinicio_ayuda')}</p>
          {:else}
            <p class="nota">{t('sin_systemd')}</p>
          {/if}
        {/if}
      </section>

      <Estadisticas />
      <Palabras />
    {/if}
  {/if}
</div>

<style>
  .admin {
    display: grid;
    grid-template-columns: minmax(0, 1fr); /* que el gráfico no ensanche la página en el celular */
    gap: 22px;
    max-width: 860px;
    margin: 0 auto;
  }
  /* hoja lisa: con tantos datos, los renglones tapan el texto */
  .admin :global(.papel) {
    background-image: linear-gradient(90deg, transparent 47px, var(--margen) 47px 49px, transparent 49px);
  }
  @media (max-width: 560px) {
    .admin :global(.papel) {
      padding-left: 30px;
      background-image: linear-gradient(90deg, transparent 17px, var(--margen) 17px 19px, transparent 19px);
    }
  }
  h1,
  h2 {
    margin: 0 0 8px;
  }
  h1 {
    font-size: 1.9rem;
  }
  h2 {
    font-size: 1.5rem;
  }
  .salas + h2 {
    margin-top: 22px;
  }
  p {
    margin: 0 0 10px;
  }
  .cuantas {
    font-family: var(--f-sello);
    font-weight: 400;
    color: var(--rojo);
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .salas {
    display: grid;
    gap: 16px;
  }
  .titulo {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 2px 12px;
    margin: 0;
  }
  .codigo {
    font-family: var(--f-mano);
    font-size: 1.3rem;
    letter-spacing: 0.12em;
    color: var(--tinta);
  }
  small {
    color: #5b5440;
  }
  .gente li {
    display: grid;
    grid-template-columns: minmax(0, 10em) minmax(0, 1fr) auto;
    gap: 0 12px;
    align-items: baseline;
    padding: 3px 0;
  }
  .apodo {
    font-family: var(--f-mano);
    font-weight: 700;
    font-size: 1.1rem;
    color: var(--tinta);
    overflow-wrap: anywhere;
  }
  .mail {
    overflow-wrap: anywhere;
  }
  .ausente .apodo {
    opacity: 0.6;
  }
  @media (max-width: 560px) {
    .gente li {
      grid-template-columns: minmax(0, 1fr) auto;
    }
    .mail {
      grid-row: 2;
      grid-column: 1 / -1;
    }
  }
  .estado {
    padding: 8px 12px;
    background: var(--amarillo);
    font-family: var(--f-mano);
    font-size: 1.1rem;
    line-height: 1.35;
  }
  .botones {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
  }
  .tilde {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    font-weight: 700;
  }
  .tilde input {
    width: 22px;
    height: 22px;
    accent-color: var(--tinta);
  }
  .nota {
    margin-top: 12px;
    color: #5b5440;
  }
  details {
    margin-bottom: 10px;
  }
  pre {
    max-height: 16em;
    overflow: auto;
    padding: 8px;
    background: var(--papel-sombra);
    font-size: 0.8rem;
    white-space: pre-wrap;
  }
</style>
