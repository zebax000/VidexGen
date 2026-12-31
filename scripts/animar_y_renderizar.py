"""
VidexGen - Módulo 4. Prueba D: dos personajes, caras, ropa, color y cortes.
Todo se crea en memoria: no modifica el .blend.

blender --background --python-exit-code 1 --python scripts/animar_y_renderizar.py
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apariencia import (  # noqa: E402
    AZUL, BLANCO, CAFE, CARNE, NEGRO, PIEL, PIEL2, ROJO, VERDE, VERTICAL,
    carniceria, crear, crear_cara, duplicar, esquinas, iluminar,
    set_expression, vestir,
)

ROOT = Path(__file__).resolve().parent.parent
DURACION = 10.0

# Acciones de cada personaje: (segundo en que empieza, acción)
ACCIONES = {
    "felipacho": [(0, "caminar"), (3, "sorpresa"), (5, "agarrar"), (7, "correr")],
    "carnicero": [(0, "esperar"), (5.6, "enojo"), (7.3, "correr")],
}
EXPRESION = {
    "felipacho": [(0, "happy"), (3.4, "surprised"), (4.2, "laughing"),
                  (5, "determined"), (5.7, "laughing"), (7, "scared")],
    "carnicero": [(0, "neutral"), (2.2, "confused"), (5.6, "angry")],
}
# Cortes: (segundo, plano, a quién se enfoca)
CORTES = [
    (0.0, "perfil", "felipacho"), (1.2, "cara", "felipacho"),
    (2.1, "cara", "carnicero"), (3.0, "medio", "felipacho"),
    (4.2, "cara", "felipacho"), (5.0, "medio", "felipacho"),
    (6.0, "cara", "carnicero"), (7.0, "general", "felipacho"),
    (8.2, "cara", "carnicero"), (9.0, "cara", "felipacho"),
]
# Plano: (altura visible en alturas de personaje, altura a la que mira, ángulo)
PLANOS = {
    "general": (2.6, 0.55, 30),
    "perfil": (2.1, 0.55, 55),
    "medio": (1.6, 0.65, 35),
    "cara": (0.95, 0.86, 14),
}


def obtener(nombre):
    objeto = bpy.data.objects.get(nombre)
    if objeto is None:
        raise ValueError(f"No existe el objeto '{nombre}' en la escena base.")
    return objeto


def suave(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def vigente(lista, t):
    """Último elemento de la lista cuyo segundo ya llegó."""
    return [fila for fila in lista if fila[0] <= t + 1e-6][-1]


def rebase(t, inicio, duracion):
    """Transición rápida que se pasa de largo y regresa (efecto cartoon)."""
    x = min(max((t - inicio) / duracion, 0.0), 1.0) - 1
    return 1 + 3.2 * x ** 3 + 2.2 * x ** 2


def curva(t, puntos):
    """Valor entre poses clave [(segundo, valor), ...], con suavizado."""
    if t <= puntos[0][0]:
        return puntos[0][1]
    for (t0, v0), (t1, v1) in zip(puntos, puntos[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * suave((t - t0) / (t1 - t0))
    return puntos[-1][1]


def pose(accion, t, duracion, h, pierna, frente, lateral):
    """Devuelve la pose de una acción en el segundo t. Ángulos en grados."""
    u = t / duracion
    p = {
        "pos": Vector(), "giro": 0.0, "inclina": 0.0, "brazo_i": 0.0,
        "brazo_d": 0.0, "pierna_i": 0.0, "pierna_d": 0.0, "cabeza": 0.0,
        "mira": 0.0, "ojos": 1.0, "boca": 1.0, "cargando": False,
        "abre": 0.0, "estira": 1.0,
    }

    if accion in ("caminar", "correr"):
        corre = accion == "correr"
        fase = 2 * math.pi * t * (2.2 if corre else 1.0)
        paso = math.sin(fase)
        alto = abs(math.cos(fase))  # 1 cuando las piernas se cruzan
        amplitud = 75 if corre else 42
        p["pierna_i"], p["pierna_d"] = -amplitud * paso, amplitud * paso
        rebote = -pierna * (1 - math.cos(math.radians(amplitud * paso)))
        rebote += pierna * (0.4 if corre else 0.18) * alto
        p["pos"] = VERTICAL * rebote
        p["estira"] = 0.92 + 0.16 * alto
        p["mira"] = -8 * paso
        p["cabeza"] = 7 * math.sin(2 * fase - 1)
        if corre:
            arranque = suave(t / 0.3)
            p["giro"] = 90 * arranque
            p["pos"] += lateral * 2.4 * h * max(t - 0.3, 0)
            p["inclina"] = 22 * rebase(t, 0.15, 0.3)
            p["brazo_i"] = p["brazo_d"] = -95 + 12 * paso
            p["ojos"], p["boca"], p["cargando"] = 1.5, 4.0, True
            if 1.3 < t < 2.1:
                p["mira"] = -65
        else:
            p["pos"] -= frente * 2.7 * pierna * duracion * (1 - u)
            p["brazo_i"], p["brazo_d"] = 60 * paso, -60 * paso
            p["inclina"] = 5

    elif accion == "sorpresa":
        golpe = rebase(t, 0.4, 0.22)
        salto = math.sin(math.pi * min(max((t - 0.4) / 0.55, 0), 1))
        p["estira"] = curva(t, [
            (0, 1), (0.35, 0.72), (0.52, 1.35), (0.9, 1.0),
            (1.02, 0.75), (1.2, 1.1), (1.35, 1.0),
        ])
        p["pos"] = VERTICAL * h * 0.35 * salto
        p["brazo_i"] = p["brazo_d"] = -150 * golpe
        p["abre"] = 55 * golpe
        p["pierna_i"], p["pierna_d"] = -25 * salto, 25 * salto
        p["cabeza"] = curva(t, [(0, 0), (0.35, 15), (0.55, -18), (1.2, -8)])
        p["ojos"], p["boca"] = 1 + 0.6 * golpe, 1 + 4 * golpe
        if t > 1.2:
            p["mira"] = 5 * math.sin(t * 40)  # tiembla de emoción

    elif accion == "agarrar":
        # Toma impulso, lo agarra de golpe y celebra.
        p["brazo_i"] = p["brazo_d"] = curva(
            t, [(0, -150), (0.45, -170), (0.65, -80), (0.8, -90)])
        p["abre"] = curva(t, [(0, 55), (0.45, 60), (0.65, -5), (0.8, 0)])
        p["estira"] = curva(t, [
            (0, 1), (0.45, 1.18), (0.65, 0.72), (0.9, 1.22),
            (1.2, 0.85), (1.45, 1.0),
        ])
        p["cabeza"] = curva(t, [(0, -8), (0.45, -15), (0.65, 22), (1.0, -10)])
        p["cargando"] = t >= 0.65
        if p["cargando"]:
            festejo = math.sin(math.pi * min(max((t - 0.75) / 0.6, 0), 1))
            p["pos"] = VERTICAL * 0.25 * h * festejo
            p["ojos"], p["boca"] = 0.35, 3.5

    elif accion == "esperar":
        p["estira"] = 1 + 0.025 * math.sin(t * 5)
        p["mira"] = 10 * math.sin(t * 2.2)
        p["brazo_i"] = p["brazo_d"] = 4 * math.sin(t * 5)

    elif accion == "enojo":
        brinco = abs(math.sin(t * 11))
        entrada = rebase(t, 0.0, 0.25)
        p["brazo_i"] = (-135 + 35 * math.sin(t * 22)) * entrada
        p["brazo_d"] = (-135 - 35 * math.sin(t * 22)) * entrada
        p["abre"] = 35 * entrada
        p["inclina"] = 14 * entrada
        p["pos"] = VERTICAL * 0.08 * h * brinco
        p["estira"] = 0.9 + 0.18 * brinco

    return p


class Personaje:
    def __init__(self, raiz, piezas, frente, lateral):
        self.raiz, self.piezas, self.frente, self.lateral = raiz, piezas, frente, lateral
        self.origen = raiz.location.copy()
        self.escala = raiz.scale.copy()
        self.suelo = min(v.z for v in esquinas(piezas["pierna_i"]))
        self.lados = {
            c: math.copysign(1, (piezas[c].matrix_world.translation
                                 - raiz.matrix_world.translation).dot(lateral))
            for c in ("brazo_i", "brazo_d")
        }
        self.bases, self.espacios = {}, {}
        for clave, objeto in piezas.items():
            padre = objeto.matrix_world @ objeto.matrix_basis.inverted()
            self.espacios[clave] = padre.to_3x3().inverted()
            self.bases[clave] = objeto.matrix_basis.to_quaternion()
            objeto.rotation_mode = "QUATERNION"
        self.base_raiz = raiz.matrix_basis.to_quaternion()
        raiz.rotation_mode = "QUATERNION"
        self.cara = None

    def aplicar(self, p, cuadro):
        """Guarda la pose como keyframes. Devuelve el giro del cuerpo."""
        estira = p["estira"]
        ancho = 1 / math.sqrt(estira)
        self.raiz.scale = (self.escala.x * ancho, self.escala.y * ancho,
                           self.escala.z * estira)
        giro = Quaternion(VERTICAL, math.radians(p["giro"]))
        inclina = Quaternion(self.lateral, math.radians(p["inclina"]))
        self.raiz.rotation_quaternion = giro @ inclina @ self.base_raiz
        self.raiz.location = (self.origen + p["pos"] + VERTICAL
                              * (self.origen.z - self.suelo) * (estira - 1))
        for dato in ("scale", "rotation_quaternion", "location"):
            self.raiz.keyframe_insert(dato, frame=cuadro)

        for clave, objeto in self.piezas.items():
            if clave == "torso":
                continue
            eje = self.espacios[clave]
            rotacion = self.bases[clave]
            if clave in self.lados:
                abre = math.radians(p["abre"]) * self.lados[clave]
                rotacion = Quaternion(eje @ self.frente, abre) @ rotacion
            rotacion = Quaternion(eje @ self.lateral, math.radians(p[clave])) @ rotacion
            if clave == "cabeza":
                mira = math.radians(p["mira"])
                rotacion = Quaternion(eje @ VERTICAL, mira) @ rotacion
            objeto.rotation_quaternion = rotacion
            objeto.keyframe_insert("rotation_quaternion", frame=cuadro)
        return giro


def animar_escena(fps):
    raiz = obtener("R6_Felipacho_ROOT")
    camara_base = obtener("Camara_Principal")
    nombres = {
        "cabeza": "R6_Cabeza", "torso": "R6_Torso",
        "brazo_i": "R6_Brazo_Izquierdo", "brazo_d": "R6_Brazo_Derecho",
        "pierna_i": "R6_Pierna_Izquierda", "pierna_d": "R6_Pierna_Derecha",
    }
    piezas = {clave: obtener(nombre) for clave, nombre in nombres.items()}
    bpy.context.view_layer.update()

    # Frente del personaje: el eje horizontal que apunta hacia la cámara.
    hacia = camara_base.matrix_world.translation - raiz.matrix_world.translation
    if abs(hacia.x) > abs(hacia.y):
        frente = Vector((math.copysign(1, hacia.x), 0, 0))
    else:
        frente = Vector((0, math.copysign(1, hacia.y), 0))
    lateral = VERTICAL.cross(frente)
    giro_z = math.atan2(frente.x, -frente.y)

    suelo = min(v.z for v in esquinas(piezas["pierna_i"]))
    h = max(v.z for v in esquinas(piezas["cabeza"])) - suelo
    hombro = piezas["brazo_i"].matrix_world.translation.z
    largo_brazo = hombro - min(v.z for v in esquinas(piezas["brazo_i"]))
    pierna = piezas["pierna_i"].matrix_world.translation.z - suelo
    origen = raiz.location.copy()

    # El carnicero es una copia, a un lado y algo más atrás.
    raiz_c, piezas_c = duplicar(raiz, piezas)
    raiz_c.location = origen - lateral * 1.8 * h - frente * 0.6 * h
    bpy.context.view_layer.update()

    elenco = {
        "felipacho": Personaje(raiz, piezas, frente, lateral),
        "carnicero": Personaje(raiz_c, piezas_c, frente, lateral),
    }
    ropa = {"felipacho": (ROJO, AZUL, PIEL), "carnicero": (BLANCO, VERDE, PIEL2)}
    for nombre, actor in elenco.items():
        vestir(actor.piezas, frente, lateral, giro_z, *ropa[nombre], nombre)
        actor.cara = crear_cara(actor.piezas["cabeza"], frente, lateral, giro_z)

    iluminar(frente, lateral)
    carniceria(origen, frente, lateral, suelo, h, giro_z)

    # Mostrador del carnicero.
    mostrador = raiz_c.location + frente * 0.45 * h
    crear("Mostrador", "cubo",
          Vector((mostrador.x, mostrador.y, suelo + 0.2 * h)),
          (1.2 * h, 0.3 * h, 0.4 * h), CAFE, giro_z)

    # Salchichón gigante con puntas atadas y motas de grasa.
    reposo = Vector((origen.x, origen.y, hombro - 0.08 * h)) + frente * largo_brazo
    salchichon = crear("Salchichon_Gigante", "esfera", reposo,
                       (1.15 * h, 0.26 * h, 0.26 * h), CARNE, giro_z)
    detalles = [salchichon]
    for x in (-0.6, 0.6):
        detalles.append(crear("Atadura", "cubo", reposo + lateral * x * h,
                              (0.08 * h,) * 3, BLANCO, giro_z, salchichon))
    for x, z in ((-0.35, 0.03), (-0.15, -0.04), (0.05, 0.05), (0.25, -0.02), (0.4, 0.03)):
        detalles.append(crear(
            "Grasa", "esfera", reposo + lateral * x * h + frente * 0.11 * h
            + VERTICAL * z * h, (0.06 * h, 0.04 * h, 0.05 * h), BLANCO,
            giro_z, salchichon))
    altura = reposo.z - 0.13 * h - suelo
    pedestal = crear("Pedestal", "cubo",
                     Vector((reposo.x, reposo.y, suelo + altura / 2)),
                     (0.25 * h, 0.2 * h, altura), NEGRO, giro_z)
    desfase = reposo - origen

    datos_camara = bpy.data.cameras.new("Camara_Planos")
    datos_camara.lens = 50
    camara = bpy.data.objects.new("Camara_Planos", datos_camara)
    bpy.context.scene.collection.objects.link(camara)
    bpy.context.scene.camera = camara

    total = round(DURACION * fps)
    for cuadro in range(1, total + 1):
        t = (cuadro - 1) / fps
        poses, giros = {}, {}
        for nombre, actor in elenco.items():
            pistas = ACCIONES[nombre]
            inicio, accion = vigente(pistas, t)
            siguientes = [s for s, _ in pistas if s > inicio]
            fin = siguientes[0] if siguientes else DURACION
            p = pose(accion, t - inicio, fin - inicio, h, pierna, frente, lateral)
            if nombre == "carnicero" and accion == "correr":
                p["mira"] = 0
            poses[nombre] = p
            giros[nombre] = actor.aplicar(p, cuadro)

            cambio, expresion = vigente(EXPRESION[nombre], t)
            # La cara "salta" al cambiar y parpadea de vez en cuando.
            golpe = 1 + 0.3 * max(0, 1 - (t - cambio) / 0.18)
            parpadeo = 0.1 if cuadro % round(2.3 * fps) < 3 else 1.0
            set_expression(actor.cara, expresion, cuadro, golpe, parpadeo)

        corte, plano, foco = vigente(CORTES, t)
        actor, p = elenco[foco], poses[foco]

        if poses["felipacho"]["cargando"]:
            giro = giros["felipacho"]
            salchichon.location = elenco["felipacho"].raiz.location + giro @ desfase
            salchichon.rotation_euler.z = giro_z + math.radians(poses["felipacho"]["giro"])
        else:
            salchichon.location = reposo
            salchichon.rotation_euler.z = giro_z
        salchichon.keyframe_insert("location", frame=cuadro)
        salchichon.keyframe_insert("rotation_euler", frame=cuadro)

        # En los planos de cara, el pedestal y lo que no carga no estorban.
        ocultar = plano == "cara" and not poses["felipacho"]["cargando"]
        for objeto in [*detalles, pedestal]:
            objeto.hide_render = ocultar
            objeto.keyframe_insert("hide_render", frame=cuadro)

        visible, mira_a, angulo = PLANOS[plano]
        lugar = actor.raiz.location
        objetivo = Vector((lugar.x, lugar.y, suelo + mira_a * h + p["pos"].z * 0.8))
        # Golpe de zoom en cada corte y acercamiento lento después.
        zoom = 1 + 0.14 * (1 - suave((t - corte) / 0.18)) - 0.05 * (t - corte)
        distancia = visible * h / 0.72 * zoom
        direccion = giros[foco] @ (Quaternion(VERTICAL, math.radians(angulo)) @ frente)
        camara.location = objetivo + direccion * distancia + VERTICAL * 0.08 * h
        if 3.4 < t < 3.9 or 5.6 < t < 5.9:
            camara.location += lateral * 0.035 * h * math.sin(t * 90)
        camara.rotation_euler = (objetivo - camara.location).to_track_quat(
            "-Z", "Y").to_euler()
        camara.keyframe_insert("location", frame=cuadro)
        camara.keyframe_insert("rotation_euler", frame=cuadro)

    return total


def renderizar(config, total):
    escena = bpy.context.scene
    video, render = config["video"], config["render"]

    escena.frame_start, escena.frame_end = 1, total
    escena.render.engine = render["engine"]
    escena.render.fps = video["fps"]
    escena.render.resolution_x = video["width"]
    escena.render.resolution_y = video["height"]
    # Media resolución para que la prueba sea rápida.
    escena.render.resolution_percentage = 50
    escena.eevee.taa_render_samples = render["samples"]

    salida = ROOT / config["paths"]["renders"] / "prueba_d_color.mp4"
    salida.parent.mkdir(parents=True, exist_ok=True)

    imagen = escena.render.image_settings
    if hasattr(imagen, "media_type"):  # Blender 5.0 o posterior
        imagen.media_type = "VIDEO"
    imagen.file_format = "FFMPEG"
    escena.render.ffmpeg.format = render["container"]
    escena.render.ffmpeg.codec = render["codec"]
    escena.render.ffmpeg.audio_codec = "NONE"
    escena.render.filepath = str(salida)

    bpy.ops.render.render(animation=True)
    print(f"RENDER COMPLETADO: {salida}")


def main():
    print(f"Blender {bpy.app.version_string}")
    with (ROOT / "config.json").open("r", encoding="utf-8") as archivo:
        config = json.load(archivo)

    bpy.ops.wm.open_mainfile(filepath=str(ROOT / config["paths"]["blender_scene"]))
    renderizar(config, animar_escena(config["video"]["fps"]))


main()