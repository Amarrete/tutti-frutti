"""Banco de categorías, con su nombre en cada idioma de pantalla.

`propia` marca las categorías de nombres propios (Nombre, País, Marca...): el diccionario no
sirve para ellas, así que con validación por diccionario pasan directo a votación.
"""

from __future__ import annotations

from dataclasses import dataclass

MINIMO = 5
MAXIMO = 12


@dataclass(frozen=True)
class Categoria:
    id: str
    es: str
    en: str
    propia: bool = False

    def nombre(self, idioma: str) -> str:
        return self.en if idioma == "en" else self.es

    def publica(self) -> dict:
        return {"id": self.id, "es": self.es, "en": self.en, "propia": self.propia}


BANCO: tuple[Categoria, ...] = (
    # las 10 clásicas
    Categoria("nombre", "Nombre", "First name", propia=True),
    Categoria("apellido", "Apellido", "Last name", propia=True),
    Categoria("animal", "Animal", "Animal"),
    Categoria("fruta_verdura", "Fruta o verdura", "Fruit or vegetable"),
    Categoria("color", "Color", "Color"),
    Categoria("pais", "País", "Country", propia=True),
    Categoria("ciudad", "Ciudad", "City", propia=True),
    Categoria("cosa", "Cosa", "Thing"),
    Categoria("comida", "Comida", "Food"),
    Categoria("marca", "Marca", "Brand", propia=True),
    # sugerencias
    Categoria("flor", "Flor", "Flower"),
    Categoria("profesion", "Profesión", "Job"),
    Categoria("deporte", "Deporte", "Sport"),
    Categoria("pelicula", "Película", "Movie", propia=True),
    Categoria("famoso", "Famoso", "Celebrity", propia=True),
    Categoria("cantante", "Cantante o banda", "Singer or band", propia=True),
    Categoria("club", "Club de fútbol", "Sports team", propia=True),
    Categoria("cuerpo", "Parte del cuerpo", "Body part"),
    Categoria("bebida", "Bebida", "Drink"),
    Categoria("instrumento", "Instrumento musical", "Musical instrument"),
    Categoria("ropa", "Prenda de ropa", "Clothing"),
    Categoria("verbo", "Verbo", "Verb"),
    Categoria("adjetivo", "Adjetivo", "Adjective"),
    Categoria("insulto", "Insulto", "Insult"),
)

CLASICAS: tuple[str, ...] = tuple(c.id for c in BANCO[:10])
POR_ID: dict[str, Categoria] = {c.id: c for c in BANCO}
SIN_BLOQUEO = "insulto"  # en esta categoría las palabras bloqueadas valen: de eso se trata


def publica(id_: str, nombre: str | None = None) -> dict:
    """Los nombres de una categoría guardada, que puede ser inventada o ya no estar en el banco."""
    if id_ in POR_ID:
        return POR_ID[id_].publica()
    return propia(id_, nombre or id_).publica()


def propia(id_: str, nombre: str) -> Categoria:
    """Una categoría inventada por el game master: el mismo nombre en los dos idiomas."""
    return Categoria(id_, nombre, nombre, propia=True)
