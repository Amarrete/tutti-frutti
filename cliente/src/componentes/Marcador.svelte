<script>
  // Tira fija arriba de todo: en qué ronda vamos y por qué se cortó. En el celular la hoja no entra
  // en la pantalla, así que esto tiene que verse sin importar hasta dónde se haya bajado.
  import { t } from '../lib/idioma.svelte.js';
  import { tiempo } from '../lib/tiempo.svelte.js';

  let { e } = $props();

  const quienBasta = $derived(e.jugadores.find((j) => j.id === e.basta_por));
  const cerrada = $derived(e.fase !== 'sorteo' && (e.fase !== 'escritura' || tiempo.ahora >= e.fin_escritura));
  const motivo = $derived.by(() => {
    if (quienBasta) return quienBasta.id === e.yo ? t('cantaste_basta') : t('canto_basta', { nombre: quienBasta.nombre });
    return cerrada ? t('se_acabo_tiempo') : '';
  });
</script>

<div class="marcador">
  <p class="ronda">{t('ronda', { n: e.ronda, total: e.rondas })}</p>
  <div class="aviso" role="status">
    {#if motivo}
      <p class="motivo">{motivo}</p>
    {:else if e.fase === 'sorteo'}
      <p class="girando">{t('girando')}</p>
    {/if}
  </div>
</div>

<style>
  .marcador {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 2px 14px;
    min-height: 44px;
    padding: 4px 14px;
    background: var(--mesa-oscura);
    border-radius: 4px;
    box-shadow: 0 3px 8px rgb(0 0 0 / 0.3);
    color: var(--papel);
    font-family: var(--f-mano);
    font-size: 1.25rem;
  }
  p {
    margin: 0;
  }
  .ronda {
    font-weight: 700;
    white-space: nowrap;
  }
  .aviso {
    min-width: 0;
  }
  .motivo {
    margin: 2px 0;
    padding: 1px 12px;
    border: 3px solid var(--rojo);
    border-radius: 6px;
    background: var(--papel);
    color: var(--rojo);
    font-family: var(--f-sello);
    font-size: 1.2rem;
    overflow-wrap: anywhere;
    animation: sello 0.35s ease-out;
  }
  @keyframes sello {
    from {
      transform: rotate(-8deg) scale(1.6);
      opacity: 0;
    }
  }
</style>
