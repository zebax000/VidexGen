"""VidexGen - Convierte un guion JSON en un video animado.

blender -b --python-exit-code 1 -P scripts/animar_historia.py -- GUION [opciones]
  --modo contacto  una imagen por plano (revisión rápida, por defecto)
  --modo borrador  video rápido sin luces (motor Workbench)
  --modo video     video final en EEVEE
  --escala 50      porcentaje de 1080x1920
  --timeline X     tiempos reales de la voz (se busca solo si existe)
  --audio X --ass Y   une voz y subtítulos al final (requiere ffmpeg)
  --rapido         imágenes de contacto sin luces (mucho más rápido)
  --sin-render     solo construye y comprueba
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import actuacion as act  # noqa: E402
import camara as cam  # noqa: E402
import mundo  # noqa: E402
from apariencia import (AZUL, BLANCO, CARNE, NEGRO, PIEL, PIEL2, ROJO, VERDE,  # noqa: E402
                        crear, iluminar)

ROOT = Path(__file__).resolve().parent.parent

# Palabras que permiten entender guiones antiguos (sin location / action).
LUGARES = {"tienda": r"tienda|carnicer|supermerc|mostrador",
           "casa": r"\bcasa\b|cuarto|habitacion|\bsala\b|cocina|sofa",
           "parque": r"parque|plaza|jardin|bosque", "calle": r"calle|acera|avenida|ciudad"}
ACCIONES = [
    ("agarrar", r"agarr|recoge|toma |levanta"), ("huir", r"huy|huir|escap|sale corriendo"),
    ("correr", r"\bcorre|persig"), ("entrar", r"\bentra"),
    ("sorpresa", r"sorpres|sorprend|descubr|salta|congelad"), ("miedo", r"miedo|asust|retroced|tiembl"),
    ("enojo", r"enoj|furios|grita"), ("reir", r"\brie|risa|carcaj"),
    ("alegria", r"celebra|baila|feliz|emocion|gana"), ("senalar", r"senala|apunta"),
    ("confusion", r"confund|confus|incredul|decepcion|duda"), ("mirar", r"mira|observ|busca"),
    ("caminar", r"camin|llega|avanza|sube|entrando"),
]
EXPRESION = {
    "sorpresa": "surprised", "miedo": "scared", "huir": "scared", "enojo": "angry",
    "reir": "laughing", "alegria": "laughing", "confusion": "confused",
    "mirar": "confused", "agarrar": "determined", "correr": "determined",
    "caminar": "happy", "entrar": "happy", "senalar": "surprised", "idle": "neutral",
}


def limpio(texto):
    texto = unicodedata.normalize("NFD", texto or "").encode("ascii", "ignore")
    return texto.decode().lower()


def primer_lugar(texto):
    """El lugar que se nombra antes: «calle frente a la tienda» es la calle."""
    hallados = [(m.start(), n) for n, r in LUGARES.items() if (m := re.search(r, texto))]
    return min(hallados)[1] if hallados else None


def deducir(escena, anterior):
    """(lugar, acción, objeto) a partir de los campos o del texto."""
    accion_txt = limpio(escena.get("character_action"))
    visual = limpio(escena.get("visual_description"))
    todo = f"{accion_txt} {visual} {limpio(escena.get('narration'))}"
    lugar = escena.get("location")
    if lugar not in mundo.ZONAS:
        lugar = primer_lugar(visual) or anterior
    accion = escena.get("action")
    if accion not in EXPRESION:
        accion = next((n for t in (accion_txt, visual)
                       for n, r in ACCIONES if re.search(r, t)), "idle")
    objeto = escena.get("object") or next(
        (n for n, r in (("salchichon", "salchich"), ("boton", "boton"),
                        ("caja", "objeto|caja|regalo|paquete")) if re.search(r, todo)), None)
    return lugar, accion, objeto


def planificar(guion, tiempos, config):
    """Lista de tramos; cada uno ocurre en un solo lugar."""
    wps = config["voice"].get("estimated_words_per_second", 2.85)
    tramos, lugar = [], None
    lugar = primer_lugar(limpio(json.dumps(guion["scenes"], ensure_ascii=False))) or "calle"
    for i, escena in enumerate(guion["scenes"]):
        if tiempos:
            dur = tiempos[i]["render_end"] - tiempos[i]["render_start"]
        else:
            dur = max(len(escena["narration"].split()) / wps, 1.5)
        nuevo, accion, objeto = deducir(escena, lugar)
        texto = limpio(" ".join(str(v) for v in escena.values()))
        datos = {"escena": i + 1, "lugar": nuevo, "accion": accion, "objeto": objeto,
                 "otro": bool(re.search(r"carnicer|vendedor|cajer|rival|amigo", texto)),
                 "camara": limpio(escena.get("camera")), "dur": dur}
        if accion == "entrar" and lugar == "calle" and nuevo in ("tienda", "casa"):
            tramos.append(datos | {"lugar": "calle", "accion": "a_puerta", "dur": dur * 0.5})
            datos["dur"] = dur * 0.5
        tramos.append(datos)
        lugar = nuevo
    return tramos


def crear_objetos():
    """Objetos de la historia: (raíz, mallas)."""
    def esfera(n, pos, tam, color, padre=None):
        return crear(n, "esfera", Vector(pos), tam, color, padre=padre)

    salchichon = esfera("Salchichon", (0, 0, -500), (3.4, 1.1, 1.1), CARNE)
    boton = crear("Boton_Base", "cubo", Vector((0, 0, -520)), (1.8, 1.8, 0.7), NEGRO)
    bpy.context.view_layer.update()
    tapa = crear("Boton_Tapa", "cilindro", Vector((0, 0, -519.4)), (1.3, 1.3, 0.6), ROJO, padre=boton)
    caja = crear("Caja", "cubo", Vector((0, 0, -540)), (1.7, 1.7, 1.7), (1.0, 0.6, 0.01))
    bpy.context.view_layer.update()
    lazo = crear("Lazo", "cubo", Vector((0, 0, -540)), (0.35, 1.76, 1.76), ROJO, padre=caja)
    return {"salchichon": (salchichon, [salchichon]), "boton": (boton, [boton, tapa]),
            "caja": (caja, [caja, lazo])}


def giro_hacia(dx, dy=0.0):
    return math.atan2(dx, -dy)


def girar(a, b, k):
    return a + math.remainder(b - a, math.tau) * act.suave(k)


def animar(tramos, lugares, elenco, objetos, config, fps):
    """Keyframes de personajes, objetos y escenarios. Devuelve datos por tramo."""
    v = config["visual"]
    prota, otro = elenco["prota"], elenco["otro"]
    peatones = [a for n, a in elenco.items() if n.startswith("peaton")]
    escenario = {n: (l.puntos["inicio"].copy(), 0.0) for n, l in lugares.items()}
    soportes = {n: l.pieza("cubo", (0.85, 0.82, 0.72), (0, 0, -600), (1.6, 1.6, 3.0))
                for n, l in lugares.items()}
    llevado, puestos = None, {}
    cuadro, anterior, previa = 1, None, act.neutra()

    for tramo in tramos:
        nombre, accion = tramo["lugar"], tramo["accion"]
        lugar = lugares[nombre]
        pos, giro = escenario[nombre]
        n = max(int(round(tramo["dur"] * fps)), 2)
        dur = n / fps
        minimo, maximo = lugar.puntos["rango"]
        x_min, x_max = lugar.origen.x + minimo, lugar.origen.x + maximo
        if nombre != anterior:
            if nombre in ("tienda", "casa") and anterior == "calle":
                pos = lugar.puntos["puerta"].copy()
                pos.y = 0
            previa = act.neutra()
            for otro_nombre, l in lugares.items():
                l.mostrar(otro_nombre == nombre, cuadro)
            anterior = nombre

        # Objeto del tramo: aparece sobre un soporte delante del protagonista.
        clave = tramo["objeto"]
        if clave and clave != llevado and (nombre, clave) not in puestos:
            sitio = lugar.puntos["objeto"].copy()
            sitio.x = min(max(sitio.x, pos.x + 4), x_max)
            puestos[(nombre, clave)] = sitio
            soportes[nombre].location = sitio + Vector((0, 0, 1.5))
        sitio = puestos.get((nombre, clave))

        # Destino si el tramo implica desplazarse.
        destino = None
        sentido = 1 if pos.x < (x_min + x_max) / 2 else -1
        if accion in ("caminar", "correr", "entrar"):
            largo = (18 if accion == "correr" else 9) * min(dur / 2.5, 1.2)
            destino = pos + Vector((sentido * largo, 0, 0))
            if sitio:
                destino = Vector((sitio.x - 2.6, 0, 0))
        elif accion == "a_puerta":
            destino = lugar.puntos["puerta"].copy()
        elif accion == "huir":
            destino = lugar.puntos["salida"].copy()
        elif accion == "agarrar" and sitio:
            destino = sitio - Vector((2.3, 0, 0))
        if destino:
            destino.x = min(max(destino.x, x_min - 2), x_max)
            if (destino - pos).length < 0.8:
                destino = None

        corre = accion in ("correr", "huir")
        t_marcha = 0.0
        if destino:
            tope = 0.6 if accion == "agarrar" else 1.0
            pasos, _ = act.plan_pasos((destino - pos).length, corre, v)
            t_marcha = min(dur * tope, pasos * (0.22 if corre else 0.42))
        inicio_pos, inicio_giro = pos.copy(), giro
        expresion = EXPRESION.get(accion, "happy")
        con_otro = tramo["otro"] or nombre == "tienda"
        enfado = tramo["otro"] and accion in ("huir", "agarrar", "enojo", "miedo")

        for k in range(n):
            t = k / fps
            f = cuadro + k
            if t < t_marcha:
                delta = destino - inicio_pos
                pose, hecho = act.marcha(t, t_marcha, delta.length, corre, v)
                pos = inicio_pos + delta.normalized() * hecho
                giro = girar(inicio_giro, giro_hacia(delta.x, delta.y), t / 0.25)
                meta = None
            else:
                if destino:
                    pos = destino.copy()
                gesto = "idle" if accion in ("caminar", "correr", "a_puerta", "entrar", "huir", "agarrar") else accion
                pose = act.gesto(gesto, t - t_marcha, v["expresividad"])
                meta = math.radians(20)          # actuar de cara a la cámara
                if accion == "agarrar" and sitio:
                    meta = math.radians(90)
                    u = t - t_marcha
                    pose["brazo_i"] = pose["brazo_d"] = act.curva(u, [(0, 0), (0.18, -25), (0.45, 90)])
                    pose["inclina"] = act.curva(u, [(0, 0), (0.2, -7), (0.45, 14), (0.8, 4)])
                    if u >= 0.45:
                        llevado = clave
                elif accion == "senalar" and sitio:
                    meta = math.radians(75)
                giro = girar(giro if k else inicio_giro, meta, 0.35)
            if llevado and accion != "agarrar":
                pose["brazo_i"] = pose["brazo_d"] = 90.0
                pose["abre"] = -6.0
            elif llevado and t >= t_marcha + 0.45:
                pose["brazo_i"] = pose["brazo_d"] = 90.0
            # Remate: en la reacción mira a cámara y baja los brazos.
            resto = dur - t
            cola = config["visual"]["segundos_reaccion"]
            if meta is not None and resto < cola and dur > cola + 1.2 and accion != "huir":
                m = act.suave((cola - resto) / 0.3)
                giro = girar(giro, math.radians(12), m * 0.6)
                if llevado is None:
                    pose["brazo_i"] *= 1 - 0.7 * m
                    pose["brazo_d"] *= 1 - 0.7 * m
                pose["mira"] *= 1 - m
            if accion == "miedo" and not destino:     # saltito hacia atrás
                pos = inicio_pos - Vector((2.2 * act.suave(t / 0.35), 0, 0))
                pose["salto"] += act.curva(t, [(0, 0), (0.18, 0.8), (0.35, 0)])
            suavizado = act.mezclar(previa, pose, act.suave((k + 1) / (0.18 * fps)))
            prota.aplicar(suavizado, pos, giro, f)
            prota.expresion(expresion, f, t, fps)

            # Objetos: en las manos, sobre su soporte o fuera de la escena.
            for nombre_obj, (raiz, _) in objetos.items():
                if nombre_obj == llevado:
                    donde = pos + Matrix.Rotation(giro, 3, "Z") @ Vector((0, -2.2, 3.6 + suavizado["salto"]))
                    raiz.rotation_euler = (0, 0, giro)
                else:
                    base = puestos.get((nombre, nombre_obj))
                    donde = base + Vector((0, 0, 3.6)) if base else Vector((0, 0, -500))
                    raiz.rotation_euler = (0, 0, 0)
                    raiz.keyframe_insert("rotation_euler", frame=f)
                raiz.location = donde
                raiz.keyframe_insert("location", frame=f)
                raiz.keyframe_insert("rotation_euler", frame=f)

            if con_otro:
                lado = lugar.puntos.get("vendedor", pos + Vector((6.5, 2.0, 0)))
                actitud = "enojo" if enfado else "idle"
                otro.aplicar(act.gesto(actitud, t, v["expresividad"]), lado,
                             giro_hacia(pos.x - lado.x, -8), f)
                otro.expresion("angry" if enfado else "neutral", f, t, fps)
            else:
                otro.aplicar(act.neutra(), Vector((0, 0, -500)), 0, f)

            fondo = lugar.puntos.get("fondo_y")
            for i, peaton in enumerate(peatones):
                if fondo is None:
                    peaton.aplicar(act.neutra(), Vector((0, 0, -500 - 10 * i)), 0, f)
                    continue
                signo = 1 if i % 2 == 0 else -1
                reloj = (f - 1) / fps
                pose_p, _ = act.marcha(reloj % 4.2, 4.2, 20, False, v)
                _, hecho = act.marcha(reloj % 4.2, 4.2, 20, False, v)
                x = lugar.origen.x + signo * (((int(reloj / 4.2) * 20 + hecho + i * 17) % 60) - 30)
                peaton.aplicar(pose_p, Vector((x, fondo, 0)), giro_hacia(signo), f)
                peaton.expresion("neutral", f, 1.0, fps)

        escenario[nombre] = (pos.copy(), giro)
        previa = suavizado
        ocupado = puestos.get((nombre, clave)) is not None
        tramo.update(enfado=enfado, desde=cuadro, hasta=cuadro + n - 1, t_marcha=t_marcha, con_otro=con_otro,
                     soporte=soportes[nombre] if ocupado else None)
        cuadro += n
    return cuadro - 1


def planos_de(tramo, indice, fps, reaccion):
    """[(desde, hasta, plano)] según lo que ocurre en el tramo."""
    a, b = tramo["desde"], tramo["hasta"]
    accion, texto = tramo["accion"], tramo["camara"]
    if tramo["t_marcha"] > 0:
        principal = "seguimiento"
    elif accion == "agarrar":
        principal = "medio"
    elif "contrapicado" in texto or accion == "enojo":
        principal = "contrapicado"
    elif tramo["con_otro"] and accion in ("idle", "mirar", "senalar"):
        principal = "dos"
    elif "general" in texto:
        principal = "general"
    else:
        principal = "medio"
    if indice == 0 or tramo.get("nuevo_lugar"):
        principal = "seguimiento" if tramo["t_marcha"] else "general"
    cola = int(reaccion * fps)
    if tramo["enfado"] and accion in ("miedo", "enojo") and b - a > 1.8 * fps:
        corte = a + int(1.0 * fps)
        return [(a, corte, "cara_otro"), (corte + 1, b, "medio")]
    emocion = accion not in ("caminar", "a_puerta", "entrar", "huir", "correr")
    if emocion and b - a > cola + 1.2 * fps:
        corte = b - cola
        if accion == "agarrar":
            corte = max(corte, a + int((tramo["t_marcha"] + 0.7) * fps))
        if b - corte < 0.8 * fps:
            return [(a, b, principal)]
        if "detalle" in texto and tramo["objeto"]:
            return [(a, a + int(fps), "detalle"), (a + int(fps) + 1, b, "cara")]
        return [(a, corte, principal), (corte + 1, b, "cara")]
    return [(a, b, principal)]


def cortar_mas(planos, tramo, fps, maximo):
    """Parte los planos largos en cortes cortos para mantener la intriga."""
    moverse = tramo["accion"] in ("caminar", "a_puerta", "entrar", "huir", "correr")
    if moverse:
        ciclo = ["pies", "seguimiento", "contrapicado"]     # primero no se ve quién
    else:
        ciclo = ["cara", "medio", "contrapicado"]
    if tramo["objeto"] and tramo["accion"] in ("senalar", "mirar", "sorpresa"):
        ciclo = ["detalle", "cara", "medio"]                # pista y luego reacción
    salida, turno = [], 0
    for a, b, plano in planos:
        trozos = max(int(round((b - a + 1) / fps / maximo)), 1)
        limites = [a + round((b - a + 1) * i / trozos) for i in range(trozos + 1)]
        for i in range(trozos):
            nuevo = plano
            if trozos > 1:
                nuevo = ciclo[turno % len(ciclo)]
                turno += 1
            if salida and salida[-1][2] == nuevo:      # que el corte se note
                nuevo = "medio" if nuevo != "medio" else "contrapicado"
            salida.append((limites[i], limites[i + 1] - 1, nuevo))
    return salida


def sujetos(plano, elenco, objetos, tramo):
    prota = elenco["prota"]
    mallas = [o for o in prota.objetos() if o.type == "MESH"]
    obj = objetos[tramo["objeto"]][1] if tramo["objeto"] else []
    if plano == "cara":
        cabeza = prota.piezas["cabeza"]
        return [cabeza, *cabeza.children_recursive]
    if plano == "cara_otro":
        cabeza = elenco["otro"].piezas["cabeza"]
        return [cabeza, *cabeza.children_recursive]
    if plano == "detalle":
        return obj
    if plano == "pies":
        piernas = [prota.piezas["pierna_i"], prota.piezas["pierna_d"]]
        return [o for p in piernas for o in (p, *p.children)]
    if tramo["accion"] in ("agarrar", "senalar"):
        mallas = mallas + obj
    if plano == "dos" or (tramo["con_otro"] and tramo["accion"] == "enojo"):
        mallas = mallas + [o for o in elenco["otro"].objetos() if o.type == "MESH"]
    return mallas


def rodar(tramos, elenco, objetos, config, fps):
    escena = bpy.context.scene
    camara = cam.crear_camara()
    margen = config["visual"]["margen_encuadre"]
    aspecto = config["video"]["width"] / config["video"]["height"]
    planos, fallos, lugar, lado = [], 0, None, 1
    for indice, tramo in enumerate(tramos):
        tramo["nuevo_lugar"] = tramo["lugar"] != lugar
        lugar = tramo["lugar"]
        interior = lugar in ("tienda", "casa")
        base_planos = planos_de(tramo, indice, fps, config["visual"]["segundos_reaccion"])
        for desde, hasta, plano in cortar_mas(base_planos, tramo, fps,
                                              config["visual"]["segundos_por_plano"]):
            lado = -lado
            muestras = {}
            for f in sorted({*range(desde, hasta + 1, 3), hasta}):
                escena.frame_set(f)
                raiz = elenco["prota"].raiz.matrix_world.translation.copy()
                muestras[f] = (raiz, cam.puntos_de(sujetos(plano, elenco, objetos, tramo)))
            sigue = plano in ("seguimiento", "cara", "pies", "contrapicado")
            puntos = [p - (r if sigue else Vector()) for r, pts in muestras.values() for p in pts]
            frente = None            # el primer plano busca la cara
            if plano == "cara":
                escena.frame_set((desde + hasta) // 2)
                frente = math.degrees(elenco["prota"].raiz.rotation_euler.z)
            objetivo, atras = cam.encuadrar(puntos, plano, margen, aspecto, lado,
                                            azimut_max=22 if interior and plano != "cara" else 60,
                                            azimut_fijo=frente)
            raices = {}
            for f in range(desde, hasta + 1):
                escena.frame_set(f)
                raices[f] = elenco["prota"].raiz.matrix_world.translation.copy()
            for f in range(desde, hasta + 1):
                base = raices[f] if sigue else Vector()
                # Golpe de zoom al cortar y temblor en las reacciones fuertes.
                s = (f - desde) / fps
                zoom = 1 + 0.18 * (1 - act.suave(s / 0.2)) - 0.035 * min(s, 1.5)
                temblor = Vector()
                if tramo["accion"] in ("sorpresa", "enojo", "miedo") and s < 0.45:
                    temblor = Vector((math.sin(s * 95), 0, math.cos(s * 80))) * 0.18 * (1 - s / 0.45)
                cam.colocar(camara, base + objetivo + temblor, atras * zoom, f)
            for f in muestras:
                escena.frame_set(f)
                fallos += cam.fuera_de_cuadro(camara, muestras[f][1]) > 0
            planos.append({"desde": desde, "hasta": hasta, "plano": plano, "lugar": lugar,
                           "accion": tramo["accion"], "escena": tramo["escena"]})
    return planos, fallos


def preparar_render(config, modo, escala):
    escena = bpy.context.scene
    video = config["video"]
    escena.render.resolution_x, escena.render.resolution_y = video["width"], video["height"]
    escena.render.resolution_percentage = escala
    escena.render.fps = video["fps"]
    if modo == "borrador":
        escena.render.engine = "BLENDER_WORKBENCH"
        escena.display.shading.light = "STUDIO"
        escena.display.shading.color_type = "MATERIAL"
        escena.display.shading.show_shadows = True
    else:
        escena.render.engine = config["render"]["engine"]
        escena.eevee.taa_render_samples = config["visual"]["muestras"]


def renderizar_video(salida):
    escena = bpy.context.scene
    imagen = escena.render.image_settings
    if hasattr(imagen, "media_type"):
        imagen.media_type = "VIDEO"
    imagen.file_format = "FFMPEG"
    escena.render.ffmpeg.format = "MPEG4"
    escena.render.ffmpeg.codec = "H264"
    escena.render.ffmpeg.audio_codec = "NONE"
    escena.render.filepath = str(salida)
    bpy.ops.render.render(animation=True)


def unir(video, audio, ass):
    if not shutil.which("ffmpeg"):
        print("AVISO: ffmpeg no está instalado; el video queda sin voz ni subtítulos.")
        return
    final = video.with_name(video.stem + "_final.mp4")
    orden = ["ffmpeg", "-y", "-i", str(video.resolve())]
    if audio:
        orden += ["-i", str(Path(audio).resolve())]
    if ass:
        # Ruta relativa: evita problemas con «C:» en el filtro de Windows.
        copia = video.with_suffix(".ass")
        shutil.copy(ass, copia)
        orden += ["-vf", f"ass={copia.name}"]
    orden += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(final.resolve())]
    subprocess.run(orden, check=True, cwd=video.parent)
    print(f"VIDEO FINAL: {final}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("guion")
    ap.add_argument("--modo", choices=("contacto", "borrador", "video"), default="contacto")
    ap.add_argument("--escala", type=int, default=50)
    ap.add_argument("--timeline")
    ap.add_argument("--audio")
    ap.add_argument("--ass")
    ap.add_argument("--sin-render", action="store_true")
    ap.add_argument("--rapido", action="store_true", help="contacto sin luces")
    args = ap.parse_args(argv)

    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    ruta = Path(args.guion).resolve()
    guion = json.loads(ruta.read_text(encoding="utf-8"))
    ruta_tl = Path(args.timeline) if args.timeline else (
        ROOT / config["paths"]["subtitles"] / f"{ruta.stem}_timeline.json")
    tiempos = None
    if ruta_tl.is_file():
        tiempos = json.loads(ruta_tl.read_text(encoding="utf-8"))["scenes"]
        if len(tiempos) != len(guion["scenes"]):
            raise ValueError("El timeline no corresponde a este guion.")

    bpy.ops.wm.open_mainfile(filepath=str(ROOT / config["paths"]["blender_scene"]))
    fps, v = config["video"]["fps"], config["visual"]
    for nombre in ("Suelo", "Plataforma_Central"):
        if nombre in bpy.data.objects:
            bpy.data.objects[nombre].hide_render = True
    iluminar(act.FRENTE, act.LATERAL)
    for o in bpy.context.scene.objects:
        if o.type == "LIGHT" and o.data.type == "SUN":
            o.data.energy *= 0.8 * v["intensidad_luz"]
    cielo = bpy.context.scene.world.node_tree.nodes
    next(n for n in cielo if n.type == "BACKGROUND").inputs["Strength"].default_value = 0.45

    tramos = planificar(guion, tiempos, config)
    tienda = guion.get("store_name") or (
        "CARNICERÍA" if re.search("carnicer|salchich", limpio(json.dumps(guion))) else "TIENDA")
    lugares = {n: mundo.construir(n, tienda, v["semilla"], v["densidad_escenario"])
               for n in dict.fromkeys(t["lugar"] for t in tramos)}
    definiciones = [("prota", ROJO, AZUL, PIEL, v["protagonista"]),
                    ("otro", BLANCO, VERDE, PIEL2, "carnicero")]
    ropas = ((VERDE, NEGRO, PIEL2), ((0.5, 0.05, 0.4), AZUL, PIEL),
             ((0.9, 0.3, 0.02), (0.1, 0.1, 0.12), PIEL2))
    definiciones += [(f"peaton{i}", *ropas[i % 3], "peaton") for i in range(v["peatones"])]
    elenco = act.crear_elenco(definiciones)
    objetos = crear_objetos()

    total = animar(tramos, lugares, elenco, objetos, config, fps)
    escena = bpy.context.scene
    escena.frame_start, escena.frame_end = 1, total
    planos, fallos = rodar(tramos, elenco, objetos, config, fps)
    print(f"Duración: {total / fps:.1f}s | tramos: {len(tramos)} | planos: {len(planos)}")
    for p in planos:
        print(f"  escena {p['escena']:>2} {p['lugar']:<7} {p['accion']:<9} {p['plano']:<12} "
              f"{(p['hasta'] - p['desde'] + 1) / fps:.1f}s")
    print(f"Muestras con algo fuera de cuadro: {fallos}")
    if args.sin_render:
        return

    preparar_render(config, "borrador" if args.rapido else args.modo, args.escala)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    carpeta = ROOT / config["paths"]["renders"]
    carpeta.mkdir(parents=True, exist_ok=True)
    if args.modo == "contacto":
        hoja = carpeta / f"contacto_{ruta.stem}_{marca}"
        hoja.mkdir()
        for i, p in enumerate(planos):
            escena.frame_set(p["desde"] + int((p["hasta"] - p["desde"]) * 0.6))
            escena.render.filepath = str(hoja / f"{i:02d}.png")
            bpy.ops.render.render(write_still=True)
        print(f"IMÁGENES: {hoja}")
    else:
        salida = carpeta / f"{ruta.stem}_{args.modo}_{marca}.mp4"
        renderizar_video(salida)
        print(f"VIDEO: {salida}")
        if args.audio or args.ass:
            unir(salida, args.audio, args.ass)


main()
