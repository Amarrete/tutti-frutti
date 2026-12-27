"""Las palabras guardadas, para que el administrador las revise y saque las que no quiere.

Junta la memoria (qué vale en cada categoría) con el registro (qué puso cada uno, también en categorías
inventadas y lo que no valió). Hay dos maneras de sacar una palabra:

- olvidar: se borra de las dos. Si alguien la vuelve a jugar, se juzga de nuevo.
- bloquear: además, no vale nunca más (salvo en Insulto, donde queda guardada).
"""

from __future__ import annotations

from typing import Any

from .categorias import publica
from .memoria import Memoria
from .registro import Registro
from .textos import normalizar

FILTROS = ("todas", "validas", "invalidas")
MAX_PALABRAS = 100


def listar(memoria: Memoria, registro: Registro | None, buscar: str = "", filtro: str = "todas") -> dict[str, Any]:
    """Una entrada por palabra, con sus categorías; primero las más usadas."""
    buscada = normalizar(buscar)
    usos: dict[tuple[str, str], dict[str, Any]] = {}
    for p in memoria.todas():
        uso = usos.setdefault((p["clave"], p["categoria"]), {**p, "nombre": None, "veces": 0, "valida": False})
        uso["veces"] += p["veces"]  # una fila por idioma
        uso["valida"] = uso["valida"] or bool(p["valida"])
    for p in registro.palabras() if registro else []:
        # lo que está en las dos ya se contó: la memoria cuenta desde antes
        usos.setdefault((p["clave"], p["categoria"]), {**p, "valida": bool(p["valida"])})

    palabras: dict[str, dict[str, Any]] = {}
    for (clave, categoria), uso in usos.items():
        if buscada not in clave:
            continue
        palabra = palabras.setdefault(clave, {"clave": clave, "texto": uso["texto"], "veces": 0, "usos": []})
        palabra["veces"] += uso["veces"]
        palabra["usos"].append({"categoria": publica(categoria, uso["nombre"]), "valida": uso["valida"]})
    elegidas = [
        p
        for p in palabras.values()
        if filtro == "todas" or any(u["valida"] == (filtro == "validas") for u in p["usos"])
    ]
    elegidas.sort(key=lambda p: (-p["veces"], p["clave"]))
    return {"palabras": elegidas[:MAX_PALABRAS], "total": len(elegidas), "bloqueadas": memoria.bloqueadas()}


def olvidar(memoria: Memoria, registro: Registro | None, textos: list[str]) -> None:
    memoria.olvidar(textos)
    if registro:
        registro.borrar_palabras(textos)


def bloquear(memoria: Memoria, registro: Registro | None, textos: list[str]) -> None:
    memoria.bloquear(textos)
    if registro:
        registro.borrar_palabras(textos, menos_insultos=True)
