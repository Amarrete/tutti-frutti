"""Puntaje de una ronda.

- 20 si sos el único jugador con alguna respuesta válida en la categoría.
- 10 por respuesta válida que nadie más escribió; 5 si otro jugador la repitió.
- 0 si está vacía o es inválida (las faltas de ortografía son inválidas; las tildes, opcionales).
- Modo moderno: cada respuesta válida de una categoría vale un punto menos que la anterior
  (10, 9, 8... o 5, 4, 3...), nunca menos de 1.
- Basta moderno: quien lo cantó pierde `penalizacion_basta` por cada categoría vacía y por cada
  respuesta inválida.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .textos import normalizar

UNICO_EN_CATEGORIA = 20
UNICA = 10
REPETIDA = 5

Clave = tuple[str, str, int]  # (jugador, categoría, índice de la respuesta)


@dataclass
class Corregida:
    texto: str
    valida: bool
    puntos: int
    repetida: bool = False

    def publica(self) -> dict:
        return {"texto": self.texto, "valida": self.valida, "puntos": self.puntos, "repetida": self.repetida}


@dataclass
class Hoja:
    total: int = 0
    penalizacion: int = 0
    detalle: dict[str, list[Corregida]] = field(default_factory=dict)

    def publica(self) -> dict:
        return {
            "total": self.total,
            "penalizacion": self.penalizacion,
            "detalle": {c: [r.publica() for r in rs] for c, rs in self.detalle.items()},
        }


def puntuar(
    jugadores: list[str],
    categorias: list[str],
    respuestas: dict[str, dict[str, list[str]]],
    validez: dict[Clave, bool],
    basta_por: str | None = None,
    penalizacion_basta: int = 0,
) -> dict[str, Hoja]:
    hojas = {j: Hoja() for j in jugadores}
    for categoria in categorias:
        validas = {
            j: [
                normalizar(texto)
                for i, texto in enumerate(respuestas.get(j, {}).get(categoria, []))
                if validez.get((j, categoria, i), False)
            ]
            for j in jugadores
        }
        con_validas = [j for j in jugadores if validas[j]]
        cuantos = Counter(clave for j in jugadores for clave in set(validas[j]))
        for j in jugadores:
            corregidas: list[Corregida] = []
            orden = 0
            for i, texto in enumerate(respuestas.get(j, {}).get(categoria, [])):
                if not validez.get((j, categoria, i), False):
                    corregidas.append(Corregida(texto, False, 0))
                    continue
                repetida = cuantos[normalizar(texto)] > 1
                if len(con_validas) == 1:
                    base = UNICO_EN_CATEGORIA
                else:
                    base = REPETIDA if repetida else UNICA
                corregidas.append(Corregida(texto, True, max(base - orden, 1), repetida))
                orden += 1
            hojas[j].detalle[categoria] = corregidas
            hojas[j].total += sum(c.puntos for c in corregidas)
    if basta_por in hojas and penalizacion_basta:
        hoja = hojas[basta_por]
        faltas = sum(1 for rs in hoja.detalle.values() if not rs)
        faltas += sum(1 for rs in hoja.detalle.values() for r in rs if not r.valida)
        hoja.penalizacion = faltas * penalizacion_basta
        hoja.total -= hoja.penalizacion
    return hojas
