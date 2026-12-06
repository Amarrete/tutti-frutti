import pytest

from tutti_frutti.categorias import BANCO
from tutti_frutti.partida import ErrorJuego

IDS = [c.id for c in BANCO]


def test_draft_normal_cada_uno_elige_su_parte(nueva):
    partida, ids = nueva(3, modo_categorias="draft", minimo_categorias=8)
    partida.empezar(ids[0])
    assert partida.fase == "draft"
    assert [partida.cupo(j) for j in ids] == [3, 3, 3]
    partida.elegir_categoria(ids[1], "animal")
    with pytest.raises(ErrorJuego):
        partida.elegir_categoria(ids[2], "animal")  # la primera que la toma la bloquea
    libres = iter(c for c in IDS if c != "animal")
    for jugador in ids:
        while partida.puede_elegir(jugador):
            partida.elegir_categoria(jugador, next(libres))
    assert partida.fase == "sorteo"
    assert len(partida.categorias) == 9


def test_exceso_rapidos_los_primeros_eligen_dos(nueva):
    partida, ids = nueva(7, modo_categorias="draft", minimo_categorias=10, exceso_draft="rapidos")
    partida.empezar(ids[0])
    assert partida.objetivo_draft() == 12
    libres = iter(IDS)
    for jugador in ids[:5]:  # los cinco rápidos eligen dos cada uno
        partida.elegir_categoria(jugador, next(libres))
        partida.elegir_categoria(jugador, next(libres))
    assert not partida.puede_elegir(ids[0])  # quedan 2 lugares para los 2 que no eligieron
    partida.elegir_categoria(ids[5], next(libres))
    partida.elegir_categoria(ids[6], next(libres))
    assert partida.fase == "sorteo" and len(partida.categorias) == 12


def test_exceso_game_master_completa(nueva):
    partida, ids = nueva(7, modo_categorias="draft", minimo_categorias=10, exceso_draft="game_master")
    partida.empezar(ids[0])
    assert partida.cupo(ids[0]) == 4 and partida.cupo(ids[1]) == 1
    libres = iter(IDS)
    for jugador in ids:
        while partida.puede_elegir(jugador):
            partida.elegir_categoria(jugador, next(libres))
    assert partida.fase == "sorteo" and len(partida.categorias) == 10


def test_exceso_inventar(nueva):
    partida, ids = nueva(7, modo_categorias="draft", minimo_categorias=10, exceso_draft="inventar")
    with pytest.raises(ErrorJuego):
        partida.empezar(ids[0])  # faltan las inventadas
    partida.config.categorias_propias = ["Postre", "Superhéroe", "Juguete"]
    partida.empezar(ids[0])
    libres = iter(IDS)
    for jugador in ids:
        partida.elegir_categoria(jugador, next(libres))
    assert partida.fase == "sorteo"
    assert [c.es for c in partida.categorias[7:]] == ["Postre", "Superhéroe", "Juguete"]
