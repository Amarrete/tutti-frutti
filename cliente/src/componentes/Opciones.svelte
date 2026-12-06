<script>
  // Grupo de opciones como casilleros de una hoja de inscripción: se marca una.
  let { leyenda, nombre, valor = $bindable(), opciones } = $props();
</script>

<fieldset class="opciones">
  <legend>{leyenda}</legend>
  <div class="lista">
    {#each opciones as o (o.valor)}
      <label class="opcion" class:apagada={o.deshabilitada}>
        <input type="radio" name={nombre} value={o.valor} bind:group={valor} disabled={o.deshabilitada} />
        <span class="casilla" aria-hidden="true"></span>
        <span class="texto">
          <strong>{o.texto}</strong>
          {#if o.ayuda}<small>{o.ayuda}</small>{/if}
        </span>
      </label>
    {/each}
  </div>
</fieldset>

<style>
  .opciones {
    margin: 0;
    padding: 0;
    border: 0;
  }
  legend {
    font-weight: 700;
    margin-bottom: 4px;
  }
  .lista {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 18px;
  }
  .opcion {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 40px;
    cursor: pointer;
  }
  .opcion.apagada {
    opacity: 0.45;
    cursor: default;
  }
  input {
    position: absolute;
    opacity: 0;
  }
  .casilla {
    flex: none;
    width: 22px;
    height: 22px;
    border: 2px solid var(--tinta);
    border-radius: 3px 5px 4px 3px;
    position: relative;
  }
  input:checked + .casilla::after {
    content: '✗';
    position: absolute;
    inset: -9px 0 0 1px;
    font-family: var(--f-mano);
    font-size: 1.7rem;
    line-height: 1;
    color: var(--tinta);
  }
  input:focus-visible + .casilla {
    outline: 3px solid var(--amarillo);
    outline-offset: 2px;
  }
  .texto {
    display: grid;
    line-height: 1.15;
  }
  strong {
    font-family: var(--f-mano);
    font-size: 1.15rem;
    color: var(--tinta);
  }
  small {
    color: #6b6450;
  }
</style>
