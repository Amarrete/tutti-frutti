from tutti_frutti.puntaje import puntuar


def validas(respuestas, invalidas=()):
    return {
        (j, c, i): (j, c, i) not in invalidas
        for j, hoja in respuestas.items()
        for c, textos in hoja.items()
        for i, _ in enumerate(textos)
    }


def test_unica_repetida_y_unico_en_la_categoria():
    respuestas = {
        "a": {"fruta": ["Banana"], "pais": ["Perú"]},
        "b": {"fruta": ["Batata"], "pais": ["peru"]},
        "c": {"fruta": [], "pais": ["Bolivia"]},
    }
    hojas = puntuar(["a", "b", "c"], ["fruta", "pais"], respuestas, validas(respuestas))
    # fruta: a y b tienen respuestas distintas -> 10 cada uno. país: Perú repetida (sin tilde) -> 5
    assert hojas["a"].total == 15
    assert hojas["b"].total == 15
    assert hojas["c"].total == 10


def test_unico_jugador_con_respuesta_valida_suma_20():
    respuestas = {"a": {"color": ["Bordó"]}, "b": {"color": ["Vanana"]}}
    hojas = puntuar(["a", "b"], ["color"], respuestas, validas(respuestas, {("b", "color", 0)}))
    assert hojas["a"].total == 20
    assert hojas["b"].total == 0


def test_moderno_cada_respuesta_vale_un_punto_menos():
    respuestas = {"a": {"animal": ["Burro", "Ballena", "Bisonte"]}, "b": {"animal": ["Ballena"]}}
    hojas = puntuar(["a", "b"], ["animal"], respuestas, validas(respuestas))
    assert [r.puntos for r in hojas["a"].detalle["animal"]] == [10, 4, 8]  # Ballena repetida: 5 - 1
    assert hojas["b"].total == 5


def test_basta_moderno_penaliza_vacias_e_invalidas():
    respuestas = {"a": {"x": ["Ala"], "y": [], "z": ["Axx"]}, "b": {"x": ["Ajo"], "y": ["Ave"], "z": ["Asa"]}}
    hojas = puntuar(
        ["a", "b"],
        ["x", "y", "z"],
        respuestas,
        validas(respuestas, {("a", "z", 0)}),
        basta_por="a",
        penalizacion_basta=5,
    )
    assert hojas["a"].penalizacion == 10
    assert hojas["a"].total == 10 - 10
