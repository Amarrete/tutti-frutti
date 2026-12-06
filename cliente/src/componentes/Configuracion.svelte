<script>
  // Las reglas que elige el game master al crear la sala (ver config.py).
  import { onMount } from 'svelte';
  import { api } from '../lib/api.js';
  import { nombreCategoria, t } from '../lib/idioma.svelte.js';
  import Opciones from './Opciones.svelte';

  let { config = $bindable() } = $props();

  let banco = $state([]);
  let minimo = $state(5);
  let maximo = $state(12);
  let disponible = $state({ ollama: false, diccionario: {} });
  let nuevaPropia = $state('');

  const c = $state({
    idioma_palabras: 'es',
    respuestas: 'clasico',
    basta: 'clasico',
    penalizacion_basta: 5,
    cuenta_regresiva: 3,
    validacion: 'democracia',
    modo_categorias: 'lista',
    categorias: [],
    categorias_propias: [],
    minimo_categorias: 8,
    exceso_draft: 'rapidos',
    vueltas: 3,
    segundos_por_vuelta: 30,
    rondas: 5,
    letras_dificiles: false,
    gm_juega: true,
  });

  onMount(async () => {
    const [cats, estado] = await Promise.all([api.categorias(), api.estado()]);
    banco = cats.banco;
    minimo = cats.minimo;
    maximo = cats.maximo;
    c.categorias = [...cats.clasicas];
    disponible = { ollama: estado.ollama.disponible, diccionario: estado.diccionario, modelo: estado.ollama.modelo };
  });

  const total = $derived(c.categorias.length + c.categorias_propias.length);
  const valida = $derived(banco.length > 0 && (c.modo_categorias === 'draft' || (total >= minimo && total <= maximo)));
  const dificiles = $derived({ es: 'Ñ Q W X Y Z', en: 'Q X Z', ambos: 'Q X Z' }[c.idioma_palabras]);

  $effect(() => {
    config = valida ? $state.snapshot(c) : null;
  });

  function alternar(id) {
    const i = c.categorias.indexOf(id);
    if (i >= 0) c.categorias.splice(i, 1);
    else if (total < maximo) c.categorias.push(id);
  }

  function agregarPropia() {
    const nombre = nuevaPropia.trim();
    if (nombre && !c.categorias_propias.includes(nombre) && total < maximo) c.categorias_propias.push(nombre);
    nuevaPropia = '';
  }
</script>

<div class="config">
  <Opciones
    leyenda={t('idioma_palabras')}
    nombre="idioma_palabras"
    bind:valor={c.idioma_palabras}
    opciones={[
      { valor: 'es', texto: t('solo_es') },
      { valor: 'en', texto: t('solo_en') },
      { valor: 'ambos', texto: t('ambos') },
    ]}
  />

  <Opciones
    leyenda={t('respuestas')}
    nombre="respuestas"
    bind:valor={c.respuestas}
    opciones={[
      { valor: 'clasico', texto: t('clasico'), ayuda: t('respuestas_clasico') },
      { valor: 'moderno', texto: t('moderno'), ayuda: t('respuestas_moderno') },
    ]}
  />

  <Opciones
    leyenda={t('regla_basta')}
    nombre="basta"
    bind:valor={c.basta}
    opciones={[
      { valor: 'clasico', texto: t('clasico'), ayuda: t('basta_clasico') },
      { valor: 'moderno', texto: t('moderno'), ayuda: t('basta_moderno') },
    ]}
  />
  {#if c.basta === 'moderno'}
    <label class="campo corto">
      <span>{t('penalizacion')}</span>
      <input type="number" min="0" max="20" bind:value={c.penalizacion_basta} />
    </label>
  {/if}

  <Opciones
    leyenda={t('cuenta_regresiva')}
    nombre="cuenta_regresiva"
    bind:valor={c.cuenta_regresiva}
    opciones={[
      { valor: 0, texto: t('corte_inmediato') },
      { valor: 3, texto: t('segundos', { n: 3 }) },
      { valor: 5, texto: t('segundos', { n: 5 }) },
    ]}
  />

  <Opciones
    leyenda={t('validacion')}
    nombre="validacion"
    bind:valor={c.validacion}
    opciones={[
      { valor: 'democracia', texto: t('democracia'), ayuda: t('democracia_ayuda') },
      {
        valor: 'ollama',
        texto: t('ollama'),
        ayuda: disponible.ollama ? `${t('ollama_ayuda')} (${disponible.modelo})` : t('no_disponible'),
        deshabilitada: !disponible.ollama,
      },
      {
        valor: 'diccionario',
        texto: t('diccionario'),
        ayuda: disponible.diccionario[c.idioma_palabras] ? t('diccionario_ayuda') : t('no_disponible'),
        deshabilitada: !disponible.diccionario[c.idioma_palabras],
      },
    ]}
  />

  <Opciones
    leyenda={t('categorias')}
    nombre="modo_categorias"
    bind:valor={c.modo_categorias}
    opciones={[
      { valor: 'lista', texto: t('modo_lista') },
      { valor: 'draft', texto: t('modo_draft') },
    ]}
  />

  {#if c.modo_categorias === 'lista'}
    <div class="categorias">
      <p class="nota" class:error={total < minimo}>{t('elegidas', { n: total, min: minimo, max: maximo })}</p>
      <div class="chips">
        {#each banco as cat (cat.id)}
          <button
            type="button"
            class="chip"
            class:elegida={c.categorias.includes(cat.id)}
            aria-pressed={c.categorias.includes(cat.id)}
            onclick={() => alternar(cat.id)}>{nombreCategoria(cat)}</button
          >
        {/each}
        {#each c.categorias_propias as propia, i (propia)}
          <button type="button" class="chip elegida propia" onclick={() => c.categorias_propias.splice(i, 1)}
            >{propia} ×</button
          >
        {/each}
      </div>
    </div>
  {:else}
    <label class="campo corto">
      <span>{t('minimo_categorias')}</span>
      <input type="number" min={minimo} max={maximo} bind:value={c.minimo_categorias} />
    </label>
    <Opciones
      leyenda={t('exceso_draft')}
      nombre="exceso_draft"
      bind:valor={c.exceso_draft}
      opciones={[
        { valor: 'rapidos', texto: t('exceso_rapidos') },
        { valor: 'game_master', texto: t('exceso_game_master') },
        { valor: 'inventar', texto: t('exceso_inventar') },
      ]}
    />
    {#if c.categorias_propias.length}
      <div class="chips">
        {#each c.categorias_propias as propia, i (propia)}
          <button type="button" class="chip elegida propia" onclick={() => c.categorias_propias.splice(i, 1)}
            >{propia} ×</button
          >
        {/each}
      </div>
    {/if}
  {/if}

  {#if c.modo_categorias === 'lista' || c.exceso_draft === 'inventar'}
    <div class="inventar">
      <label class="campo">
        <span>{t('agregar_propia')}</span>
        <input
          type="text"
          bind:value={nuevaPropia}
          maxlength="30"
          autocomplete="off"
          spellcheck="false"
          onkeydown={(e) => e.key === 'Enter' && (e.preventDefault(), agregarPropia())}
        />
      </label>
      <button type="button" class="boton" onclick={agregarPropia} disabled={!nuevaPropia.trim()}>{t('agregar')}</button>
    </div>
  {/if}

  <fieldset class="numeros">
    <legend>{t('reloj')}</legend>
    <label class="campo"><span>{t('vueltas')}</span><input type="number" min="1" max="10" bind:value={c.vueltas} /></label>
    <label class="campo"
      ><span>{t('segundos_vuelta')}</span><input type="number" min="10" max="120" step="5" bind:value={c.segundos_por_vuelta} /></label
    >
    <label class="campo"><span>{t('rondas')}</span><input type="number" min="1" max="26" bind:value={c.rondas} /></label>
  </fieldset>

  <label class="tilde"><input type="checkbox" bind:checked={c.letras_dificiles} /> {t('letras_dificiles', { letras: dificiles })}</label>
  <label class="tilde"><input type="checkbox" bind:checked={c.gm_juega} /> {t('gm_juega')}</label>
</div>

<style>
  .config {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .corto input {
    max-width: 7ch;
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .chip {
    min-height: 36px;
    padding: 2px 12px;
    border: 1.5px dashed var(--tinta-suave);
    border-radius: 18px;
    background: transparent;
    font-family: var(--f-mano);
    font-size: 1.05rem;
    color: var(--tinta-suave);
  }
  .chip.elegida {
    border-style: solid;
    border-color: var(--tinta);
    background: rgb(39 64 122 / 0.1);
    color: var(--tinta);
    font-weight: 700;
  }
  .chip.propia {
    border-color: var(--margen);
    color: var(--rojo);
    background: rgb(217 83 79 / 0.08);
  }
  .inventar {
    display: flex;
    align-items: end;
    gap: 10px;
  }
  .inventar .campo {
    flex: 1;
    min-width: 0;
  }
  .numeros {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 20px;
    margin: 0;
    padding: 0;
    border: 0;
  }
  .numeros legend {
    font-weight: 700;
    margin-bottom: 4px;
  }
  .numeros input {
    max-width: 7ch;
  }
  .numeros .campo > span {
    font-weight: 400;
    font-size: 0.9rem;
  }
  .tilde {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 36px;
  }
  .tilde input {
    width: 20px;
    height: 20px;
    accent-color: var(--tinta);
  }
</style>
