<script>
  import { t } from '../lib/idioma.svelte.js';
  import { onMount } from 'svelte';
  import { borrarRondas } from '../lib/hojas.js';
  import { enviar } from '../lib/juego.svelte.js';
  import SalirSala from './SalirSala.svelte';

  let { e, yo, codigo } = $props();

  onMount(() => borrarRondas(codigo)); // una partida nueva arranca con la hoja limpia

  let copiado = $state(false);
  const link = $derived(`${location.origin}${location.pathname}#/unirse/${codigo}`);
  const jugando = $derived(e.jugadores.filter((j) => j.juega).length);

  async function copiar() {
    try {
      await navigator.clipboard.writeText(link);
      copiado = true;
      setTimeout(() => (copiado = false), 2000);
    } catch {
      /* sin permiso para el portapapeles: el link queda a la vista */
    }
  }

  const reglas = $derived([
    t(e.config.idioma_palabras === 'es' ? 'solo_es' : e.config.idioma_palabras === 'en' ? 'solo_en' : 'ambos'),
    `${t('respuestas')}: ${t(e.config.respuestas)}`,
    `${t('regla_basta')}: ${t(e.config.basta)}`,
    `${t('validacion')}: ${t(e.config.validacion)}`,
    `${t('reloj')}: ${e.config.vueltas} × ${e.config.segundos_por_vuelta} s`,
    `${t('rondas')}: ${e.config.rondas}`,
  ]);
</script>

<section class="papel carpeta espera">
  <p class="a-mano">{t('sala')}</p>
  <p class="codigo">{codigo}</p>
  <p>{t('compartir')}</p>
  <p class="link"><code>{link}</code> <button class="boton plano" onclick={copiar}>{copiado ? t('copiado') : t('copiar')}</button></p>

  <h2>{t('reglas')}</h2>
  <ul class="reglas a-mano">
    {#each reglas as r (r)}<li>{r}</li>{/each}
    {#if e.config.modo_categorias === 'lista'}
      <li>{t('categorias')}: {e.config.categorias.length + e.config.categorias_propias.length}</li>
    {:else}
      <li>{t('modo_draft')}</li>
    {/if}
  </ul>

  {#if yo?.es_gm}
    <ul class="gestion">
      {#each e.jugadores as j (j.id)}
        {#if j.id !== yo.id}
          <li>{j.nombre} <button class="boton plano" onclick={() => enviar('sacar', { jugador: j.id })}>{t('sacar')}</button></li>
        {/if}
      {/each}
    </ul>
    {#if jugando < 2}<p class="nota">{t('faltan_jugadores')}</p>{/if}
    <button class="boton lleno grande" disabled={jugando < 2} onclick={() => enviar('empezar')}>{t('empezar')}</button>
  {:else}
    <p class="a-mano esperando">{t('esperando_gm')}</p>
  {/if}
  <div class="pie"><SalirSala {yo} {codigo} /></div>
</section>

<style>
  .pie {
    margin-top: 18px;
  }
  .espera {
    display: grid;
    gap: 6px;
    justify-items: start;
  }
  p {
    margin: 0;
  }
  .codigo {
    font-family: var(--f-sello);
    font-size: 4rem;
    letter-spacing: 0.2em;
    line-height: 1.1;
    color: var(--rojo);
  }
  .link code {
    word-break: break-all;
  }
  h2 {
    margin: 18px 0 0;
  }
  .reglas {
    margin: 0;
    padding-left: 1.2em;
    font-size: 1.1rem;
  }
  .gestion {
    list-style: none;
    padding: 0;
    margin: 10px 0 0;
  }
  .grande {
    margin-top: 14px;
    font-size: 1.4rem;
  }
  .esperando {
    margin-top: 16px;
    font-size: 1.3rem;
  }
</style>
