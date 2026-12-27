"""Reinicio del servidor pedido por un administrador, con o sin instalar la versión nueva (como el truco).

1. El administrador lo pide. Desde ese momento no se crean salas ni se empiezan partidas, y todos ven un
   aviso.
2. Se espera a que terminen las partidas en juego (ver `Sala.ocupada`): las salas viven en memoria, así que
   reiniciar las borra.
3. Si pidió instalar la versión nueva, se deja la marca `datos/actualizar`. El servidor se cierra con el
   código 3 y systemd lo vuelve a levantar (`Restart=on-failure`). Antes de arrancar, systemd corre
   `herramientas/actualizar.sh` como root (`ExecStartPre=+…`): si encuentra la marca, hace `git pull` e
   instala. Ver docs/publicar.md.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .sala import Sala, Salas

bitacora = logging.getLogger("uvicorn.error")
CODIGO_REINICIO = 3  # systemd reinicia el servicio si sale con un código distinto de 0


class Reinicio:
    def __init__(self, salas: Salas, datos: Path | None = None, apagar: Callable[[], None] | None = None):
        self.salas = salas
        self.datos = datos  # ahí va la marca para actualizar
        self.apagar = apagar  # None: nadie volvería a levantar el servidor (no corre con systemd)
        self.pausa = 0.5  # que llegue la respuesta al que lo pidió
        self.pedido: dict[str, Any] | None = None
        self.codigo_salida = 0
        self._tarea: asyncio.Task | None = None
        self._sin_instalar = False
        if datos and (datos / "actualizar").exists():
            # actualizar.sh la borra al empezar: si sigue acá, systemd no lo está corriendo
            self._sin_instalar = True
            with contextlib.suppress(OSError):
                (datos / "actualizar").unlink()
            bitacora.error("Se pidió actualizar pero actualizar.sh no corrió: falta ExecStartPre (docs/publicar.md)")

    # ------------------------------------------------------------ estado

    def esperadas(self) -> list[Sala]:
        return [s for s in self.salas.salas.values() if s.ocupada]

    def publico(self) -> dict[str, Any] | None:
        if not self.pedido:
            return None
        return {"actualizar": self.pedido["actualizar"], "esperando": len(self.esperadas())}

    def ultima_actualizacion(self) -> dict[str, Any] | None:
        """Lo que dejó escrito actualizar.sh la última vez (si alguna vez corrió)."""
        if self._sin_instalar:
            return {"estado": "sin_instalar"}
        if self.datos:
            with contextlib.suppress(OSError, ValueError):
                return json.loads((self.datos / "actualizacion.json").read_text(encoding="utf-8"))
        return None

    # ---------------------------------------------------------- acciones

    def pedir(self, quien: str, actualizar: bool) -> None:
        self.pedido = {"por": quien, "actualizar": actualizar}
        self.salas.pausadas = True
        bitacora.warning(
            "REINICIO pedido por %s%s: se espera a %d partidas.",
            quien,
            " (con actualización)" if actualizar else "",
            len(self.esperadas()),
        )
        if self._tarea is None or self._tarea.done():
            self._tarea = asyncio.create_task(self._vigilar())

    def cancelar(self, quien: str) -> None:
        if self._tarea and not self._tarea.done():
            self._tarea.cancel()
        self.pedido = None
        self.salas.pausadas = False
        bitacora.warning("REINICIO cancelado por %s.", quien)

    def ahora(self) -> None:
        """Sin esperar a nadie (las partidas en juego se cortan)."""
        if self._tarea and not self._tarea.done():
            self._tarea.cancel()
        self._tarea = asyncio.create_task(self._cerrar())

    async def _vigilar(self) -> None:
        while self.esperadas():
            await asyncio.sleep(1)
        await self._cerrar()

    async def _cerrar(self) -> None:
        await asyncio.sleep(self.pausa)
        if self.pedido is None or self.apagar is None:
            return
        if self.pedido["actualizar"] and self.datos:
            (self.datos / "actualizar").write_text(json.dumps({"fecha": time.time()}), encoding="utf-8")
        bitacora.warning("REINICIO: cerrando el servidor%s.", " para actualizarlo" if self.pedido["actualizar"] else "")
        self.codigo_salida = CODIGO_REINICIO
        self.apagar()
