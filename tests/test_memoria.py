import asyncio

from tutti_frutti.config import Config
from tutti_frutti.memoria import Memoria
from tutti_frutti.partida import DURACION_RUEDA
from tutti_frutti.servidor.sala import Sala


def test_guardar_y_buscar_sin_tildes_ni_mayusculas():
    memoria = Memoria(":memory:")
    assert memoria.buscar("es", "pais", "Perú") is None
    memoria.guardar("es", "pais", "Perú", True, "votos")
    assert memoria.buscar("es", "pais", "peru") is True
    assert memoria.buscar("en", "pais", "Peru") is None  # otro idioma
    memoria.guardar("es", "fruta_verdura", "Vanana", False, "ollama")
    assert memoria.buscar("es", "fruta_verdura", "vanana") is False
    memoria.guardar("es", "fruta_verdura", "Vanana", False, "memoria")
    assert memoria.cantidad() == 2


def test_ambos_idiomas_vale_lo_aprobado_en_cualquiera():
    memoria = Memoria(":memory:")
    memoria.guardar("en", "cosa", "Chair", True, "votos")
    memoria.guardar("es", "cosa", "Chair", False, "votos")
    assert memoria.buscar("ambos", "cosa", "chair") is True
    assert memoria.buscar("es", "cosa", "chair") is False


def test_la_sala_recuerda_entre_rondas(reloj):
    memoria = Memoria(":memory:")
    juzgadas = []

    class JuezFalso:
        async def juzgar(self, categoria, letra, idioma, palabras, solo_categoria=False):
            juzgadas.extend(palabras)
            return [True] * len(palabras)

    config = Config(validacion="ollama", categorias=["nombre", "animal", "color", "pais", "cosa"], rondas=2)
    sala = Sala("ABCD", config, JuezFalso(), None, memoria)
    p = sala.partida
    p.reloj = reloj
    gm = p.agregar_jugador("Hugo", es_gm=True)
    otro = p.agregar_jugador("Gaby")

    async def ronda(texto_animal: str, votar_en_contra: bool) -> None:
        reloj.avanzar(DURACION_RUEDA)
        p.tick()
        p.escribir(gm.id, "animal", [p.letra + texto_animal])
        reloj.avanzar(1000)
        p.tick()
        await sala._validar()
        if votar_en_contra:
            p.impugnar(otro.id, [gm.id, "animal", 0])
            p.votar(otro.id, [gm.id, "animal", 0], False)
        await sala.manejar(gm, {"tipo": "cerrar_validacion"})

    async def jugar() -> None:
        await sala.manejar(gm, {"tipo": "empezar"})
        await ronda("aaa", votar_en_contra=True)  # Ollama dijo que sí, pero la votación la tiró
        letra = p.letra
        assert memoria.buscar("es", "animal", letra + "aaa") is False
        await sala.manejar(gm, {"tipo": "siguiente"})
        p.letra = letra  # misma letra para probar que se acuerda
        p.reloj = reloj
        await ronda("aaa", votar_en_contra=False)

    asyncio.run(jugar())
    assert len(juzgadas) == 1  # la segunda vez salió de la memoria
    assert p.fuentes == {(gm.id, "animal", 0): "memoria"}
    assert p.hojas[gm.id].total == 0
