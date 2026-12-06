"""Validación por diccionario con Hunspell local (diccionarios de LibreOffice).

Si la palabra está (con tildes opcionales: "Peru" vale por "Perú"), es válida; para la categoría,
los jugadores pueden impugnar. Si no está, pasa a votación: al diccionario le faltan palabras
("bife", "palta", "brócoli"), así que no alcanza para invalidar. Las categorías de nombres propios
no se buscan y pasan directo a votación.
"""

from __future__ import annotations

import logging
from pathlib import Path

from ..categorias import Categoria

bitacora = logging.getLogger("uvicorn.error")

ARCHIVOS = {"es": ("es_AR", "es_ES"), "en": ("en_US",)}
TILDES = str.maketrans({"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú"})


def variantes(palabra: str) -> list[str]:
    """La palabra como vino, en minúscula, con mayúscula inicial, y con una tilde en cada vocal posible.

    En español una palabra lleva a lo sumo una tilde, así que alcanza con probar de a una.
    """
    base = palabra.lower()
    formas = [palabra, base, base.capitalize()]
    for i, letra in enumerate(base):
        if letra in "aeiou":
            con_tilde = base[:i] + letra.translate(TILDES) + base[i + 1 :]
            formas += [con_tilde, con_tilde.capitalize()]
    if "u" in base:
        formas.append(base.replace("u", "ü"))  # pingüino
    return list(dict.fromkeys(formas))


class Diccionarios:
    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self._cargados: dict[str, object | None] = {}

    def _diccionario(self, idioma: str):
        if idioma not in self._cargados:
            self._cargados[idioma] = None
            for nombre in ARCHIVOS[idioma]:
                if (self.carpeta / f"{nombre}.dic").exists():
                    from spylls.hunspell import Dictionary

                    self._cargados[idioma] = Dictionary.from_files(str(self.carpeta / nombre))
                    break
            else:
                bitacora.warning(
                    "No está el diccionario %s en %s (herramientas/bajar_diccionarios.py)", idioma, self.carpeta
                )
        return self._cargados[idioma]

    def disponible(self, idioma_palabras: str) -> bool:
        idiomas = ("es", "en") if idioma_palabras == "ambos" else (idioma_palabras,)
        return all(self._diccionario(i) is not None for i in idiomas)

    def existe(self, texto: str, idioma_palabras: str) -> bool | None:
        """True o False; None si no hay diccionario para ese idioma."""
        idiomas = ("es", "en") if idioma_palabras == "ambos" else (idioma_palabras,)
        resultado: bool | None = None
        for idioma in idiomas:
            diccionario = self._diccionario(idioma)
            if diccionario is None:
                continue
            palabras = texto.replace("-", " ").split()
            if palabras and all(any(diccionario.lookup(v) for v in variantes(p)) for p in palabras):
                return True
            resultado = False
        return resultado

    def juzgar(self, texto: str, categoria: Categoria, idioma_palabras: str) -> bool | None:
        if categoria.propia or not self.existe(texto, idioma_palabras):
            return None
        return True
