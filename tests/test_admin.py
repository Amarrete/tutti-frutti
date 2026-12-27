"""La página de administración: quién entra, qué ve, el registro de partidas y el reinicio."""

import asyncio
import json
import re
import time
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from tutti_frutti import __version__
from tutti_frutti.config import Config
from tutti_frutti.estadisticas import calcular
from tutti_frutti.registro import Registro
from tutti_frutti.servidor.acceso import AccesoCloudflare
from tutti_frutti.servidor.app import crear_app
from tutti_frutti.servidor.reinicio import CODIGO_REINICIO
from tutti_frutti.servidor.sala import GRACIA_DESCONEXION, GRACIA_FINAL, Salas

CLAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
EMISOR = "https://equipo.cloudflareaccess.com"


def como(email, clave=CLAVE, aud="aud-tutti", vence=600):
    datos = {"email": email, "aud": aud, "iss": EMISOR, "exp": time.time() + vence}
    return {"cf-access-jwt-assertion": jwt.encode(datos, clave, algorithm="RS256")}


HUGO, GABY = como("Hugo@example.com"), como("gaby@example.com")


@pytest.fixture
def app(tmp_path):
    return crear_app(
        cliente=None,
        registro=Registro(":memory:"),
        acceso=AccesoCloudflare("equipo", "aud-tutti", clave_publica=CLAVE.public_key()),
        admins=["hugo@example.com"],
        datos=tmp_path,
    )


@pytest.fixture
def cliente(app):
    with TestClient(app) as c:
        yield c


def _sala(cliente, **config):
    gm = cliente.post("/api/salas", json={"nombre": "Hugui", "config": config}, headers=HUGO).json()
    otra = cliente.post(f"/api/salas/{gm['codigo']}/jugadores", json={"nombre": "Gaby"}, headers=GABY).json()
    return gm, otra


def _hasta(ws, condicion):
    for _ in range(30):
        if condicion(m := ws.receive_json()):
            return m
    raise AssertionError("no llegó el mensaje esperado")


def test_solo_entran_los_administradores(cliente):
    otra = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    falsos = [
        {},
        GABY,
        como("hugo@example.com", clave=otra),
        como("hugo@example.com", aud="otra-aplicacion"),
        como("hugo@example.com", vence=-60),
    ]
    for h in falsos:
        assert cliente.get("/api/admin", headers=h).status_code == 403
        assert cliente.get("/api/admin/estadisticas", headers=h).status_code == 403
        assert cliente.post("/api/admin/reinicio", json={}, headers=h).status_code == 403
        assert cliente.delete("/api/admin/reinicio", headers=h).status_code == 403
        assert cliente.get("/api/servidor", headers=h).json()["admin"] is False
    assert cliente.get("/api/admin", headers=HUGO).status_code == 200
    assert cliente.get("/api/servidor", headers=HUGO).json()["admin"] is True


def test_sin_access_no_hay_administrador():
    with TestClient(crear_app(cliente=None, admins=["hugo@example.com", ""])) as c:
        assert c.get("/api/admin", headers=HUGO).status_code == 403
        assert c.get("/api/servidor", headers=HUGO).json()["admin"] is False


def test_se_ven_las_partidas_con_apodo_y_mail(cliente, app):
    gm, otra = _sala(cliente)
    with (
        cliente.websocket_connect(f"/ws/{gm['codigo']}?token={gm['token']}") as ws,
        cliente.websocket_connect(f"/ws/{gm['codigo']}?token={otra['token']}") as ws_gaby,
    ):
        info = cliente.get("/api/admin", headers=HUGO).json()
        assert info["en_juego"] == [] and len(info["esperando"]) == 1
        ws.send_json({"tipo": "empezar"})
        vista = _hasta(ws_gaby, lambda m: m.get("fase") == "sorteo")
        assert "example.com" not in json.dumps(vista)  # los demás jugadores no ven los mails

        info = cliente.get("/api/admin", headers=HUGO).json()
        assert info["esperando"] == []
        (sala,) = info["en_juego"]
        assert [(j["nombre"], j["email"]) for j in sala["jugadores"]] == [
            ("Hugui", "hugo@example.com"),
            ("Gaby", "gaby@example.com"),
        ]
        assert "token" not in json.dumps(info)


def test_registro_y_estadisticas(cliente, app):
    gm, otra = _sala(cliente)
    with cliente.websocket_connect(f"/ws/{gm['codigo']}?token={gm['token']}") as ws:

        def jugar(rondas):
            ws.send_json({"tipo": "empezar"})
            _hasta(ws, lambda m: m.get("fase") == "sorteo")
            partida = app.state.salas.buscar(gm["codigo"]).partida
            if rondas:
                partida.historial.append({"ronda": 1, "letra": "A", "puntos": {}})
                partida.jugadores[otra["jugador"]].total = 50
            ws.send_json({"tipo": "terminar"})
            _hasta(ws, lambda m: m.get("fase") in ("final", "espera"))

        jugar(rondas=0)  # se cortó antes de la primera ronda: no cuenta como jugada
        jugar(rondas=1)
        d = cliente.get("/api/admin/estadisticas?periodo=dia&tz=America/Vancouver", headers=HUGO).json()
    assert d["contador"]["hoy"] == d["contador"]["total"] == 1
    assert d["resumen"]["partidas"] == 1 and d["resumen"]["cortadas"] == 1
    assert d["serie"][-1]["partidas"] == 1 and len(d["serie"]) == 30
    assert [(j["nombre"], j["email"], j["ganadas"]) for j in d["jugadores"]] == [
        ("Gaby", "gaby@example.com", 1),
        ("Hugui", "hugo@example.com", 0),
    ]
    assert cliente.get("/api/admin/estadisticas?periodo=siglo", headers=HUGO).status_code == 422


def test_cuentas_por_semana_y_zona_horaria():
    registro = Registro(":memory:")

    def partida(inicio, estado="terminada"):
        registro._db.execute(
            "INSERT INTO partidas (sala, inicio, fin, estado, rondas, config) VALUES ('A', ?, ?, ?, 5, '{}')",
            (inicio, inicio, estado),
        )

    from zoneinfo import ZoneInfo

    # el lunes 21/12/2026 a las 03:00 UTC, en Buenos Aires ya es lunes; en Vancouver todavía es domingo
    partida("2026-12-21T03:00:00+00:00")
    partida("2026-12-16T20:00:00+00:00")
    partida("2026-12-16T20:00:00+00:00", "cortada")
    partida("2026-11-10T20:00:00+00:00")
    ahora = datetime(2026, 12, 23, 12, tzinfo=UTC)
    ba = calcular(registro, "semana", ZoneInfo("America/Argentina/Buenos_Aires"), ahora)["contador"]
    va = calcular(registro, "semana", ZoneInfo("America/Vancouver"), ahora)["contador"]
    assert (ba["semana"], ba["semana_pasada"]) == (1, 1)
    assert (va["semana"], va["semana_pasada"]) == (0, 2)
    assert (ba["mes"], ba["mes_pasado"], ba["total"]) == (2, 1, 3)
    for periodo, n in (("dia", 30), ("semana", 26), ("mes", 12)):
        assert len({b["desde"] for b in calcular(registro, periodo, UTC, ahora)["serie"]}) == n


def test_las_que_quedaron_a_medias_se_cortan_al_arrancar(tmp_path, nueva):
    partida, _ = nueva(2)
    Registro(tmp_path / "p.sqlite").empezar("ABCD", partida)
    (fila,) = Registro(tmp_path / "p.sqlite").desde("")
    assert fila["estado"] == "cortada" and len(fila["participantes"]) == 2


def test_que_salas_espera_un_reinicio():
    async def probar():
        sala = Salas().crear(Config())
        assert not sala.ocupada  # sala de espera
        sala.partida.fase = "escritura"
        assert sala.ocupada  # se acaban de desconectar todos: se les da un rato para volver
        sala.ultima_actividad -= GRACIA_DESCONEXION + 1
        assert not sala.ocupada
        sala.conexiones["x"] = {object()}
        assert sala.ocupada
        sala.partida.fase, sala.terminada = "final", time.time()
        assert sala.ocupada  # están mirando el resultado
        sala.terminada -= GRACIA_FINAL + 1
        assert not sala.ocupada

    asyncio.run(probar())


def test_reinicio_espera_y_no_deja_empezar(cliente, app, tmp_path):
    apagados = []
    r = app.state.reinicio
    assert cliente.post("/api/admin/reinicio", json={}, headers=HUGO).status_code == 409  # sin systemd
    r.apagar, r.pausa = lambda: apagados.append(1), 0
    jugando, _ = _sala(cliente)
    esperando, _ = _sala(cliente)
    with (
        cliente.websocket_connect(f"/ws/{jugando['codigo']}?token={jugando['token']}") as ws,
        cliente.websocket_connect(f"/ws/{esperando['codigo']}?token={esperando['token']}") as ws2,
    ):
        ws.send_json({"tipo": "empezar"})
        _hasta(ws, lambda m: m.get("fase") == "sorteo")
        cliente.post("/api/admin/reinicio", json={"actualizar": True}, headers=HUGO)
        assert cliente.get("/api/servidor").json()["reinicio"] == {"actualizar": True, "esperando": 1}
        assert cliente.post("/api/salas", json={"nombre": "Ana"}).status_code == 409
        ws2.send_json({"tipo": "empezar"})
        assert "reiniciar" in _hasta(ws2, lambda m: m["tipo"] == "error")["mensaje"]

        assert cliente.delete("/api/admin/reinicio", headers=HUGO).status_code == 200
        assert cliente.post("/api/salas", json={"nombre": "Ana"}).status_code == 200
        assert not apagados and not (tmp_path / "actualizar").exists()

        cliente.post("/api/admin/reinicio", json={"actualizar": True}, headers=HUGO)
        time.sleep(0.1)
        assert not apagados  # sigue esperando
        ws.send_json({"tipo": "terminar"})  # sin rondas jugadas: vuelve a la sala de espera
        limite = time.monotonic() + 5
        while not apagados and time.monotonic() < limite:
            time.sleep(0.05)
    assert apagados == [1] and r.codigo_salida == CODIGO_REINICIO
    assert (tmp_path / "actualizar").exists()


def test_reiniciar_ya_no_espera(cliente, app, tmp_path):
    apagados = []
    app.state.reinicio.apagar, app.state.reinicio.pausa = lambda: apagados.append(1), 0
    gm, _ = _sala(cliente)
    with cliente.websocket_connect(f"/ws/{gm['codigo']}?token={gm['token']}") as ws:
        ws.send_json({"tipo": "empezar"})
        _hasta(ws, lambda m: m.get("fase") == "sorteo")
        cliente.post("/api/admin/reinicio", json={"ya": True}, headers=HUGO)
        time.sleep(0.3)
    assert apagados == [1]
    assert not (tmp_path / "actualizar").exists()  # reiniciar sin actualizar


def test_avisa_si_systemd_no_corre_el_script(tmp_path):
    (tmp_path / "actualizar").write_text("{}")
    r = crear_app(cliente=None, datos=tmp_path).state.reinicio
    assert r.ultima_actualizacion() == {"estado": "sin_instalar"}
    assert not (tmp_path / "actualizar").exists()


def test_todas_las_versiones_coinciden():
    """Si no coinciden, a todos les aparece siempre el aviso de "hay una versión nueva"."""
    raiz = Path(__file__).resolve().parents[1]
    assert tomllib.loads((raiz / "pyproject.toml").read_text())["project"]["version"] == __version__
    assert json.loads((raiz / "cliente/package.json").read_text())["version"] == __version__
    compilado = "".join(f.read_text() for f in (raiz / "cliente/dist/assets").glob("*.js"))
    assert re.search(rf"[\"'`]{re.escape(__version__)}[\"'`]", compilado), "falta npm run build"
