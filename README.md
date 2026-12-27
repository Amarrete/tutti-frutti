# Tutti Frutti

El Tutti Frutti de siempre, para jugar online entre amigos desde el navegador. Servidor en Python (FastAPI + WebSockets) y cliente web en Svelte, con la estética de la hoja de cuaderno: rueda de letras, reloj de arena y el sello de ¡Basta!.

Las reglas y el diseño están en el documento "Tutti Frutti: reglas y diseño".

> Estado: pasos 2 y 3 — servidor con validación (Democracia, Ollama, diccionario y memoria) y cliente web en español e inglés. Lo próximo: probar con amigos y publicarlo.

## Uso

```bash
pip install -e ".[dev,servidor]"
python herramientas/bajar_diccionarios.py      # Hunspell de LibreOffice, español (AR) e inglés (US)

pytest                                          # motor, puntaje, draft, validadores y servidor
python herramientas/probar_ollama.py --ollama http://192.168.1.94:11434   # qué modelo juzga mejor

# servidor (en la LAN: http://<ip-de-esta-pc>:8000; la API se documenta sola en /docs)
python -m tutti_frutti.servidor --ollama http://192.168.1.94:11434
```

Para jugar, desde cualquier PC o celular de la casa se abre `http://<ip-de-esta-pc>:8000`. El cliente ya viene compilado en `cliente/dist/`, así que no hace falta Node. Solo para modificarlo hace falta [Node.js](https://nodejs.org) 20 o más nuevo:

```bash
cd cliente
npm install
npm run dev      # http://localhost:5173 con recarga en vivo (el servidor Python tiene que estar corriendo en el 8000)
npm run build    # regenera cliente/dist/, que es lo que sirve el servidor
```

Opciones del servidor: `--puerto`, `--ollama URL` (o `no`), `--ollama-modelo` (si no, elige el primero instalado de una lista de preferidos; hoy `llama3.1`), `--diccionarios CARPETA`, `--memoria ARCHIVO` (o `no`; por defecto `datos/memoria.sqlite`). También las variables `TUTTI_OLLAMA` y `TUTTI_OLLAMA_MODELO`.

## Cómo se juega contra la API

1. `POST /api/salas` con `{"nombre": "Hugo", "config": {...}}` crea la sala; el que la crea es el game master. Devuelve `codigo`, `jugador` y `token`.
2. `POST /api/salas/{codigo}/jugadores` con `{"nombre": "Gaby"}` suma un jugador (solo antes de empezar).
3. Cada jugador abre `ws://<servidor>/ws/{codigo}?token=...`. Con cada cambio llega `{"tipo": "estado", ...}` con lo que ese jugador puede ver; los errores llegan como `{"tipo": "error", "mensaje": ...}`. El token sirve para reconectarse si se recarga la página.

Mensajes que manda el cliente:

| tipo | datos | quién |
| --- | --- | --- |
| `empezar` | | game master |
| `sacar` | `jugador` | game master, antes de empezar |
| `elegir` | `categoria` (id del banco) | draft |
| `escribir` | `categoria`, `textos` (lista; en clásico solo cuenta la primera) | durante la escritura |
| `basta` | | durante la escritura |
| `votar` | `clave` ([jugador, categoría, índice]), `valida` | validación |
| `impugnar` | `clave` | validación con Ollama o diccionario |
| `listo` | | validación (cuando todos los conectados están listos, se puntúa) |
| `cerrar_validacion` | | game master |
| `siguiente` | | game master, en resultados |
| `revancha` | | game master, al final |

Opciones de `config` (todas con valor por defecto, ver `src/tutti_frutti/config.py`): `idioma_palabras` (es, en, ambos), `respuestas` (clasico, moderno), `basta` (clasico, moderno), `penalizacion_basta`, `cuenta_regresiva` (0, 3, 5), `validacion` (democracia, ollama, diccionario), `modo_categorias` (lista, draft), `categorias`, `categorias_propias`, `minimo_categorias`, `exceso_draft` (rapidos, game_master, inventar), `vueltas`, `segundos_por_vuelta`, `rondas`, `letras_dificiles`, `gm_juega`.

## Estructura

```
src/tutti_frutti/
├── config.py            Opciones de la sala
├── categorias.py        Banco de categorías en español e inglés
├── letras.py            Letras de la rueda según el idioma
├── textos.py            Tildes opcionales, mayúsculas y espacios
├── memoria.py           Palabras ya juzgadas (SQLite)
├── registro.py          Partidas jugadas y qué puso cada uno en cada ronda (SQLite)
├── estadisticas.py      Cuánto se juega y en qué categorías, para la administración
├── palabras.py          Ver, olvidar y bloquear palabras, para la administración
├── puntaje.py           20 / 10 / 5 / 0, modo moderno y penalización del Basta
├── partida.py           La partida: fases, draft, rondas, reloj de arena, votos
├── validacion/          Prechequeo, Democracia, Ollama y diccionario (Hunspell)
└── servidor/            FastAPI: salas, WebSockets, administración y reinicio
cliente/                 Svelte 5 + Vite (src/) y el compilado que sirve el servidor (dist/)
herramientas/            Bajar diccionarios, comparar modelos de Ollama
tests/
```

**Memoria de palabras.** Al cerrar cada ronda se guarda en `datos/memoria.sqlite` si cada respuesta terminó válida o inválida, por idioma y categoría (sin tildes ni mayúsculas). Con Ollama o diccionario, primero se busca ahí y solo lo nuevo se consulta. Lo que sale de la memoria se puede impugnar, y si la votación lo cambia, la memoria se corrige.

**Registro de partidas.** En `datos/partidas.sqlite` queda cada partida con sus participantes y, al cerrar cada ronda, qué puso cada uno en cada categoría (también las inventadas, las vacías y lo que no valió). De ahí salen las categorías más jugadas y las más fáciles: en cuántas de las veces que a alguien le tocó llenarla puso al menos una respuesta válida.

**Palabras no deseadas.** Desde la administración se puede *olvidar* una palabra (se borra; si se vuelve a jugar, se juzga de nuevo) o *bloquear* (se borra y no vale nunca más, salvo en la categoría Insulto). Se compara la palabra entera, sin tildes ni mayúsculas: bloquear una no bloquea su plural. En el registro se borra el texto pero no la fila, así que las estadísticas no cambian.

**Administración.** En `#/admin`, solo para los mails de `TUTTI_ADMINS` verificados por Cloudflare Access: partidas en juego, estadísticas, palabras guardadas y actualización del servidor. Ver `docs/publicar.md`. Para publicar una versión nueva hay que subir el número en `pyproject.toml`, `src/tutti_frutti/__init__.py` y `cliente/package.json`, y después `npm run build`.

Las salas viven en memoria: si se reinicia el servidor, las partidas en curso se pierden. Una sala sin nadie conectado se borra a las 6 horas.
