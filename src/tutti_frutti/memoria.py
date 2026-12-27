"""Memoria de palabras ya juzgadas (SQLite).

Cada vez que se cierra una ronda se guarda, por idioma y categoría, si cada respuesta terminó
válida o inválida. En las rondas siguientes (y en otras partidas) se mira primero acá, y solo lo
que no está se le pregunta a Ollama o al diccionario. Lo que sale de la memoria se puede impugnar
igual; si la votación lo cambia, la memoria se corrige.

Las respuestas se guardan normalizadas (sin tildes ni mayúsculas), así que "Perú" y "peru" son la
misma entrada. Las categorías inventadas por el game master no se guardan.

Acá está también la lista de palabras bloqueadas por el administrador: no valen en ninguna categoría
(salvo Insulto) y no se guardan. Se comparan enteras: bloquear una no bloquea sus variantes.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .categorias import SIN_BLOQUEO
from .textos import limpiar, normalizar

ESQUEMA = """
CREATE TABLE IF NOT EXISTS palabras (
    idioma TEXT NOT NULL,          -- es, en o ambos (el idioma de las palabras de esa partida)
    categoria TEXT NOT NULL,       -- id del banco de categorías
    clave TEXT NOT NULL,           -- la respuesta normalizada
    texto TEXT NOT NULL,           -- como la escribió alguien la última vez
    valida INTEGER NOT NULL,
    fuente TEXT NOT NULL,          -- votos, aceptada, ollama, diccionario o memoria
    veces INTEGER NOT NULL DEFAULT 1,
    actualizada TEXT NOT NULL,
    PRIMARY KEY (idioma, categoria, clave)
);
CREATE TABLE IF NOT EXISTS bloqueadas (
    clave TEXT PRIMARY KEY,
    texto TEXT NOT NULL,
    desde TEXT NOT NULL
);
"""


def _ahora() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Memoria:
    def __init__(self, archivo: Path | str):
        if archivo != ":memory:":
            Path(archivo).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(archivo), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.executescript(ESQUEMA)
            # en memoria, porque se mira por cada respuesta al cerrar la escritura
            self._bloqueadas = frozenset(c for (c,) in self._db.execute("SELECT clave FROM bloqueadas"))

    def buscar(self, idioma: str, categoria: str, texto: str) -> bool | None:
        """True o False si ya se juzgó; None si es nueva.

        Con palabras en ambos idiomas vale lo que se haya aprobado en español, en inglés o en ambos.
        """
        idiomas = ("es", "en", "ambos") if idioma == "ambos" else (idioma,)
        marcas = ",".join("?" * len(idiomas))
        with self._lock:
            filas = self._db.execute(
                f"SELECT idioma, valida FROM palabras WHERE categoria = ? AND clave = ? AND idioma IN ({marcas})",
                (categoria, normalizar(texto), *idiomas),
            ).fetchall()
        if any(valida for _, valida in filas):
            return True
        if any(i == idioma for i, _ in filas):
            return False
        return None

    def guardar(self, idioma: str, categoria: str, texto: str, valida: bool, fuente: str) -> None:
        with self._lock, self._db:
            if self.bloqueada(categoria, texto):  # la bloquearon mientras se corregía la ronda
                return
            self._db.execute(
                """
                INSERT INTO palabras (idioma, categoria, clave, texto, valida, fuente, veces, actualizada)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT (idioma, categoria, clave) DO UPDATE SET
                    texto = excluded.texto, valida = excluded.valida, veces = veces + 1,
                    actualizada = excluded.actualizada,
                    -- una votación o un veredicto nuevo pisa la fuente; volver a usar la memoria, no
                    fuente = CASE WHEN excluded.fuente = 'memoria' THEN fuente ELSE excluded.fuente END
                """,
                (idioma, categoria, normalizar(texto), texto, int(valida), fuente, _ahora()),
            )

    def todas(self) -> list[dict[str, Any]]:
        campos = ("idioma", "categoria", "clave", "texto", "valida", "veces", "actualizada")
        with self._lock:
            filas = self._db.execute(f"SELECT {', '.join(campos)} FROM palabras").fetchall()
        return [dict(zip(campos, f, strict=True)) for f in filas]

    def olvidar(self, textos: Iterable[str]) -> None:
        """Las borra de todas las categorías: la próxima vez que alguien las juegue se juzgan de nuevo."""
        with self._lock, self._db:
            self._db.executemany("DELETE FROM palabras WHERE clave = ?", [(normalizar(t),) for t in textos])

    # ---------------------------------------------------------------- palabras bloqueadas

    def bloqueada(self, categoria: str, texto: str) -> bool:
        return categoria != SIN_BLOQUEO and normalizar(texto) in self._bloqueadas

    def bloqueadas(self) -> list[dict[str, str]]:
        with self._lock:
            filas = self._db.execute("SELECT clave, texto FROM bloqueadas ORDER BY clave").fetchall()
        return [{"clave": c, "texto": t} for c, t in filas]

    def bloquear(self, textos: Iterable[str]) -> None:
        nuevas = {normalizar(t): limpiar(t) for t in textos if normalizar(t)}
        with self._lock, self._db:
            self._db.executemany(
                "INSERT OR IGNORE INTO bloqueadas (clave, texto, desde) VALUES (?, ?, ?)",
                [(clave, texto, _ahora()) for clave, texto in nuevas.items()],
            )
            self._db.executemany(
                "DELETE FROM palabras WHERE clave = ? AND categoria != ?", [(clave, SIN_BLOQUEO) for clave in nuevas]
            )
            self._bloqueadas |= nuevas.keys()

    def desbloquear(self, textos: Iterable[str]) -> None:
        claves = {normalizar(t) for t in textos}
        with self._lock, self._db:
            self._db.executemany("DELETE FROM bloqueadas WHERE clave = ?", [(c,) for c in claves])
            self._bloqueadas -= claves

    def cantidad(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM palabras").fetchone()[0]
