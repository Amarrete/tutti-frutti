import asyncio
import json
from pathlib import Path

import httpx
import pytest

from tutti_frutti.categorias import POR_ID
from tutti_frutti.validacion import prechequear
from tutti_frutti.validacion.democracia import Votacion
from tutti_frutti.validacion.diccionario import Diccionarios
from tutti_frutti.validacion.ollama import JuezOllama, interpretar

CARPETA = Path(__file__).resolve().parents[1] / "diccionarios"


def test_prechequeo_descarta_vacias_letra_y_repetidas_propias():
    veredictos = prechequear({"a": {"animal": ["Burro", "burro", "Gato", ""]}}, "B")
    assert [veredictos[("a", "animal", i)] for i in range(4)] == [None, False, False, False]


def test_votacion_empate_favorece_al_jugador():
    votacion = Votacion()
    clave = ("a", "animal", 0)
    assert votacion.resultado(clave)
    votacion.votar(clave, "b", False)
    votacion.votar(clave, "c", True)
    assert votacion.resultado(clave)
    votacion.votar(clave, "d", False)
    assert not votacion.resultado(clave)
    with pytest.raises(ValueError):
        votacion.votar(clave, "a", True)


@pytest.mark.skipif(not (CARPETA / "es_AR.dic").exists(), reason="faltan los diccionarios")
def test_diccionario_tildes_opcionales_y_faltas():
    d = Diccionarios(CARPETA)
    animal, pais = POR_ID["animal"], POR_ID["pais"]
    assert d.juzgar("Ballena", animal, "es")
    assert d.juzgar("pinguino", animal, "es")  # pingüino
    assert d.juzgar("Peru", POR_ID["cosa"], "es")  # Perú sin tilde
    assert d.juzgar("Vanana", POR_ID["fruta_verdura"], "es") is False
    assert d.juzgar("Brasil", pais, "es") is None  # nombre propio: a votación
    assert d.juzgar("Whale", animal, "es") is False
    assert d.juzgar("Whale", animal, "ambos")
    assert d.juzgar("oso hormiguero", animal, "es")


def test_interpretar_respuesta_de_ollama():
    contenido = json.dumps(
        {"respuestas": [{"palabra": "Banana", "valida": True}, {"palabra": "Vanana", "valida": False}]}
    )
    assert interpretar(contenido, ["Banana", "Vanana", "Otra"]) == [True, False, None]
    assert interpretar("esto no es json", ["x"]) == [None]


def test_juez_ollama_con_servidor_falso():
    pedidos = []

    def responder(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "nomic-embed-text"}, {"name": "gemma2:9b"}]})
        cuerpo = json.loads(request.content)
        pedidos.append(cuerpo)
        contenido = json.dumps({"respuestas": [{"palabra": "Banana", "valida": True}]})
        return httpx.Response(200, json={"message": {"content": contenido}})

    juez = JuezOllama("http://ollama", transporte=httpx.MockTransport(responder))
    assert asyncio.run(juez.juzgar("Fruta", "B", "es", ["Banana"])) == [True]
    assert pedidos[0]["model"] == "gemma2:9b"
    assert pedidos[0]["options"]["temperature"] == 0


def test_juez_ollama_caido_manda_todo_a_votacion():
    def caido(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no hay nadie")

    juez = JuezOllama("http://ollama", modelo="x", transporte=httpx.MockTransport(caido))
    assert asyncio.run(juez.juzgar("Fruta", "B", "es", ["Banana", "Batata"])) == [None, None]
