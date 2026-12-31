"""
VidexGen - Generador de guiones.
Gemini es el modo principal. El modo offline solo se ejecuta con --offline.
"""
import argparse
import json
import os
import random
import re
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"

# Cargar las variables del archivo .env ubicado en la raíz.
load_dotenv(ROOT / ".env")

# Esquema estructurado admitido por Google Gen AI SDK.
GUION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "idea": {"type": "STRING"},
        "language": {"type": "STRING"},
        "duration_target": {"type": "INTEGER"},
        "store_name": {"type": "STRING"},
        "scenes": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "INTEGER"},
                    "narration": {"type": "STRING"},
                    "visual_description": {"type": "STRING"},
                    "character_action": {"type": "STRING"},
                    "camera": {"type": "STRING"},
                    "sfx": {"type": "STRING", "nullable": True},
                    # Opcionales: ayudan a construir el mundo y la actuación.
                    "location": {"type": "STRING", "enum": [
                        "calle", "tienda", "casa", "parque"]},
                    "action": {"type": "STRING", "enum": [
                        "idle", "caminar", "correr", "entrar", "huir", "mirar",
                        "senalar", "sorpresa", "miedo", "alegria", "reir",
                        "enojo", "confusion", "agarrar"]},
                    "object": {"type": "STRING", "nullable": True, "enum": [
                        "salchichon", "boton", "caja"]}
                },
                "required": [
                    "id", "narration", "visual_description",
                    "character_action", "camera", "sfx"
                ]
            }
        }
    },
    "required": ["title", "idea", "language", "duration_target", "scenes"]
}


def cargar_configuracion():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"No se encontró config.json: {CONFIG_PATH}")
    with CONFIG_PATH.open("r", encoding="utf-8") as archivo:
        return json.load(archivo)


def resolver_ruta(ruta):
    return ROOT / ruta


def cargar_ideas(config):
    ruta = resolver_ruta(config["paths"]["ideas"])
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el archivo de ideas: {ruta}")
    ideas = [
        linea.strip()
        for linea in ruta.read_text(encoding="utf-8").splitlines()
        if linea.strip() and not linea.lstrip().startswith("#")
    ]
    if not ideas:
        raise ValueError("ideas.txt no contiene ideas utilizables.")
    return ideas


def seleccionar_idea(config):
    return random.choice(cargar_ideas(config))


def palabras_por_segundo(config):
    """Calibración única usada por el prompt y por la validación."""
    valor = float(config["voice"].get("estimated_words_per_second", 2.85))
    if valor <= 0:
        raise ValueError("voice.estimated_words_per_second debe ser mayor que cero.")
    return valor


def construir_prompt(idea, config):
    video = config["video"]
    script = config["script"]
    creative = config["creative"]["content"]
    estructura = script["structure"]
    requisitos = script["requirements"]

    objetivo = round(video["duration_target"] * palabras_por_segundo(config))
    minimo_palabras = objetivo - 5
    maximo_palabras = objetivo + 5
    escenas_objetivo = int(estructura.get("target_scenes", 11))
    por_escena = round(objetivo / escenas_objetivo)

    return f"""
Crea una historia original para un vídeo vertical corto de VidexGen.

IDEA BASE:
{idea}

CONTEXTO DEL CANAL:
- Idioma: {script.get("language", "español latino")}.
- Estilo: Roblox cartoon con personajes R6 y escenarios coloridos low-poly.
- Público: {creative.get("audience", "adolescentes")}.
- Humor: {", ".join(creative.get("humor", []))}.
- Tono: {", ".join(creative.get("tone", []))}.
- Contenido apto para público general.

OBJETIVO:
- Duración objetivo: {video["duration_target"]} segundos.
- Duración permitida: {video["duration_min"]} a {video["duration_max"]} segundos.
- Crear entre {video["scenes_min"]} y {video["scenes_max"]} escenas (idealmente {escenas_objetivo}).
- LONGITUD OBLIGATORIA: la suma de todos los campos "narration" debe tener entre {minimo_palabras} y {maximo_palabras} palabras, unas {por_escena} por escena. Cuéntalas antes de responder.
- Escribe los números con letras dentro de la narración.
- El primer momento debe funcionar como hook inmediato (aprox. {estructura["hook_seconds"]} segundos).
- La introducción debe ser breve (máximo aproximado {estructura["introduction_seconds"]} segundos).

CRITERIOS NARRATIVOS:
- Primero piensa en una historia completa con causa, consecuencia y resolución; después distribúyela en escenas.
- La historia debe tener principio, desarrollo, giro inesperado conectado con lo anterior y un final satisfactorio.
- Mantén los mismos personajes, sus rasgos y el lugar durante toda la historia, salvo que la trama justifique un cambio.
- Cada escena debe continuar la anterior. No incluyas escenas de relleno.
- Evita repetir el mismo chiste, reacción o información.
- El humor puede ser absurdo y exagerado, pero el espectador debe entender qué está pasando.
- Cada escena debe poder convertirse en una acción sencilla de animar en Blender con personajes Roblox R6.
- Describe acciones físicas concretas y visibles. Evita conceptos abstractos imposibles de representar.
- Las descripciones visuales deben mantener consistencia de personajes, vestuario y escenario.
- La cámara debe indicar un encuadre o movimiento simple (por ejemplo: plano medio, primer plano, seguimiento, contrapicado).
- Los efectos SFX deben ser breves y opcionales; usa null si no hace falta uno.
- La narración debe sonar natural en español latino, como un narrador de Reels.
- No escribas diálogos largos ni explicaciones innecesarias.
- En cada escena indica "location" y "action" con los valores permitidos; usa "object" solo si interviene ese objeto. Cambia de lugar únicamente si la historia lo exige.
- Si hay una tienda, pon su letrero en "store_name" (máximo 14 letras).

Devuelve únicamente el contenido que cumpla el esquema estructurado solicitado. No añadas Markdown ni explicaciones.
""".strip()


def generar_guion_gemini(idea, config):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "No está configurada GEMINI_API_KEY. Configúrala en la terminal "
            "y vuelve a ejecutar el generador. No pegues la clave en el código."
        )

    try:
        from google import genai
        from google.genai import types
    except ImportError as error:
        raise RuntimeError(
            "Falta google-genai. Instálalo con: pip install -r requirements.txt"
        ) from error

    ai = config["script"]["ai"]
    model = ai["model"]
    response_format = ai.get("response_format", "application/json")
    temperature = float(ai.get("temperature", 0.8))

    client = genai.Client(api_key=api_key)
    try:
        response = client.models.generate_content(
            model=model,
            contents=construir_prompt(idea, config),
            config=types.GenerateContentConfig(
                response_mime_type=response_format,
                response_schema=GUION_SCHEMA,
                temperature=temperature
            )
        )
        texto = response.text
        if not texto:
            raise RuntimeError("Gemini devolvió una respuesta vacía.")
        try:
            guion = json.loads(texto)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Gemini no devolvió un JSON válido: {error}"
            ) from error
        guion["generation_mode"] = "gemini"
        return guion
    finally:
        client.close()


def generar_guion_offline(idea, config):
    """Plantilla simple de prueba. No se usa como fallback automático."""
    escenas = [
        ("Todo empezó cuando el personaje encontró algo rarísimo en el suelo.",
         "Un personaje R6 descubre un objeto brillante en el suelo.",
         "Se agacha, lo recoge y lo observa confundido.", "Plano medio", "pop"),
        ("El objeto empezó a vibrar en sus manos como si tuviera vida.",
         "El objeto tiembla en sus manos y emite destellos.",
         "El personaje retrocede sorprendido.", "Primer plano", "suspenso"),
        ("Y claro, decidió presionar el único botón enorme que tenía.",
         "Un botón enorme aparece sobre el objeto.",
         "El personaje lo presiona con un dedo.", "Plano detalle", "click"),
        ("De repente, todo el suelo se convirtió en una pista de baile.",
         "El escenario cambia a una pista colorida.",
         "El personaje empieza a bailar sin control.", "Plano general", "whoosh"),
        ("Pero nadie le explicó por qué todos lo estaban mirando tan serios.",
         "Otros personajes R6 lo observan en silencio.",
         "El protagonista se detiene y mira a los lados.", "Paneo lateral", None),
        ("Entonces apareció un cartel que decía: nivel uno.",
         "Un cartel gigante aparece detrás del protagonista.",
         "El personaje señala el cartel confundido.", "Contrapicado", "pop"),
        ("El objeto había activado un concurso inesperado.",
         "Una pequeña plataforma de concurso aparece en escena.",
         "El personaje sube a la plataforma.", "Seguimiento", None),
        ("Su rival era literalmente una silla con piernas.",
         "Una silla caricaturesca con piernas entra caminando.",
         "El protagonista señala a la silla, incrédulo.", "Plano general", "bruh"),
        ("La silla hizo un giro imposible, cruzó la meta y ganó.",
         "La silla gira exageradamente y cruza la meta.",
         "El protagonista queda congelado de sorpresa.", "Cámara rápida", "vine_boom"),
        ("Y el gran premio de consolación era... otra silla.",
         "Aparece una segunda silla sobre un pedestal.",
         "El personaje mira a cámara, decepcionado.", "Primer plano", "bruh")
    ]
    return {
        "title": "El concurso más inesperado",
        "idea": idea,
        "language": config["script"].get("language", "español latino"),
        "duration_target": config["video"]["duration_target"],
        "generation_mode": "offline",
        "scenes": [
            {
                "id": i + 1, "narration": item[0],
                "visual_description": item[1],
                "character_action": item[2],
                "camera": item[3], "sfx": item[4]
            }
            for i, item in enumerate(escenas)
        ]
    }


def validar_guion(guion, config):
    errores = []
    video = config["video"]
    validacion = config["script"].get("validation", {})

    if not isinstance(guion, dict):
        raise ValueError("El guion debe ser un objeto JSON.")

    for campo in ("title", "idea", "language"):
        if not isinstance(guion.get(campo), str) or not guion[campo].strip():
            errores.append(f"El campo '{campo}' falta o está vacío.")

    escenas = guion.get("scenes")
    if not isinstance(escenas, list):
        errores.append("'scenes' debe ser una lista.")
        escenas = []

    if validacion.get("check_scene_count", True):
        minimo = int(video["scenes_min"])
        maximo = int(video["scenes_max"])
        if not minimo <= len(escenas) <= maximo:
            errores.append(f"El guion debe tener entre {minimo} y {maximo} escenas; recibió {len(escenas)}.")

    ids = []
    palabras_totales = 0
    campos_texto = ("narration", "visual_description", "character_action", "camera")

    for indice, escena in enumerate(escenas, start=1):
        if not isinstance(escena, dict):
            errores.append(f"La escena {indice} no es un objeto.")
            continue

        scene_id = escena.get("id")
        if not isinstance(scene_id, int):
            errores.append(f"La escena {indice} tiene un id no entero.")
        else:
            ids.append(scene_id)

        for campo in campos_texto:
            valor = escena.get(campo)
            if not isinstance(valor, str) or not valor.strip():
                errores.append(f"La escena {indice}: '{campo}' falta o está vacío.")

        narracion = escena.get("narration", "")
        if isinstance(narracion, str):
            palabras_totales += len(re.findall(r"\b\w+\b", narracion))

        sfx = escena.get("sfx")
        if sfx is not None and not isinstance(sfx, str):
            errores.append(f"La escena {indice}: 'sfx' debe ser texto o null.")

    if ids and (len(ids) != len(set(ids)) or ids != list(range(1, len(ids) + 1))):
        errores.append("Los ids de las escenas deben ser únicos y consecutivos desde 1.")

    wps = palabras_por_segundo(config)
    duracion_estimada = palabras_totales / wps

    if validacion.get("check_duration_estimate", True) and palabras_totales:
        if not video["duration_min"] <= duracion_estimada <= video["duration_max"]:
            objetivo = round(video["duration_target"] * wps)
            errores.append(
                f"La narración tiene {palabras_totales} palabras "
                f"(duración estimada {duracion_estimada:.1f}s a {wps} palabras/s). "
                f"El rango permitido es {video['duration_min']}-{video['duration_max']}s "
                f"y el objetivo son unas {objetivo} palabras. Vuelve a generar."
            )

    if errores:
        raise ValueError("El guion no superó la validación:\n- " + "\n- ".join(errores))

    guion["word_count"] = palabras_totales
    guion["duration_estimate_seconds"] = round(duracion_estimada, 2)
    return guion


def guardar_guion(guion, config):
    carpeta = resolver_ruta(config["paths"]["guiones"])
    carpeta.mkdir(parents=True, exist_ok=True)
    marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    ruta = carpeta / f"guion_{marca_tiempo}.json"
    ruta.write_text(
        json.dumps(guion, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )
    return ruta


def main():
    parser = argparse.ArgumentParser(description="Genera guiones para VidexGen.")
    parser.add_argument(
        "--offline", action="store_true",
        help="Usa explícitamente la plantilla offline de prueba."
    )
    args = parser.parse_args()

    print("\nVIDEXGEN - GENERADOR DE GUIONES")
    print("=" * 40)

    config = cargar_configuracion()
    idea = seleccionar_idea(config)
    print(f"Idea seleccionada: {idea}")

    if args.offline:
        if not config["script"]["fallback"].get("offline_enabled", False):
            raise RuntimeError("El modo offline está desactivado en config.json.")
        guion = generar_guion_offline(idea, config)
    else:
        if config["script"].get("mode") != "gemini":
            raise RuntimeError(
                "El modo principal no está configurado como Gemini. "
                "Cambia script.mode a 'gemini' o ejecuta --offline de forma explícita."
            )
        print(f"Modelo: {config['script']['ai']['model']}")
        guion = generar_guion_gemini(idea, config)

    guion = validar_guion(guion, config)
    ruta = guardar_guion(guion, config)

    print("\nGUION GENERADO Y VALIDADO")
    print(f"Título: {guion['title']}")
    print(f"Modo: {guion['generation_mode']}")
    print(f"Escenas: {len(guion['scenes'])}")
    print(f"Palabras: {guion['word_count']}")
    print(f"Duración estimada: {guion['duration_estimate_seconds']} s")
    print(f"Archivo: {ruta}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"\nERROR: {error}")
        raise SystemExit(1)