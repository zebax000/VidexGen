"""VidexGen - Apariencia: colores, luz, caras, ropa y escenario."""
import math

import bmesh
import bpy
from mathutils import Vector

VERTICAL = Vector((0, 0, 1))

# Colores en espacio lineal.
ROJO, AZUL, VERDE = (0.8, 0.03, 0.02), (0.02, 0.12, 0.6), (0.05, 0.45, 0.1)
AMARILLO, PIEL, PIEL2 = (1.0, 0.6, 0.01), (0.9, 0.5, 0.25), (0.6, 0.27, 0.13)
BLANCO, NEGRO, CAFE = (0.9, 0.9, 0.9), (0.008, 0.006, 0.006), (0.18, 0.06, 0.015)
CARNE, CIELO = (0.45, 0.025, 0.02), (0.22, 0.55, 0.95)

# ojo_alto, pupila, ceja_giro (+ enojo), ceja_altura, boca, ancho, alto
EXPRESIONES = {
    "neutral": (1.0, 1.0, 0, 0.0, "linea", 1.0, 1.0),
    "happy": (1.0, 1.1, -6, 0.02, "sonrisa", 1.0, 1.0),
    "laughing": (0.25, 1.0, -12, 0.05, "abierta", 1.3, 1.2),
    "surprised": (1.35, 0.8, -8, 0.10, "abierta", 0.7, 1.2),
    "scared": (1.45, 0.55, -24, 0.08, "abierta", 1.2, 0.9),
    "angry": (0.7, 0.9, 28, -0.05, "triste", 1.0, 1.0),
    "determined": (0.75, 1.0, 18, -0.03, "sonrisa", 0.9, 0.7),
    "confused": (1.0, 0.9, -14, 0.04, "linea", 0.6, 1.0),
}


def esquinas(objeto):
    return [objeto.matrix_world @ Vector(e) for e in objeto.bound_box]


def medidas(objeto, frente, lateral):
    """Centro, ancho, alto y distancia del centro a la cara delantera."""
    puntos = esquinas(objeto)
    centro = sum(puntos, Vector()) / 8
    lados = [p.dot(lateral) for p in puntos]
    alturas = [p.z for p in puntos]
    fondo = max((p - centro).dot(frente) for p in puntos)
    return centro, max(lados) - min(lados), max(alturas) - min(alturas), fondo


def material(color, brillo=0.55):
    nombre = f"VG_{color}_{brillo}"
    mat = bpy.data.materials.get(nombre)
    if mat is None:
        mat = bpy.data.materials.new(nombre)
        mat.use_nodes = True
        nodo = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        nodo.inputs["Base Color"].default_value = (*color, 1)
        nodo.inputs["Roughness"].default_value = brillo
        mat.diffuse_color = (*color, 1)  # color en vistas previas rápidas
    return mat


def pintar(objeto, color):
    objeto.data.materials.clear()
    objeto.data.materials.append(material(color))


def enlazar(objeto):
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


def emparentar(objeto, padre):
    objeto.parent = padre
    objeto.matrix_parent_inverse = padre.matrix_world.inverted()


def crear(nombre, forma, posicion, escala, color, giro_z=0.0, padre=None):
    """Cubo, esfera o cilindro de tamaño 1, escalado a las medidas dadas."""
    malla = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    if forma == "cubo":
        bmesh.ops.create_cube(bm, size=1)
    elif forma == "cilindro":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24,
                              radius1=0.5, radius2=0.5, depth=1)
    else:
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.5)
    bm.to_mesh(malla)
    bm.free()
    objeto = enlazar(bpy.data.objects.new(nombre, malla))
    objeto.location = posicion
    objeto.scale = escala
    objeto.rotation_euler = (0, 0, giro_z)
    pintar(objeto, color)
    if forma == "cubo":
        bisel = objeto.modifiers.new("Redondeo", "BEVEL")
        bisel.width, bisel.segments = 0.08, 3
    if padre:
        emparentar(objeto, padre)
    return objeto


def redondear(objeto, proporcion=0.1):
    """Bordes redondeados, proporcionales al tamaño de la malla."""
    ejes = list(zip(*(tuple(e) for e in objeto.bound_box)))
    lado = min(max(v) - min(v) for v in ejes) if ejes else 1
    bisel = objeto.modifiers.new("Redondeo", "BEVEL")
    bisel.width = proporcion * (lado or 1)
    bisel.segments = 3


def arco(nombre, curva, padre, posicion, escala, giro_z):
    """Boca curva: sonrisa (curva=1) o triste (curva=-1)."""
    puntos, caras = [], []
    for i in range(13):
        x = i / 12 - 0.5
        z = curva * (4 * x * x - 0.5) * 0.7
        grosor = 0.16 * (1 - 2.5 * x * x)
        puntos += [(x, 0, z - grosor), (x, 0, z + grosor)]
    for i in range(12):
        a = 2 * i
        caras.append((a, a + 2, a + 3, a + 1))
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(puntos, [], caras)
    objeto = enlazar(bpy.data.objects.new(nombre, malla))
    objeto.location, objeto.scale = posicion, escala
    objeto.rotation_euler = (0, 0, giro_z)
    pintar(objeto, NEGRO)
    emparentar(objeto, padre)
    return objeto


def crear_cara(cabeza, frente, lateral, giro_z):
    centro, ancho, alto, fondo = medidas(cabeza, frente, lateral)

    def punto(x, z, capa):
        return (centro + frente * (fondo + capa * 0.025 * ancho)
                + lateral * x * ancho + VERTICAL * z * alto)

    ojos = []
    for x in (-0.21, 0.21):
        base = (0.27 * ancho, 0.05 * ancho, 0.27 * alto)
        blanco = crear("Ojo", "esfera", punto(x, 0.1, 0), base, BLANCO,
                       giro_z, cabeza)
        pupila = crear("Pupila", "esfera", punto(x * 0.92, 0.09, 1),
                       (0.14 * ancho, 0.05 * ancho, 0.16 * alto), NEGRO,
                       giro_z, cabeza)
        brillo = crear("Brillo", "esfera", punto(x * 0.92 + 0.03, 0.13, 2),
                       (0.04 * ancho,) * 3, BLANCO, giro_z, cabeza)
        ceja = crear("Ceja", "cubo", punto(x, 0.31, 1),
                     (0.27 * ancho, 0.05 * ancho, 0.07 * alto), CAFE,
                     giro_z, cabeza)
        ojos.append({
            "x": x, "blanco": (blanco, blanco.scale.copy()),
            "pupila": (pupila, pupila.scale.copy()),
            "brillo": brillo, "ceja": (ceja, ceja.location.copy()),
        })

    pos = punto(0, -0.24, 1)
    boca_ancho, boca_alto = 0.44 * ancho, 0.3 * alto
    bocas = {
        "linea": [crear("Boca_Linea", "cubo", pos,
                        (boca_ancho * 0.7, 0.04 * ancho, 0.05 * alto), NEGRO,
                        giro_z, cabeza)],
        "sonrisa": [arco("Sonrisa", 1, cabeza, punto(0, -0.24, 1),
                         (boca_ancho, 1, boca_alto), giro_z)],
        "triste": [arco("Triste", -1, cabeza, punto(0, -0.26, 1),
                        (boca_ancho * 0.8, 1, boca_alto), giro_z)],
        "abierta": [
            crear("Boca_Abierta", "esfera", pos,
                  (boca_ancho * 0.8, 0.05 * ancho, boca_alto), NEGRO,
                  giro_z, cabeza),
            crear("Dientes", "cubo", punto(0, -0.15, 2),
                  (boca_ancho * 0.45, 0.03 * ancho, 0.05 * alto), BLANCO,
                  giro_z, cabeza),
        ],
    }
    base = {o: o.scale.copy() for grupo in bocas.values() for o in grupo}
    return {"ojos": ojos, "bocas": bocas, "base": base, "alto": alto,
            "giro_z": giro_z}


def set_expression(cara, nombre, cuadro, golpe=1.0, parpadeo=1.0):
    """Pone la expresión y la guarda como keyframe en el cuadro dado."""
    ojo_alto, pupila_t, ceja, subir, tipo, ancho, alto = EXPRESIONES[nombre]

    def escalar(objeto, base, x, z):
        objeto.scale = (base.x * x, base.y, base.z * z)
        objeto.keyframe_insert("scale", frame=cuadro)

    for ojo in cara["ojos"]:
        abierto = max(ojo_alto * parpadeo, 0.08)
        escalar(*ojo["blanco"], golpe, abierto * golpe)
        escalar(*ojo["pupila"], pupila_t, min(pupila_t, abierto * 1.5))
        ojo["brillo"].hide_render = abierto < 0.5
        ojo["brillo"].keyframe_insert("hide_render", frame=cuadro)

        objeto, lugar = ojo["ceja"]
        angulo = math.radians(ceja) * -math.copysign(1, ojo["x"])
        if nombre == "confused" and ojo["x"] > 0:
            angulo = math.radians(12)
        objeto.rotation_euler = (0, angulo, cara["giro_z"])
        objeto.location = lugar + VERTICAL * subir * cara["alto"] * golpe
        objeto.keyframe_insert("rotation_euler", frame=cuadro)
        objeto.keyframe_insert("location", frame=cuadro)

    for clave, grupo in cara["bocas"].items():
        for objeto in grupo:
            objeto.hide_render = clave != tipo
            objeto.keyframe_insert("hide_render", frame=cuadro)
            if clave == tipo:
                escalar(objeto, cara["base"][objeto], ancho * golpe, alto * golpe)


def vestir(piezas, frente, lateral, giro_z, camisa, pantalon, piel, rol):
    """Colorea el R6 y le pone manos, zapatos, gorro y ropa."""
    colores = {
        "cabeza": piel, "torso": camisa, "brazo_i": camisa, "brazo_d": camisa,
        "pierna_i": pantalon, "pierna_d": pantalon,
    }
    for clave, objeto in piezas.items():
        objeto.data = objeto.data.copy()  # color propio por pieza
        pintar(objeto, colores[clave])
        redondear(objeto)

    for clave in ("brazo_i", "brazo_d", "pierna_i", "pierna_d"):
        centro, ancho, alto, fondo = medidas(piezas[clave], frente, lateral)
        brazo = clave.startswith("brazo")
        crear("Mano" if brazo else "Zapato", "cubo",
              centro - VERTICAL * alto * 0.39 + frente * (0 if brazo else fondo * 0.3),
              (ancho * 1.08, fondo * (2.15 if brazo else 2.6), alto * 0.24),
              piel if brazo else NEGRO, giro_z, piezas[clave])

    c, ancho, alto, fondo = medidas(piezas["cabeza"], frente, lateral)
    cima = c + VERTICAL * alto * 0.5
    t, t_ancho, t_alto, t_fondo = medidas(piezas["torso"], frente, lateral)
    delante = t + frente * (t_fondo * 1.08)
    cabeza, torso = piezas["cabeza"], piezas["torso"]

    if rol == "felipacho":
        crear("Gorra", "cilindro", cima + VERTICAL * alto * 0.04,
              (ancho * 1.08, fondo * 2.15, alto * 0.24), AZUL, giro_z, cabeza)
        crear("Visera", "cubo", cima + frente * fondo * 1.35 - VERTICAL * alto * 0.02,
              (ancho * 0.7, fondo * 0.9, alto * 0.07), AZUL, giro_z, cabeza)
        for i in (-1, 0, 1):
            crear("Franja", "cubo", delante + VERTICAL * i * t_alto * 0.26,
                  (t_ancho * 0.96, t_fondo * 0.12, t_alto * 0.1),
                  AMARILLO, giro_z, torso)
    elif rol == "carnicero":
        crear("Gorro_Base", "cilindro", cima + VERTICAL * alto * 0.12,
              (ancho * 0.85, fondo * 1.7, alto * 0.35), BLANCO, giro_z, cabeza)
        crear("Gorro_Copa", "esfera", cima + VERTICAL * alto * 0.42,
              (ancho * 1.15, fondo * 2.3, alto * 0.45), BLANCO, giro_z, cabeza)
        for x in (-0.14, 0.14):
            crear("Bigote", "esfera",
                  c + frente * fondo * 1.08 + lateral * x * ancho
                  - VERTICAL * alto * 0.11,
                  (ancho * 0.32, ancho * 0.1, alto * 0.11), CAFE, giro_z, cabeza)
        crear("Delantal", "cubo", delante - VERTICAL * t_alto * 0.12,
              (t_ancho * 0.72, t_fondo * 0.15, t_alto * 0.95), ROJO, giro_z, torso)


def duplicar(raiz, piezas):
    """Copia el personaje (antes de vestirlo) para crear uno nuevo."""
    copias = {}
    for objeto in [raiz, *raiz.children_recursive]:
        nuevo = objeto.copy()
        if objeto.data:
            nuevo.data = objeto.data.copy()
        copias[objeto] = enlazar(nuevo)
    for original, nuevo in copias.items():
        if original.parent in copias:
            nuevo.parent = copias[original.parent]
    return copias[raiz], {c: copias[o] for c, o in piezas.items()}


def iluminar(frente, lateral):
    """Luz cartoon: colores vivos, cielo azul, sol principal y relleno."""
    escena = bpy.context.scene
    escena.view_settings.view_transform = "Standard"
    if escena.world is None:
        escena.world = bpy.data.worlds.new("Cielo")
    escena.world.use_nodes = True
    fondo = next(n for n in escena.world.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (*CIELO, 1)
    fondo.inputs["Strength"].default_value = 0.65

    for objeto in escena.objects:
        if objeto.type == "LIGHT":
            objeto.hide_render = True
    for nombre, hacia, energia, color in (
        ("Sol", frente + lateral * 0.7 + VERTICAL * 1.2, 2.3, (1.0, 0.92, 0.8)),
        ("Relleno", frente - lateral + VERTICAL * 0.4, 0.7, (0.65, 0.78, 1.0)),
        ("Contorno", -frente - lateral * 0.5 + VERTICAL, 1.2, (1.0, 0.75, 0.5)),
    ):
        luz = bpy.data.lights.new(nombre, "SUN")
        luz.energy, luz.color, luz.angle = energia, color, math.radians(25)
        objeto = enlazar(bpy.data.objects.new(nombre, luz))
        objeto.rotation_euler = (-hacia).to_track_quat("-Z", "Y").to_euler()


def carniceria(origen, frente, lateral, suelo, h, giro_z):
    base = Vector((origen.x, origen.y, suelo))
    fondo = base - frente * 3.6 * h
    crear("Pared", "cubo", fondo + VERTICAL * 1.6 * h,
          (20 * h, 0.1 * h, 3.2 * h), (0.95, 0.65, 0.25), giro_z)
    for i in range(-16, 30):
        crear("Baldosa", "cubo",
              fondo + frente * 0.08 * h + lateral * i * 0.34 * h
              + VERTICAL * 0.4 * h,
              (0.31 * h, 0.08 * h, 0.8 * h),
              BLANCO if i % 2 else (0.1, 0.55, 0.6), giro_z)
    for i in range(-8, 16):
        punto = fondo + lateral * i * 0.55 * h + frente * 0.2 * h
        crear("Colgado", "esfera", punto + VERTICAL * (1.3 + 0.1 * (i % 3)) * h,
              (0.17 * h, 0.17 * h, 0.55 * h), CARNE)

    letrero = bpy.data.curves.new("Letrero", "FONT")
    letrero.body, letrero.align_x = "CARNICERÍA", "CENTER"
    letrero.size, letrero.extrude = 0.55 * h, 0.03 * h
    letrero.materials.append(material(ROJO))
    texto = enlazar(bpy.data.objects.new("Letrero", letrero))
    texto.location = fondo + frente * 0.12 * h + VERTICAL * 2.05 * h
    texto.rotation_euler = (math.radians(90), 0, giro_z)

    for nombre, color in (("Suelo", (0.55, 0.35, 0.18)),
                          ("Plataforma_Central", (0.75, 0.55, 0.3))):
        objeto = bpy.data.objects.get(nombre)
        if objeto:
            pintar(objeto, color)