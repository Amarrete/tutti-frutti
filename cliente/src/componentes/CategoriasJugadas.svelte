<script>
  // Qué categorías se juegan más y en cuáles se acierta más.
  import { nombreCategoria, pantalla, t } from '../lib/idioma.svelte.js';

  let { categorias } = $props();

  const ORDENES = ['jugadas', 'faciles', 'dificiles'];
  const POCAS = 10; // con menos hojas que estas, el porcentaje todavía no dice nada
  const VISIBLES = 10;
  let orden = $state('jugadas');
  let todas = $state(false);

  const num = (n) => n.toLocaleString(pantalla.idioma === 'en' ? 'en' : 'es-AR');
  const pct = (a, b) => Math.round((100 * a) / b);
  const acierto = (c) => c.aciertos / c.hojas;
  const pocas = (c) => c.hojas < POCAS;

  const ordenadas = $derived(
    orden === 'jugadas'
      ? categorias // ya vienen así del servidor
      : categorias.toSorted(
          (a, b) => pocas(a) - pocas(b) || (orden === 'faciles' ? acierto(b) - acierto(a) : acierto(a) - acierto(b)) || b.hojas - a.hojas,
        ),
  );
  const visibles = $derived(todas ? ordenadas : ordenadas.slice(0, VISIBLES));
</script>

<h3>{t('categorias')}</h3>
{#if categorias.length}
  <div class="ordenes" role="group" aria-label={t('ordenar')}>
    {#each ORDENES as o (o)}
      <button class:activo={orden === o} aria-pressed={orden === o} onclick={() => (orden = o)}>{t(`orden_${o}`)}</button>
    {/each}
  </div>
  <table>
    <thead>
      <tr>
        <th scope="col">{t('col_categoria')}</th>
        <th scope="col" class="n">{t('col_partidas')}</th>
        <th scope="col" class="n">{t('col_rondas')}</th>
        <th scope="col" class="n">{t('col_aciertos')}</th>
        <th scope="col" class="n">{t('col_vacias')}</th>
      </tr>
    </thead>
    <tbody>
      {#each visibles as c (c.categoria.id)}
        <tr class:pocas={pocas(c)}>
          <th scope="row">
            {nombreCategoria(c.categoria)}
            {#if c.categoria.id.startsWith('propia:')}<small>{t('inventada')}</small>{/if}
          </th>
          <td class="n">{num(c.partidas)}</td>
          <td class="n">{num(c.rondas)}</td>
          <td class="n">
            {pct(c.aciertos, c.hojas)}%{#if pocas(c)}<span title={t('pocos_datos')}>*</span>{/if}
            <span class="riel" aria-hidden="true"><span style:width="{pct(c.aciertos, c.hojas)}%"></span></span>
          </td>
          <td class="n">{pct(c.vacias, c.hojas)}%</td>
        </tr>
      {/each}
    </tbody>
  </table>
  {#if categorias.length > VISIBLES}
    <button class="boton plano" onclick={() => (todas = !todas)}>{todas ? t('ver_menos') : t('ver_todas', { n: categorias.length })}</button>
  {/if}
  <p class="nota">
    {t('aciertos_ayuda')}
    {#if categorias.some(pocas)}* {t('pocos_datos')}{/if}
  </p>
{:else}
  <p class="nota">{t('sin_categorias')}</p>
{/if}

<style>
  h3 {
    margin: 22px 0 6px;
    font-size: 1.2rem;
  }
  .ordenes {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-bottom: 6px;
  }
  .ordenes button {
    min-height: 40px;
    padding: 0 14px;
    border: 2px solid transparent;
    border-radius: 4px;
    background: var(--papel);
    color: var(--tinta);
    font-weight: 700;
  }
  .ordenes button.activo {
    border-color: var(--tinta);
  }
  table {
    width: 100%;
    border-collapse: collapse;
  }
  th,
  td {
    padding: 5px 8px 5px 0;
    border-bottom: 1px solid var(--papel-sombra);
    text-align: left;
    vertical-align: baseline;
  }
  thead th {
    font-size: 0.85rem;
    color: #5b5440;
  }
  tbody th {
    font-family: var(--f-mano);
    font-size: 1.1rem;
    line-height: 1.2;
    color: var(--tinta);
    overflow-wrap: anywhere;
  }
  .n {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .riel {
    display: block;
    height: 5px;
    min-width: 48px;
    margin-top: 2px;
    background: var(--papel-sombra);
    border-radius: 3px;
  }
  .riel span {
    display: block;
    height: 100%;
    background: var(--verde);
    border-radius: 3px;
  }
  .pocas td {
    color: #6b6450;
  }
  .pocas .riel span {
    opacity: 0.45;
  }
  small {
    font-family: var(--f-ui);
    font-weight: 400;
    font-size: 0.8rem;
    color: #5b5440;
  }
  .nota {
    margin-top: 8px;
  }
  @media (max-width: 560px) {
    th,
    td {
      padding-right: 6px;
    }
    thead th {
      font-size: 0.75rem;
    }
  }
</style>
