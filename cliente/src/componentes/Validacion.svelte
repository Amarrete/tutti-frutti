<script>
  // Corrección: todas las respuestas a la vista; se votan las dudosas y se impugnan los veredictos automáticos.
  import { nombreCategoria, t } from '../lib/idioma.svelte.js';
  import { enviar } from '../lib/juego.svelte.js';

  let { e, yo } = $props();

  const nombres = $derived(Object.fromEntries(e.jugadores.map((j) => [j.id, j.nombre])));
  const porCategoria = $derived(
    e.categorias.map((c) => ({ categoria: c, respuestas: e.respuestas.filter((r) => r.clave[1] === c.id) })),
  );
  const juegan = $derived(e.jugadores.filter((j) => j.juega && j.conectado).length);
  const estoyListo = $derived(e.listos.includes(e.yo));
  const automatico = $derived(e.config.validacion !== 'democracia');

  function estado(r) {
    if (r.descartada) return { clase: 'mal', texto: r.bloqueada ? t('palabra_bloqueada') : t('descartada') };
    if (r.en_votacion) return { clase: 'duda', texto: r.impugnada ? t('impugnada') : t('en_votacion') };
    const fuente = r.fuente ? t(`fuente_${r.fuente}`) : '';
    return { clase: r.automatico ? 'bien' : 'mal', texto: fuente };
  }
</script>

<section class="papel carpeta validacion">
  <h2>{t('validacion_titulo')} <span class="letra">{e.letra}</span></h2>

  {#if e.validando}
    <p class="a-mano esperando">{e.config.validacion === 'ollama' ? t('validando_ollama') : t('validando')}</p>
  {:else}
    <p class="nota">{t('votar_ayuda')}</p>
    {#each porCategoria as { categoria, respuestas } (categoria.id)}
      <div class="categoria">
        <h3>{nombreCategoria(categoria)}</h3>
        {#if respuestas.length === 0}
          <p class="nota">{t('sin_respuesta')}</p>
        {/if}
        <ul>
          {#each respuestas as r (r.clave.join('|'))}
            {@const est = estado(r)}
            {@const mia = r.clave[0] === e.yo}
            <li class={est.clase}>
              <span class="quien">{mia ? t('tuya') : nombres[r.clave[0]]}</span>
              <span class="palabra">{r.texto}</span>
              <span class="estado">
                {#if !r.descartada && !r.en_votacion}<span class="marca">{r.automatico ? '✓' : '✗'}</span>{/if}
                {est.texto}
                {#if r.en_votacion && r.votos.a_favor + r.votos.en_contra > 0}<small>{t('votos', { si: r.votos.a_favor, no: r.votos.en_contra })}</small>{/if}
              </span>
              <span class="acciones">
                {#if r.en_votacion && !mia && yo?.juega}
                  <button
                    class="voto si"
                    class:elegido={r.mi_voto === true}
                    aria-pressed={r.mi_voto === true}
                    onclick={() => enviar('votar', { clave: r.clave, valida: true })}>{t('vale')}</button
                  >
                  <button
                    class="voto no"
                    class:elegido={r.mi_voto === false}
                    aria-pressed={r.mi_voto === false}
                    onclick={() => enviar('votar', { clave: r.clave, valida: false })}>{t('no_vale')}</button
                  >
                {:else if automatico && !r.descartada && !r.en_votacion && yo?.juega}
                  <button class="boton plano" onclick={() => enviar('impugnar', { clave: r.clave })}>{t('impugnar')}</button>
                {/if}
              </span>
            </li>
          {/each}
        </ul>
      </div>
    {/each}

    <div class="pie">
      <p class="a-mano">{t('esperando_listos', { n: e.listos.length, total: juegan })}</p>
      {#if yo?.juega}
        <button class="boton lleno" disabled={estoyListo} onclick={() => enviar('listo')}>{t('listo')}</button>
      {/if}
      {#if yo?.es_gm}
        <button class="boton" onclick={() => enviar('cerrar_validacion')}>{t('cerrar_votacion')}</button>
      {/if}
    </div>
  {/if}
</section>

<style>
  .validacion {
    display: grid;
    gap: 10px;
  }
  h2 {
    margin: 0;
    font-size: 1.8rem;
  }
  .letra {
    font-family: var(--f-sello);
    color: var(--rojo);
    margin-left: 8px;
  }
  .esperando {
    font-size: 1.4rem;
    animation: latir 1.2s ease-in-out infinite;
  }
  @keyframes latir {
    50% {
      opacity: 0.4;
    }
  }
  .categoria h3 {
    margin: 8px 0 0;
    font-size: 1.35rem;
    border-bottom: 2px solid var(--tinta);
    display: inline-block;
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: grid;
    grid-template-columns: minmax(70px, 120px) minmax(100px, 1fr) minmax(110px, 1fr) auto;
    align-items: center;
    gap: 10px;
    min-height: var(--alto-renglon);
  }
  @media (max-width: 640px) {
    li {
      grid-template-columns: 1fr 1fr;
      padding: 4px 0;
    }
  }
  .quien {
    color: var(--tinta-suave);
    font-size: 0.95rem;
  }
  .palabra {
    font-family: var(--f-mano);
    font-size: 1.3rem;
    color: var(--tinta);
  }
  li.mal .palabra {
    text-decoration: line-through;
    text-decoration-color: var(--rojo);
    text-decoration-thickness: 2px;
  }
  .estado {
    font-size: 0.9rem;
    color: #6b6450;
  }
  .marca {
    font-family: var(--f-mano);
    font-weight: 700;
    font-size: 1.3rem;
  }
  li.bien .marca {
    color: var(--verde);
  }
  li.mal .marca,
  li.mal .estado {
    color: var(--rojo);
  }
  li.duda .estado {
    color: #a8761a;
    font-weight: 700;
  }
  small {
    margin-left: 6px;
    font-weight: 400;
  }
  .acciones {
    display: flex;
    gap: 6px;
  }
  .voto {
    min-height: 36px;
    padding: 2px 10px;
    border: 2px solid currentColor;
    border-radius: 18px;
    background: transparent;
    font-family: var(--f-mano);
    font-weight: 700;
  }
  .voto.si {
    color: var(--verde);
  }
  .voto.no {
    color: var(--rojo);
  }
  .voto.elegido.si {
    background: var(--verde);
    color: var(--papel);
    border-color: var(--verde);
  }
  .voto.elegido.no {
    background: var(--rojo);
    color: var(--papel);
    border-color: var(--rojo);
  }
  .pie {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
    margin-top: 12px;
  }
  .pie p {
    margin: 0 auto 0 0;
    font-size: 1.2rem;
  }
</style>
