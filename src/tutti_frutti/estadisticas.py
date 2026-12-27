"""Estadísticas para la página de administración: cuánto se juega, cuándo, quiénes, con qué reglas y en qué
categorías.

Los días se cuentan en la zona horaria de quien mira, y cada partida cuenta en el día en que empezó.
"""

from __future__ import annotations

import statistics
from collections import Counter
from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .categorias import publica
from .registro import Registro

PERIODOS = {"dia": 30, "semana": 26, "mes": 12}  # cuántas barras tiene cada vista
REGLAS = ("validacion", "respuestas", "basta", "modo_categorias", "idioma_palabras")
MAX_JUGADORES = 12


def zona(nombre: str | None, offset_min: int | None = None) -> tzinfo:
    """La zona del navegador; si el servidor no la conoce, el desfasaje que mandó; si no, UTC."""
    if nombre:
        try:
            return ZoneInfo(nombre)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            pass
    if offset_min is not None and -900 <= offset_min <= 900:
        return timezone(timedelta(minutes=offset_min))
    return UTC


def _balde(d: date, periodo: str) -> date:
    """El primer día de la semana o del mes de esa fecha."""
    if periodo == "semana":
        return d - timedelta(days=d.weekday())
    if periodo == "mes":
        return d.replace(day=1)
    return d


def _anterior(d: date, periodo: str) -> date:
    """El comienzo del período anterior al que empieza en `d`."""
    return _balde(d - timedelta(days=1), periodo)


def calcular(
    registro: Registro, periodo: str = "semana", tz: tzinfo = UTC, ahora: datetime | None = None
) -> dict[str, Any]:
    if periodo not in PERIODOS:
        raise ValueError(f"periodo inválido: {periodo}")
    hoy = (ahora or datetime.now(UTC)).astimezone(tz).date()
    barras = [_balde(hoy, periodo)]
    while len(barras) < PERIODOS[periodo]:
        barras.append(_anterior(barras[-1], periodo))
    barras.reverse()
    lunes, mes = _balde(hoy, "semana"), _balde(hoy, "mes")
    lunes_pasado, mes_pasado = _anterior(lunes, "semana"), _anterior(mes, "mes")

    primero = min(barras[0], lunes_pasado, mes_pasado)
    inicio_utc = datetime(primero.year, primero.month, primero.day, tzinfo=tz).astimezone(UTC)
    partidas = registro.desde(inicio_utc.isoformat(timespec="seconds"))
    for p in partidas:
        p["dia"] = datetime.fromisoformat(p["inicio"]).astimezone(tz).date()
    terminadas = [p for p in partidas if p["estado"] == "terminada"]

    def entre(desde: date, hasta: date | None = None) -> int:
        return sum(p["dia"] >= desde and (hasta is None or p["dia"] < hasta) for p in terminadas)

    cuenta = Counter(_balde(p["dia"], periodo) for p in terminadas)
    ventana = [p for p in terminadas if p["dia"] >= barras[0]]
    minutos = [
        (datetime.fromisoformat(p["fin"]) - datetime.fromisoformat(p["inicio"])).total_seconds() / 60 for p in ventana
    ]
    jugadores = _jugadores(ventana)
    b = barras[0]
    ventana_utc = datetime(b.year, b.month, b.day, tzinfo=tz).astimezone(UTC).isoformat(timespec="seconds")
    return {
        "contador": {
            "hoy": entre(hoy),
            "semana": entre(lunes),
            "semana_pasada": entre(lunes_pasado, lunes),
            "mes": entre(mes),
            "mes_pasado": entre(mes_pasado, mes),
            "total": registro.total(),
        },
        "serie": [{"desde": b.isoformat(), "partidas": cuenta[b]} for b in barras],
        "resumen": {
            "partidas": len(ventana),
            "cortadas": sum(p["estado"] == "cortada" and p["dia"] >= barras[0] for p in partidas),
            "horas": round(sum(minutos) / 60, 1),
            "minutos": round(statistics.median(minutos)) if minutos else None,
            "rondas": sum(p["rondas"] for p in ventana),
            "personas": len(jugadores),
        },
        "jugadores": jugadores[:MAX_JUGADORES],
        "reglas": {r: dict(Counter(p["config"].get(r) for p in ventana).most_common()) for r in REGLAS}
        if ventana
        else {},
        # todas las rondas puntuadas, también las de partidas que no se terminaron
        "categorias": [
            {**c, "categoria": publica(c["categoria"], c["nombre"])} for c in registro.categorias(ventana_utc)
        ],
    }


def _jugadores(partidas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cada persona es su mail; sin mail (en la red de casa), su apodo. Se muestra el último apodo que usó."""
    personas: dict[str, dict[str, Any]] = {}
    for p in partidas:
        for g in p["participantes"]:
            if not g["juega"]:
                continue
            clave = g["email"] or f"apodo:{g['nombre'].casefold()}"
            j = personas.setdefault(clave, {"email": g["email"], "partidas": 0, "ganadas": 0})
            j["nombre"] = g["nombre"]
            j["partidas"] += 1
            j["ganadas"] += g["gano"]
    return sorted(personas.values(), key=lambda j: (-j["partidas"], -j["ganadas"], j["nombre"].casefold()))
