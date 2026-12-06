"""Votación: cada jugador vota las respuestas de los demás.

Una respuesta se invalida si hay más votos en contra que a favor; el empate (o nadie votó)
favorece al jugador.
"""

from __future__ import annotations

from ..puntaje import Clave


class Votacion:
    def __init__(self) -> None:
        self.votos: dict[Clave, dict[str, bool]] = {}

    def votar(self, clave: Clave, votante: str, valida: bool) -> None:
        if clave[0] == votante:
            raise ValueError("no se puede votar la respuesta propia")
        self.votos.setdefault(clave, {})[votante] = valida

    def resultado(self, clave: Clave) -> bool:
        votos = self.votos.get(clave, {})
        contra = sum(1 for v in votos.values() if not v)
        return contra <= len(votos) - contra

    def publica(self, clave: Clave) -> dict:
        votos = self.votos.get(clave, {})
        return {"a_favor": sum(votos.values()), "en_contra": sum(1 for v in votos.values() if not v)}
