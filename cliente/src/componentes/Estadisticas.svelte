<script>
  // Cuánto se juega, quiénes y con qué reglas. Los días son los del reloj de quien mira.
  import { api } from '../lib/api.js';
  import { pantalla, t } from '../lib/idioma.svelte.js';
  import CategoriasJugadas from './CategoriasJugadas.svelte';

  const PERIODOS = ['dia', 'semana', 'mes'];
  const REGLAS = {
    validacion: { titulo: 'validacion', valores: { democracia: 'democracia', ollama: 'ollama', diccionario: 'diccionario' } },
    respuestas: { titulo: 'respuestas', valores: { clasico: 'clasico', moderno: 'moderno' } },
    basta: { titulo: 'regla_basta', valores: { clasico: 'clasico', moderno: 'moderno' } },
    modo_categorias: { titulo: 'categorias', valores: { lista: 'regla_lista', draft: 'regla_draft' } },
    idioma_palabras: { titulo: 'idioma_palabras', valores: { es: 'solo_es', en: 'solo_en', ambos: 'ambos' } },
  };
  const ALTO = 160;
  const ABAJO = 24;
  const IZQ = 30;

  let periodo = $state('semana');
  let d = $state(null);
  let error = $state(null);
  let sel = $state(null); // barra señalada
  let ancho = $state(600);

  $effect(() => {
    const p = periodo;
    api
      .estadisticas(p, Intl.DateTimeFormat().resolvedOptions().timeZone, -new Date().getTimezoneOffset())
      .then((r) => {
        if (p !== periodo) return; // ya se eligió otro
        d = { ...r, periodo: p };
        sel = null;
        error = null;
      })
      .catch((e) => (error = e.message));
  });

  const local = $derived(pantalla.idioma === 'en' ? 'en' : 'es-AR');
  const num = (n) => (n ?? 0).toLocaleString(local);
  const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0);

  function etiqueta(iso, larga = false) {
    const f = new Date(`${iso}T00:00`);
    if (d.periodo === 'mes') return f.toLocaleDateString(local, larga ? { month: 'long', year: 'numeric' } : { month: 'short' });
    const dia = f.toLocaleDateString(local, { day: 'numeric', month: 'short' });
    return larga && d.periodo === 'semana' ? t('semana_del', { dia }) : dia;
  }

  const serie = $derived(d?.serie ?? []);
  const maximo = $derived(Math.max(1, ...serie.map((b) => b.partidas)));
  const escalon = $derived([1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find((p) => maximo / p <= 4) ?? Math.ceil(maximo / 4));
  const techo = $derived(Math.ceil(maximo / escalon) * escalon);
  const lineas = $derived(Array.from({ length: techo / escalon }, (_, i) => (i + 1) * escalon));
  const paso = $derived(Math.max(ancho - IZQ, 100) / Math.max(serie.length, 1));
  const barra = $derived(Math.min(24, Math.max(2, paso - 2)));
  const cada = $derived(Math.max(1, Math.ceil(52 / paso))); // una etiqueta cada tantas barras, para que no se pisen
  const y = (v) => ALTO - (v / techo) * (ALTO - 8);

  /** Barra apoyada en la base, con las puntas de arriba redondeadas. */
  function forma(i, v) {
    const x = IZQ + i * paso + (paso - barra) / 2;
    const r = Math.min(4, barra / 2, ALTO - y(v));
    return `M${x},${ALTO}V${y(v) + r}q0,${-r} ${r},${-r}h${barra - 2 * r}q${r},0 ${r},${r}V${ALTO}Z`;
  }
</script>

<section class="papel">
  <h2>{t('estadisticas')}</h2>
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  {#if d}
    <dl class="contador">
      {#each ['hoy', 'semana', 'semana_pasada', 'mes', 'mes_pasado', 'total'] as c (c)}
        <div>
          <dt>{t(`cuenta_${c}`)}</dt>
          <dd>{num(d.contador[c])}</dd>
        </div>
      {/each}
    </dl>

    <div class="periodos" role="group" aria-label={t('agrupar')}>
      {#each PERIODOS as p (p)}
        <button class:activo={periodo === p} aria-pressed={periodo === p} onclick={() => (periodo = p)}>{t(`por_${p}`)}</button>
      {/each}
    </div>

    <p class="lectura" aria-live="polite">
      {#if sel !== null && serie[sel]}
        {etiqueta(serie[sel].desde, true)}: <strong>{t('n_partidas', { n: num(serie[sel].partidas) })}</strong>
      {:else}
        {t(`ventana_${d.periodo}`)}: <strong>{t('n_partidas', { n: num(d.resumen.partidas) })}</strong>
      {/if}
    </p>
    <div class="grafico" bind:clientWidth={ancho}>
      <svg width={ancho} height={ALTO + ABAJO} role="img" aria-label={t(`ventana_${d.periodo}`)} onpointerleave={() => (sel = null)}>
        {#each lineas as v (v)}
          <line class="guia" x1={IZQ} x2={ancho} y1={y(v)} y2={y(v)} />
          <text x={IZQ - 6} y={y(v) + 4} text-anchor="end">{v}</text>
        {/each}
        {#each serie as b, i (b.desde)}
          {#if b.partidas}<path class="barra" class:elegida={sel === i} d={forma(i, b.partidas)} />{/if}
          {#if (serie.length - 1 - i) % cada === 0}
            <text x={Math.min(IZQ + (i + 0.5) * paso, ancho - 20)} y={ALTO + 17} text-anchor="middle">{etiqueta(b.desde)}</text>
          {/if}
          <rect class="zona" x={IZQ + i * paso} y="0" width={paso} height={ALTO + ABAJO} role="presentation"
            onpointerenter={() => (sel = i)} onpointerdown={() => (sel = i)} />
        {/each}
        <line class="base" x1={IZQ} x2={ancho} y1={ALTO} y2={ALTO} />
      </svg>
    </div>
    <details>
      <summary>{t('ver_tabla')}</summary>
      <table>
        <tbody>
          {#each serie.toReversed() as b (b.desde)}
            <tr><th scope="row">{etiqueta(b.desde, true)}</th><td>{num(b.partidas)}</td></tr>
          {/each}
        </tbody>
      </table>
    </details>

    {#if d.resumen.partidas}
      <p>
        {t('resumen', {
          personas: num(d.resumen.personas),
          rondas: num(d.resumen.rondas),
          horas: num(d.resumen.horas),
          minutos: num(d.resumen.minutos),
        })}
        {#if d.resumen.cortadas}{t('resumen_cortadas', { n: num(d.resumen.cortadas) })}{/if}
      </p>
      <div class="dos">
        <div>
          <h3>{t('quienes')}</h3>
          <ul>
            {#each d.jugadores as j (j.email ?? j.nombre)}
              <li>
                <span class="fila"><strong class="apodo">{j.nombre}</strong> <span>{t('n_partidas', { n: num(j.partidas) })}</span></span>
                <small>{j.email ?? t('sin_mail')}</small>
                <small>{t('gano_pct', { n: pct(j.ganadas, j.partidas) })}</small>
              </li>
            {/each}
          </ul>
        </div>
        <div>
          <h3>{t('reglas')}</h3>
          <dl class="reglas">
            {#each Object.entries(REGLAS) as [regla, { titulo, valores }] (regla)}
              <dt>{t(titulo)}</dt>
              <dd>
                {Object.entries(d.reglas[regla] ?? {})
                  .map(([v, n]) => `${t(valores[v] ?? v)} ${pct(n, d.resumen.partidas)}%`)
                  .join(', ')}
              </dd>
            {/each}
          </dl>
        </div>
      </div>
    {:else}
      <p class="nota">{t('sin_partidas')}</p>
    {/if}
    <CategoriasJugadas categorias={d.categorias} />
  {/if}
</section>

<style>
  h2 {
    margin: 0 0 8px;
    font-size: 1.5rem;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 1.2rem;
  }
  p {
    margin: 0 0 10px;
  }
  .contador {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
    gap: 10px 16px;
    margin: 0 0 18px;
  }
  .contador div {
    display: flex;
    flex-direction: column;
  }
  .contador dd {
    margin: 0;
    font-family: var(--f-mano);
    font-weight: 700;
    font-size: 2.1rem;
    line-height: 1.1;
    color: var(--tinta);
  }
  .periodos {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-bottom: 10px;
  }
  .periodos button {
    min-height: 40px;
    padding: 0 14px;
    border: 2px solid transparent;
    border-radius: 4px;
    background: var(--papel);
    color: var(--tinta);
    font-weight: 700;
  }
  .periodos button.activo {
    border-color: var(--tinta);
  }
  .grafico {
    width: 100%;
    overflow: hidden;
    background: var(--papel);
    margin-bottom: 8px;
  }
  svg {
    display: block;
  }
  .guia {
    stroke: rgb(0 0 0 / 0.1);
  }
  .base {
    stroke: var(--tinta-suave);
  }
  text {
    font-size: 12px;
    fill: #5b5440;
  }
  .barra {
    fill: var(--tinta);
  }
  .barra.elegida {
    fill: var(--rojo);
  }
  .zona {
    fill: transparent;
  }
  details {
    margin-bottom: 14px;
    background: var(--papel);
  }
  table {
    margin-top: 6px;
    border-collapse: collapse;
  }
  th {
    padding: 2px 24px 2px 0;
    font-weight: 400;
    text-align: left;
  }
  td {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .dos {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr));
    gap: 18px 32px;
    margin-top: 16px;
  }
  ul {
    display: grid;
    gap: 8px;
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li {
    display: grid;
  }
  .fila {
    display: flex;
    justify-content: space-between;
    gap: 12px;
  }
  .apodo {
    font-family: var(--f-mano);
    font-size: 1.1rem;
    color: var(--tinta);
    overflow-wrap: anywhere;
  }
  small {
    color: #5b5440;
    overflow-wrap: anywhere;
  }
  .reglas {
    margin: 0;
  }
  .reglas dt {
    font-weight: 700;
  }
  .reglas dd {
    margin: 0 0 8px;
  }
  .nota {
    color: #5b5440;
  }
</style>
