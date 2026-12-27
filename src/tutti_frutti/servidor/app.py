"""API HTTP + WebSocket (FastAPI).

REST: crear sala, unirse, datos para las pantallas de inicio. WebSocket: una conexión por jugador,
por la que llega el estado de la partida y se mandan las jugadas. La página de administración
(`/api/admin/...`) es solo para los mails de `admins`, verificados por Cloudflare Access.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Iterable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import __version__, palabras
from ..categorias import BANCO, CLASICAS, MAXIMO, MINIMO
from ..config import Config, ErrorConfig
from ..estadisticas import PERIODOS, calcular, zona
from ..memoria import Memoria
from ..partida import MAX_LARGO, ErrorJuego
from ..registro import Registro
from ..validacion.diccionario import Diccionarios
from ..validacion.ollama import JuezOllama
from .acceso import AccesoCloudflare
from .reinicio import Reinicio
from .sala import Sala, Salas

RAIZ = Path(__file__).resolve().parents[3]


def _resumen(sala: Sala) -> dict[str, Any]:
    """Lo que ve el administrador de una sala: quiénes están, con su mail."""
    p = sala.partida
    return {
        "codigo": sala.codigo,
        "fase": p.fase,
        "ronda": p.ronda,
        "rondas": p.config.rondas,
        "minutos": int((time.time() - (sala.empezada or sala.creada)) // 60),
        "abandonada": not sala.con_gente,
        "jugadores": [{**j.publico(), "email": j.email} for j in p.jugadores.values()],
    }


class Nombre(BaseModel):
    nombre: str = Field(min_length=1, max_length=24)


class SalaPedida(Nombre):
    config: dict[str, Any] = {}


class PedidoReinicio(BaseModel):
    actualizar: bool = False
    ya: bool = False  # sin esperar a las partidas en juego


class Palabras(BaseModel):
    palabras: list[Annotated[str, Field(max_length=2 * MAX_LARGO)]] = Field(min_length=1, max_length=200)


def correo(request: Request) -> str | None:
    """El mail que verificó Cloudflare Access; None en la red de casa."""
    acceso = request.app.state.acceso
    return acceso.email(request) if acceso else None


Correo = Annotated[str | None, Depends(correo)]


def administrador(request: Request, email: Correo) -> str:
    if email is None or email not in request.app.state.admins:
        raise HTTPException(403, "Solo para administradores")
    return email


Admin = Annotated[str, Depends(administrador)]


def crear_app(
    juez: JuezOllama | None = None,
    diccionarios: Diccionarios | None = None,
    cliente: Path | None = RAIZ / "cliente" / "dist",
    memoria: Memoria | None = None,
    registro: Registro | None = None,
    acceso: AccesoCloudflare | None = None,
    admins: Iterable[str] = (),
    datos: Path | None = None,
) -> FastAPI:
    """`admins`: mails de quienes ven la administración. `datos`: carpeta donde se pide la actualización."""
    mails_admin = {m.strip().lower() for m in admins if m.strip()}

    @asynccontextmanager
    async def ciclo(_app: FastAPI):
        # cargar el modelo de Ollama al arrancar: la primera carga puede tardar un par de minutos
        tarea = asyncio.create_task(juez.precalentar()) if juez else None
        yield
        if tarea:
            tarea.cancel()

    app = FastAPI(title="Tutti Frutti", version=__version__, lifespan=ciclo)
    salas = Salas(juez, diccionarios, memoria, registro)
    reinicio = Reinicio(salas, datos)
    app.state.salas = salas
    app.state.reinicio = reinicio
    app.state.acceso = acceso
    app.state.admins = mails_admin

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
    async def crear_sala(pedido: SalaPedida, email: Correo) -> dict:
        if salas.pausadas:
            raise HTTPException(409, "El servidor se va a reiniciar: probá de nuevo en unos minutos")
        try:
            config = Config.desde(pedido.config)
        except (ErrorConfig, TypeError) as e:
            raise HTTPException(422, str(e)) from e
        sala = salas.crear(config)
        jugador = sala.partida.agregar_jugador(pedido.nombre, es_gm=True, email=email)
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
    async def unirse(codigo: str, pedido: Nombre, email: Correo) -> dict:
        sala = salas.buscar(codigo)
        if sala is None:
            raise HTTPException(404, "No existe esa sala")
        try:
            async with sala.lock:
                jugador = sala.partida.agregar_jugador(pedido.nombre, email=email)
        except ErrorJuego as e:
            raise HTTPException(409, str(e)) from e
        await sala.difundir()
        return {"codigo": sala.codigo, "jugador": jugador.id, "token": jugador.token}

    # ---------------------------------------------------------------- servidor y administración

    @app.get("/api/servidor")
    def servidor(email: Correo) -> dict:
        """Lo consultan todos cada tanto: la versión, si hay un reinicio en camino y si soy administrador."""
        return {"version": __version__, "reinicio": reinicio.publico(), "admin": email in mails_admin}

    @app.get("/api/admin")
    async def administracion(_admin: Admin) -> dict:
        en_vivo = [s for s in salas.salas.values() if not s.cerrada]
        return {
            "version": __version__,
            "en_juego": [_resumen(s) for s in en_vivo if s.partida.en_curso],
            "esperando": [_resumen(s) for s in en_vivo if not s.partida.en_curso and s.con_gente],
            "reinicio": reinicio.publico(),
            "ultima_actualizacion": reinicio.ultima_actualizacion(),
            "puede_reiniciar": reinicio.apagar is not None,
            "puede_actualizar": reinicio.apagar is not None and datos is not None,
        }

    @app.get("/api/admin/estadisticas")
    def estadisticas(_admin: Admin, periodo: str = "semana", tz: str = "", offset: int | None = None) -> dict:
        if registro is None:
            raise HTTPException(404, "El registro de partidas está apagado")
        if periodo not in PERIODOS:
            raise HTTPException(422, "periodo tiene que ser dia, semana o mes")
        return calcular(registro, periodo, zona(tz, offset))

    def con_memoria() -> Memoria:
        if memoria is None:
            raise HTTPException(404, "La memoria de palabras está apagada")
        return memoria

    @app.get("/api/admin/palabras")
    def ver_palabras(_admin: Admin, buscar: str = "", filtro: str = "todas") -> dict:
        if filtro not in palabras.FILTROS:
            raise HTTPException(422, "filtro tiene que ser todas, validas o invalidas")
        return palabras.listar(con_memoria(), registro, buscar, filtro)

    @app.post("/api/admin/palabras/olvidar")
    def olvidar_palabras(pedido: Palabras, _admin: Admin) -> dict:
        palabras.olvidar(con_memoria(), registro, pedido.palabras)
        return {}

    @app.post("/api/admin/palabras/bloquear")
    def bloquear_palabras(pedido: Palabras, _admin: Admin) -> dict:
        palabras.bloquear(con_memoria(), registro, pedido.palabras)
        return {}

    @app.post("/api/admin/palabras/desbloquear")
    def desbloquear_palabras(pedido: Palabras, _admin: Admin) -> dict:
        con_memoria().desbloquear(pedido.palabras)
        return {}

    @app.post("/api/admin/reinicio")
    async def pedir_reinicio(pedido: PedidoReinicio, admin: Admin) -> dict:
        if reinicio.apagar is None:
            raise HTTPException(409, "El servidor no corre con systemd: nadie lo volvería a levantar")
        if not reinicio.pedido:
            reinicio.pedir(admin, pedido.actualizar)
        if pedido.ya:
            reinicio.ahora()
        return {"reinicio": reinicio.publico()}

    @app.delete("/api/admin/reinicio")
    async def cancelar_reinicio(admin: Admin) -> dict:
        reinicio.cancelar(admin)
        return {"reinicio": None}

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
