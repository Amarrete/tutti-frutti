"""Validación con un modelo local en Ollama.

Por categoría, una sola consulta con todas las respuestas: el modelo contesta en JSON si cada
palabra existe, está bien escrita (las tildes no importan) y pertenece a la categoría. Si tarda
más de `timeout`, falla o contesta algo que no se entiende, esas respuestas pasan a votación (None).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

import httpx

bitacora = logging.getLogger("uvicorn.error")

DEFECTO = "http://localhost:11434"
# si no se elige modelo: el primero instalado que empiece con alguno de estos (si no, el primero).
# Hay que confirmarlo con herramientas/probar_ollama.py en la GPU de 8 GB.
PREFERIDOS = ("qwen3", "qwen2.5", "gemma3", "gemma2", "llama3.1", "mistral-nemo", "llama3.2", "mistral")
NO_SIRVEN = ("embed", "coder", "code")

IDIOMAS = {"es": "español", "en": "inglés", "ambos": "español o inglés (cualquiera de los dos)"}

ESQUEMA = {
    "type": "object",
    "properties": {
        "respuestas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"palabra": {"type": "string"}, "valida": {"type": "boolean"}},
                "required": ["palabra", "valida"],
            },
        }
    },
    "required": ["respuestas"],
}


def mensajes(categoria: str, letra: str, idioma_palabras: str, palabras: list[str]) -> list[dict[str, str]]:
    sistema = (
        "Sos el juez de un Tutti Frutti (el juego de escribir una palabra por categoría con una letra). "
        "Para cada palabra decidí si es válida. Es válida solo si cumple TODO: "
        f"1) es una palabra o nombre real en {IDIOMAS[idioma_palabras]}; "
        "2) está bien escrita, sin faltas de ortografía (las tildes y las mayúsculas no importan); "
        f"3) empieza con la letra {letra}; "
        f'4) pertenece a la categoría "{categoria}". '
        "Sé justo pero estricto: una palabra mal escrita (por ejemplo 'Vanana' por 'Banana') es inválida. "
        'Contestá solo con JSON: {"respuestas": [{"palabra": "...", "valida": true}]}, '
        "en el mismo orden que las palabras."
    )
    lista = "\n".join(f"- {p}" for p in palabras)
    return [
        {"role": "system", "content": sistema},
        {"role": "user", "content": f"Categoría: {categoria}\nLetra: {letra}\nPalabras:\n{lista}"},
    ]


def interpretar(contenido: str, palabras: list[str]) -> list[bool | None]:
    """Lo que contestó el modelo, en el orden de `palabras`. None donde no se entiende."""
    try:
        datos = json.loads(contenido)
        items = datos["respuestas"] if isinstance(datos, dict) else datos
    except (json.JSONDecodeError, KeyError, TypeError):
        return [None] * len(palabras)
    por_palabra = {}
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and isinstance(item.get("valida"), bool):
            por_palabra[str(item.get("palabra", "")).strip().casefold()] = item["valida"]
    resultado: list[bool | None] = []
    for i, palabra in enumerate(palabras):
        clave = palabra.strip().casefold()
        if clave in por_palabra:
            resultado.append(por_palabra[clave])
        elif len(items) == len(palabras) and isinstance(items[i], dict) and isinstance(items[i].get("valida"), bool):
            resultado.append(items[i]["valida"])  # devolvió la palabra cambiada, pero en orden
        else:
            resultado.append(None)
    return resultado


@dataclass
class JuezOllama:
    url: str = DEFECTO
    modelo: str | None = None
    timeout: float = 10.0
    transporte: httpx.AsyncBaseTransport | None = None  # para las pruebas
    _modelos: list[str] | None = field(default=None, repr=False)

    async def modelos(self) -> list[str]:
        if self._modelos is None:
            try:
                async with httpx.AsyncClient(timeout=2.0, transport=self.transporte) as c:
                    r = await c.get(f"{self.url}/api/tags")
                    r.raise_for_status()
                    self._modelos = [m["name"] for m in r.json().get("models", [])]
            except (httpx.HTTPError, ValueError, KeyError):
                return []
        return self._modelos

    async def elegido(self) -> str | None:
        if self.modelo:
            return self.modelo
        instalados = [m for m in await self.modelos() if not any(x in m for x in NO_SIRVEN)]
        for prefijo in PREFERIDOS:
            for m in instalados:
                if m.startswith(prefijo):
                    return m
        return instalados[0] if instalados else None

    async def juzgar(self, categoria: str, letra: str, idioma_palabras: str, palabras: list[str]) -> list[bool | None]:
        if not palabras:
            return []
        modelo = await self.elegido()
        if modelo is None:
            return [None] * len(palabras)
        cuerpo = {
            "model": modelo,
            "messages": mensajes(categoria, letra, idioma_palabras, palabras),
            "format": ESQUEMA,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"temperature": 0},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transporte) as c:
                r = await c.post(f"{self.url}/api/chat", json=cuerpo)
                if r.status_code == 400 and "think" in r.text:  # modelos que no piensan
                    cuerpo.pop("think")
                    r = await c.post(f"{self.url}/api/chat", json=cuerpo)
                r.raise_for_status()
                return interpretar(r.json()["message"]["content"], palabras)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            bitacora.warning("Ollama no pudo validar %s: %s", categoria, e)
            return [None] * len(palabras)
