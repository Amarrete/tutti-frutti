"""Las rondas en el registro, las estadísticas por categoría y la limpieza de palabras."""

import asyncio
import sqlite3
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from tutti_frutti import palabras
from tutti_frutti.config import Config
from tutti_frutti.estadisticas import calcular
from tutti_frutti.memoria import Memoria
from tutti_frutti.partida import DURACION_RUEDA
from tutti_frutti.registro import Registro
from tutti_frutti.servidor.acceso import AccesoCloudflare
from tutti_frutti.servidor.app import crear_app
from tutti_frutti.servidor.sala import Sala

from .test_admin import CLAVE, GABY, HUGO

CATEGORIAS = ["animal", "cosa", "color", "pais", "insulto"]


@pytest.fixture
def bases():
    return Memoria(":memory:"), Registro(":memory:")


def _jugar(bases, reloj, hojas, categorias=CATEGORIAS, propias=("Cosas de Playa",), antes_de_cerrar=lambda: None):
    """Una ronda entera en democracia. `hojas`: por jugador, el final de cada respuesta (se le antepone la letra)."""
    memoria, registro = bases
    config = Config(categorias=list(categorias), categorias_propias=list(propias), rondas=1)
    sala = Sala("ABCD", config, None, None, memoria, registro)
    p = sala.partida
    p.reloj = reloj
    gente = [p.agregar_jugador(f"J{i}", es_gm=i == 0) for i in range(len(hojas))]

    async def ronda():
        await sala.manejar(gente[0], {"tipo": "empezar"})
        p.letra = "M"
        reloj.avanzar(DURACION_RUEDA)
        p.tick()
        for j, hoja in zip(gente, hojas, strict=True):
            for categoria, texto in hoja.items():
                p.escribir(j.id, categoria, [texto])
        reloj.avanzar(1000)
        p.tick()
        antes_de_cerrar()
        await sala.manejar(gente[0], {"tipo": "cerrar_validacion"})
        await sala.manejar(gente[0], {"tipo": "siguiente"})

    asyncio.run(ronda())
    assert p.fase == "final"
    return p, gente


def _filas(registro):
    return {(f["jugador"], f["categoria"]): f for f in registro._db.execute("SELECT * FROM respuestas")}


def test_se_guarda_la_ronda_y_se_cuenta_por_categoria(bases, reloj):
    _, registro = bases
    _, (a, b) = _jugar(bases, reloj, [{"animal": "Mono", "cosa": "Zapato", "propia_0": "Malla"}, {"animal": "Mula"}])
    filas = _filas(registro)
    assert len(filas) == 12  # 2 jugadores por 6 categorías, también las vacías
    assert (filas[a.id, "animal"]["clave"], filas[a.id, "animal"]["valida"]) == ("mono", 1)
    assert filas[a.id, "cosa"]["fuente"] == "descartada" and filas[a.id, "cosa"]["texto"] == "Zapato"
    assert filas[b.id, "cosa"]["fuente"] == "vacia" and filas[b.id, "cosa"]["texto"] is None

    _jugar(bases, reloj, [{"animal": "Mono"}, {}], propias=["cosas de playa"])
    por_id = {c["categoria"]["id"]: c for c in calcular(registro)["categorias"]}
    animal = por_id["animal"]
    assert [animal[k] for k in ("partidas", "rondas", "hojas", "aciertos", "vacias")] == [2, 2, 4, 3, 1]
    cosa = por_id["cosa"]
    assert [cosa[k] for k in ("hojas", "aciertos", "vacias")] == [4, 0, 3]
    playa = por_id["propia:cosas de playa"]  # la misma aunque cambien las mayúsculas
    assert playa["partidas"] == 2 and playa["categoria"]["es"].casefold() == "cosas de playa"
    # fuera del período no se cuentan
    assert calcular(registro, ahora=datetime(2100, 1, 1, tzinfo=UTC))["categorias"] == []


def test_varias_respuestas_cuentan_como_una_hoja(bases, reloj, nueva):
    _, registro = bases
    partida, (gm, _) = nueva(2, categorias=CATEGORIAS, respuestas="moderno")
    pid = registro.empezar("ABCD", partida)
    partida.empezar(gm)
    partida.letra = "M"
    reloj.avanzar(DURACION_RUEDA)
    partida.tick()
    partida.escribir(gm, "animal", ["Mono", "", "Mula", "Oso"])
    reloj.avanzar(1000)
    partida.tick()
    partida.cerrar_validacion(gm)
    registro.ronda(pid, partida)
    (animal,) = (c for c in registro.categorias("") if c["categoria"] == "animal")
    assert (animal["hojas"], animal["aciertos"], animal["vacias"]) == (2, 1, 1)
    assert {p["clave"] for p in registro.palabras()} == {"mono", "mula", "oso"}


def test_lista_de_palabras(bases, reloj):
    memoria, registro = bases
    memoria.guardar("es", "animal", "Mono", True, "votos")  # de antes de que se guardaran las rondas
    _jugar(bases, reloj, [{"animal": "Mono", "cosa": "Zapato", "propia_0": "Malla"}, {"cosa": "Mono"}])
    d = palabras.listar(memoria, registro)
    assert [(p["texto"], p["veces"]) for p in d["palabras"]] == [("Mono", 3), ("Malla", 1), ("Zapato", 1)]
    assert {u["categoria"]["id"] for u in d["palabras"][0]["usos"]} == {"animal", "cosa"}
    assert [p["clave"] for p in palabras.listar(memoria, registro, "MÓN")["palabras"]] == ["mono"]
    assert [p["clave"] for p in palabras.listar(memoria, registro, filtro="invalidas")["palabras"]] == ["zapato"]


def test_olvidar_no_cambia_las_estadisticas(bases, reloj):
    memoria, registro = bases
    _jugar(bases, reloj, [{"animal": "Mono", "propia_0": "Mono"}, {"insulto": "Mono"}])
    antes = registro.categorias("")
    palabras.olvidar(memoria, registro, ["MONO"])
    assert palabras.listar(memoria, registro)["palabras"] == []
    assert registro.categorias("") == antes
    assert memoria.buscar("es", "animal", "mono") is None  # se juzga de nuevo


def test_bloquear(bases, reloj):
    memoria, registro = bases
    hojas = [{"animal": "Mono", "propia_0": "Mono", "cosa": "Mesa"}, {"insulto": "Mono"}]
    _jugar(bases, reloj, hojas)
    palabras.bloquear(memoria, registro, [" Móno ", ""])
    d = palabras.listar(memoria, registro)
    assert d["bloqueadas"] == [{"clave": "mono", "texto": "Móno"}]
    # solo queda en Insulto
    assert {p["clave"]: [u["categoria"]["id"] for u in p["usos"]] for p in d["palabras"]} == {
        "mesa": ["cosa"],
        "mono": ["insulto"],
    }

    p, (a, b) = _jugar(bases, reloj, hojas)
    assert (p.hojas[a.id].total, p.hojas[b.id].total) == (20, 20)  # la mesa y el insulto
    filas = _filas(registro)
    for categoria in ("animal", "propia:cosas de playa"):
        assert filas[a.id, categoria]["fuente"] == "bloqueada" and filas[a.id, categoria]["texto"] is None
    assert memoria.buscar("es", "animal", "mono") is None
    assert memoria.buscar("es", "insulto", "mono") is True

    memoria.desbloquear(["mono"])
    p, (a, _) = _jugar(bases, reloj, hojas)
    assert p.hojas[a.id].total == 60 and memoria.bloqueadas() == []


def test_bloquear_mientras_se_corrige(bases, reloj):
    memoria, registro = bases
    _jugar(
        bases,
        reloj,
        [{"animal": "Mono"}, {}],
        antes_de_cerrar=lambda: palabras.bloquear(memoria, registro, ["mono"]),
    )
    assert palabras.listar(memoria, registro)["palabras"] == []


def test_la_respuesta_bloqueada_no_va_a_votacion(bases, reloj):
    memoria, registro = bases
    memoria.bloquear(["mono"])
    p, (a, _) = _jugar(bases, reloj, [{"animal": "Mono"}, {}])
    assert p.prohibidas == {(a.id, "animal", 0)}
    assert not p.a_votacion((a.id, "animal", 0))


def test_bases_de_la_version_anterior(tmp_path):
    """Las que ya están en el servidor: se agregan las tablas nuevas y lo guardado sigue."""
    db = sqlite3.connect(tmp_path / "memoria.sqlite")
    db.execute(
        "CREATE TABLE palabras (idioma TEXT NOT NULL, categoria TEXT NOT NULL, clave TEXT NOT NULL,"
        " texto TEXT NOT NULL, valida INTEGER NOT NULL, fuente TEXT NOT NULL, veces INTEGER NOT NULL DEFAULT 1,"
        " actualizada TEXT NOT NULL, PRIMARY KEY (idioma, categoria, clave))"
    )
    db.execute("INSERT INTO palabras VALUES ('es', 'animal', 'mono', 'Mono', 1, 'votos', 4, '2026-12-01')")
    db.commit()
    db.close()
    memoria = Memoria(tmp_path / "memoria.sqlite")
    assert memoria.buscar("es", "animal", "mono") is True
    memoria.bloquear(["mono"])
    otra = Memoria(tmp_path / "memoria.sqlite")  # al reiniciar sigue bloqueada
    assert otra.bloqueada("animal", "Mono") and not otra.bloqueada("insulto", "Mono")
    assert otra.cantidad() == 0


def test_api_de_palabras(bases):
    memoria, registro = bases
    memoria.guardar("es", "animal", "Mono", True, "votos")
    memoria.guardar("es", "animal", "Mula", True, "votos")
    acceso = AccesoCloudflare("equipo", "aud-tutti", clave_publica=CLAVE.public_key())
    app = crear_app(cliente=None, memoria=memoria, registro=registro, acceso=acceso, admins=["hugo@example.com"])
    with TestClient(app) as c:
        for h in ({}, GABY):
            assert c.get("/api/admin/palabras", headers=h).status_code == 403
            for accion in ("olvidar", "bloquear", "desbloquear"):
                r = c.post(f"/api/admin/palabras/{accion}", json={"palabras": ["mono"]}, headers=h)
                assert r.status_code == 403
        assert memoria.cantidad() == 2

        def lista():
            return c.get("/api/admin/palabras", headers=HUGO).json()

        assert lista()["total"] == 2
        c.post("/api/admin/palabras/olvidar", json={"palabras": ["mula"]}, headers=HUGO)
        c.post("/api/admin/palabras/bloquear", json={"palabras": ["mono"]}, headers=HUGO)
        assert (lista()["palabras"], len(lista()["bloqueadas"])) == ([], 1)
        c.post("/api/admin/palabras/desbloquear", json={"palabras": ["mono"]}, headers=HUGO)
        assert lista()["bloqueadas"] == []
        assert c.get("/api/admin/palabras?filtro=x", headers=HUGO).status_code == 422
    with TestClient(crear_app(cliente=None, acceso=acceso, admins=["hugo@example.com"])) as c:
        assert c.get("/api/admin/palabras", headers=HUGO).status_code == 404
