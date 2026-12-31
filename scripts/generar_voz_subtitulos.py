"""
VidexGen - Generación de voz, subtítulos ASS y timeline por escena.
Lee los ajustes desde config.json.
"""
import asyncio
import html
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

import edge_tts
from mutagen.mp3 import MP3

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"

# Fracción mínima del texto del guion que deben cubrir los eventos de voz.
COBERTURA_MINIMA = 0.95
# Margen de redondeo, en segundos, al comparar tiempos con el MP3.
TOLERANCIA = 0.05


def cargar_configuracion():
    with CONFIG_PATH.open("r", encoding="utf-8") as archivo:
        return json.load(archivo)


def resolver_ruta(ruta):
    return ROOT / ruta


def buscar_guion(config):
    """Usa la ruta recibida por terminal o el guion más reciente."""
    if len(sys.argv) > 1:
        ruta = Path(sys.argv[1])
        if not ruta.is_absolute():
            ruta = ROOT / ruta
        if not ruta.is_file():
            raise FileNotFoundError(f"No existe el guion: {ruta}")
        return ruta

    carpeta = resolver_ruta(config["paths"]["guiones"])
    if not carpeta.exists():
        raise FileNotFoundError(f"No existe la carpeta de guiones: {carpeta}")

    archivos = sorted(
        carpeta.glob("guion_*.json"),
        key=lambda archivo: archivo.stat().st_mtime,
        reverse=True
    )
    if not archivos:
        raise FileNotFoundError(
            "No hay guiones disponibles. Ejecuta primero generar_guion.py."
        )
    return archivos[0]


def cargar_guion(ruta):
    with ruta.open("r", encoding="utf-8") as archivo:
        guion = json.load(archivo)
    if not isinstance(guion.get("scenes"), list) or not guion["scenes"]:
        raise ValueError("El guion no contiene escenas.")
    return guion


def preparar_narracion(guion):
    textos = []
    for escena in guion["scenes"]:
        texto = escena.get("narration", "").strip()
        if not texto:
            raise ValueError(f"La escena {escena.get('id')} no tiene narración.")
        textos.append(texto)
    return " ".join(textos)


async def sintetizar_audio(texto, ruta_audio, config):
    voz_config = config["voice"]
    voces = [voz_config.get("voice"), voz_config.get("fallback_voice")]
    ultimo_error = None

    for voz in voces:
        if not voz:
            continue
        audio = bytearray()
        palabras = []
        try:
            comunicacion = edge_tts.Communicate(
                text=texto,
                voice=voz,
                boundary="WordBoundary",
                rate=voz_config.get("rate", "+0%"),
                volume=voz_config.get("volume", "+0%"),
                pitch=voz_config.get("pitch", "+0Hz")
            )
            async for evento in comunicacion.stream():
                if evento["type"] == "audio":
                    audio.extend(evento["data"])
                elif evento["type"] == "WordBoundary":
                    palabras.append({
                        "text": html.unescape(evento["text"]),
                        "start": evento["offset"] / 10_000_000,
                        "duration": evento["duration"] / 10_000_000
                    })

            if not audio:
                raise RuntimeError("Edge TTS no generó audio.")
            if not palabras:
                raise RuntimeError("Edge TTS no proporcionó eventos WordBoundary.")

            ruta_audio.parent.mkdir(parents=True, exist_ok=True)
            ruta_audio.write_bytes(audio)
            print(f"Voz utilizada: {voz}")
            return palabras
        except Exception as error:
            ultimo_error = error
            print(f"No se pudo utilizar la voz {voz}: {error}")

    raise RuntimeError(f"No fue posible generar la narración: {ultimo_error}")


def medir_duracion(ruta_audio):
    duracion = float(MP3(ruta_audio).info.length)
    if duracion <= 0:
        raise ValueError(f"No se pudo medir la duración de {ruta_audio}")
    return duracion


def validar_eventos(palabras, duracion_audio):
    anterior = 0.0
    for palabra in palabras:
        inicio = palabra["start"]
        final = inicio + palabra["duration"]
        if inicio < anterior or final > duracion_audio + TOLERANCIA:
            raise ValueError(
                f"Evento de voz fuera de orden o del audio: '{palabra['text']}' "
                f"({inicio:.3f}-{final:.3f}s, audio {duracion_audio:.3f}s)."
            )
        anterior = inicio


def solo_letras(texto):
    return "".join(c for c in texto.casefold() if c.isalnum())


def asignar_escenas(guion, palabras):
    """
    Devuelve el índice de escena de cada evento comparando las letras del
    guion con las de los eventos. No depende de que coincida el número de
    palabras (Edge TTS puede unir o separar algunas).
    """
    texto_guion, escena_de_letra = "", []
    for indice, escena in enumerate(guion["scenes"]):
        letras = solo_letras(escena["narration"])
        texto_guion += letras
        escena_de_letra += [indice] * len(letras)

    texto_voz, evento_de_letra = "", []
    for indice, palabra in enumerate(palabras):
        letras = solo_letras(palabra["text"])
        texto_voz += letras
        evento_de_letra += [indice] * len(letras)

    votos = [[] for _ in palabras]
    coincidentes = 0
    comparador = SequenceMatcher(None, texto_guion, texto_voz, autojunk=False)
    for i, j, largo in comparador.get_matching_blocks():
        coincidentes += largo
        for k in range(largo):
            votos[evento_de_letra[j + k]].append(escena_de_letra[i + k])

    cobertura = coincidentes / max(len(texto_guion), 1)
    if cobertura < COBERTURA_MINIMA:
        raise ValueError(
            f"Los eventos de voz solo coinciden con el {cobertura:.0%} del guion. "
            "No se asignarán escenas a ciegas."
        )

    asignacion, actual = [], 0
    for lista in votos:
        if lista:
            actual = max(set(lista), key=lista.count)
        asignacion.append(actual)
    return asignacion


def calcular_timeline(guion, palabras, duracion_audio):
    """Tiempos hablados (start/end) y cobertura visual (render_start/end)."""
    asignacion = asignar_escenas(guion, palabras)
    timeline = []

    for indice, escena in enumerate(guion["scenes"]):
        propias = [p for p, a in zip(palabras, asignacion) if a == indice]
        if not propias:
            raise ValueError(f"La escena {escena['id']} quedó sin eventos de voz.")
        inicio = propias[0]["start"]
        final = min(propias[-1]["start"] + propias[-1]["duration"], duracion_audio)
        timeline.append({
            "scene_id": escena["id"],
            "start": round(inicio, 3),
            "end": round(final, 3),
            "duration": round(final - inicio, 3)
        })

    # Cada escena se ve hasta que empieza la siguiente: sin huecos.
    for indice, escena in enumerate(timeline):
        escena["render_start"] = 0.0 if indice == 0 else escena["start"]
        es_ultima = indice == len(timeline) - 1
        escena["render_end"] = (
            round(duracion_audio, 3) if es_ultima else timeline[indice + 1]["start"]
        )
        if escena["render_end"] <= escena["render_start"]:
            raise ValueError(f"La escena {escena['scene_id']} no tiene tiempo visual.")

    return timeline


def agrupar_palabras(palabras, cantidad):
    if cantidad < 1:
        raise ValueError("subtitles.words_per_caption debe ser mayor que cero.")
    return [
        palabras[inicio:inicio + cantidad]
        for inicio in range(0, len(palabras), cantidad)
    ]


def convertir_tiempo_ass(segundos):
    # Trabajar en centésimas evita valores inválidos como 0:00:60.00.
    total = max(0, round(segundos * 100))
    horas, total = divmod(total, 360_000)
    minutos, total = divmod(total, 6_000)
    segs, centesimas = divmod(total, 100)
    return f"{horas}:{minutos:02d}:{segs:02d}.{centesimas:02d}"


def escapar_texto_ass(texto):
    return (
        texto.replace("\\", "")
        .replace("{", "(")
        .replace("}", ")")
        .replace("\n", " ")
    )


def generar_subtitulos(palabras, ruta_subtitulos, config, duracion_audio):
    ajustes = config["subtitles"]
    cantidad = int(ajustes.get("words_per_caption", 3))
    duracion_minima = float(ajustes.get("minimum_duration", 0.35))

    grupos = agrupar_palabras(palabras, cantidad)
    ancho = int(config["video"]["width"])
    alto = int(config["video"]["height"])

    # Estas claves coinciden con config.json: font y minimum_duration.
    fuente = ajustes.get("font", "Arial")
    tamano = int(ajustes.get("font_size", 76))
    negrita = -1 if ajustes.get("bold", True) else 0
    borde = ajustes.get("outline", 5)
    sombra = ajustes.get("shadow", 1)
    color_principal = ajustes.get("primary_color", "&H0000FFFF")
    color_secundario = ajustes.get("secondary_color", "&H00FFFFFF")
    color_borde = ajustes.get("outline_color", "&H00000000")
    alineacion = int(ajustes.get("alignment", 5))
    posicion_x = int(ajustes.get("position_x", ancho // 2))
    posicion_y = int(ajustes.get("position_y", int(alto * 0.615)))

    encabezado = f"""[Script Info]
Title: VidexGen Subtitles
ScriptType: v4.00+
PlayResX: {ancho}
PlayResY: {alto}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{fuente},{tamano},{color_principal},{color_secundario},{color_borde},&H80000000,{negrita},0,0,0,100,100,0,0,1,{borde},{sombra},{alineacion},{ajustes.get("margin_left", 80)},{ajustes.get("margin_right", 80)},{ajustes.get("margin_vertical", 200)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lineas = []
    for numero, grupo in enumerate(grupos):
        texto = " ".join(escapar_texto_ass(p["text"]) for p in grupo)
        inicio = float(grupo[0]["start"])
        ultima = grupo[-1]
        final = float(ultima["start"]) + float(ultima["duration"])
        final = max(final, inicio + duracion_minima)
        # Sin solaparse con el siguiente subtítulo ni pasar del audio.
        if numero + 1 < len(grupos):
            final = min(final, grupos[numero + 1][0]["start"])
        final = min(final, duracion_audio)

        texto_formateado = f"{{\\pos({posicion_x},{posicion_y})}}{texto}"
        lineas.append(
            f"Dialogue: 0,{convertir_tiempo_ass(inicio)},"
            f"{convertir_tiempo_ass(final)},Default,,0,0,0,,{texto_formateado}"
        )

    ruta_subtitulos.parent.mkdir(parents=True, exist_ok=True)
    ruta_subtitulos.write_text(
        encabezado + "\n".join(lineas) + "\n",
        encoding="utf-8-sig"
    )


def guardar_timeline(timeline, ruta, guion, duracion_audio, ruta_audio):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = {
        "title": guion.get("title", "VidexGen"),
        "audio_file": ruta_audio.name,
        "audio_duration": round(duracion_audio, 3),
        "scenes": timeline
    }
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )


def comprobar_duracion(duracion, guion, config):
    """Informa la velocidad real y detiene el proceso si está fuera de rango."""
    video = config["video"]
    palabras = sum(
        len(re.findall(r"\b\w+\b", e["narration"])) for e in guion["scenes"]
    )
    wps = palabras / duracion
    configurada = config["voice"].get("estimated_words_per_second", 2.85)

    print(f"Duración real del MP3: {duracion:.2f} s")
    print(f"Velocidad medida: {wps:.2f} palabras/s ({palabras} palabras; "
          f"configurada: {configurada})")

    minimo, maximo = video["duration_min"], video["duration_max"]
    if not minimo <= duracion <= maximo:
        diferencia = round(video["duration_target"] * wps) - palabras
        accion = "añade" if diferencia > 0 else "quita"
        raise ValueError(
            f"El audio dura {duracion:.2f}s, fuera del rango {minimo}-{maximo}s. "
            f"Para llegar a {video['duration_target']}s, {accion} unas "
            f"{abs(diferencia)} palabras. No se generaron subtítulos ni timeline."
        )


async def main():
    print("\nVIDEXGEN - GENERADOR DE VOZ Y SUBTÍTULOS")
    print("=" * 45)

    config = cargar_configuracion()
    # Sin voz no hay tiempos con los que sincronizar nada.
    if not config.get("voice", {}).get("enabled", True):
        print("La generación de voz está desactivada en config.json.")
        return
    con_subtitulos = config.get("subtitles", {}).get("enabled", True)

    ruta_guion = buscar_guion(config)
    guion = cargar_guion(ruta_guion)
    print(f"Guion: {ruta_guion.name}")
    print(f"Historia: {guion.get('title', 'Sin título')}")

    texto = preparar_narracion(guion)
    carpeta_audios = resolver_ruta(config["paths"]["audios"])
    # La clave correcta del config es paths.subtitles, no paths.subtitulos.
    carpeta_subtitulos = resolver_ruta(config["paths"]["subtitles"])

    identificador = ruta_guion.stem
    ruta_audio = carpeta_audios / f"{identificador}_voz.mp3"
    ruta_ass = carpeta_subtitulos / f"{identificador}.ass"
    ruta_timeline = carpeta_subtitulos / f"{identificador}_timeline.json"

    # Borrar salidas anteriores para que un fallo no deje datos obsoletos.
    ruta_ass.unlink(missing_ok=True)
    ruta_timeline.unlink(missing_ok=True)

    print("\nGenerando narración...")
    palabras = await sintetizar_audio(texto, ruta_audio, config)
    duracion = medir_duracion(ruta_audio)
    comprobar_duracion(duracion, guion, config)
    validar_eventos(palabras, duracion)

    print("Calculando tiempos de escenas...")
    timeline = calcular_timeline(guion, palabras, duracion)

    if con_subtitulos:
        print("Generando subtítulos...")
        generar_subtitulos(palabras, ruta_ass, config, duracion)
    guardar_timeline(timeline, ruta_timeline, guion, duracion, ruta_audio)

    print("\nPROCESO COMPLETADO")
    print("=" * 45)
    print(f"Audio: {ruta_audio}")
    if con_subtitulos:
        print(f"Subtítulos: {ruta_ass}")
    print(f"Timeline: {ruta_timeline}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print(f"\nERROR: {error}")
        raise SystemExit(1)