"""API HTTP + WebSocket (FastAPI).

REST: crear sala, unirse, datos para las pantallas de inicio. WebSocket: una conexión por jugador,
por la que llega el estado de la partida y se mandan las jugadas.
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import __version__
from ..categorias import BANCO, CLASICAS, MAXIMO, MINIMO
from ..config import Config, ErrorConfig
from ..memoria import Memoria
from ..partida import ErrorJuego
from ..validacion.diccionario import Diccionarios
from ..validacion.ollama import JuezOllama
from .sala import Salas

RAIZ = Path(__file__).resolve().parents[3]


class Nombre(BaseModel):
    nombre: str = Field(min_length=1, max_length=24)


class SalaPedida(Nombre):
    config: dict[str, Any] = {}


def crear_app(
    juez: JuezOllama | None = None,
    diccionarios: Diccionarios | None = None,
    cliente: Path | None = RAIZ / "cliente" / "dist",
    memoria: Memoria | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def ciclo(_app: FastAPI):
        # cargar el modelo de Ollama al arrancar: la primera carga puede tardar un par de minutos
        tarea = asyncio.create_task(juez.precalentar()) if juez else None
        yield
        if tarea:
            tarea.cancel()

    app = FastAPI(title="Tutti Frutti", version=__version__, lifespan=ciclo)
    salas = Salas(juez, diccionarios, memoria)
    app.state.salas = salas

    @app.get("/api/estado")
    async def estado() -> dict:
        modelo = await juez.elegido() if juez else None
        return {
            "version": __version__,
            "ollama": {"disponible": modelo is not None, "modelo": modelo},
            "diccionario": {i: bool(diccionarios and diccionarios.disponible(i)) for i in ("es", "en", "ambos")},
            "memoria": memoria.cantidad() if memoria else None,
        }

    @app.get("/api/categorias")
    def categorias() -> dict:
        return {"banco": [c.publica() for c in BANCO], "clasicas": list(CLASICAS), "minimo": MINIMO, "maximo": MAXIMO}

    @app.post("/api/salas")
    async def crear_sala(pedido: SalaPedida) -> dict:
        try:
            config = Config.desde(pedido.config)
        except (ErrorConfig, TypeError) as e:
            raise HTTPException(422, str(e)) from e
        sala = salas.crear(config)
        jugador = sala.partida.agregar_jugador(pedido.nombre, es_gm=True)
        return {"codigo": sala.codigo, "jugador": jugador.id, "token": jugador.token}

    @app.get("/api/salas/{codigo}")
    def ver_sala(codigo: str) -> dict:
        sala = salas.buscar(codigo)
        if sala is None:
            raise HTTPException(404, "No existe esa sala")
        p = sala.partida
        return {
            "codigo": sala.codigo,
            "fase": p.fase,
            "abierta": p.fase == "espera",
            "jugadores": [j.nombre for j in p.jugadores.values()],
            "idioma_palabras": p.config.idioma_palabras,
        }

    @app.post("/api/salas/{codigo}/jugadores")
    async def unirse(codigo: str, pedido: Nombre) -> dict:
        sala = salas.buscar(codigo)
        if sala is None:
            raise HTTPException(404, "No existe esa sala")
        try:
            async with sala.lock:
                jugador = sala.partida.agregar_jugador(pedido.nombre)
        except ErrorJuego as e:
            raise HTTPException(409, str(e)) from e
        await sala.difundir()
        return {"codigo": sala.codigo, "jugador": jugador.id, "token": jugador.token}

    @app.websocket("/ws/{codigo}")
    async def conexion(ws: WebSocket, codigo: str, token: str = "") -> None:
        sala = salas.buscar(codigo)
        jugador = sala.partida.por_token(token) if sala and token else None
        await ws.accept()  # cerrar antes de aceptar le llega al navegador como 403, sin el código
        if sala is None or jugador is None:
            await ws.close(code=4404)  # la sala ya no existe (p. ej. se reinició el servidor)
            return
        await sala.conectar(jugador, ws)
        try:
            while True:
                texto = await ws.receive_text()
                try:
                    mensaje = json.loads(texto)
                    if not isinstance(mensaje, dict):
                        raise ValueError
                except ValueError:
                    await ws.send_json({"tipo": "error", "mensaje": "Mensaje inválido"})
                    continue
                try:
                    await sala.manejar(jugador, mensaje)
                except ErrorJuego as e:
                    await ws.send_json({"tipo": "error", "mensaje": str(e)})
                if sala.cerrada or jugador.id not in sala.partida.jugadores:
                    break  # salió, lo sacaron o cerró la sala: el socket ya está cerrado
        except WebSocketDisconnect:
            pass
        finally:
            await sala.desconectar(jugador, ws)

    if cliente is not None and cliente.is_dir():
        app.mount("/", StaticFiles(directory=cliente, html=True), name="cliente")
    return app
