<script>
  // Una ronda: la rueda sortea la letra, corre el reloj de arena y cada uno llena su hoja.
  import { t } from '../lib/idioma.svelte.js';
  import { enviar } from '../lib/juego.svelte.js';
  import { tiempo } from '../lib/tiempo.svelte.js';
  import HojaJuego from './HojaJuego.svelte';
  import RelojArena from './RelojArena.svelte';
  import Rueda from './Rueda.svelte';

  let { e, yo, codigo } = $props();

  const sorteando = $derived(e.fase === 'sorteo');
  const cerrada = $derived(tiempo.ahora >= e.fin_escritura);
  const quienBasta = $derived(e.jugadores.find((j) => j.id === e.basta_por));
</script>

<div class="ronda">
  <div class="tablero">
    <div class="cabecera">
      <p class="a-mano numero">{t('ronda', { n: e.ronda, total: e.rondas })}</p>
      {#if sorteando}<p class="a-mano girando">{t('girando')}</p>{/if}
    </div>
    <div class="aparatos" class:grande={sorteando}>
      <Rueda
        letras={e.letras_rueda}
        letra={e.letra}
        usadas={e.letras_usadas}
        inicio={e.inicio_escritura}
        tamanio={sorteando ? 300 : 140}
      />
      {#if !sorteando}
        <div class="letra" aria-label="{t('letra')} {e.letra}">{e.letra}</div>
        <RelojArena
          inicio={e.inicio_escritura}
          fin={e.fin_escritura}
          vueltas={e.config.vueltas}
          segundos={e.config.segundos_por_vuelta}
        />
      {/if}
    </div>
    {#if quienBasta}
      <p class="aviso-basta" role="status">
        {quienBasta.id === e.yo ? t('cantaste_basta') : t('canto_basta', { nombre: quienBasta.nombre })}
      </p>
    {/if}
  </div>

  {#if !sorteando}
    {#if yo?.juega}
      {#key e.ronda}
        <HojaJuego {e} {codigo} {cerrada} alBasta={() => enviar('basta')} />
      {/key}
    {:else}
      <p class="papel a-mano">{t('no_juegas')}</p>
    {/if}
  {/if}
</div>

<style>
  .ronda {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }
  .tablero {
    display: grid;
    gap: 8px;
  }
  .cabecera {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }
  .cabecera p {
    margin: 0;
    color: var(--papel);
    font-size: 1.4rem;
    text-shadow: 0 1px 2px rgb(0 0 0 / 0.5);
  }
  .aparatos {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 28px;
    flex-wrap: wrap;
  }
  .letra {
    display: grid;
    place-items: center;
    width: 120px;
    height: 120px;
    background: var(--papel);
    box-shadow: 0 6px 14px rgb(0 0 0 / 0.35);
    transform: rotate(-3deg);
    font-family: var(--f-sello);
    font-size: 5rem;
    color: var(--rojo);
    animation: aparecer 0.4s ease-out;
  }
  @media (max-width: 420px) {
    .aparatos {
      gap: 12px;
    }
    .letra {
      width: 96px;
      height: 96px;
      font-size: 4rem;
    }
  }
  @keyframes aparecer {
    from {
      transform: rotate(-20deg) scale(1.6);
      opacity: 0;
    }
  }
  .aviso-basta {
    justify-self: center;
    margin: 0;
    padding: 6px 18px;
    border: 3px solid var(--rojo);
    border-radius: 6px;
    background: rgb(251 247 234 / 0.92);
    color: var(--rojo);
    font-family: var(--f-sello);
    font-size: 1.6rem;
    transform: rotate(-2deg);
    animation: sello 0.35s ease-out;
  }
  @keyframes sello {
    from {
      transform: rotate(-12deg) scale(2);
      opacity: 0;
    }
  }
</style>
