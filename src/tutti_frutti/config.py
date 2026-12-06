"""Opciones que elige el game master al crear la sala (ver el documento de reglas y diseño)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .categorias import CLASICAS, MAXIMO, MINIMO, POR_ID
from .letras import IDIOMAS_PALABRAS


class ErrorConfig(ValueError):
    pass


OPCIONES = {
    "idioma_palabras": IDIOMAS_PALABRAS,
    "respuestas": ("clasico", "moderno"),
    "basta": ("clasico", "moderno"),
    "validacion": ("democracia", "ollama", "diccionario"),
    "modo_categorias": ("lista", "draft"),
    "exceso_draft": ("rapidos", "game_master", "inventar"),
}

CUENTAS_REGRESIVAS = (0, 3, 5)


@dataclass
class Config:
    idioma_palabras: str = "es"
    respuestas: str = "clasico"  # clasico: una palabra por categoría; moderno: varias
    basta: str = "clasico"  # clasico: solo con la hoja completa; moderno: cuando sea, con penalización
    penalizacion_basta: int = 5  # basta moderno: puntos por cada respuesta vacía o inválida
    cuenta_regresiva: int = 3  # segundos entre el "¡Basta!" y el corte
    validacion: str = "democracia"
    modo_categorias: str = "lista"
    categorias: list[str] = field(default_factory=lambda: list(CLASICAS))  # modo lista: ids del banco
    categorias_propias: list[str] = field(default_factory=list)  # nombres inventados por el game master
    minimo_categorias: int = 8  # modo draft
    exceso_draft: str = "rapidos"  # modo draft, si el reparto pasa de 12
    vueltas: int = 3  # del reloj de arena
    segundos_por_vuelta: int = 30
    rondas: int = 5
    letras_dificiles: bool = False
    gm_juega: bool = True

    @classmethod
    def desde(cls, datos: dict) -> Config:
        conocidos = {k: v for k, v in datos.items() if k in cls.__dataclass_fields__}
        desconocidos = set(datos) - set(conocidos)
        if desconocidos:
            raise ErrorConfig(f"opciones desconocidas: {', '.join(sorted(desconocidos))}")
        config = cls(**conocidos)
        config.validar()
        return config

    def validar(self) -> None:
        for nombre, valores in OPCIONES.items():
            if getattr(self, nombre) not in valores:
                raise ErrorConfig(f"{nombre} tiene que ser uno de: {', '.join(valores)}")
        if self.cuenta_regresiva not in CUENTAS_REGRESIVAS:
            raise ErrorConfig("cuenta_regresiva tiene que ser 0, 3 o 5")
        if not 0 <= self.penalizacion_basta <= 20:
            raise ErrorConfig("penalizacion_basta va de 0 a 20")
        if not 1 <= self.vueltas <= 10:
            raise ErrorConfig("vueltas va de 1 a 10")
        if not 10 <= self.segundos_por_vuelta <= 120:
            raise ErrorConfig("segundos_por_vuelta va de 10 a 120")
        if not 1 <= self.rondas <= 26:
            raise ErrorConfig("rondas va de 1 a 26")
        self.categorias_propias = [" ".join(n.split())[:30] for n in self.categorias_propias if n.strip()]
        if self.modo_categorias == "lista":
            desconocidas = [c for c in self.categorias if c not in POR_ID]
            if desconocidas:
                raise ErrorConfig(f"categorías desconocidas: {', '.join(desconocidas)}")
            if len(set(self.categorias)) != len(self.categorias):
                raise ErrorConfig("hay categorías repetidas")
            total = len(self.categorias) + len(self.categorias_propias)
            if not MINIMO <= total <= MAXIMO:
                raise ErrorConfig(f"hacen falta entre {MINIMO} y {MAXIMO} categorías")
        elif not MINIMO <= self.minimo_categorias <= MAXIMO:
            raise ErrorConfig(f"el mínimo de categorías va de {MINIMO} a {MAXIMO}")

    def publica(self) -> dict:
        return asdict(self)
