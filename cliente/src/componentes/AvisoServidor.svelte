<script>
  // Papelito arriba de todo: reinicio anunciado, servidor reiniciándose o versión nueva para recargar.
  import { t } from '../lib/idioma.svelte.js';
  import { ruta } from '../lib/ruta.svelte.js';
  import { servidor, VERSION } from '../lib/servidor.svelte.js';

  const nueva = $derived(servidor.version && servidor.version !== VERSION);
  const texto = $derived.by(() => {
    if (ruta.pagina === 'admin' && !nueva) return null; // esa página ya lo cuenta
    if (servidor.caido) return servidor.anunciado ? t('aviso_reiniciando') : null;
    if (servidor.reinicio) return servidor.reinicio.esperando ? t('aviso_reinicio_espera') : t('aviso_reinicio');
    return nueva ? t('aviso_version', { version: servidor.version }) : null;
  });
</script>

{#if texto}
  <div class="aviso-servidor" role="status">
    <p>{texto}</p>
    {#if nueva && !servidor.caido && !servidor.reinicio}
      <button class="boton" onclick={() => location.reload()}>{t('recargar')}</button>
    {/if}
  </div>
{/if}

<style>
  .aviso-servidor {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
    width: min(720px, calc(100vw - 24px));
    margin: 0 auto 14px;
    padding: 8px 16px;
    background: var(--amarillo);
    color: var(--texto);
    box-shadow: 0 4px 10px rgb(0 0 0 / 0.3);
    transform: rotate(-0.3deg);
  }
  p {
    flex: 1 1 260px;
    margin: 0;
    font-family: var(--f-mano);
    font-size: 1.1rem;
    line-height: 1.3;
  }
</style>
