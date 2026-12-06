"""Letras de la rueda según el idioma de las palabras."""

from __future__ import annotations

import random
import string

IDIOMAS_PALABRAS = ("es", "en", "ambos")

ABECEDARIOS = {
    "es": tuple(string.ascii_uppercase[:14]) + ("Ñ",) + tuple(string.ascii_uppercase[14:]),
    "en": tuple(string.ascii_uppercase),
    # en ambos idiomas: las letras comunes; la Ñ solo existe con palabras en español
    "ambos": tuple(string.ascii_uppercase),
}

DIFICILES = {
    "es": frozenset("ÑQWXYZ"),
    "en": frozenset("QXZ"),
    # W e Y son fáciles en inglés, y con "ambos" vale cualquier idioma
    "ambos": frozenset("QXZ"),
}


def letras_de_la_rueda(idioma_palabras: str, incluir_dificiles: bool) -> tuple[str, ...]:
    letras = ABECEDARIOS[idioma_palabras]
    if incluir_dificiles:
        return letras
    return tuple(letra for letra in letras if letra not in DIFICILES[idioma_palabras])


def sortear(disponibles: tuple[str, ...], usadas: list[str], rng: random.Random) -> str:
    """Una letra que no salió en esta partida. Si ya salieron todas, se vuelve a empezar."""
    libres = [letra for letra in disponibles if letra not in usadas]
    return rng.choice(libres or list(disponibles))
