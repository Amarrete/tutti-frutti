"""Compara modelos de Ollama como jueces del Tutti Frutti.

Le pasa a cada modelo las mismas respuestas (válidas, con faltas, de otra categoría, sin tilde,
en inglés) y muestra cuántas acertó y cuánto tardó por categoría.

    python herramientas/probar_ollama.py --ollama http://192.168.1.94:11434
    python herramientas/probar_ollama.py --ollama http://192.168.1.94:11434 --modelos gemma2:9b,qwen2.5:7b

Sin --modelos prueba todos los instalados menos los de código y los de embeddings.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tutti_frutti.validacion.ollama import NO_SIRVEN, JuezOllama  # noqa: E402

# (categoría, letra, idioma de las palabras, [(palabra, ¿válida?)])
CASOS = [
    (
        "Fruta o verdura",
        "B",
        "es",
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
        [
            ("Pingüino", True),
            ("pinguino", True),
            ("Pez espada", True),
            ("Pera", False),
            ("Pantera", True),
            ("Perrro", False),
        ],
    ),
    ("País", "P", "es", [("Perú", True), ("Peru", True), ("Paraguay", True), ("Paris", False), ("Portugal", True)]),
    (
        "Color",
        "A",
        "es",
        [("Amarillo", True), ("Azul", True), ("Árbol", False), ("Anaranjado", True), ("Amarrillo", False)],
    ),
    ("Cosa", "M", "es", [("Mesa", True), ("Martillo", True), ("Mezsa", False), ("Mochila", True)]),
    ("Marca", "C", "es", [("Coca-Cola", True), ("Chevrolet", True), ("Casa", False), ("Canon", True)]),
    ("Nombre", "G", "es", [("Gabriela", True), ("Gustavo", True), ("Gato", False), ("Gaby", True)]),
    ("Animal", "C", "ambos", [("Cat", True), ("Caballo", True), ("Cow", True), ("Chair", False)]),
    ("Fruit or vegetable", "A", "en", [("Apple", True), ("Apricot", True), ("Aple", False), ("Anchovy", False)]),
]


async def probar(juez: JuezOllama, modelo: str) -> tuple[int, int, int, float]:
    juez.modelo = modelo
    aciertos = total = sin_respuesta = 0
    inicio = time.perf_counter()
    for categoria, letra, idioma, casos in CASOS:
        palabras = [p for p, _ in casos]
        t = time.perf_counter()
        veredictos = await juez.juzgar(categoria, letra, idioma, palabras)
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
    return aciertos, total, sin_respuesta, time.perf_counter() - inicio


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ollama", default="http://localhost:11434")
    parser.add_argument("--modelos", help="separados por coma; por defecto, todos los instalados")
    parser.add_argument("--timeout", type=float, default=120, help="segundos por consulta (la primera carga el modelo)")
    args = parser.parse_args()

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
        print(f"\n{modelo}")
        juez.timeout = args.timeout
        await juez.juzgar("Animal", "A", "es", ["Abeja"])  # precalentar: carga el modelo en la GPU
        aciertos, total, sin_respuesta, segundos = await probar(juez, modelo)
        resumen.append((aciertos / total, -segundos, modelo, aciertos, total, sin_respuesta, segundos))
    print("\nResumen (mejor primero)")
    for _, _, modelo, aciertos, total, sin_respuesta, segundos in sorted(resumen, reverse=True):
        print(f"  {modelo:<28} {aciertos}/{total} aciertos, {sin_respuesta} sin respuesta, {segundos:.0f} s en total")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
