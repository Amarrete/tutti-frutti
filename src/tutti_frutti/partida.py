"""Una partida de Tutti Frutti: jugadores, categorías, rondas, validación y puntaje.

No sabe nada de la red: el servidor llama a sus métodos y a `tick(ahora)` cada tanto, y manda a
cada jugador su `vista`. Todos los tiempos son de `reloj()` (segundos, como time.time()).

Fases: espera → [draft] → sorteo → escritura → validacion → resultados → (sorteo... | final)
"""

from __future__ import annotations

import math
import random
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

from .categorias import BANCO, MAXIMO, POR_ID, Categoria, propia
from .config import Config
from .letras import letras_de_la_rueda, sortear
from .puntaje import Clave, Hoja, puntuar
from .textos import limpiar, normalizar
from .validacion import prechequear
from .validacion.democracia import Votacion

MAX_JUGADORES = 12
DURACION_RUEDA = 6.0  # segundos que gira la rueda antes de empezar a escribir
MAX_RESPUESTAS_MODERNO = 10
MAX_LARGO = 40


class ErrorJuego(Exception):
    pass


@dataclass
class Jugador:
    id: str
    nombre: str
    token: str
    es_gm: bool = False
    juega: bool = True
    email: str | None = None  # el que verificó Cloudflare Access; solo lo ve el administrador
    conectado: bool = False
    total: int = 0

    def publico(self) -> dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "es_gm": self.es_gm,
            "juega": self.juega,
            "conectado": self.conectado,
            "total": self.total,
        }


@dataclass
class Jugada:
    """Lo que puso un jugador en una categoría, para las estadísticas. Sin texto: la dejó vacía."""

    jugador: str
    categoria: str  # id del banco; las inventadas, "propia:" y el nombre normalizado
    nombre: str | None  # solo de las inventadas
    texto: str | None
    valida: bool
    fuente: str  # vacia, descartada, bloqueada, votos, aceptada, ollama, diccionario o memoria


class Partida:
    def __init__(
        self,
        config: Config,
        rng: random.Random | None = None,
        reloj: Callable[[], float] = time.time,
        bloqueada: Callable[[str, str], bool] = lambda categoria, texto: False,
    ):
        self.config = config
        self.rng = rng or random.Random()
        self.reloj = reloj
        self.bloqueada = bloqueada  # (categoría, texto): si el administrador no la deja usar
        self.jugadores: dict[str, Jugador] = {}
        self.fase = "espera"
        self.categorias: list[Categoria] = []
        self.elegidas: dict[str, str] = {}  # draft: categoría → jugador
        self.ronda = 0
        self.letra: str | None = None
        self.letras_usadas: list[str] = []
        self.inicio_escritura = 0.0
        self.fin_escritura = 0.0
        self.basta_por: str | None = None
        self.respuestas: dict[str, dict[str, list[str]]] = {}
        self.veredictos: dict[Clave, bool | None] = {}  # prechequeo + método automático
        self.fuentes: dict[Clave, str] = {}  # de dónde salió cada veredicto automático (memoria, ollama...)
        self.confirmadas: list[tuple[str, str, bool, str]] = []  # (categoría, texto, válida, fuente) para la memoria
        self.jugadas: list[Jugada] = []  # la última ronda puntuada, entera, para el registro
        self.descartadas: set[Clave] = set()  # las que el prechequeo ya invalidó
        self.prohibidas: set[Clave] = set()  # de esas, las que son palabras bloqueadas
        self.impugnadas: set[Clave] = set()
        self.votacion = Votacion()
        self.validando = False  # el servidor está esperando a Ollama o al diccionario
        self.listos: set[str] = set()
        self.hojas: dict[str, Hoja] = {}
        self.historial: list[dict] = []

    # ---------------------------------------------------------------- jugadores

    def agregar_jugador(self, nombre: str, es_gm: bool = False, email: str | None = None) -> Jugador:
        nombre = limpiar(nombre)[:24]
        if not nombre:
            raise ErrorJuego("Falta el nombre")
        if self.fase != "espera":
            raise ErrorJuego("La partida ya empezó")
        if len(self.jugadores) >= MAX_JUGADORES:
            raise ErrorJuego(f"La sala está llena ({MAX_JUGADORES} jugadores)")
        if any(j.nombre.casefold() == nombre.casefold() for j in self.jugadores.values()):
            raise ErrorJuego("Ya hay alguien con ese nombre")
        jugador = Jugador(
            id=secrets.token_hex(4),
            nombre=nombre,
            token=secrets.token_urlsafe(16),
            es_gm=es_gm,
            juega=self.config.gm_juega or not es_gm,
            email=email,
        )
        self.jugadores[jugador.id] = jugador
        return jugador

    def por_token(self, token: str) -> Jugador | None:
        return next((j for j in self.jugadores.values() if secrets.compare_digest(j.token, token)), None)

    def sacar_jugador(self, por: str, jugador_id: str) -> None:
        self._gm(por)
        if self.fase != "espera":
            raise ErrorJuego("Solo se puede sacar a alguien antes de empezar")
        if jugador_id == por:
            raise ErrorJuego("El game master no se puede sacar a sí mismo")
        self.jugadores.pop(jugador_id, None)

    def salir(self, jugador_id: str) -> None:
        """Un jugador (no el game master) deja la sala antes de empezar o al terminar."""
        jugador = self._jugador(jugador_id)
        if jugador.es_gm:
            raise ErrorJuego("El game master cierra la sala, no sale")
        if self.fase not in ("espera", "final"):
            raise ErrorJuego("No se puede salir en medio de la partida")
        del self.jugadores[jugador_id]

    @property
    def en_curso(self) -> bool:
        return self.fase not in ("espera", "final")

    @property
    def activos(self) -> list[Jugador]:
        return [j for j in self.jugadores.values() if j.juega]

    def _gm(self, jugador_id: str) -> Jugador:
        jugador = self._jugador(jugador_id)
        if not jugador.es_gm:
            raise ErrorJuego("Solo el game master puede hacer eso")
        return jugador

    def _jugador(self, jugador_id: str) -> Jugador:
        if jugador_id not in self.jugadores:
            raise ErrorJuego("No estás en esta sala")
        return self.jugadores[jugador_id]

    def _activo(self, jugador_id: str) -> Jugador:
        jugador = self._jugador(jugador_id)
        if not jugador.juega:
            raise ErrorJuego("No estás jugando en esta partida")
        return jugador

    # ---------------------------------------------------------------- inicio y draft

    def empezar(self, por: str) -> None:
        self._gm(por)
        if self.fase != "espera":
            raise ErrorJuego("La partida ya empezó")
        if len(self.activos) < 2:
            raise ErrorJuego("Hacen falta al menos 2 jugadores")
        for jugador in self.jugadores.values():
            jugador.total = 0
        self.ronda = 0
        self.letras_usadas = []
        self.historial = []
        if self.config.modo_categorias == "lista":
            self.categorias = [POR_ID[c] for c in self.config.categorias] + self._propias()
            self._iniciar_ronda()
            return
        if self._exceso() and self.config.exceso_draft == "inventar":
            faltan = self.config.minimo_categorias - len(self.activos)
            if len(self.config.categorias_propias) < faltan:
                raise ErrorJuego(f"El game master tiene que inventar {faltan} categorías antes de empezar")
        self.categorias = []
        self.elegidas = {}
        self.fase = "draft"

    def _propias(self) -> list[Categoria]:
        return [propia(f"propia_{i}", nombre) for i, nombre in enumerate(self.config.categorias_propias)]

    def _por_jugador(self) -> int:
        return math.ceil(self.config.minimo_categorias / len(self.activos))

    def _exceso(self) -> bool:
        """Si cada uno eligiendo su parte se pasa de 12 categorías."""
        return len(self.activos) * self._por_jugador() > MAXIMO

    def _extra_gm(self) -> int:
        if self._exceso() and self.config.exceso_draft == "game_master":
            return max(self.config.minimo_categorias - len(self.activos), 0)
        return 0

    def cupo(self, jugador_id: str) -> int:
        """Cuántas categorías puede elegir este jugador en el draft."""
        jugador = self._jugador(jugador_id)
        base = 0
        if jugador.juega:
            base = self._por_jugador() if not self._exceso() or self.config.exceso_draft == "rapidos" else 1
        return base + (self._extra_gm() if jugador.es_gm else 0)

    def objetivo_draft(self) -> int:
        if not self._exceso():
            return len(self.activos) * self._por_jugador()
        if self.config.exceso_draft == "rapidos":
            return MAXIMO
        return len(self.activos) + self._extra_gm()

    def puede_elegir(self, jugador_id: str) -> bool:
        if self.fase != "draft":
            return False
        mias = sum(1 for j in self.elegidas.values() if j == jugador_id)
        if mias >= self.cupo(jugador_id):
            return False
        if self._exceso() and self.config.exceso_draft == "rapidos" and mias > 0:
            # el segundo pedido solo si queda lugar para que los que no eligieron ninguna elijan una
            sin_elegir = sum(1 for j in self.activos if j.id not in self.elegidas.values())
            return self.objetivo_draft() - len(self.elegidas) > sin_elegir
        return True

    def elegir_categoria(self, jugador_id: str, categoria_id: str) -> None:
        if self.fase != "draft":
            raise ErrorJuego("No es momento de elegir categorías")
        if categoria_id not in POR_ID:
            raise ErrorJuego("Esa categoría no existe")
        if categoria_id in self.elegidas:
            raise ErrorJuego("Esa categoría ya la eligió otro")
        if not self.puede_elegir(jugador_id):
            raise ErrorJuego("Ya elegiste todas las que te tocaban")
        self.elegidas[categoria_id] = jugador_id
        if len(self.elegidas) >= self.objetivo_draft() or not any(self.puede_elegir(j) for j in self.jugadores):
            self.categorias = [POR_ID[c] for c in self.elegidas]
            if self._exceso() and self.config.exceso_draft == "inventar":
                faltan = max(self.config.minimo_categorias - len(self.categorias), 0)
                self.categorias += self._propias()[:faltan]
            self._iniciar_ronda()

    # ---------------------------------------------------------------- rondas

    def _iniciar_ronda(self) -> None:
        self.ronda += 1
        disponibles = letras_de_la_rueda(self.config.idioma_palabras, self.config.letras_dificiles)
        self.letra = sortear(disponibles, self.letras_usadas, self.rng)
        self.letras_usadas.append(self.letra)
        ahora = self.reloj()
        self.inicio_escritura = ahora + DURACION_RUEDA
        self.fin_escritura = self.inicio_escritura + self.config.vueltas * self.config.segundos_por_vuelta
        self.basta_por = None
        self.respuestas = {j.id: {c.id: [] for c in self.categorias} for j in self.activos}
        self.veredictos = {}
        self.fuentes = {}
        self.descartadas = set()
        self.prohibidas = set()
        self.impugnadas = set()
        self.votacion = Votacion()
        self.listos = set()
        self.hojas = {}
        self.fase = "sorteo"

    def tick(self) -> bool:
        """Avanza lo que dependa del tiempo. Devuelve True si cambió algo."""
        ahora = self.reloj()
        if self.fase == "sorteo" and ahora >= self.inicio_escritura:
            self.fase = "escritura"
            return True
        if self.fase == "escritura" and ahora >= self.fin_escritura:
            self._cerrar_escritura()
            return True
        return False

    def escribir(self, jugador_id: str, categoria_id: str, textos: list[str]) -> None:
        self._activo(jugador_id)
        if self.fase != "escritura" or self.reloj() >= self.fin_escritura:
            raise ErrorJuego("No se puede escribir ahora")
        if categoria_id not in self.respuestas[jugador_id]:
            raise ErrorJuego("Esa categoría no está en la hoja")
        maximo = 1 if self.config.respuestas == "clasico" else MAX_RESPUESTAS_MODERNO
        limpios = [limpiar(t)[:MAX_LARGO] for t in textos[:maximo]]
        while limpios and not limpios[-1]:
            limpios.pop()
        self.respuestas[jugador_id][categoria_id] = limpios

    def hoja_completa(self, jugador_id: str) -> bool:
        return all(any(t for t in textos) for textos in self.respuestas.get(jugador_id, {}).values())

    def cantar_basta(self, jugador_id: str) -> None:
        self._activo(jugador_id)
        if self.fase != "escritura":
            raise ErrorJuego("No se puede cantar ¡Basta! ahora")
        if self.basta_por is not None:
            raise ErrorJuego("Ya cantaron ¡Basta!")
        if self.config.basta == "clasico" and not self.hoja_completa(jugador_id):
            raise ErrorJuego("Para cantar ¡Basta! tenés que completar toda la hoja")
        self.basta_por = jugador_id
        self.fin_escritura = min(self.fin_escritura, self.reloj() + self.config.cuenta_regresiva)
        if self.config.cuenta_regresiva == 0:
            self._cerrar_escritura()

    def _cerrar_escritura(self) -> None:
        self.fin_escritura = min(self.fin_escritura, self.reloj())
        self.veredictos = prechequear(self.respuestas, self.letra or "")
        self.prohibidas = {
            (j, c, i)
            for (j, c, i), v in self.veredictos.items()
            if v is None and self.bloqueada(c, self.respuestas[j][c][i])
        }
        self.veredictos |= dict.fromkeys(self.prohibidas, False)
        self.descartadas = {c for c, v in self.veredictos.items() if v is False}
        self.validando = self.config.validacion != "democracia" and bool(self.pendientes_automaticos())
        self.fase = "validacion"

    # ---------------------------------------------------------------- validación

    def pendientes_automaticos(self) -> dict[str, list[tuple[Clave, str]]]:
        """Lo que tiene que juzgar Ollama o el diccionario, agrupado por categoría."""
        pendientes: dict[str, list[tuple[Clave, str]]] = {}
        for clave, veredicto in self.veredictos.items():
            if veredicto is None:
                jugador, categoria, i = clave
                pendientes.setdefault(categoria, []).append((clave, self.respuestas[jugador][categoria][i]))
        return pendientes

    def aplicar_veredictos(self, veredictos: dict[Clave, bool | None], fuentes: dict[Clave, str] | None = None) -> None:
        for clave, veredicto in veredictos.items():
            if clave in self.veredictos and clave not in self.descartadas:
                self.veredictos[clave] = veredicto
                if veredicto is not None:
                    self.fuentes[clave] = (fuentes or {}).get(clave, self.config.validacion)
        self.validando = False

    def fuente_final(self, clave: Clave) -> str:
        if clave in self.descartadas:
            return "bloqueada" if clave in self.prohibidas else "descartada"
        if self.a_votacion(clave):
            return "votos" if self.votacion.votos.get(clave) else "aceptada"
        return self.fuentes.get(clave, self.config.validacion)

    def a_votacion(self, clave: Clave) -> bool:
        return clave not in self.descartadas and (self.veredictos.get(clave) is None or clave in self.impugnadas)

    def _clave(self, datos: list | tuple) -> Clave:
        try:
            clave = (str(datos[0]), str(datos[1]), int(datos[2]))
        except (IndexError, TypeError, ValueError) as e:
            raise ErrorJuego("Respuesta desconocida") from e
        if clave not in self.veredictos:
            raise ErrorJuego("Respuesta desconocida")
        return clave

    def votar(self, votante: str, datos: list, valida: bool) -> None:
        self._activo(votante)
        if self.fase != "validacion" or self.validando:
            raise ErrorJuego("No se puede votar ahora")
        clave = self._clave(datos)
        if not self.a_votacion(clave):
            raise ErrorJuego("Esa respuesta no está en votación")
        try:
            self.votacion.votar(clave, votante, bool(valida))
        except ValueError as e:
            raise ErrorJuego("No podés votar tu propia respuesta") from e

    def impugnar(self, jugador_id: str, datos: list) -> None:
        self._activo(jugador_id)
        if self.fase != "validacion" or self.validando:
            raise ErrorJuego("No se puede impugnar ahora")
        clave = self._clave(datos)
        if clave in self.descartadas:
            raise ErrorJuego("Esa respuesta no se puede impugnar")
        self.impugnadas.add(clave)

    def listo(self, jugador_id: str) -> None:
        self._activo(jugador_id)
        if self.fase != "validacion" or self.validando:
            raise ErrorJuego("No es momento")
        self.listos.add(jugador_id)
        if all(j.id in self.listos for j in self.activos if j.conectado):
            self._puntuar()

    def cerrar_validacion(self, por: str) -> None:
        self._gm(por)
        if self.fase != "validacion" or self.validando:
            raise ErrorJuego("No es momento")
        self._puntuar()

    def validez(self, clave: Clave) -> bool:
        if clave in self.descartadas:
            return False
        if self.a_votacion(clave):
            return self.votacion.resultado(clave)
        return bool(self.veredictos[clave])

    def _puntuar(self) -> None:
        validez = {clave: self.validez(clave) for clave in self.veredictos}
        self.confirmadas = [
            (clave[1], self.respuestas[clave[0]][clave[1]][clave[2]], validez[clave], self.fuente_final(clave))
            for clave in self.veredictos
            if clave not in self.descartadas
        ]
        self.jugadas = self._jugadas(validez)
        self.hojas = puntuar(
            [j.id for j in self.activos],
            [c.id for c in self.categorias],
            self.respuestas,
            validez,
            basta_por=self.basta_por if self.config.basta == "moderno" else None,
            penalizacion_basta=self.config.penalizacion_basta,
        )
        for jugador_id, hoja in self.hojas.items():
            self.jugadores[jugador_id].total += hoja.total
        self.historial.append(
            {"ronda": self.ronda, "letra": self.letra, "puntos": {j: h.total for j, h in self.hojas.items()}}
        )
        self.fase = "resultados"

    def _jugadas(self, validez: dict[Clave, bool]) -> list[Jugada]:
        jugadas = []
        for categoria in self.categorias:
            inventada = categoria.id not in POR_ID
            cat = f"propia:{normalizar(categoria.es)}" if inventada else categoria.id
            nombre = categoria.es if inventada else None
            for j in self.activos:
                claves = [(j.id, categoria.id, i) for i, t in enumerate(self.respuestas[j.id][categoria.id]) if t]
                if not claves:
                    jugadas.append(Jugada(j.id, cat, nombre, None, False, "vacia"))
                for clave in claves:
                    texto = self.respuestas[j.id][categoria.id][clave[2]]
                    jugadas.append(Jugada(j.id, cat, nombre, texto, validez[clave], self.fuente_final(clave)))
        return jugadas

    def siguiente(self, por: str) -> None:
        self._gm(por)
        if self.fase != "resultados":
            raise ErrorJuego("No es momento")
        if self.ronda >= self.config.rondas:
            self.fase = "final"
        else:
            self._iniciar_ronda()

    def terminar(self, por: str) -> None:
        """El game master corta la partida cuando quiera.

        La ronda en curso (si no llegó a los resultados) no cuenta. Si ya se jugó alguna ronda se va
        al final con los puntos que haya; si no, se vuelve a la sala de espera.
        """
        self._gm(por)
        if self.fase in ("espera", "final"):
            raise ErrorJuego("No hay partida en curso")
        self.validando = False
        if self.fase != "resultados":
            self.ronda = len(self.historial)
            self.hojas = {}
        if self.historial:
            self.fase = "final"
        else:
            self.fase = "espera"
            self.categorias = []
            self.elegidas = {}

    def revancha(self, por: str) -> None:
        self._gm(por)
        if self.fase != "final":
            raise ErrorJuego("No es momento")
        self.fase = "espera"
        self.categorias = []
        self.elegidas = {}

    # ---------------------------------------------------------------- vista

    def vista(self, jugador_id: str) -> dict:
        """Lo que ve un jugador: nunca las respuestas ajenas mientras se escribe."""
        ahora = self.reloj()
        vista: dict = {
            "ahora": ahora,
            "fase": self.fase,
            "yo": jugador_id,
            "config": self.config.publica(),
            "jugadores": [j.publico() for j in self.jugadores.values()],
            "categorias": [c.publica() for c in self.categorias],
            "ronda": self.ronda,
            "rondas": self.config.rondas,
            "letra": self.letra,
            "letras_usadas": self.letras_usadas,
            "letras_rueda": list(letras_de_la_rueda(self.config.idioma_palabras, self.config.letras_dificiles)),
            "inicio_escritura": self.inicio_escritura,
            "fin_escritura": self.fin_escritura,
            "basta_por": self.basta_por,
            "historial": self.historial,
        }
        if self.fase == "draft":
            vista["draft"] = {
                "banco": [c.publica() for c in BANCO],
                "elegidas": self.elegidas,
                "cupo": self.cupo(jugador_id),
                "puedo_elegir": self.puede_elegir(jugador_id),
                "objetivo": self.objetivo_draft(),
            }
        if self.fase in ("sorteo", "escritura"):
            vista["mis_respuestas"] = self.respuestas.get(jugador_id)
            vista["completadas"] = {
                j: sum(1 for textos in hoja.values() if textos) for j, hoja in self.respuestas.items()
            }
        if self.fase == "validacion":
            vista["validando"] = self.validando
            vista["listos"] = sorted(self.listos)
            vista["respuestas"] = [
                {
                    "clave": list(clave),
                    "texto": self.respuestas[clave[0]][clave[1]][clave[2]],
                    "descartada": clave in self.descartadas,
                    "bloqueada": clave in self.prohibidas,
                    "automatico": self.veredictos[clave],
                    "fuente": self.fuentes.get(clave),
                    "impugnada": clave in self.impugnadas,
                    "en_votacion": self.a_votacion(clave),
                    "votos": self.votacion.publica(clave),
                    "mi_voto": self.votacion.votos.get(clave, {}).get(jugador_id),
                }
                for clave in self.veredictos
            ]
        if self.fase in ("resultados", "final"):
            vista["hojas"] = {j: h.publica() for j, h in self.hojas.items()}
        return vista
