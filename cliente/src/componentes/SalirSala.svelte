<script>
  // Salir de la sala. Si es el game master, la sala se cierra para todos.
  import { t } from '../lib/idioma.svelte.js';
  import { desconectar, enviar } from '../lib/juego.svelte.js';
  import { ir } from '../lib/ruta.svelte.js';
  import { olvidar } from '../lib/sesion.js';

  let { yo, codigo } = $props();
  let confirmando = $state(false);

  function salir() {
    enviar('salir');
    desconectar();
    olvidar(codigo);
    ir('/');
  }
</script>

<div class="salir">
  {#if !yo?.es_gm}
    <button class="boton plano" onclick={salir}>{t('salir_sala')}</button>
  {:else if confirmando}
    <p>{t('cerrar_sala_seguro')}</p>
    <button class="boton lleno" onclick={salir}>{t('cerrar_sala_si')}</button>
    <button class="boton plano" onclick={() => (confirmando = false)}>{t('cerrar_sala_no')}</button>
  {:else}
    <button class="boton plano" onclick={() => (confirmando = true)}>{t('cerrar_sala')}</button>
  {/if}
</div>

<style>
  .salir {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
  }
  p {
    margin: 0;
    flex-basis: 100%;
  }
</style>
