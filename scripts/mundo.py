"""VidexGen - Escenarios low-poly: calle, tienda, casa y parque.

Convención: la cámara está en -Y, el fondo en +Y, el suelo en z=0.
Un personaje mide ~5.3 unidades. Cada lugar vive en su propia zona de X.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from apariencia import material

ZONAS = {"calle": 0.0, "tienda": 300.0, "casa": 600.0, "parque": 900.0}
_mallas = {}


def _malla(forma, color):
    """Una sola malla por forma y color: miles de copias casi no pesan."""
    clave = (forma, color)
    if clave not in _mallas:
        malla = bpy.data.meshes.new(f"{forma}_mundo")
        bm = bmesh.new()
        if forma == "cubo":
            bmesh.ops.create_cube(bm, size=1)
        elif forma in ("cilindro", "cono"):
            bmesh.ops.create_cone(
                bm, cap_ends=True, segments=12, radius1=0.5,
                radius2=0.5 if forma == "cilindro" else 0.0, depth=1)
        else:
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5)
        bm.to_mesh(malla)
        bm.free()
        malla.materials.append(material(color, 0.75))
        _mallas[clave] = malla
    return _mallas[clave]


class Lugar:
    """Construye piezas en coordenadas locales y las agrupa para ocultarlas."""

    def __init__(self, nombre):
        self.nombre = nombre
        self.origen = Vector((ZONAS[nombre], 0, 0))
        self.objetos = []
        self.puntos = {}

    def p(self, x, y, z=0.0):
        return self.origen + Vector((x, y, z))

    def _enlazar(self, objeto):
        bpy.context.scene.collection.objects.link(objeto)
        self.objetos.append(objeto)
        return objeto

    def pieza(self, forma, color, pos, tam, giro=(0, 0, 0)):
        o = self._enlazar(bpy.data.objects.new(forma, _malla(forma, color)))
        o.location, o.scale, o.rotation_euler = self.p(*pos), tam, giro
        return o

    def cubo(self, color, x, y, z, ax, ay, az):
        """(x, y) centro, z base."""
        return self.pieza("cubo", color, (x, y, z + az / 2), (ax, ay, az))

    def texto(self, cadena, x, y, z, tam, color):
        curva = bpy.data.curves.new("Texto", "FONT")
        curva.body, curva.align_x, curva.align_y = cadena, "CENTER", "CENTER"
        curva.size, curva.extrude = tam, 0.05
        curva.materials.append(material(color))
        o = self._enlazar(bpy.data.objects.new("Texto", curva))
        o.location = self.p(x, y, z)
        o.rotation_euler = (math.radians(90), 0, 0)

    def luz(self, x, y, z, energia, color):
        dato = bpy.data.lights.new("Lampara", "POINT")
        dato.energy, dato.color = energia, color
        dato.shadow_soft_size = 1.5
        o = self._enlazar(bpy.data.objects.new("Lampara", dato))
        o.location = self.p(x, y, z)

    def mostrar(self, visible, cuadro):
        for o in self.objetos:
            o.hide_render = not visible
            o.keyframe_insert("hide_render", frame=cuadro)


# ---------- Componentes reutilizables ----------

VIDRIO, MARCO, MADERA = (0.25, 0.55, 0.75), (0.85, 0.82, 0.72), (0.23, 0.09, 0.025)
HOJA, TRONCO, METAL = (0.04, 0.3, 0.06), (0.14, 0.055, 0.015), (0.06, 0.07, 0.09)


def ventana(l, x, y, z, ancho=2.4, alto=2.6):
    l.cubo(MARCO, x, y, z, ancho + 0.4, 0.3, alto + 0.4)
    l.cubo(VIDRIO, x, y - 0.1, z + 0.2, ancho, 0.3, alto)
    l.cubo(MARCO, x, y - 0.2, z + 0.2, 0.15, 0.2, alto)
    l.cubo(MARCO, x, y - 0.25, z - 0.1, ancho + 0.7, 0.6, 0.25)


def edificio(l, x, y, ancho, alto, color, techo, puerta=True):
    l.cubo(color, x, y + 2, 0, ancho, 4, alto)
    l.cubo(techo, x, y + 1.8, alto, ancho + 0.4, 4.6, 0.5)
    columnas = max(int(ancho // 3.6), 1)
    for piso in range(int((alto - 6) // 4) + 1):
        for c in range(columnas):
            vx = x - ancho / 2 + (c + 0.5) * ancho / columnas
            ventana(l, vx, y - 0.05, 6.6 + piso * 4, 1.9, 2.1)
    if puerta:
        l.cubo(MARCO, x - ancho * 0.22, y - 0.05, 0, 2.9, 0.3, 5.9)
        l.cubo(techo, x - ancho * 0.22, y - 0.15, 0, 2.4, 0.3, 5.6)
        ventana(l, x + ancho * 0.2, y - 0.05, 1.8, ancho * 0.32, 2.8)


def arbol(l, x, y, escala=1.0):
    l.pieza("cilindro", TRONCO, (x, y, 1.6 * escala), (0.8 * escala, 0.8 * escala, 3.2 * escala))
    for dx, dz, r in ((0, 4.6, 3.6), (-1.0, 3.9, 2.4), (1.1, 4.1, 2.6)):
        l.pieza("esfera", HOJA, (x + dx * escala, y, dz * escala), (r * escala,) * 3)


def farola(l, x, y):
    l.pieza("cilindro", METAL, (x, y, 3.8), (0.3, 0.3, 7.6))
    l.cubo(METAL, x, y - 0.5, 7.5, 0.4, 1.4, 0.3)
    l.pieza("esfera", (1.0, 0.8, 0.3), (x, y - 1.1, 7.3), (0.7, 0.7, 0.6))


def auto(l, x, y, color):
    l.cubo(color, x, y, 0.5, 7.5, 3.2, 1.5)
    l.cubo(color, x - 0.5, y, 2.0, 4.0, 2.9, 1.4)
    l.cubo(VIDRIO, x - 0.5, y, 2.2, 3.5, 3.0, 0.9)
    for dx in (-2.4, 2.4):
        for dy in (-1.5, 1.5):
            l.pieza("cilindro", (0.01, 0.01, 0.012), (x + dx, y + dy, 0.7),
                    (1.4, 1.4, 0.6), (math.pi / 2, 0, 0))


def banca(l, x, y):
    l.cubo(MADERA, x, y, 1.1, 5, 1.4, 0.3)
    l.cubo(MADERA, x, y + 0.7, 1.9, 5, 0.3, 1.2)
    for dx in (-2.1, 2.1):
        l.cubo(METAL, x + dx, y, 0, 0.3, 1.2, 1.1)


def estanteria(l, x, y, ancho, azar):
    l.cubo(MADERA, x, y + 0.5, 0, ancho, 0.2, 7)
    colores = ((0.7, 0.04, 0.03), (0.95, 0.55, 0.02), (0.03, 0.35, 0.65),
               (0.2, 0.5, 0.05), (0.45, 0.025, 0.02))
    for nivel in range(4):
        z = 0.7 + nivel * 1.6
        l.cubo(MADERA, x, y, z, ancho, 1.2, 0.2)
        px = x - ancho / 2 + 0.6
        while px < x + ancho / 2 - 0.4:
            alto = azar.uniform(0.6, 1.15)
            l.pieza(azar.choice(("cubo", "cilindro", "esfera")),
                    azar.choice(colores), (px, y - 0.1, z + 0.2 + alto / 2),
                    (0.6, 0.6, alto))
            px += 0.9


# ---------- Lugares ----------

def calle(nombre_tienda, azar, densidad):
    l = Lugar("calle")
    l.cubo((0.55, 0.5, 0.42), 0, 1.5, -1, 130, 11, 1.02)           # acera
    l.cubo(MARCO, 0, -4.1, -1, 130, 0.4, 1.1)                      # bordillo
    l.cubo((0.045, 0.05, 0.065), 0, -26, -1.1, 130, 44, 1.0)       # calzada
    for i in range(-10, 11):
        l.cubo((0.9, 0.65, 0.05), i * 6, -12, -0.1, 3, 0.4, 0.02)
        l.cubo((0.4, 0.36, 0.3), i * 6, 1.5, 0.0, 0.08, 11, 0.025)
    paleta = ((0.75, 0.2, 0.08), (0.08, 0.35, 0.45), (0.85, 0.5, 0.08),
              (0.35, 0.12, 0.4), (0.12, 0.4, 0.16), (0.7, 0.65, 0.5))
    x = -52.0
    while x < 52:
        ancho = azar.choice((9.0, 11.0, 13.0))
        if x < 17 and x + ancho > 5:            # hueco reservado para la tienda
            x = 17.0
            continue
        edificio(l, x + ancho / 2, 7, ancho - 0.3, azar.choice((11.0, 14.0, 17.0)),
                 azar.choice(paleta), azar.choice(((0.1, 0.05, 0.04), (0.3, 0.08, 0.05))))
        x += ancho
    # Tienda: fachada con vitrina, toldo, letrero y puerta.
    edificio(l, 11, 7, 11.7, 13, (0.9, 0.42, 0.1), (0.25, 0.03, 0.02), puerta=False)
    l.cubo(MARCO, 9, 6.95, 0, 3.4, 0.3, 6.1)
    l.cubo(MADERA, 9, 6.8, 0, 2.9, 0.3, 5.8)
    l.cubo(VIDRIO, 9, 6.6, 2.8, 1.7, 0.2, 2.4)
    ventana(l, 14, 6.9, 1.4, 3.8, 3.4)
    for i in range(12):
        l.cubo((0.7, 0.02, 0.02) if i % 2 else (0.9, 0.9, 0.85),
               5.65 + i * 0.97, 5.9, 6.2, 0.97, 2.2, 0.35)
    l.cubo((0.3, 0.02, 0.015), 11, 6.7, 6.8, 11, 0.3, 1.8)
    l.texto(nombre_tienda, 11, 6.45, 7.7, min(1.4, 15 / max(len(nombre_tienda), 1)),
            (1.0, 0.75, 0.05))
    for x in (-27, -5, 21, 36):
        farola(l, x, 5.2)
    for x in (-19, 3, 28):
        arbol(l, x, 5.0, 0.85)
    auto(l, -33, -8, (0.02, 0.18, 0.65))
    if densidad > 0.5:
        auto(l, 34, -8, (0.65, 0.03, 0.03))
        banca(l, -9, 5.3)
        for x in (-33, 24):
            l.pieza("cilindro", (0.05, 0.22, 0.1), (x, 5.2, 1.1), (1.4, 1.4, 2.2))
    l.puntos = {"inicio": l.p(-13, 0), "centro": l.p(-1, 0), "puerta": l.p(9, 4.8),
                "salida": l.p(-22, 0), "objeto": l.p(3, 0),
                "fondo_y": 3.6, "rango": (-24.0, 24.0)}
    return l


def tienda(nombre_tienda, azar, densidad):
    l = Lugar("tienda")
    l.cubo((0.45, 0.24, 0.1), 0, -40, -1, 150, 100, 1.0)
    for i in range(-8, 9):
        for j in range(-8, 5):
            if (i + j) % 2:
                l.cubo((0.62, 0.4, 0.2), i * 2, j * 2, 0, 2, 2, 0.02)
    pared = (0.9, 0.55, 0.18)   # mismo naranja que la fachada exterior
    l.cubo(pared, 0, 9, 0, 34, 0.6, 26)
    for lado in (-16.5, 16.5):
        l.cubo((0.08, 0.3, 0.35), lado, -1, 0, 0.6, 20, 26)
    l.cubo((0.3, 0.02, 0.015), 0, 8.5, 9.3, 14, 0.4, 2)
    l.texto(nombre_tienda, 0, 8.2, 10.3, min(1.5, 19 / max(len(nombre_tienda), 1)),
            (1.0, 0.75, 0.05))
    for x in (-8, 0, 8):
        estanteria(l, x, 7.5, 7, azar)
    # Puerta y vitrina a la izquierda (por donde se entra desde la calle).
    l.cubo(MARCO, -16.1, 1, 0, 0.3, 3.6, 6.4)
    l.cubo(VIDRIO, -16.0, 1, 0, 0.3, 3.0, 6.0)
    l.cubo(MARCO, -16.1, -5.5, 2, 0.3, 6.4, 4.4)
    l.cubo((0.22, 0.55, 0.95), -16.0, -5.5, 2.2, 0.3, 6.0, 4.0)
    # Mostrador a la derecha.
    l.cubo(MADERA, 8.5, 3.0, 0, 7, 2, 2.3)
    l.cubo(MARCO, 8.5, 3.0, 2.3, 7.4, 2.4, 0.3)
    l.cubo(METAL, 10.5, 3.0, 2.6, 1.5, 1.2, 0.9)
    for x in (-7, 0, 7):
        l.pieza("cilindro", METAL, (x, 2, 13), (0.15, 0.15, 3))
        l.pieza("cono", (0.05, 0.3, 0.2), (x, 2, 11.5), (2.4, 2.4, 1.2))
        l.luz(x, 1.5, 10.5, 450, (1.0, 0.85, 0.6))
    if densidad > 0.5:
        for x in (-13, 14):
            for k in range(3):
                l.cubo(MADERA if k % 2 else (0.35, 0.16, 0.04), x, 6, k * 1.3, 2.4, 2, 1.25)
    l.puntos = {"inicio": l.p(-12, 0), "centro": l.p(-3, 0), "puerta": l.p(-13, 1),
                "salida": l.p(-14, 1), "objeto": l.p(1, 0),
                "vendedor": l.p(9, 5.3), "rango": (-12.0, 12.0)}
    return l


def casa(azar, densidad):
    l = Lugar("casa")
    l.cubo((0.35, 0.17, 0.06), 0, -40, -1, 150, 100, 1.0)
    l.cubo((0.18, 0.4, 0.5), 0, 8, 0, 34, 0.6, 26)
    for lado in (-16.5, 16.5):
        l.cubo((0.7, 0.55, 0.38), lado, -1, 0, 0.6, 19, 26)
    l.cubo(MARCO, 0, 7.6, 0, 33, 0.3, 0.6)
    l.cubo((0.55, 0.05, 0.08), 0, 0, 0, 14, 7, 0.04)               # alfombra
    l.cubo((0.08, 0.28, 0.14), -6, 6, 0, 8, 2.4, 1.7)              # sofá
    l.cubo((0.08, 0.28, 0.14), -6, 7, 1.7, 8, 0.8, 2)
    for x in (-9.8, -2.2):
        l.cubo((0.05, 0.2, 0.1), x, 6, 0, 0.8, 2.6, 2.8)
    estanteria(l, 9, 6.6, 5, azar)
    ventana(l, -6, 7.6, 6, 4.5, 3.5)
    for x, c in ((2, (0.9, 0.4, 0.05)), (4.6, (0.3, 0.1, 0.45))):
        l.cubo(MADERA, x, 7.6, 6.5, 2.2, 0.2, 2.6)
        l.cubo(c, x, 7.45, 6.8, 1.7, 0.2, 2.0)
    l.pieza("cilindro", METAL, (13, 5, 2.8), (0.25, 0.25, 5.6))
    l.pieza("cono", (0.95, 0.7, 0.3), (13, 5, 6.2), (2.4, 2.4, 1.6))
    l.luz(12, 3, 7, 500, (1.0, 0.75, 0.45))
    l.puntos = {"inicio": l.p(-11, 0), "centro": l.p(-2, 0), "puerta": l.p(-13, 0),
                "salida": l.p(-14, 0), "objeto": l.p(3, 0), "rango": (-12.0, 12.0)}
    return l


def parque(azar, densidad):
    l = Lugar("parque")
    l.cubo((0.09, 0.36, 0.05), 0, 0, -1.02, 130, 120, 1.0)
    l.cubo((0.5, 0.36, 0.18), 0, 0, -0.05, 130, 8, 0.07)           # sendero
    for i in range(int(14 * densidad) + 6):
        arbol(l, azar.uniform(-45, 45), azar.uniform(9, 26), azar.uniform(0.9, 1.5))
    banca(l, -7, 5.5)
    banca(l, 14, 5.5)
    l.pieza("cilindro", MARCO, (6, 9, 0.6), (8, 8, 1.2))
    l.pieza("cilindro", VIDRIO, (6, 9, 1.25), (7, 7, 0.2))
    l.pieza("cilindro", MARCO, (6, 9, 2.4), (1.2, 1.2, 3))
    l.pieza("esfera", VIDRIO, (6, 9, 4.2), (2.2, 2.2, 1.2))
    for x in (-18, 2, 22):
        farola(l, x, 5)
    for i in range(int(40 * densidad)):
        l.pieza("esfera", azar.choice(((0.9, 0.1, 0.2), (1.0, 0.6, 0.02), (0.6, 0.1, 0.7))),
                (azar.uniform(-30, 30), azar.uniform(4.5, 8), 0.2), (0.45,) * 3)
    l.puntos = {"inicio": l.p(-13, 0), "centro": l.p(-1, 0), "puerta": l.p(13, 0),
                "salida": l.p(-22, 0), "objeto": l.p(3, 0),
                "fondo_y": 3.6, "rango": (-24.0, 24.0)}
    return l


def construir(nombre, nombre_tienda="TIENDA", semilla=0, densidad=1.0):
    azar = random.Random(f"{nombre}-{semilla}")
    if nombre in ("calle", "tienda"):
        return (calle if nombre == "calle" else tienda)(nombre_tienda, azar, densidad)
    return (casa if nombre == "casa" else parque)(azar, densidad)
