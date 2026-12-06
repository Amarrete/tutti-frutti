"""Normalización de respuestas: tildes opcionales, sin distinguir mayúsculas ni espacios extra."""

from __future__ import annotations

import unicodedata


def sin_tildes(texto: str) -> str:
    """Saca tildes y diéresis pero conserva la Ñ, que es otra letra."""
    salida = []
    for letra in texto:
        if letra in "ñÑ":
            salida.append(letra)
            continue
        descompuesta = unicodedata.normalize("NFD", letra)
        salida.append("".join(c for c in descompuesta if unicodedata.category(c) != "Mn"))
    return "".join(salida)


def limpiar(texto: str) -> str:
    """Lo que escribió el jugador, sin espacios de más (así se muestra y se guarda)."""
    return " ".join(texto.split())


def normalizar(texto: str) -> str:
    """Clave de comparación: "  Perú " y "peru" son la misma respuesta."""
    return sin_tildes(limpiar(texto)).casefold()


def empieza_con(texto: str, letra: str) -> bool:
    clave = normalizar(texto)
    return bool(clave) and clave[0] == normalizar(letra)
