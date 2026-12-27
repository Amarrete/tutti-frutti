"""Una sala en vivo: la partida, las conexiones de cada jugador y el reloj que la hace avanzar."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import secrets
import time
from collections.abc import Callable
from typing import Any

from fastapi import WebSocket

from ..categorias import POR_ID, Categoria
from ..config import Config
from ..memoria import Memoria
from ..partida import ErrorJuego, Jugador, Partida
from ..puntaje import Clave
from ..registro import Registro
from ..validacion.diccionario import Diccionarios
from ..validacion.ollama import JuezOllama

bitacora = logging.getLogger("uvicorn.error")

LETRAS_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # sin I ni O, que se confunden con 1 y 0
TICK = 0.25
GRACIA_DESCONEXION = 120  # segundos que se espera a una partida en la que se desconectaron todos
GRACIA_FINAL = 45  # segundos para mirar el resultado final antes de un reinicio


class Sala:
    def __init__(
        self,
        codigo: str,
        config: Config,
        juez: JuezOllama | None,
        diccionarios: Diccionarios | None,
        memoria: Memoria | None = None,
        registro: Registro | None = None,
        pausadas: Callable[[], bool] = lambda: False,
    ):
        self.codigo = codigo
        self.partida = Partida(config, bloqueada=memoria.bloqueada if memoria else lambda c, t: False)
        self.juez = juez
        self.diccionarios = diccionarios
        self.memoria = memoria
        self.registro = registro
        self.pausadas = pausadas  # True: el servidor se va a reiniciar y no se empiezan partidas
        self.registrada: int | None = None  # id de la partida en curso en el registro
        self.creada = time.time()
        self.empezada = 0.0
        self.terminada = 0.0
        self.conexiones: dict[str, set[WebSocket]] = {}
        self.lock = asyncio.Lock()
        self.ultima_actividad = time.time()
        self.cerrada = False
        self._reloj: asyncio.Task | None = None
        self._validacion: asyncio.Task | None = None

    @property
    def con_gente(self) -> bool:
        return any(self.conexiones.values())

    @property
    def ocupada(self) -> bool:
        """Si un reinicio tiene que esperar a esta sala."""
        if self.cerrada:
            return False
        ahora = time.time()
        if self.partida.en_curso:
            return self.con_gente or ahora - self.ultima_actividad < GRACIA_DESCONEXION
        return self.partida.fase == "final" and self.con_gente and ahora - self.terminada < GRACIA_FINAL

    # ------------------------------------------------------------ conexiones

    async def conectar(self, jugador: Jugador, ws: WebSocket) -> None:
        self.conexiones.setdefault(jugador.id, set()).add(ws)
        jugador.conectado = True
        self._arrancar_reloj()
        await self.difundir()

    async def desconectar(self, jugador: Jugador, ws: WebSocket) -> None:
        self.conexiones.get(jugador.id, set()).discard(ws)
        if not self.conexiones.get(jugador.id) and not self.cerrada:
            jugador.conectado = False
            await self.difundir()

    async def difundir(self) -> None:
        self.ultima_actividad = time.time()
        for jugador_id, sockets in list(self.conexiones.items()):
            if not sockets:
                continue
            vista = {"tipo": "estado", **self.partida.vista(jugador_id)}
            for ws in list(sockets):
                try:
                    await ws.send_json(vista)
                except Exception:  # la conexión se cayó; la limpia desconectar()
                    sockets.discard(ws)

    # ------------------------------------------------------------ mensajes

    async def manejar(self, jugador: Jugador, mensaje: dict[str, Any]) -> None:
        p = self.partida
        tipo = mensaje.get("tipo")
        async with self.lock:
            match tipo:
                case "empezar":
                    if self.pausadas():
                        raise ErrorJuego("El servidor se va a reiniciar: por ahora no se empiezan partidas")
                    p.empezar(jugador.id)
                case "sacar":
                    p.sacar_jugador(jugador.id, str(mensaje.get("jugador")))
                case "elegir":
                    p.elegir_categoria(jugador.id, str(mensaje.get("categoria")))
                case "escribir":
                    textos = mensaje.get("textos")
                    if not isinstance(textos, list):
                        raise ErrorJuego("Faltan los textos")
                    p.escribir(jugador.id, str(mensaje.get("categoria")), [str(t) for t in textos])
                case "basta":
                    p.cantar_basta(jugador.id)
                case "votar":
                    p.votar(jugador.id, mensaje.get("clave"), bool(mensaje.get("valida")))
                case "impugnar":
                    p.impugnar(jugador.id, mensaje.get("clave"))
                case "listo":
                    p.listo(jugador.id)
                case "cerrar_validacion":
                    p.cerrar_validacion(jugador.id)
                case "siguiente":
                    p.siguiente(jugador.id)
                case "revancha":
                    p.revancha(jugador.id)
                case "salir":
                    if jugador.es_gm:
                        self.cerrada = True
                    else:
                        p.salir(jugador.id)
                case "terminar":
                    p.terminar(jugador.id)
                case _:
                    raise ErrorJuego("Mensaje desconocido")
            self._revisar_validacion()
            await self._recordar()
            await self._registrar_ronda()
            await self.registrar()
        await self._echar()
        await self.difundir()

    async def _echar(self) -> None:
        """Cierra (código 4404) las conexiones de quien ya no está, o de todos si se cerró la sala."""
        for jugador_id, sockets in list(self.conexiones.items()):
            if self.cerrada or jugador_id not in self.partida.jugadores:
                del self.conexiones[jugador_id]
                for ws in list(sockets):
                    with contextlib.suppress(Exception):
                        await ws.close(code=4404)

    async def registrar(self) -> None:
        """Anota en el registro si la partida empezó, terminó o se cortó."""
        p = self.partida
        en_curso = p.en_curso and not self.cerrada
        if en_curso and not self.empezada:
            self.empezada = time.time()
            accion = "empezar"
        elif self.empezada and not en_curso:
            self.empezada = 0.0
            self.terminada = time.time()
            accion = "terminar" if p.fase == "final" else "cortar"
        else:
            return
        if self.registro is None:
            return
        try:
            if accion == "empezar":
                self.registrada = await asyncio.to_thread(self.registro.empezar, self.codigo, p)
            elif self.registrada is not None:
                pid, self.registrada = self.registrada, None
                await asyncio.to_thread(getattr(self.registro, accion), pid, p)
        except Exception:
            bitacora.exception("No se pudo guardar en el registro de partidas")

    async def _registrar_ronda(self) -> None:
        """Al cerrar una ronda, guarda en el registro qué puso cada uno en cada categoría."""
        p = self.partida
        if not p.jugadas:
            return
        if self.registro is not None and self.registrada is not None:
            try:
                await asyncio.to_thread(self.registro.ronda, self.registrada, p, p.bloqueada)
            except Exception:
                bitacora.exception("No se pudo guardar la ronda en el registro de partidas")
        p.jugadas = []

    async def _recordar(self) -> None:
        """Al cerrar una ronda, guarda en la memoria cómo terminó cada respuesta."""
        p = self.partida
        if not p.confirmadas:
            return
        confirmadas, p.confirmadas = p.confirmadas, []
        if self.memoria is None:
            return
        idioma = p.config.idioma_palabras

        def guardar() -> None:
            for categoria, texto, valida, fuente in confirmadas:
                if categoria in POR_ID:  # las inventadas por el game master no
                    self.memoria.guardar(idioma, categoria, texto, valida, fuente)

        try:
            await asyncio.to_thread(guardar)
        except Exception:
            bitacora.exception("No se pudo guardar en la memoria")

    # ------------------------------------------------------------ tiempo y validación automática

    def _arrancar_reloj(self) -> None:
        if self._reloj is None or self._reloj.done():
            self._reloj = asyncio.create_task(self._latir())

    async def _latir(self) -> None:
        while any(self.conexiones.values()):
            await asyncio.sleep(TICK)
            async with self.lock:
                cambio = self.partida.tick()
                self._revisar_validacion()
            if cambio:
                await self.difundir()

    def _revisar_validacion(self) -> None:
        if self.partida.validando and (self._validacion is None or self._validacion.done()):
            self._validacion = asyncio.create_task(self._validar())

    async def _validar(self) -> None:
        p = self.partida
        ronda = p.ronda
        idioma = p.config.idioma_palabras
        veredictos: dict[Clave, bool | None] = {}
        fuentes: dict[Clave, str] = {}
        try:
            for categoria_id, pendientes in p.pendientes_automaticos().items():
                categoria = self._categoria(categoria_id)
                if self.memoria is not None and categoria_id in POR_ID:
                    recordados = await asyncio.to_thread(
                        lambda ps=pendientes, c=categoria_id: [self.memoria.buscar(idioma, c, t) for _, t in ps]
                    )
                    for (clave, _), v in zip(pendientes, recordados, strict=True):
                        if v is not None:
                            veredictos[clave], fuentes[clave] = v, "memoria"
                    pendientes = [(clave, t) for clave, t in pendientes if clave not in veredictos]
                if not pendientes:
                    continue
                textos = [texto for _, texto in pendientes]
                if p.config.validacion == "ollama" and self.juez is not None:
                    resultado = await self._con_ollama(categoria, textos)
                elif p.config.validacion == "diccionario" and self.diccionarios is not None:
                    resultado = await asyncio.to_thread(
                        lambda c=categoria, ts=textos: [self.diccionarios.juzgar(t, c, idioma) for t in ts]
                    )
                else:
                    resultado = [None] * len(textos)
                veredictos.update({clave: v for (clave, _), v in zip(pendientes, resultado, strict=True)})
        except Exception:
            bitacora.exception("Falló la validación automática; lo que falta pasa a votación")
        async with self.lock:
            if p.ronda == ronda and p.fase == "validacion":
                p.aplicar_veredictos(veredictos, fuentes)
        await self.difundir()

    async def _con_ollama(self, categoria: Categoria, textos: list[str]) -> list[bool | None]:
        """Primero el diccionario, después Ollama.

        Lo que está en el diccionario ya está bien escrito (con tildes opcionales): al modelo solo se le
        pregunta la categoría. Lo que no está (nombres propios, o palabras que le faltan al diccionario,
        como "bife" o "palta") lo juzga el modelo completo: ortografía y categoría.
        """
        p = self.partida
        idioma = p.config.idioma_palabras
        nombre = categoria.nombre("en" if idioma == "en" else "es")
        letra = p.letra or ""
        if categoria.propia or self.diccionarios is None or not self.diccionarios.disponible(idioma):
            return await self.juez.juzgar(nombre, letra, idioma, textos)
        en_diccionario = await asyncio.to_thread(lambda: [bool(self.diccionarios.existe(t, idioma)) for t in textos])
        conocidas = [t for t, ok in zip(textos, en_diccionario, strict=True) if ok]
        desconocidas = [t for t, ok in zip(textos, en_diccionario, strict=True) if not ok]
        juicio = dict(zip(conocidas, await self.juez.juzgar(nombre, letra, idioma, conocidas, True), strict=True))
        juicio |= dict(zip(desconocidas, await self.juez.juzgar(nombre, letra, idioma, desconocidas), strict=True))
        return [juicio.get(t) for t in textos]

    def _categoria(self, categoria_id: str) -> Categoria:
        for categoria in self.partida.categorias:
            if categoria.id == categoria_id:
                return categoria
        return POR_ID[categoria_id]


class Salas:
    def __init__(
        self,
        juez: JuezOllama | None = None,
        diccionarios: Diccionarios | None = None,
        memoria: Memoria | None = None,
        registro: Registro | None = None,
    ):
        self.juez = juez
        self.diccionarios = diccionarios
        self.memoria = memoria
        self.registro = registro
        self.pausadas = False  # True: el servidor se va a reiniciar
        self.salas: dict[str, Sala] = {}
        self._precalentar: asyncio.Task | None = None

    def crear(self, config: Config) -> Sala:
        self.limpiar()
        while True:
            codigo = "".join(secrets.choice(LETRAS_CODIGO) for _ in range(4))
            if codigo not in self.salas:
                break
        sala = Sala(codigo, config, self.juez, self.diccionarios, self.memoria, self.registro, lambda: self.pausadas)
        self.salas[codigo] = sala
        if config.validacion == "ollama" and self.juez is not None:
            # que el modelo esté cargado para cuando termine la primera ronda
            self._precalentar = asyncio.get_running_loop().create_task(self.juez.precalentar())
        return sala

    def buscar(self, codigo: str) -> Sala | None:
        codigo = codigo.strip().upper()
        sala = self.salas.get(codigo)
        if sala is not None and sala.cerrada:
            del self.salas[codigo]
            return None
        return sala

    def limpiar(self, horas: float = 6) -> None:
        """Borra las salas sin nadie conectado y sin movimiento hace `horas`."""
        limite = time.time() - horas * 3600
        for codigo, sala in list(self.salas.items()):
            if sala.ultima_actividad < limite and not sala.con_gente:
                if self.registro is not None and sala.registrada is not None:
                    self.registro.cortar(sala.registrada, sala.partida)
                with contextlib.suppress(KeyError):
                    del self.salas[codigo]
