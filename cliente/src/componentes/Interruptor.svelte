<script>
  // Interruptor deslizante EN / ES: el idioma de MI pantalla.
  import { cambiarIdioma, pantalla } from '../lib/idioma.svelte.js';

  const espanol = $derived(pantalla.idioma === 'es');
</script>

<button
  class="interruptor"
  type="button"
  role="switch"
  aria-checked={espanol}
  aria-label={espanol ? 'Idioma: español. Cambiar a inglés' : 'Language: English. Switch to Spanish'}
  onclick={() => cambiarIdioma(espanol ? 'en' : 'es')}
>
  <span class:activo={!espanol}>EN</span>
  <span class="riel"><span class="perilla" class:derecha={espanol}></span></span>
  <span class:activo={espanol}>ES</span>
</button>

<style>
  .interruptor {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 4px 10px;
    border: 0;
    background: transparent;
    color: var(--papel);
    font-weight: 700;
    letter-spacing: 0.05em;
  }
  span {
    opacity: 0.55;
  }
  span.activo {
    opacity: 1;
  }
  .riel {
    position: relative;
    width: 46px;
    height: 24px;
    border-radius: 12px;
    background: rgb(0 0 0 / 0.35);
    box-shadow: inset 0 2px 3px rgb(0 0 0 / 0.4);
    opacity: 1;
  }
  .perilla {
    position: absolute;
    top: 3px;
    left: 3px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: var(--papel);
    transition: transform 0.2s;
    opacity: 1;
  }
  .perilla.derecha {
    transform: translateX(22px);
  }
</style>
