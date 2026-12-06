"""Compara modelos de Ollama como jueces del Tutti Frutti.

Le pasa a cada modelo las mismas respuestas (válidas, con faltas, de otra categoría, sin tilde,
en inglés) y muestra cuántas acertó y cuánto tardó por categoría. Primero carga cada modelo en la
GPU (eso puede tardar minutos y no se cuenta).

Por defecto juzga como el servidor: si la palabra está en el diccionario, el modelo solo decide la
categoría; si no está (o es un nombre propio), el modelo juzga todo. Con --sin-diccionario, todo el modelo.

    python herramientas/probar_ollama.py --ollama http://192.168.1.94:11434
    python herramientas/probar_ollama.py --ollama http://192.168.1.94:11434 --modelos gemma2:9b,qwen3:8b --crudo

Sin --modelos prueba todos los instalados menos los de código y los de embeddings.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from tutti_frutti.validacion.diccionario import Diccionarios  # noqa: E402
from tutti_frutti.validacion.ollama import NO_SIRVEN, JuezOllama  # noqa: E402

# (categoría, letra, idioma de las palabras, ¿nombres propios?, [(palabra, ¿válida?)])
CASOS = [
    (
        "Fruta o verdura",
        "B",
        "es",
        False,
        [
            ("Banana", True),
            ("Vanana", False),
            ("Batata", True),
            ("Bife", False),
            ("brocoli", True),
            ("Berenjena", True),
        ],
    ),
    (
        "Animal",
        "P",
        "es",
        False,
        [
            ("Pingüino", True),
            ("pinguino", True),
            ("Pez espada", True),
            ("Pera", False),
            ("Pantera", True),
            ("Perrro", False),
        ],
    ),
    (
        "País",
        "P",
        "es",
        True,
        [("Perú", True), ("Peru", True), ("Paraguay", True), ("Paris", False), ("Portugal", True)],
    ),
    (
        "Color",
        "A",
        "es",
        False,
        [("Amarillo", True), ("Azul", True), ("Árbol", False), ("Anaranjado", True), ("Amarrillo", False)],
    ),
    ("Cosa", "M", "es", False, [("Mesa", True), ("Martillo", True), ("Mezsa", False), ("Mochila", True)]),
    ("Marca", "C", "es", True, [("Coca-Cola", True), ("Chevrolet", True), ("Casa", False), ("Canon", True)]),
    ("Nombre", "G", "es", True, [("Gabriela", True), ("Gustavo", True), ("Gato", False), ("Gaby", True)]),
    ("Animal", "C", "ambos", False, [("Cat", True), ("Caballo", True), ("Cow", True), ("Chair", False)]),
    ("Fruit or vegetable", "A", "en", False, [("Apple", True), ("Apricot", True), ("Aple", False), ("Anchovy", False)]),
]


async def juzgar(juez, diccionarios, categoria, letra, idioma, propia, palabras):
    """Igual que el servidor: lo que está en el diccionario, solo la categoría; lo demás, el modelo completo."""
    if diccionarios is None or propia:
        return await juez.juzgar(categoria, letra, idioma, palabras)
    en_diccionario = [bool(diccionarios.existe(p, idioma)) for p in palabras]
    conocidas = [p for p, ok in zip(palabras, en_diccionario, strict=True) if ok]
    desconocidas = [p for p, ok in zip(palabras, en_diccionario, strict=True) if not ok]
    juicio = dict(zip(conocidas, await juez.juzgar(categoria, letra, idioma, conocidas, True), strict=True))
    juicio |= dict(zip(desconocidas, await juez.juzgar(categoria, letra, idioma, desconocidas), strict=True))
    return [juicio.get(p) for p in palabras]


async def probar(juez, diccionarios, crudo: bool) -> tuple[int, int, int, float]:
    aciertos = total = sin_respuesta = 0
    inicio = time.perf_counter()
    for categoria, letra, idioma, propia, casos in CASOS:
        palabras = [p for p, _ in casos]
        t = time.perf_counter()
        juez.ultimo_contenido = None
        veredictos = await juzgar(juez, diccionarios, categoria, letra, idioma, propia, palabras)
        errores = []
        for (palabra, esperado), veredicto in zip(casos, veredictos, strict=True):
            total += 1
            if veredicto is None:
                sin_respuesta += 1
                errores.append(f"{palabra}=?")
            elif veredicto == esperado:
                aciertos += 1
            else:
                errores.append(f"{palabra}={'sí' if veredicto else 'no'}")
        print(f"  {categoria:<20} {letra}  {time.perf_counter() - t:5.1f} s  {', '.join(errores) or 'todo bien'}")
        if crudo and juez.ultimo_contenido:
            print(f"      {juez.ultimo_contenido.strip()}")
    return aciertos, total, sin_respuesta, time.perf_counter() - inicio


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ollama", default="http://localhost:11434")
    parser.add_argument("--modelos", help="separados por coma; por defecto, todos los instalados")
    parser.add_argument("--timeout", type=float, default=30, help="segundos por consulta, con el modelo ya cargado")
    parser.add_argument("--sin-diccionario", action="store_true", help="que el modelo juzgue también la ortografía")
    parser.add_argument("--crudo", action="store_true", help="mostrar lo que contestó el modelo")
    args = parser.parse_args()

    diccionarios = None if args.sin_diccionario else Diccionarios(RAIZ / "diccionarios")
    if diccionarios and not diccionarios.disponible("ambos"):
        print("Faltan los diccionarios: python herramientas/bajar_diccionarios.py (o usá --sin-diccionario)")
        return 1
    juez = JuezOllama(args.ollama, timeout=args.timeout)
    modelos = (
        args.modelos.split(",")
        if args.modelos
        else [m for m in await juez.modelos() if not any(x in m for x in NO_SIRVEN)]
    )
    if not modelos:
        print(f"No encontré modelos en {args.ollama}")
        return 1
    resumen = []
    for modelo in modelos:
        juez.modelo = modelo
        print(f"\n{modelo}")
        carga = await juez.precalentar(timeout=600)
        if carga is None:
            print("  no se pudo cargar")
            continue
        print(f"  cargado en {carga:.0f} s")
        aciertos, total, sin_respuesta, segundos = await probar(juez, diccionarios, args.crudo)
        resumen.append((aciertos / total, -segundos, modelo, aciertos, total, sin_respuesta, segundos, carga))
    print("\nResumen (mejor primero)")
    for _, _, modelo, aciertos, total, sin_respuesta, segundos, carga in sorted(resumen, reverse=True):
        print(
            f"  {modelo:<28} {aciertos}/{total} aciertos, {sin_respuesta} sin respuesta, "
            f"{segundos:.0f} s jugando, {carga:.0f} s de carga"
        )
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
