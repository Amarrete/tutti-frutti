"""Registro de las partidas jugadas (SQLite), para las estadísticas de la página de administración.

Una fila por partida, desde que se empieza, y otra por cada participante, con su apodo y el mail que
verificó Cloudflare Access (si lo hay). Al cerrar cada ronda se guarda además qué puso cada uno en cada
categoría. `memoria.py` es otra cosa: qué palabras valen, sin saber quién las usó ni cuándo.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .categorias import SIN_BLOQUEO
from .partida import Partida
from .textos import normalizar

ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidas (
    id INTEGER PRIMARY KEY,
    sala TEXT NOT NULL,
    inicio TEXT NOT NULL,           -- UTC
    fin TEXT,
    estado TEXT NOT NULL,           -- jugando, terminada o cortada (nadie llegó al final)
    rondas INTEGER NOT NULL DEFAULT 0,  -- las que se jugaron completas
    config TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS partidas_inicio ON partidas (inicio);
CREATE TABLE IF NOT EXISTS participantes (
    partida_id INTEGER NOT NULL REFERENCES partidas (id),
    jugador TEXT NOT NULL,          -- id del jugador en la sala
    nombre TEXT NOT NULL,
    email TEXT,
    juega INTEGER NOT NULL,         -- 0: el game master que solo mira
    puntos INTEGER NOT NULL DEFAULT 0,
    gano INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (partida_id, jugador)
);
CREATE TABLE IF NOT EXISTS respuestas (
    partida_id INTEGER NOT NULL REFERENCES partidas (id),
    ronda INTEGER NOT NULL,
    letra TEXT NOT NULL,
    jugador TEXT NOT NULL,
    categoria TEXT NOT NULL,        -- id del banco, o "propia:nombre" si la inventó el game master
    nombre TEXT,                    -- el de la categoría inventada
    clave TEXT,                     -- la respuesta normalizada
    texto TEXT,                     -- NULL si la dejó vacía, o si el administrador borró la palabra
    valida INTEGER NOT NULL,
    fuente TEXT NOT NULL            -- vacia, descartada, bloqueada, votos, aceptada, ollama...
);
CREATE INDEX IF NOT EXISTS respuestas_partida ON respuestas (partida_id);
CREATE INDEX IF NOT EXISTS respuestas_clave ON respuestas (clave);
"""


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Registro:
    def __init__(self, archivo: Path | str):
        if archivo != ":memory:":
            Path(archivo).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(archivo), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.executescript(ESQUEMA)
            # las que quedaron a medias cuando se cerró el servidor ya no existen
            self._db.execute("UPDATE partidas SET estado = 'cortada' WHERE estado = 'jugando'")

    def empezar(self, sala: str, partida: Partida) -> int:
        with self._lock, self._db:
            pid = self._db.execute(
                "INSERT INTO partidas (sala, inicio, estado, config) VALUES (?, ?, 'jugando', ?)",
                (sala, _ahora(), json.dumps(partida.config.publica(), ensure_ascii=False)),
            ).lastrowid
            self._db.executemany(
                "INSERT INTO participantes (partida_id, jugador, nombre, email, juega) VALUES (?, ?, ?, ?, ?)",
                [(pid, j.id, j.nombre, j.email, int(j.juega)) for j in partida.jugadores.values()],
            )
        return pid

    def ronda(self, pid: int, partida: Partida, bloqueada: Callable[[str, str], bool] = lambda c, t: False) -> None:
        """Guarda lo que puso cada uno en la ronda que se acaba de puntuar; las palabras bloqueadas, sin el texto."""
        filas = []
        for j in partida.jugadas:
            texto = None if j.texto is None or bloqueada(j.categoria, j.texto) else j.texto
            clave = None if texto is None else normalizar(texto)
            filas.append(
                (pid, partida.ronda, partida.letra, j.jugador, j.categoria, j.nombre, clave, texto, j.valida, j.fuente)
            )
        with self._lock, self._db:
            self._db.executemany("INSERT INTO respuestas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", filas)

    def terminar(self, pid: int, partida: Partida) -> None:
        mejor = max((j.total for j in partida.activos), default=0)
        with self._lock, self._db:
            self._db.execute(
                "UPDATE partidas SET fin = ?, estado = 'terminada', rondas = ? WHERE id = ?",
                (_ahora(), len(partida.historial), pid),
            )
            self._db.executemany(
                "UPDATE participantes SET puntos = ?, gano = ? WHERE partida_id = ? AND jugador = ?",
                [(j.total, int(j.total == mejor), pid, j.id) for j in partida.activos],
            )

    def cortar(self, pid: int, partida: Partida) -> None:
        with self._lock, self._db:
            self._db.execute(
                "UPDATE partidas SET fin = ?, estado = 'cortada', rondas = ? WHERE id = ?",
                (_ahora(), len(partida.historial), pid),
            )

    def desde(self, inicio: str) -> list[dict[str, Any]]:
        """Las partidas que empezaron desde ese momento (ISO, UTC), con sus participantes."""
        with self._lock:
            filas = self._db.execute("SELECT * FROM partidas WHERE inicio >= ? ORDER BY inicio", (inicio,)).fetchall()
            gente = self._db.execute(
                "SELECT pa.* FROM participantes pa JOIN partidas p ON p.id = pa.partida_id WHERE p.inicio >= ?"
                " ORDER BY pa.partida_id",
                (inicio,),
            ).fetchall()
        partidas = {f["id"]: {**dict(f), "config": json.loads(f["config"]), "participantes": []} for f in filas}
        for g in gente:
            if g["partida_id"] in partidas:
                partidas[g["partida_id"]]["participantes"].append(dict(g))
        return list(partidas.values())

    def categorias(self, inicio: str) -> list[dict[str, Any]]:
        """Por categoría, en las partidas que empezaron desde ese momento: cuánto se jugó y cómo les fue.

        `hojas` son las veces que alguien tuvo que llenarla (un jugador en una ronda): en cuántas puso
        al menos una válida y en cuántas la dejó vacía.
        """
        with self._lock:
            filas = self._db.execute(
                """
                SELECT categoria, MAX(nombre) AS nombre, COUNT(DISTINCT partida_id) AS partidas,
                       COUNT(DISTINCT partida_id || '-' || ronda) AS rondas, COUNT(*) AS hojas,
                       SUM(valida) AS aciertos, SUM(vacia) AS vacias
                FROM (
                    SELECT r.categoria, MAX(r.nombre) AS nombre, r.partida_id, r.ronda,
                           MAX(r.valida) AS valida, MAX(r.fuente = 'vacia') AS vacia
                    FROM respuestas r JOIN partidas p ON p.id = r.partida_id
                    WHERE p.inicio >= ?
                    GROUP BY r.categoria, r.partida_id, r.ronda, r.jugador
                )
                GROUP BY categoria ORDER BY partidas DESC, rondas DESC, categoria
                """,
                (inicio,),
            ).fetchall()
        return [dict(f) for f in filas]

    def palabras(self) -> list[dict[str, Any]]:
        """Las palabras usadas, por categoría: cuántas veces, y si la última vez valió."""
        with self._lock:
            filas = self._db.execute(
                # con MAX(rowid), SQLite toma las demás columnas de esa misma fila: la última
                "SELECT clave, categoria, nombre, texto, valida, COUNT(*) AS veces, MAX(rowid) FROM respuestas"
                " WHERE clave IS NOT NULL GROUP BY clave, categoria"
            ).fetchall()
        return [dict(f) for f in filas]

    def borrar_palabras(self, textos: Iterable[str], menos_insultos: bool = False) -> None:
        """Borra el texto pero no la fila: las estadísticas de las categorías no cambian."""
        with self._lock, self._db:
            self._db.executemany(
                "UPDATE respuestas SET clave = NULL, texto = NULL WHERE clave = ? AND categoria != ?",
                [(normalizar(t), SIN_BLOQUEO if menos_insultos else "") for t in textos],
            )

    def total(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM partidas WHERE estado = 'terminada'").fetchone()[0]
