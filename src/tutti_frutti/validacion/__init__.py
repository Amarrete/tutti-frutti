"""Validación de respuestas.

Primero el servidor descarta solo lo obvio (`prechequear`): vacías, las que no empiezan con la
letra y las repetidas dentro de la hoja del mismo jugador. El resto lo decide el método elegido:
Democracia (votan los jugadores), Ollama o Diccionario. Lo que Ollama o el diccionario no pueden
decidir (None) pasa a votación, y cualquier jugador puede impugnar un veredicto automático.
"""

from __future__ import annotations

from ..puntaje import Clave
from ..textos import empieza_con, normalizar


def prechequear(respuestas: dict[str, dict[str, list[str]]], letra: str) -> dict[Clave, bool | None]:
    veredictos: dict[Clave, bool | None] = {}
    for jugador, hoja in respuestas.items():
        for categoria, textos in hoja.items():
            vistas: set[str] = set()
            for i, texto in enumerate(textos):
                clave = normalizar(texto)
                if not clave or not empieza_con(texto, letra) or clave in vistas:
                    veredictos[(jugador, categoria, i)] = False
                else:
                    veredictos[(jugador, categoria, i)] = None
                vistas.add(clave)
    return veredictos
