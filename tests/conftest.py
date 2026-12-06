import random

import pytest

from tutti_frutti.config import Config
from tutti_frutti.partida import Partida


class Reloj:
    def __init__(self, inicio: float = 1000.0):
        self.ahora = inicio

    def __call__(self) -> float:
        return self.ahora

    def avanzar(self, segundos: float) -> None:
        self.ahora += segundos


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def nueva(reloj):
    def crear(n: int = 3, **opciones) -> tuple[Partida, list[str]]:
        partida = Partida(Config.desde(opciones), rng=random.Random(7), reloj=reloj)
        ids = [partida.agregar_jugador("Hugo", es_gm=True).id]
        ids += [partida.agregar_jugador(f"Jugador {i}").id for i in range(1, n)]
        return partida, ids

    return crear
