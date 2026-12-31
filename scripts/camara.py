"""VidexGen - Encuadres calculados a partir del tamaño real de los objetos."""
import math

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

LENTE, SENSOR = 55.0, 36.0
# plano: (azimut, elevación, distancia mínima)
PLANOS = {
    "general": (18, 10, 30), "medio": (26, 7, 17), "seguimiento": (12, 7, 24),
    "cara": (16, 3, 9), "cara_otro": (10, 3, 9), "detalle": (20, 14, 9), "dos": (30, 8, 20),
    "contrapicado": (22, -7, 15), "pies": (28, 8, 9),
}


def puntos_de(objetos):
    grafo = bpy.context.evaluated_depsgraph_get()
    puntos = []
    for o in objetos:
        if o.type == "MESH" and not o.hide_render:
            m = o.evaluated_get(grafo).matrix_world
            puntos += [m @ Vector(e) for e in o.bound_box]
    return puntos


def crear_camara():
    dato = bpy.data.cameras.new("Camara_Historia")
    dato.lens, dato.sensor_fit, dato.sensor_height = LENTE, "VERTICAL", SENSOR
    camara = bpy.data.objects.new("Camara_Historia", dato)
    bpy.context.scene.collection.objects.link(camara)
    bpy.context.scene.camera = camara
    return camara


def encuadrar(puntos, plano, margen, aspecto, lado=1, azimut_max=60, azimut_fijo=None):
    """Devuelve (objetivo, desplazamiento de cámara) que incluye todos los puntos."""
    azimut, elevacion, minima = PLANOS[plano]
    deseado = azimut * lado if azimut_fijo is None else azimut_fijo
    az = math.radians(max(-azimut_max, min(azimut_max, deseado)))
    el = math.radians(elevacion)
    atras = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    adelante = -atras
    derecha = adelante.cross(Vector((0, 0, 1))).normalized()
    arriba = derecha.cross(adelante)
    ejes = list(zip(*puntos))
    objetivo = Vector([(min(e) + max(e)) / 2 for e in ejes])
    tv = SENSOR / 2 / LENTE
    th = tv * aspecto
    util = 1 - margen
    # Abajo se deja más aire porque ahí van los subtítulos.
    abajo = util * (0.6 if plano in ("cara", "medio", "dos") else 0.9)
    if abajo < util:
        alto = max(p.z for p in puntos) - min(p.z for p in puntos)
        objetivo.z -= alto * 0.12
    distancia = minima
    for p in puntos:
        q = p - objetivo
        x, y, z = q.dot(derecha), q.dot(arriba), q.dot(adelante)
        distancia = max(distancia, abs(x) / (th * util) - z,
                        y / (tv * util) - z, -y / (tv * abajo) - z)
    posicion = atras * distancia
    posicion.z = max(posicion.z, 0.6 - objetivo.z)
    return objetivo, posicion


def colocar(camara, objetivo, desplazamiento, cuadro):
    camara.location = objetivo + desplazamiento
    camara.rotation_euler = (-desplazamiento).to_track_quat("-Z", "Y").to_euler()
    camara.keyframe_insert("location", frame=cuadro)
    camara.keyframe_insert("rotation_euler", frame=cuadro)


def fuera_de_cuadro(camara, puntos):
    escena = bpy.context.scene
    bpy.context.view_layer.update()
    malos = 0
    for p in puntos:
        v = world_to_camera_view(escena, camara, p)
        malos += not (-0.001 <= v.x <= 1.001 and -0.001 <= v.y <= 1.001 and v.z > 0)
    return malos
