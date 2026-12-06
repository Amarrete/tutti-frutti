<script>
  // Mi hoja: una columna por categoría y una fila por ronda, como en el papel. Arriba las rondas anteriores.
  import { onDestroy, onMount } from 'svelte';
  import { nombreCategoria, t } from '../lib/idioma.svelte.js';
  import { enviar } from '../lib/juego.svelte.js';
  import { rondasAnteriores } from '../lib/hojas.js';

  let { e, codigo, cerrada, alBasta } = $props();

  const moderno = e.config.respuestas === 'moderno';
  // lo que escribo vive acá; al servidor se manda un rato después de dejar de tipear
  const mias = $state(
    Object.fromEntries(e.categorias.map((c) => [c.id, [...(e.mis_respuestas?.[c.id] ?? []), ''].slice(0, moderno ? 99 : 1)])),
  );
  const anteriores = rondasAnteriores(codigo);
  const pendientes = {};

  function cambio(categoria) {
    clearTimeout(pendientes[categoria]);
    pendientes[categoria] = setTimeout(() => mandar(categoria), 350);
  }

  function mandar(categoria) {
    clearTimeout(pendientes[categoria]);
    delete pendientes[categoria];
    if (!cerrada) enviar('escribir', { categoria, textos: mias[categoria].filter((x) => x.trim()) });
  }

  function otra(categoria) {
    mias[categoria].push('');
  }

  // en moderno, siempre queda un renglón vacío para la próxima respuesta
  function alTipear(categoria, i) {
    if (moderno && i === mias[categoria].length - 1 && mias[categoria][i].trim()) otra(categoria);
    cambio(categoria);
  }

  const completa = $derived(e.categorias.every((c) => mias[c.id].some((x) => x.trim())));
  const puedeBasta = $derived(!cerrada && !e.basta_por && (e.config.basta === 'moderno' || completa));

  function basta() {
    for (const c of Object.keys(pendientes)) mandar(c);
    alBasta();
  }

  // pantallas angostas: la hoja en lista (una categoría por renglón)
  let angosta = $state(false);
  let consulta;
  onMount(() => {
    consulta = matchMedia('(max-width: 700px)');
    angosta = consulta.matches;
    consulta.onchange = (m) => (angosta = m.matches);
  });
  onDestroy(() => {
    if (consulta) consulta.onchange = null;
    for (const c of Object.keys(pendientes)) mandar(c);
  });

  const atributos = {
    type: 'text',
    autocomplete: 'off',
    autocorrect: 'off',
    autocapitalize: 'off',
    spellcheck: 'false',
    maxlength: 40,
    'data-lpignore': 'true',
    'data-1p-ignore': '',
  };
</script>

{#snippet casilla(c)}
  <div class="casilla">
    {#each mias[c.id] as _, i (i)}
      <input
        {...atributos}
        aria-label="{nombreCategoria(c)} {i + 1}"
        bind:value={mias[c.id][i]}
        disabled={cerrada}
        oninput={() => alTipear(c.id, i)}
        onblur={() => pendientes[c.id] && mandar(c.id)}
      />
    {/each}
  </div>
{/snippet}

<section class="papel hoja" class:angosta>
  {#if angosta}
    <div class="lista">
      <div class="letra-margen">{e.letra}</div>
      {#each e.categorias as c (c.id)}
        <label class="renglon">
          <span class="categoria">{nombreCategoria(c)}</span>
          {@render casilla(c)}
        </label>
      {/each}
    </div>
  {:else}
    <div class="scroll">
      <table style:min-width="{40 + e.categorias.length * 105 + 60}px">
        <thead>
          <tr>
            <th class="margen"></th>
            {#each e.categorias as c (c.id)}<th>{nombreCategoria(c)}</th>{/each}
            <th class="total">{t('total')}</th>
          </tr>
        </thead>
        <tbody>
          {#each anteriores as r (r.ronda)}
            <tr class="anterior">
              <td class="margen">{r.letra}</td>
              {#each e.categorias as c (c.id)}
                <td>
                  {#each r.detalle[c.id] ?? [] as resp, k (k)}
                    <span class="vieja" class:mal={!resp.valida}>{resp.texto}</span>
                    <sup class="nota-roja">{resp.puntos}</sup>
                  {/each}
                </td>
              {/each}
              <td class="total nota-roja">{r.total}</td>
            </tr>
          {/each}
          <tr class="actual">
            <td class="margen letra-margen">{e.letra}</td>
            {#each e.categorias as c (c.id)}<td>{@render casilla(c)}</td>{/each}
            <td class="total"></td>
          </tr>
        </tbody>
      </table>
    </div>
  {/if}

  <div class="pie">
    {#if moderno}<p class="nota">{t('respuestas_moderno')}</p>{/if}
    <button
      class="sello"
      disabled={!puedeBasta}
      title={!completa && e.config.basta === 'clasico' ? t('basta_completa') : ''}
      onclick={basta}>{t('basta')}</button
    >
  </div>
  {#if !puedeBasta && !completa && e.config.basta === 'clasico' && !cerrada && !e.basta_por}
    <p class="nota derecha">{t('basta_completa')}</p>
  {/if}
</section>

<style>
  .hoja {
    padding-left: 6px;
    --alto-renglon: 40px;
  }
  .hoja.angosta {
    padding-left: 58px;
  }
  .scroll {
    overflow-x: auto;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    table-layout: fixed;
  }
  th {
    height: var(--alto-renglon);
    padding: 0 8px;
    overflow: hidden;
    text-overflow: ellipsis;
    font-family: var(--f-mano);
    font-size: 1.1rem;
    color: var(--tinta);
    text-align: left;
    white-space: nowrap;
    border-right: 1px solid rgb(39 64 122 / 0.25);
  }
  td {
    vertical-align: top;
    padding: 0 6px;
    border-right: 1px solid rgb(39 64 122 / 0.25);
    font-family: var(--f-mano);
    font-size: 1.15rem;
    color: var(--tinta);
    line-height: var(--alto-renglon);
  }
  .margen {
    position: sticky;
    left: 0;
    z-index: 1;
    background: var(--papel);
    min-width: 40px;
    width: 40px;
    padding: 0;
    border: 0;
    text-align: center;
    font-family: var(--f-sello);
    color: var(--rojo);
  }
  th:nth-child(2),
  td:nth-child(2) {
    padding-left: 10px;
  }
  .total {
    width: 60px;
    border-right: 0;
    text-align: right;
  }
  .anterior td {
    color: var(--tinta-suave);
  }
  .vieja.mal {
    text-decoration: line-through;
    text-decoration-color: var(--rojo);
  }
  .nota-roja {
    font-family: var(--f-mano);
    color: var(--rojo);
    font-weight: 700;
  }
  .casilla {
    display: grid;
  }
  .casilla input {
    width: 100%;
    min-height: var(--alto-renglon);
    height: var(--alto-renglon);
    border: 0;
    padding: 0 4px;
    background: transparent;
    font-size: 1.35rem;
  }
  .casilla input:focus {
    background: rgb(243 211 107 / 0.25);
  }
  .casilla input:disabled {
    color: var(--tinta);
    opacity: 1;
  }
  .letra-margen {
    font-family: var(--f-sello);
    font-size: 1.8rem;
    color: var(--rojo);
  }
  .lista {
    display: grid;
    position: relative;
  }
  .lista .letra-margen {
    position: absolute;
    left: -46px;
    top: -6px;
  }
  .renglon {
    display: grid;
    grid-template-columns: minmax(90px, 35%) 1fr;
    align-items: start;
  }
  .categoria {
    font-family: var(--f-mano);
    font-weight: 700;
    color: var(--tinta);
    line-height: var(--alto-renglon);
  }
  .pie {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    margin-top: 16px;
  }
  .sello {
    margin-left: auto;
    padding: 6px 26px;
    border: 4px double var(--rojo);
    border-radius: 8px;
    background: transparent;
    color: var(--rojo);
    font-family: var(--f-sello);
    font-size: 2rem;
    transform: rotate(-4deg);
    transition: transform 0.1s;
  }
  .sello:not(:disabled):hover {
    transform: rotate(-4deg) scale(1.06);
    background: rgb(192 57 43 / 0.08);
  }
  .sello:not(:disabled):active {
    transform: rotate(-4deg) scale(0.95);
  }
  .sello:disabled {
    opacity: 0.3;
    cursor: default;
  }
  .derecha {
    text-align: right;
  }
</style>
