<script>
  import { onMount } from 'svelte';
  import { t } from './lib/idioma.svelte.js';
  import { ruta } from './lib/ruta.svelte.js';
  import { servidor, vigilarServidor } from './lib/servidor.svelte.js';
  import Admin from './componentes/Admin.svelte';
  import AvisoServidor from './componentes/AvisoServidor.svelte';
  import Interruptor from './componentes/Interruptor.svelte';
  import Inicio from './componentes/Inicio.svelte';
  import Sala from './componentes/Sala.svelte';

  onMount(vigilarServidor);
</script>

<header class="arriba">
  <a href="#/" class="marca">Tutti Frutti</a>
  <div class="derecha">
    {#if servidor.admin && ruta.pagina !== 'admin'}<a href="#/admin" class="admin">{t('admin')}</a>{/if}
    <Interruptor />
  </div>
</header>

<AvisoServidor />

<main>
  {#if ruta.pagina === 'sala' && ruta.codigo}
    {#key ruta.codigo}
      <Sala codigo={ruta.codigo} />
    {/key}
  {:else if ruta.pagina === 'admin'}
    <Admin />
  {:else}
    <Inicio codigoInicial={ruta.pagina === 'unirse' ? ruta.codigo : null} />
  {/if}
</main>

<style>
  .arriba {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 16px;
  }
  .marca {
    font-family: var(--f-sello);
    font-size: 1.6rem;
    color: var(--papel);
    text-decoration: none;
    text-shadow: 0 2px 0 rgb(0 0 0 / 0.35);
    transform: rotate(-2deg);
  }
  .derecha {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .admin {
    display: inline-flex;
    align-items: center;
    min-height: 44px;
    color: var(--papel);
    font-weight: 700;
  }
  main {
    padding: 4px 12px 40px;
    max-width: 1200px;
    margin: 0 auto;
  }
</style>
