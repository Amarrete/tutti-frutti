"""python -m tutti_frutti.servidor [--puerto 8000] [--ollama URL] [--ollama-modelo M] [--memoria F]"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import uvicorn

from ..memoria import Memoria
from ..validacion.diccionario import Diccionarios
from ..validacion.ollama import DEFECTO, JuezOllama
from .app import RAIZ, crear_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor del Tutti Frutti")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--puerto", type=int, default=8000)
    parser.add_argument(
        "--ollama", default=os.environ.get("TUTTI_OLLAMA", DEFECTO), help="dirección de Ollama, o 'no' para apagarlo"
    )
    parser.add_argument("--ollama-modelo", default=os.environ.get("TUTTI_OLLAMA_MODELO"))
    parser.add_argument("--diccionarios", type=Path, default=RAIZ / "diccionarios")
    parser.add_argument(
        "--memoria",
        type=Path,
        default=RAIZ / "datos" / "memoria.sqlite",
        help="palabras ya juzgadas; 'no' para no usarla",
    )
    args = parser.parse_args()

    juez = None if args.ollama == "no" else JuezOllama(args.ollama, args.ollama_modelo)
    memoria = None if str(args.memoria) == "no" else Memoria(args.memoria)
    app = crear_app(juez, Diccionarios(args.diccionarios), memoria=memoria)
    uvicorn.run(app, host=args.host, port=args.puerto)


if __name__ == "__main__":
    main()
