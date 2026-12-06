"""Memoria de palabras ya juzgadas (SQLite).

Cada vez que se cierra una ronda se guarda, por idioma y categoría, si cada respuesta terminó
válida o inválida. En las rondas siguientes (y en otras partidas) se mira primero acá, y solo lo
que no está se le pregunta a Ollama o al diccionario. Lo que sale de la memoria se puede impugnar
igual; si la votación lo cambia, la memoria se corrige.

Las respuestas se guardan normalizadas (sin tildes ni mayúsculas), así que "Perú" y "peru" son la
misma entrada. Las categorías inventadas por el game master no se guardan.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from .textos import normalizar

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
)
"""


class Memoria:
    def __init__(self, archivo: Path | str):
        if archivo != ":memory:":
            Path(archivo).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(archivo), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.execute(ESQUEMA)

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
        ahora = datetime.now(UTC).isoformat(timespec="seconds")
        with self._lock, self._db:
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
                (idioma, categoria, normalizar(texto), texto, int(valida), fuente, ahora),
            )

    def cantidad(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM palabras").fetchone()[0]
