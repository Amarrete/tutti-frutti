import random

import pytest

from tutti_frutti.config import Config, ErrorConfig
from tutti_frutti.letras import letras_de_la_rueda, sortear
from tutti_frutti.textos import empieza_con, normalizar


def test_normalizar_tildes_mayusculas_y_espacios():
    assert normalizar("  Perú ") == normalizar("peru") == "peru"
    assert normalizar("Buenos   Aires") == "buenos aires"
    assert normalizar("Ñandú") == "ñandu"  # la Ñ es otra letra


def test_empieza_con():
    assert empieza_con("Árbol", "A")
    assert not empieza_con("Ñandú", "N")
    assert empieza_con("ñandú", "Ñ")
    assert not empieza_con("   ", "A")


def test_letras_de_la_rueda():
    assert "Ñ" in letras_de_la_rueda("es", True)
    assert "Ñ" not in letras_de_la_rueda("es", False)
    assert "Ñ" not in letras_de_la_rueda("ambos", True)
    assert "W" in letras_de_la_rueda("en", False)
    assert "W" not in letras_de_la_rueda("es", False)


def test_sortear_no_repite_hasta_agotar():
    rng = random.Random(1)
    letras = ("A", "B", "C")
    usadas: list[str] = []
    for _ in range(3):
        usadas.append(sortear(letras, usadas, rng))
    assert sorted(usadas) == ["A", "B", "C"]
    assert sortear(letras, usadas, rng) in letras


@pytest.mark.parametrize(
    "opciones",
    [
        {"respuestas": "otro"},
        {"categorias": ["nombre", "animal"]},
        {"categorias": ["nombre", "nombre", "animal", "color", "cosa"]},
        {"categorias": ["inventada", "animal", "color", "cosa", "pais"]},
        {"cuenta_regresiva": 4},
        {"modo_categorias": "draft", "minimo_categorias": 13},
        {"cualquiera": 1},
    ],
)
def test_config_invalida(opciones):
    with pytest.raises(ErrorConfig):
        Config.desde(opciones)


def test_config_con_propias():
    config = Config.desde({"categorias": ["nombre", "animal", "color", "cosa"], "categorias_propias": [" Postre  "]})
    assert config.categorias_propias == ["Postre"]
