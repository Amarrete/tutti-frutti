<script>
  import { ruta } from './lib/ruta.svelte.js';
  import Interruptor from './componentes/Interruptor.svelte';
  import Inicio from './componentes/Inicio.svelte';
  import Sala from './componentes/Sala.svelte';
</script>

<header class="arriba">
  <a href="#/" class="marca">Tutti Frutti</a>
  <Interruptor />
</header>

<main>
  {#if ruta.pagina === 'sala' && ruta.codigo}
    {#key ruta.codigo}
      <Sala codigo={ruta.codigo} />
    {/key}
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
  main {
    padding: 4px 12px 40px;
    max-width: 1200px;
    margin: 0 auto;
  }
</style>
