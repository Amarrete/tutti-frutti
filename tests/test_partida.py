import pytest

from tutti_frutti.partida import DURACION_RUEDA, ErrorJuego

CINCO = ["nombre", "animal", "color", "pais", "cosa"]


def llenar(partida, jugador, textos):
    for categoria, texto in zip(CINCO, textos, strict=True):
        partida.escribir(jugador, categoria, [texto] if texto else [])


def hasta_escritura(partida, reloj):
    reloj.avanzar(DURACION_RUEDA)
    assert partida.tick()
    assert partida.fase == "escritura"


def test_ronda_completa_con_democracia(nueva, reloj):
    partida, (gm, b, c) = nueva(3, categorias=CINCO, rondas=1)
    with pytest.raises(ErrorJuego):
        partida.empezar(b)  # solo el game master
    partida.empezar(gm)
    assert partida.fase == "sorteo"
    letra = partida.letra
    with pytest.raises(ErrorJuego):
        partida.escribir(gm, "nombre", ["x"])  # todavía gira la rueda
    hasta_escritura(partida, reloj)

    palabra = f"{letra}xxx"
    llenar(partida, gm, [palabra] * 5)
    llenar(partida, b, [palabra, f"{letra}yyy", "", "", "Zzz"])
    with pytest.raises(ErrorJuego):
        partida.cantar_basta(b)  # basta clásico: hoja incompleta
    partida.cantar_basta(gm)
    assert partida.fin_escritura == reloj() + 3

    # durante la escritura nadie ve las respuestas ajenas
    vista = partida.vista(c)
    assert "respuestas" not in vista and vista["completadas"][b] == 3

    reloj.avanzar(3)
    assert partida.tick()
    assert partida.fase == "validacion" and not partida.validando
    assert partida.veredictos[(b, "cosa", 0)] is False  # no empieza con la letra
    assert partida.a_votacion((b, "animal", 0))

    with pytest.raises(ErrorJuego):
        partida.votar(b, [b, "animal", 0], True)  # la propia no
    partida.votar(gm, [b, "animal", 0], False)
    partida.votar(c, [b, "animal", 0], False)
    for jugador in (gm, b, c):
        partida.jugadores[jugador].conectado = True
    for jugador in (gm, b, c):
        partida.listo(jugador)
    assert partida.fase == "resultados"
    # nombre: gm y b repiten -> 5 cada uno; animal: b invalidada, gm único -> 20
    assert partida.hojas[gm].detalle["animal"][0].puntos == 20
    assert partida.hojas[b].detalle["nombre"][0].puntos == 5
    assert partida.hojas[b].total == 5
    partida.siguiente(gm)
    assert partida.fase == "final"
    partida.revancha(gm)
    assert partida.fase == "espera"


def test_el_reloj_de_arena_termina_la_ronda(nueva, reloj):
    partida, (gm, *_) = nueva(2, categorias=CINCO, vueltas=2, segundos_por_vuelta=20)
    partida.empezar(gm)
    hasta_escritura(partida, reloj)
    reloj.avanzar(39)
    assert not partida.tick()
    reloj.avanzar(1)
    assert partida.tick() and partida.fase == "validacion"


def test_basta_moderno_y_cuenta_regresiva_cero(nueva, reloj):
    partida, (gm, b) = nueva(2, categorias=CINCO, basta="moderno", cuenta_regresiva=0)
    partida.empezar(gm)
    hasta_escritura(partida, reloj)
    partida.cantar_basta(b)  # con la hoja vacía se puede
    assert partida.fase == "validacion"
    partida.cerrar_validacion(gm)
    assert partida.hojas[b].penalizacion == 25


def test_moderno_admite_varias_y_clasico_una(nueva, reloj):
    partida, (gm, b) = nueva(2, categorias=CINCO, respuestas="moderno")
    partida.empezar(gm)
    hasta_escritura(partida, reloj)
    partida.escribir(gm, "animal", ["a", "b", "", ""])
    assert partida.respuestas[gm]["animal"] == ["a", "b"]

    clasica, (gm2, _) = nueva(2, categorias=CINCO)
    clasica.empezar(gm2)
    hasta_escritura(clasica, reloj)
    clasica.escribir(gm2, "animal", ["a", "b"])
    assert clasica.respuestas[gm2]["animal"] == ["a"]


def test_gm_que_no_juega(nueva):
    partida, (gm, b, c) = nueva(3, categorias=CINCO, gm_juega=False)
    partida.empezar(gm)
    assert set(partida.respuestas) == {b, c}
    with pytest.raises(ErrorJuego):
        partida.escribir(gm, "animal", ["x"])


def test_validacion_automatica_e_impugnacion(nueva, reloj):
    partida, (gm, b) = nueva(2, categorias=CINCO, validacion="diccionario")
    partida.empezar(gm)
    hasta_escritura(partida, reloj)
    letra = partida.letra
    partida.escribir(gm, "animal", [f"{letra}aa"])
    partida.escribir(b, "animal", [f"{letra}bb"])
    reloj.avanzar(1000)
    partida.tick()
    assert partida.validando
    with pytest.raises(ErrorJuego):
        partida.votar(gm, [b, "animal", 0], False)
    pendientes = partida.pendientes_automaticos()
    assert len(pendientes["animal"]) == 2
    partida.aplicar_veredictos({(gm, "animal", 0): True, (b, "animal", 0): True})
    partida.impugnar(gm, [b, "animal", 0])
    partida.votar(gm, [b, "animal", 0], False)
    partida.cerrar_validacion(gm)
    assert partida.hojas[gm].total == 20 and partida.hojas[b].total == 0


def test_no_se_une_nadie_con_la_partida_empezada_ni_nombres_repetidos(nueva):
    partida, (gm, *_) = nueva(2, categorias=CINCO)
    with pytest.raises(ErrorJuego):
        partida.agregar_jugador("hugo")
    partida.empezar(gm)
    with pytest.raises(ErrorJuego):
        partida.agregar_jugador("Gaby")


def test_terminar_en_medio_de_una_ronda(nueva, reloj):
    partida, (gm, b) = nueva(2, categorias=CINCO, rondas=3)
    with pytest.raises(ErrorJuego):
        partida.terminar(gm)  # todavía no empezó
    partida.empezar(gm)
    hasta_escritura(partida, reloj)
    with pytest.raises(ErrorJuego):
        partida.terminar(b)  # solo el game master
    partida.terminar(gm)  # sin rondas jugadas: vuelve a la espera
    assert partida.fase == "espera" and partida.ronda == 0

    partida.empezar(gm)
    hasta_escritura(partida, reloj)
    letra = partida.letra
    llenar(partida, gm, [f"{letra}xxx"] * 5)
    partida.cantar_basta(gm)
    reloj.avanzar(10)
    partida.tick()
    partida.cerrar_validacion(gm)
    assert partida.fase == "resultados"
    total = partida.jugadores[gm].total
    partida.siguiente(gm)
    hasta_escritura(partida, reloj)
    partida.terminar(gm)  # la segunda ronda no cuenta
    assert partida.fase == "final" and partida.ronda == 1
    assert partida.jugadores[gm].total == total
    partida.revancha(gm)
    assert partida.fase == "espera"
