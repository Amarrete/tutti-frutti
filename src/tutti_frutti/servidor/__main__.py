"""python -m tutti_frutti.servidor [--puerto 8000] [--ollama URL] [--ollama-modelo M] [--memoria F] [--partidas F]"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import uvicorn

from ..memoria import Memoria
from ..registro import Registro
from ..validacion.diccionario import Diccionarios
from ..validacion.ollama import DEFECTO, JuezOllama
from .acceso import AccesoCloudflare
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
    parser.add_argument(
        "--partidas",
        type=Path,
        help="registro de partidas, para las estadísticas; por defecto, partidas.sqlite al lado de la memoria",
    )
    # la página de administración (ver docs/publicar.md)
    parser.add_argument("--cf-equipo", default=os.environ.get("TUTTI_CF_EQUIPO"), help="equipo de Cloudflare Access")
    parser.add_argument("--cf-aud", default=os.environ.get("TUTTI_CF_AUD"), help="AUD de la aplicación de Access")
    parser.add_argument(
        "--admins", default=os.environ.get("TUTTI_ADMINS", ""), help="mails de los administradores, separados por coma"
    )
    args = parser.parse_args()
    if bool(args.cf_equipo) != bool(args.cf_aud):
        parser.error("--cf-equipo y --cf-aud van juntos")

    juez = None if args.ollama == "no" else JuezOllama(args.ollama, args.ollama_modelo)
    memoria = None if str(args.memoria) == "no" else Memoria(args.memoria)
    if args.partidas is None:
        args.partidas = (RAIZ / "datos" if memoria is None else args.memoria.parent) / "partidas.sqlite"
    app = crear_app(
        juez,
        Diccionarios(args.diccionarios),
        memoria=memoria,
        registro=Registro(args.partidas),
        acceso=AccesoCloudflare(args.cf_equipo, args.cf_aud) if args.cf_equipo else None,
        admins=args.admins.split(","),
        datos=args.partidas.parent,
    )
    # timeout_graceful_shutdown: que un WebSocket colgado no demore el reinicio
    servidor = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.puerto, timeout_graceful_shutdown=10))
    if os.environ.get("INVOCATION_ID"):  # lo pone systemd, que es quien vuelve a levantar el servidor
        app.state.reinicio.apagar = lambda: setattr(servidor, "should_exit", True)
    try:
        servidor.run()
    except KeyboardInterrupt:
        pass
    if not servidor.started:
        sys.exit(1)
    sys.exit(app.state.reinicio.codigo_salida)


if __name__ == "__main__":
    main()
