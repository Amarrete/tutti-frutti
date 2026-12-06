"""Baja los diccionarios Hunspell de LibreOffice (español de Argentina e inglés de EE. UU.).

    python herramientas/bajar_diccionarios.py

Quedan en diccionarios/ (no se suben a git). Son libres: ver la licencia de cada uno en
https://github.com/LibreOffice/dictionaries
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/LibreOffice/dictionaries/master"
ARCHIVOS = ["es/es_AR.dic", "es/es_AR.aff", "en/en_US.dic", "en/en_US.aff"]
DESTINO = Path(__file__).resolve().parents[1] / "diccionarios"


def main() -> int:
    DESTINO.mkdir(exist_ok=True)
    for archivo in ARCHIVOS:
        destino = DESTINO / Path(archivo).name
        print(f"Bajando {archivo}...")
        urllib.request.urlretrieve(f"{BASE}/{archivo}", destino)
    print(f"Listo: {DESTINO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
