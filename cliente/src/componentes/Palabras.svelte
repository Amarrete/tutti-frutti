<script>
  // Las palabras guardadas: buscarlas, olvidarlas o bloquearlas.
  import { api } from '../lib/api.js';
  import { nombreCategoria, pantalla, t } from '../lib/idioma.svelte.js';

  const FILTROS = ['todas', 'validas', 'invalidas'];

  let buscar = $state('');
  let filtro = $state('todas');
  let d = $state(null);
  let error = $state(null);
  let apagada = $state(false); // el servidor corre sin memoria
  let marcadas = $state([]); // claves
  let confirmar = $state(null); // 'olvidar' o 'bloquear'
  let nueva = $state('');
  let aviso = $state(null);
  let ocupado = $state(false);
  let pedido = 0;

  async function cargar() {
    const este = ++pedido;
    try {
      const r = await api.palabras(buscar, filtro);
      if (este !== pedido) return; // ya se buscó otra cosa
      d = r;
      // solo se puede tocar lo que está a la vista
      marcadas = marcadas.filter((c) => r.palabras.some((p) => p.clave === c));
      if (!marcadas.length) confirmar = null;
      error = null;
    } catch (e) {
      if (este !== pedido) return;
      if (e.estado === 404) apagada = true;
      else error = e.message;
    }
  }

  $effect(() => {
    buscar;
    filtro;
    const espera = setTimeout(cargar, d ? 250 : 0);
    return () => clearTimeout(espera);
  });

  async function hacer(accion, palabras) {
    ocupado = true;
    aviso = null;
    try {
      await api.cambiarPalabras(accion, palabras);
      aviso = t(`hecho_${accion}`, { n: palabras.length });
      marcadas = [];
      confirmar = null;
      await cargar();
      return true;
    } catch (e) {
      error = e.message;
    } finally {
      ocupado = false;
    }
  }

  async function bloquearNueva(ev) {
    ev.preventDefault();
    const palabras = nueva.split(',').map((p) => p.trim()).filter(Boolean);
    if (palabras.length && (await hacer('bloquear', palabras))) nueva = '';
  }

  const num = (n) => n.toLocaleString(pantalla.idioma === 'en' ? 'en' : 'es-AR');
</script>

{#if !apagada}
  <section class="papel">
    <h2>{t('palabras')}</h2>
    <p>{t('palabras_ayuda')}</p>
    {#if error}<p class="error" role="alert">{error}</p>{/if}

    {#if d}
      <div class="filtros">
        <label class="campo">
          <span>{t('buscar_palabra')}</span>
          <input type="text" bind:value={buscar} maxlength="40" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" />
        </label>
        <div class="grupo" role="group" aria-label={t('mostrar')}>
          {#each FILTROS as f (f)}
            <button class:activo={filtro === f} aria-pressed={filtro === f} onclick={() => (filtro = f)}>{t(`filtro_${f}`)}</button>
          {/each}
        </div>
      </div>

      {#if d.palabras.length}
        <ul class="lista">
          {#each d.palabras as p (p.clave)}
            <li>
              <label>
                <input type="checkbox" value={p.clave} bind:group={marcadas} />
                <span class="palabra">{p.texto}</span>
                <span class="usos">
                  {#each p.usos as u (u.categoria.id)}
                    <span class={u.valida ? 'bien' : 'mal'}>
                      <span aria-hidden="true">{u.valida ? '✓' : '✗'}</span>
                      {nombreCategoria(u.categoria)}<span class="oculto">: {u.valida ? t('vale') : t('no_vale')}</span>
                    </span>
                  {/each}
                </span>
                <small>{t('n_veces', { n: num(p.veces) })}</small>
              </label>
            </li>
          {/each}
        </ul>
        {#if d.total > d.palabras.length}
          <p class="nota">{t('hay_mas', { n: num(d.palabras.length), total: num(d.total) })}</p>
        {/if}
      {:else}
        <p class="nota">{buscar || filtro !== 'todas' ? t('ninguna_palabra') : t('sin_palabras')}</p>
      {/if}

      {#if aviso}<p class="hecho" role="status">{aviso}</p>{/if}

      {#if marcadas.length}
        <div class="acciones">
          {#if confirmar}
            <span>{t(`${confirmar}_seguro`, { n: marcadas.length })}</span>
            <button class="boton lleno" disabled={ocupado} onclick={() => hacer(confirmar, $state.snapshot(marcadas))}>{t(`${confirmar}_si`)}</button>
            <button class="boton plano" onclick={() => (confirmar = null)}>{t('ya_no')}</button>
          {:else}
            <strong>{t('n_marcadas', { n: marcadas.length })}</strong>
            <button class="boton" onclick={() => (confirmar = 'olvidar')}>{t('olvidar')}</button>
            <button class="boton lleno" onclick={() => (confirmar = 'bloquear')}>{t('bloquear')}</button>
            <button class="boton plano" onclick={() => (marcadas = [])}>{t('desmarcar')}</button>
          {/if}
        </div>
      {/if}

      <h3>{t('bloqueadas')}</h3>
      <form onsubmit={bloquearNueva}>
        <label class="campo">
          <span>{t('bloquear_otra')}</span>
          <input type="text" bind:value={nueva} autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" />
        </label>
        <button class="boton" disabled={ocupado || !nueva.trim()}>{t('bloquear')}</button>
      </form>
      {#if d.bloqueadas.length}
        <details>
          <summary>{t('ver_bloqueadas', { n: d.bloqueadas.length })}</summary>
          <ul class="bloqueadas">
            {#each d.bloqueadas as b (b.clave)}
              <li>
                <span class="palabra">{b.texto}</span>
                <button class="boton plano" disabled={ocupado} onclick={() => hacer('desbloquear', [b.clave])}>
                  {t('desbloquear')}<span class="oculto"> {b.texto}</span>
                </button>
              </li>
            {/each}
          </ul>
        </details>
      {/if}
    {/if}
  </section>
{/if}

<style>
  h2 {
    margin: 0 0 8px;
    font-size: 1.5rem;
  }
  h3 {
    margin: 22px 0 6px;
    font-size: 1.2rem;
  }
  p {
    margin: 0 0 10px;
  }
  .filtros,
  form {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 10px 18px;
    margin-bottom: 10px;
  }
  .campo {
    flex: 1 1 220px;
    min-width: 0;
  }
  .campo input {
    width: 100%;
  }
  .grupo {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .grupo button {
    min-height: 40px;
    padding: 0 12px;
    border: 2px solid transparent;
    border-radius: 4px;
    background: var(--papel);
    color: var(--tinta);
    font-weight: 700;
  }
  .grupo button.activo {
    border-color: var(--tinta);
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .lista {
    max-height: 420px;
    margin-bottom: 10px;
    overflow-y: auto;
    border: 1px solid var(--papel-sombra);
  }
  .lista li + li {
    border-top: 1px solid var(--papel-sombra);
  }
  .lista label {
    display: grid;
    grid-template-columns: 22px minmax(0, 11em) minmax(0, 1fr) auto;
    align-items: center;
    gap: 2px 12px;
    min-height: 44px;
    padding: 4px 10px;
    cursor: pointer;
  }
  .lista label:has(input:checked) {
    background: rgb(243 211 107 / 0.35);
  }
  .lista input {
    width: 22px;
    height: 22px;
    margin: 0;
    accent-color: var(--tinta);
  }
  .palabra {
    font-family: var(--f-mano);
    font-weight: 700;
    font-size: 1.1rem;
    line-height: 1.2;
    color: var(--tinta);
    overflow-wrap: anywhere;
  }
  .usos {
    display: flex;
    flex-wrap: wrap;
    gap: 0 12px;
    font-size: 0.9rem;
  }
  .bien > span:first-child {
    color: var(--verde);
    font-weight: 700;
  }
  .mal > span:first-child {
    color: var(--rojo);
    font-weight: 700;
  }
  small {
    color: #5b5440;
  }
  @media (max-width: 560px) {
    .lista label {
      grid-template-columns: 22px minmax(0, 1fr) auto;
    }
    .usos {
      grid-row: 2;
      grid-column: 2 / -1;
    }
  }
  .acciones {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
    padding: 8px 12px;
    background: var(--amarillo);
  }
  .hecho {
    font-weight: 700;
    color: var(--verde);
  }
  .bloqueadas {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 20px;
    margin-top: 6px;
  }
  .bloqueadas li {
    display: flex;
    align-items: center;
  }
</style>
