"""Validación con un modelo local en Ollama.

Si hay diccionario, primero se revisa la ortografía con Hunspell (es más confiable con las faltas
y las tildes) y al modelo solo se le pregunta si la palabra pertenece a la categoría. Las
categorías de nombres propios, que el diccionario no conoce, las juzga el modelo completo.

Por categoría, una sola consulta con todas las respuestas: el modelo contesta en JSON si cada
palabra existe, está bien escrita (las tildes no importan) y pertenece a la categoría. Si tarda
más de `timeout`, falla o contesta algo que no se entiende, esas respuestas pasan a votación (None).
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field

import httpx

bitacora = logging.getLogger("uvicorn.error")

DEFECTO = "http://localhost:11434"
# si no se elige modelo: el primero instalado que empiece con alguno de estos (si no, el primero).
# Orden según herramientas/probar_ollama.py del 5/12 en la GPU de 8 GB: llama3.1:8b acertó 39 de 42.
PREFERIDOS = ("llama3.1", "qwen2.5", "llama3.2", "gemma2", "gemma4", "qwen3", "mistral-nemo", "mistral")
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


def mensajes(
    categoria: str, letra: str, idioma_palabras: str, palabras: list[str], solo_categoria: bool = False
) -> list[dict[str, str]]:
    """`solo_categoria`: la ortografía ya la revisó el diccionario; el modelo solo juzga la categoría."""
    comun = (
        "Sos el juez de un Tutti Frutti (el juego de escribir una palabra por categoría con una letra). "
        f"Todas las palabras ya empiezan con la letra {letra}: eso no lo tenés que revisar. "
        "Las tildes y las mayúsculas NO importan nunca: 'Peru' vale igual que 'Perú'. "
    )
    if solo_categoria:
        reglas = (
            f'Para cada palabra decidí solo si pertenece a la categoría "{categoria}" '
            f"(en {IDIOMAS[idioma_palabras]}). La ortografía ya fue revisada. Sé generoso: si es un ejemplo "
            "razonable de la categoría, es válida. "
        )
    else:
        reglas = (
            "Para cada palabra decidí si es válida. Es válida si cumple las dos cosas: "
            f"1) es una palabra o nombre real en {IDIOMAS[idioma_palabras]}, bien escrito (una letra cambiada, "
            "de más o de menos, como 'Vanana' o 'Perrro', la hace inválida; una tilde de menos no); "
            f'2) pertenece a la categoría "{categoria}". '
        )
    sistema = (
        comun + reglas + 'Contestá solo con JSON: {"respuestas": [{"palabra": "...", "valida": true}]}, '
        "con las palabras escritas igual que te las pasé y en el mismo orden."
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
    ultimo_contenido: str | None = field(default=None, repr=False)  # lo último que contestó, para depurar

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

    async def precalentar(self, timeout: float = 300) -> float | None:
        """Carga el modelo en la GPU (la primera vez puede tardar minutos). Devuelve los segundos, o None."""
        modelo = await self.elegido()
        if modelo is None:
            return None
        inicio = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=self.transporte) as c:
                r = await c.post(f"{self.url}/api/generate", json={"model": modelo, "keep_alive": "30m"})
                r.raise_for_status()
        except httpx.HTTPError as e:
            bitacora.warning("No se pudo cargar %s en Ollama: %s", modelo, type(e).__name__)
            return None
        segundos = time.perf_counter() - inicio
        bitacora.info("Modelo %s cargado en Ollama (%.0f s)", modelo, segundos)
        return segundos

    async def juzgar(
        self, categoria: str, letra: str, idioma_palabras: str, palabras: list[str], solo_categoria: bool = False
    ) -> list[bool | None]:
        if not palabras:
            return []
        modelo = await self.elegido()
        if modelo is None:
            return [None] * len(palabras)
        cuerpo = {
            "model": modelo,
            "messages": mensajes(categoria, letra, idioma_palabras, palabras, solo_categoria),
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
                self.ultimo_contenido = r.json()["message"]["content"]
                return interpretar(self.ultimo_contenido, palabras)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            bitacora.warning("Ollama no pudo validar %s: %s %s", categoria, type(e).__name__, e)
            return [None] * len(palabras)
