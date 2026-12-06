<script>
  // Puntos de la ronda, corregidos como lo haría un profesor: en rojo, en el margen.
  import { onMount } from 'svelte';
  import { guardarRonda } from '../lib/hojas.js';
  import { nombreCategoria, t } from '../lib/idioma.svelte.js';
  import { enviar } from '../lib/juego.svelte.js';

  let { e, yo, codigo } = $props();

  const filas = $derived(
    e.jugadores
      .filter((j) => e.hojas[j.id])
      .map((j) => ({ jugador: j, hoja: e.hojas[j.id] }))
      .sort((a, b) => b.hoja.total - a.hoja.total),
  );
  const ultima = $derived(e.ronda >= e.rondas);

  onMount(() => {
    const mia = e.hojas[e.yo];
    if (mia) guardarRonda(codigo, { ronda: e.ronda, letra: e.letra, detalle: mia.detalle, total: mia.total });
  });
</script>

<section class="papel carpeta resultados">
  <h2>{t('resultados')} <span class="letra">{e.letra}</span></h2>
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th></th>
          {#each e.categorias as c (c.id)}<th>{nombreCategoria(c)}</th>{/each}
          <th class="num">{t('total')}</th>
        </tr>
      </thead>
      <tbody>
        {#each filas as { jugador, hoja } (jugador.id)}
          <tr class:yo={jugador.id === e.yo}>
            <th class="nombre">{jugador.nombre}</th>
            {#each e.categorias as c (c.id)}
              <td>
                {#each hoja.detalle[c.id] ?? [] as r, i (i)}
                  <span class="resp" class:mal={!r.valida}>{r.texto}</span><sup class="puntos" class:repetida={r.repetida}
                    >{r.puntos}</sup
                  >
                {:else}
                  <span class="vacia">—</span>
                {/each}
              </td>
            {/each}
            <td class="num">
              <span class="total">{hoja.total}</span>
              {#if hoja.penalizacion}<small class="penal">{t('penalizacion_basta', { n: hoja.penalizacion })}</small>{/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>

  <div class="pie">
    {#if yo?.es_gm}
      <button class="boton lleno" onclick={() => enviar('siguiente')}>{ultima ? t('ver_final') : t('siguiente_ronda')}</button>
    {:else}
      <p class="a-mano">{t('esperando_siguiente')}</p>
    {/if}
  </div>
</section>

<style>
  .resultados {
    display: grid;
    gap: 12px;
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
  .scroll {
    overflow-x: auto;
  }
  table {
    border-collapse: collapse;
    min-width: max-content;
    width: 100%;
  }
  th,
  td {
    padding: 2px 10px;
    text-align: left;
    vertical-align: top;
    font-family: var(--f-mano);
    color: var(--tinta);
    line-height: var(--alto-renglon);
    border-right: 1px solid rgb(39 64 122 / 0.2);
  }
  thead th {
    font-size: 1.05rem;
  }
  .nombre {
    font-size: 1.15rem;
  }
  tr.yo .nombre {
    text-decoration: underline wavy var(--margen);
  }
  td {
    font-size: 1.2rem;
  }
  .resp.mal {
    text-decoration: line-through;
    text-decoration-color: var(--rojo);
    text-decoration-thickness: 2px;
    color: var(--tinta-suave);
  }
  .puntos {
    margin: 0 8px 0 2px;
    font-weight: 700;
    color: var(--rojo);
  }
  .vacia {
    color: var(--tinta-suave);
  }
  .num {
    text-align: right;
    border-right: 0;
  }
  .total {
    display: inline-block;
    min-width: 2.2em;
    padding: 0 4px;
    border: 2px solid var(--rojo);
    border-radius: 50%;
    text-align: center;
    font-weight: 700;
    color: var(--rojo);
    line-height: 1.6;
  }
  .penal {
    display: block;
    line-height: 1.2;
    color: var(--rojo);
    font-size: 0.85rem;
  }
  .pie {
    display: flex;
    justify-content: flex-end;
  }
  .pie p {
    margin: 0;
    font-size: 1.2rem;
  }
</style>
