"""VidexGen - Personajes R6 y animaciones reutilizables.

El personaje mira hacia -Y con giro 0. Las piernas son rígidas: al caminar,
el desplazamiento del cuerpo se CALCULA a partir del ángulo de la pierna de
apoyo, por eso el pie no resbala.
"""
import math

import bpy
from mathutils import Euler, Matrix, Vector

from apariencia import crear_cara, duplicar, set_expression, vestir

FRENTE, LATERAL = Vector((0, -1, 0)), Vector((1, 0, 0))
PIEZAS = {
    "cabeza": "R6_Cabeza", "torso": "R6_Torso",
    "brazo_i": "R6_Brazo_Izquierdo", "brazo_d": "R6_Brazo_Derecho",
    "pierna_i": "R6_Pierna_Izquierda", "pierna_d": "R6_Pierna_Derecha",
}
CADERA, LARGO = 2.0, 2.0          # altura de la cadera = largo de la pierna


def neutra():
    """Ángulos en grados. Positivo = hacia adelante / arriba."""
    return dict.fromkeys((
        "brazo_i", "brazo_d", "abre", "pierna_i", "pierna_d", "inclina",
        "cabeza", "mira", "ladea", "salto", "alza_i", "alza_d"), 0.0) | {"estira": 1.0, "rebota": 1.0}


def suave(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def curva(t, puntos):
    if t <= puntos[0][0]:
        return puntos[0][1]
    for (a, va), (b, vb) in zip(puntos, puntos[1:]):
        if t <= b:
            return va + (vb - va) * suave((t - a) / (b - a))
    return puntos[-1][1]


def mezclar(a, b, k):
    return {c: a[c] + (b[c] - a[c]) * k for c in b}


def plan_pasos(distancia, correr, ajustes):
    """Número de pasos y amplitud exacta para recorrer 'distancia'."""
    amplitud = math.radians(50 if correr else 35) * ajustes["longitud_paso"]
    paso = 2 * LARGO * math.sin(amplitud)
    n = max(int(round(distancia / paso)), 2)        # incluye medio paso al salir y al llegar
    seno = min(distancia / ((n - 1) * 2 * LARGO), 0.95)
    return n, seno


def marcha(t, duracion, distancia, correr, ajustes):
    """Pose y distancia recorrida en el instante t."""
    p = neutra()
    n, seno = plan_pasos(distancia, correr, ajustes)
    avance_paso = min(duracion / n, 0.22 if correr else 0.42)
    u = min(max(t / avance_paso, 0.0), n - 1e-6)
    i, s = int(u), u - int(u)
    primero, ultimo = i == 0, i == n - 1
    # Seno del ángulo de la pierna de apoyo: baja linealmente = velocidad constante.
    ini, fin = (0 if primero else seno), (0 if ultimo else -seno)
    apoyo = ini + (fin - ini) * s
    desde, hasta = (0 if primero else -seno), (0 if ultimo else seno)
    libre = desde + (hasta - desde) * suave(s)
    hecho = 0.0
    for k in range(i):
        hecho += LARGO * seno * (1 if k == 0 else 2)
    hecho += LARGO * (ini - apoyo)
    a, b = ("pierna_i", "pierna_d") if i % 2 == 0 else ("pierna_d", "pierna_i")
    p[a] = math.degrees(math.asin(apoyo))
    p[b] = math.degrees(math.asin(libre))
    p["alza_" + b[-1]] = math.sin(math.pi * s) * (0.55 if correr else 0.28)
    brazo = (1.8 if correr else 1.45) * ajustes["amplitud_brazos"]
    p["brazo_i"], p["brazo_d"] = -p["pierna_i"] * brazo, -p["pierna_d"] * brazo
    p["inclina"] = 18 if correr else 4
    fase = math.pi * (i + s)
    p["cabeza"] = (-10 if correr else 0) + 6 * math.sin(2 * fase - 1)
    p["mira"] = -8 * math.sin(fase)
    p["rebota"] = 1 + 0.07 * ajustes["rebote"] * (math.sin(math.pi * s) - 0.6)
    p["ladea"] = (2 if i % 2 else -2) * math.sin(math.pi * s)
    p["salto"] = math.sin(math.pi * s) * (0.35 if correr else 0.05) * ajustes["rebote"]
    if u >= n - 1e-3:
        p = neutra()
    return p, hecho


def gesto(accion, t, fuerza):
    """Actuación en el sitio: anticipación, acción, recuperación y pausa."""
    p = neutra()

    def c(*puntos):
        return curva(t, puntos)

    if accion == "sorpresa":   # se aplasta, sale disparado y queda temblando
        p["estira"] = c((0, 1), (0.22, 0.68), (0.38, 1.42), (0.68, 1.05), (0.8, 0.72), (0.98, 1.14), (1.15, 1))
        p["salto"] = c((0.24, 0), (0.48, 1.9), (0.78, 0))
        p["brazo_i"] = p["brazo_d"] = c((0, 0), (0.22, -40), (0.45, 70), (0.9, 45))
        p["abre"] = c((0.22, 0), (0.45, 140), (0.9, 105))
        p["pierna_i"] = c((0.3, 0), (0.48, 38), (0.78, 0))
        p["pierna_d"] = -p["pierna_i"]
        p["cabeza"] = c((0, 0), (0.22, 26), (0.45, -30), (0.9, -14))
        p["inclina"] = c((0.22, 8), (0.48, -20), (1.0, -9))
        if t > 0.95:
            p["mira"] = 6 * math.sin(t * 38)
    elif accion == "miedo":
        k = c((0, 0), (0.22, 1.25), (0.4, 1))
        temblor = math.sin(t * 38) * k
        p.update(brazo_i=65 * k + 18 * temblor, brazo_d=65 * k - 18 * temblor,
                 abre=45 * k, inclina=-24 * k, cabeza=10 * k + 5 * temblor,
                 mira=9 * temblor, ladea=4 * temblor, pierna_i=26 * k,
                 pierna_d=-20 * k, estira=1 - 0.14 * k + 0.025 * temblor)
    elif accion == "alegria":
        k = c((0, 0), (0.22, 1))
        brinco = abs(math.sin(max(t - 0.2, 0) * 8))
        baile = math.sin(t * 8) * k
        p.update(brazo_i=155 * k + 25 * baile, brazo_d=155 * k - 25 * baile,
                 abre=38 * k + 22 * brinco, salto=1.5 * brinco * k,
                 cabeza=-18 * k, ladea=16 * baile, pierna_i=28 * baile,
                 pierna_d=-28 * baile, estira=1 + (brinco - 0.5) * 0.3 * k)
    elif accion == "reir":             # carcajada doblándose
        k = c((0, 0), (0.25, 1))
        ja = math.sin(t * 19) * k
        dobla = math.sin(t * 4.5) * k
        p.update(inclina=22 * dobla + 9 * ja, cabeza=-24 * dobla + 9 * ja,
                 brazo_i=45 * k + 20 * ja, brazo_d=45 * k - 20 * ja,
                 abre=30 * k, salto=0.25 * abs(ja), estira=1 + 0.09 * ja)
    elif accion == "enojo":
        k = c((0, 0), (0.18, -0.5), (0.36, 1.3), (0.5, 1))
        sacude = math.sin(t * 24) if t > 0.4 else 0
        pisa = max(math.sin(t * 12), 0) if t > 0.4 else 0
        p.update(inclina=13 * k, cabeza=-4 * k + 7 * sacude, abre=105 * k + 30 * sacude,
                 brazo_i=15 * k, brazo_d=15 * k,
                 mira=16 * sacude, salto=0.55 * pisa,
                 estira=1 + 0.11 * sacude * max(k, 0))
    elif accion == "confusion":
        p["ladea"] = c((0, 0), (0.25, 25), (0.9, 25), (1.1, -25))
        p["mira"] = c((0, 0), (0.3, 55), (0.7, 55), (0.9, -55), (1.4, -55), (1.6, 0))
        p["brazo_d"] = c((0.2, 0), (0.5, 150), (1.4, 150), (1.7, 40))
        p["abre"] = c((0.2, 0), (0.5, 30))
        p["estira"] = c((0, 1), (0.2, 0.9), (0.4, 1.08), (0.6, 1))
    elif accion == "senalar":
        p["brazo_d"] = c((0, 0), (0.18, -25), (0.4, 102), (0.55, 92))
        p["inclina"] = c((0, 0), (0.18, -5), (0.42, 9))
        p["cabeza"] = c((0.2, 0), (0.5, 5))
    elif accion == "mirar":
        p["mira"] = c((0, 0), (0.45, 38), (0.95, 38), (1.45, -38), (2.0, -38), (2.3, 0))
        p["inclina"] = c((0, 0), (0.4, 4))
    else:  # idle: respiración
        p["estira"] = 1 + 0.012 * math.sin(t * 3.2)
        p["brazo_i"] = p["brazo_d"] = 3 * math.sin(t * 3.2)
        p["mira"] = 5 * math.sin(t * 1.1)
    base = neutra()
    return mezclar(base, p, fuerza)


class Actor:
    def __init__(self, raiz, piezas, nombre):
        self.piezas, self.raiz = piezas, raiz
        self.cara = crear_cara(piezas["cabeza"], FRENTE, LATERAL, 0.0)
        bpy.context.view_layer.update()
        # Pivote de cadera: inclina el tronco sin mover las piernas.
        cadera = bpy.data.objects.new(f"Cadera_{nombre}", None)
        bpy.context.scene.collection.objects.link(cadera)
        cadera.parent = raiz
        cadera.location = (0, 0, CADERA)
        bpy.context.view_layer.update()
        for clave in ("torso", "cabeza", "brazo_i", "brazo_d"):
            o = piezas[clave]
            mundo = o.matrix_world.copy()
            o.parent = cadera
            o.matrix_parent_inverse.identity()
            o.matrix_basis = cadera.matrix_world.inverted() @ mundo
        self.cadera = cadera
        self.base = {c: o.location.copy() for c, o in piezas.items()}

    def objetos(self):
        return [self.raiz, *self.raiz.children_recursive]

    def aplicar(self, pose, pos, giro, cuadro):
        rad = math.radians
        estira = pose["estira"]
        ancho = 1 / math.sqrt(estira)
        # Con la pierna inclinada la cadera baja: así el pie sigue en el suelo.
        caidas = []
        for lado in "id":
            if pose[f"alza_{lado}"] < 0.01:
                a = rad(pose[f"pierna_{lado}"])
                canto = 0.5 if a > 0 else 0.8      # talón o punta del zapato
                caidas.append(LARGO * (1 - math.cos(a)) - canto * math.sin(abs(a)))
        baja = min(caidas or [0])
        self.raiz.location = pos + Vector((0, 0, pose["salto"] - baja))
        self.raiz.rotation_euler = (0, 0, giro)
        self.raiz.scale = (ancho, ancho, estira)
        for dato in ("location", "rotation_euler", "scale"):
            self.raiz.keyframe_insert(dato, frame=cuadro)
        self.cadera.rotation_euler = (rad(pose["inclina"]), rad(pose["ladea"]), 0)
        self.cadera.keyframe_insert("rotation_euler", frame=cuadro)
        self.cadera.scale = (1, 1, pose["rebota"])
        self.cadera.keyframe_insert("scale", frame=cuadro)
        for lado, signo in (("i", -1), ("d", 1)):
            brazo, pierna = self.piezas[f"brazo_{lado}"], self.piezas[f"pierna_{lado}"]
            brazo.rotation_euler = Euler((rad(-pose[f"brazo_{lado}"]),
                                          rad(-signo * pose["abre"]), 0), "YXZ")
            pierna.rotation_euler = (rad(-pose[f"pierna_{lado}"]), 0, 0)
            pierna.location = self.base[f"pierna_{lado}"] + Vector((0, 0, pose[f"alza_{lado}"]))
            brazo.keyframe_insert("rotation_euler", frame=cuadro)
            pierna.keyframe_insert("rotation_euler", frame=cuadro)
            pierna.keyframe_insert("location", frame=cuadro)
        cabeza = self.piezas["cabeza"]
        cabeza.rotation_euler = (rad(pose["cabeza"]), rad(pose["ladea"] * 0.6), rad(pose["mira"]))
        cabeza.keyframe_insert("rotation_euler", frame=cuadro)

    def expresion(self, nombre, cuadro, desde_cambio, fps):
        golpe = 1 + 0.55 * max(0, 1 - desde_cambio / 0.18)
        parpadeo = 0.1 if cuadro % round(2.6 * fps) < 3 else 1.0
        set_expression(self.cara, nombre, cuadro, golpe, parpadeo)

    def mostrar(self, visible, cuadro):
        """Solo se usa para ocultar al actor completo."""
        if visible:
            return
        for o in self.objetos():
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=cuadro)


def crear_elenco(definiciones):
    """definiciones: [(nombre, camisa, pantalon, piel, rol), ...]"""
    raiz = bpy.data.objects["R6_Felipacho_ROOT"]
    piezas = {c: bpy.data.objects[n] for c, n in PIEZAS.items()}
    # En escena_base.blend el origen de las piernas está en su centro: se sube
    # a la cadera (solo en memoria) para que giren desde la articulación.
    for clave in ("pierna_i", "pierna_d"):
        pierna = piezas[clave]
        arriba = max(e[2] for e in pierna.bound_box)
        if arriba > 0.01:
            pierna.data = pierna.data.copy()
            pierna.data.transform(Matrix.Translation((0, 0, -arriba)))
            pierna.location.z += arriba
    bpy.context.view_layer.update()
    copias = [(raiz, piezas)] + [duplicar(raiz, piezas) for _ in definiciones[1:]]
    bpy.context.view_layer.update()
    elenco = {}
    for (r, pz), (nombre, camisa, pantalon, piel, rol) in zip(copias, definiciones):
        vestir(pz, FRENTE, LATERAL, 0.0, camisa, pantalon, piel, rol)
        elenco[nombre] = Actor(r, pz, nombre)
    return elenco
