import time

from fastapi.testclient import TestClient

from tutti_frutti.servidor.app import crear_app

CINCO = ["nombre", "animal", "color", "pais", "cosa"]


def recibir_hasta(ws, condicion, intentos=20):
    for _ in range(intentos):
        mensaje = ws.receive_json()
        if condicion(mensaje):
            return mensaje
    raise AssertionError("no llegó el mensaje esperado")


def test_crear_unirse_y_jugar_una_ronda():
    app = crear_app(cliente=None)
    with TestClient(app) as cliente:
        assert cliente.get("/api/categorias").json()["clasicas"][:2] == ["nombre", "apellido"]
        r = cliente.post("/api/salas", json={"nombre": "Hugo", "config": {"categorias": ["x"]}})
        assert r.status_code == 422

        gm = cliente.post("/api/salas", json={"nombre": "Hugo", "config": {"categorias": CINCO, "rondas": 1}}).json()
        codigo = gm["codigo"]
        assert cliente.get(f"/api/salas/{codigo.lower()}").json()["jugadores"] == ["Hugo"]
        gaby = cliente.post(f"/api/salas/{codigo}/jugadores", json={"nombre": "Gaby"}).json()
        assert cliente.post(f"/api/salas/{codigo}/jugadores", json={"nombre": "gaby"}).status_code == 409

        sala = app.state.salas.buscar(codigo)
        with (
            cliente.websocket_connect(f"/ws/{codigo}?token={gm['token']}") as ws_gm,
            cliente.websocket_connect(f"/ws/{codigo}?token={gaby['token']}") as ws_gaby,
        ):
            ws_gaby.send_json({"tipo": "empezar"})
            assert recibir_hasta(ws_gaby, lambda m: m["tipo"] == "error")["mensaje"].startswith("Solo el game")

            ws_gm.send_json({"tipo": "empezar"})
            estado = recibir_hasta(ws_gm, lambda m: m.get("fase") == "sorteo")
            letra = estado["letra"]
            sala.partida.inicio_escritura = time.time()  # que no gire la rueda los 6 segundos
            sala.partida.fin_escritura = sala.partida.inicio_escritura + 60
            recibir_hasta(ws_gm, lambda m: m.get("fase") == "escritura")
            for categoria in CINCO:
                ws_gm.send_json({"tipo": "escribir", "categoria": categoria, "textos": [f"{letra}aaa"]})
            ws_gm.send_json({"tipo": "basta"})
            estado = recibir_hasta(ws_gaby, lambda m: m.get("basta_por") == gm["jugador"])
            assert "mis_respuestas" in estado and estado["mis_respuestas"]["animal"] == []
            sala.partida.fin_escritura = time.time()
            estado = recibir_hasta(ws_gaby, lambda m: m.get("fase") == "validacion")
            assert len(estado["respuestas"]) == 5
            ws_gaby.send_json({"tipo": "votar", "clave": [gm["jugador"], "animal", 0], "valida": False})
            ws_gaby.send_json({"tipo": "listo"})
            ws_gm.send_json({"tipo": "listo"})
            estado = recibir_hasta(ws_gm, lambda m: m.get("fase") == "resultados")
            assert estado["hojas"][gm["jugador"]]["total"] == 80  # 4 únicas de 20, animal invalidada


def test_token_invalido_se_rechaza():
    app = crear_app(cliente=None)
    with TestClient(app) as cliente:
        gm = cliente.post("/api/salas", json={"nombre": "Hugo"}).json()
        try:
            with cliente.websocket_connect(f"/ws/{gm['codigo']}?token=otro") as ws:
                ws.receive_json()
            raise AssertionError("debería haber cerrado")
        except Exception as e:  # WebSocketDisconnect
            assert getattr(e, "code", None) == 4404
