import bpy
import json
import math
from pathlib import Path
from mathutils import Vector

# ============================================================
# VIDEXGEN - CREACION DE ESCENA BASE
# Compatible con Blender 5.3.1
# ============================================================

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


config = load_config()


# ============================================================
# UTILIDADES
# ============================================================

def get_collection(name):
    collection = bpy.data.collections.get(name)

    if collection is None:
        collection = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)

    return collection


def move_to_collection(obj, collection):
    for old_collection in list(obj.users_collection):
        old_collection.objects.unlink(obj)

    collection.objects.link(obj)


def create_material(name, color, roughness=0.8):
    material = bpy.data.materials.get(name)

    if material is None:
        material = bpy.data.materials.new(name)

    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True

    principled = material.node_tree.nodes.get("Principled BSDF")

    if principled:
        principled.inputs["Base Color"].default_value = (*color, 1.0)
        principled.inputs["Roughness"].default_value = roughness

    return material


def create_cube(name, dimensions, location, material, collection):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)

    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions

    bpy.ops.object.transform_apply(
        location=False,
        rotation=False,
        scale=True
    )

    obj.data.materials.append(material)
    move_to_collection(obj, collection)

    return obj


def create_pivot_part(
        name,
        dimensions,
        pivot,
        center,
        material,
        collection,
        parent
):
    """
    Crea una pieza cuyo origen queda en su pivote.
    Esto permite rotar brazos desde los hombros.
    """

    dx, dy, dz = dimensions

    cx = center[0] - pivot[0]
    cy = center[1] - pivot[1]
    cz = center[2] - pivot[2]

    vertices = []

    for x in (-dx / 2, dx / 2):
        for y in (-dy / 2, dy / 2):
            for z in (-dz / 2, dz / 2):
                vertices.append((cx + x, cy + y, cz + z))

    faces = [
        (0, 1, 3, 2),
        (4, 6, 7, 5),
        (0, 4, 5, 1),
        (2, 3, 7, 6),
        (0, 2, 6, 4),
        (1, 5, 7, 3)
    ]

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    obj.location = pivot
    obj.parent = parent

    return obj


# ============================================================
# LIMPIAR ESCENA
# ============================================================

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for collection in list(bpy.data.collections):
        if collection.name != "Collection":
            bpy.data.collections.remove(collection)


# ============================================================
# PERSONAJE R6
# ============================================================

def create_r6_character():
    print("Creando personaje R6...")

    characters = get_collection("PERSONAJES")

    # Materiales
    skin = create_material(
        "R6_Piel",
        (0.95, 0.65, 0.38)
    )

    shirt = create_material(
        "R6_Camisa",
        (0.1, 0.3, 0.95)
    )

    pants = create_material(
        "R6_Pantalon",
        (0.12, 0.16, 0.25)
    )

    # Control principal del personaje
    root = bpy.data.objects.new("R6_Felipacho_ROOT", None)
    characters.objects.link(root)

    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.8
    root.location = (0, 0, 0)

    # Cabeza
    create_pivot_part(
        "R6_Cabeza",
        (1.2, 1.2, 1.2),
        (0, 0, 4.65),
        (0, 0, 4.65),
        skin,
        characters,
        root
    )

    # Torso
    create_pivot_part(
        "R6_Torso",
        (2, 1, 2),
        (0, 0, 3),
        (0, 0, 3),
        shirt,
        characters,
        root
    )

    # Brazo izquierdo
    create_pivot_part(
        "R6_Brazo_Izquierdo",
        (0.8, 1, 2),
        (-1.4, 0, 3.9),
        (-1.4, 0, 2.9),
        skin,
        characters,
        root
    )

    # Brazo derecho
    create_pivot_part(
        "R6_Brazo_Derecho",
        (0.8, 1, 2),
        (1.4, 0, 3.9),
        (1.4, 0, 2.9),
        skin,
        characters,
        root
    )

    # Pierna izquierda
    create_pivot_part(
        "R6_Pierna_Izquierda",
        (0.9, 1, 2),
        (-0.5, 0, 1),
        (-0.5, 0, 1),
        pants,
        characters,
        root
    )

    # Pierna derecha
    create_pivot_part(
        "R6_Pierna_Derecha",
        (0.9, 1, 2),
        (0.5, 0, 1),
        (0.5, 0, 1),
        pants,
        characters,
        root
    )

    return root


# ============================================================
# ESCENARIO BASE
# ============================================================

def create_environment():
    print("Creando escenario...")

    environment = get_collection("ESCENARIO")

    grass = create_material(
        "Suelo_Verde",
        (0.12, 0.48, 0.2)
    )

    platform = create_material(
        "Plataforma",
        (0.2, 0.25, 0.35)
    )

    # Suelo
    create_cube(
        "Suelo",
        (200, 200, 0.3),
        (0, 0, -0.35),
        grass,
        environment
    )

    # Plataforma central
    create_cube(
        "Plataforma_Central",
        (14, 14, 0.4),
        (0, 0, -0.05),
        platform,
        environment
    )


# ============================================================
# ILUMINACION
# ============================================================

def create_lighting():
    print("Configurando iluminacion...")

    lighting = get_collection("ILUMINACION")

    bpy.ops.object.light_add(
        type="AREA",
        location=(0, -6, 10)
    )

    key = bpy.context.object
    key.name = "Luz_Principal"
    key.data.energy = 1800
    key.data.shape = "DISK"
    key.data.size = 8

    key.rotation_euler = (
        math.radians(25),
        0,
        0
    )

    move_to_collection(key, lighting)

    bpy.ops.object.light_add(
        type="AREA",
        location=(5, 4, 7)
    )

    fill = bpy.context.object
    fill.name = "Luz_Relleno"
    fill.data.energy = 1000
    fill.data.size = 6

    fill.rotation_euler = (
        math.radians(25),
        0,
        math.radians(140)
    )

    move_to_collection(fill, lighting)


# ============================================================
# CAMARA VERTICAL
# ============================================================

def create_camera():
    print("Configurando camara...")

    cameras = get_collection("CAMARAS")

    bpy.ops.object.camera_add(
        location=(6, -15, 7)
    )

    camera = bpy.context.object
    camera.name = "Camara_Principal"

    target = Vector((0, 0, 2.6))
    direction = target - camera.location

    camera.rotation_euler = direction.to_track_quat(
        "-Z",
        "Y"
    ).to_euler()

    camera.data.lens = 50
    camera.data.type = "PERSP"

    move_to_collection(camera, cameras)

    scene = bpy.context.scene
    scene.camera = camera


# ============================================================
# CONFIGURACION DE RENDER
# ============================================================

def configure_render():
    print("Configurando renderizado...")

    scene = bpy.context.scene

    video = config["video"]
    render = config["render"]

    scene.render.engine = render.get(
        "engine",
        "BLENDER_EEVEE_NEXT"
    )

    scene.render.resolution_x = video["width"]
    scene.render.resolution_y = video["height"]

    scene.render.resolution_percentage = render.get(
        "resolution_percentage",
        100
    )

    scene.render.fps = video["fps"]

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    scene.render.film_transparent = render.get(
        "transparent",
        False
    )

    if hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = render.get(
            "samples",
            32
        )

    scene.render.image_settings.color_depth = "8"

    scene.view_settings.view_transform = "AgX"

    # Fondo
    world = bpy.data.worlds.new("VidexGen_World")
    world.use_nodes = True

    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (
        0.18,
        0.28,
        0.45,
        1
    )

    background.inputs["Strength"].default_value = 0.6

    scene.world = world


# ============================================================
# GUARDAR ESCENA
# ============================================================

def save_scene():
    scene_path = ROOT / config["paths"]["blender_scene"]

    scene_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    bpy.ops.wm.save_as_mainfile(
        filepath=str(scene_path)
    )

    print(f"Escena guardada: {scene_path}")


# ============================================================
# EJECUCION PRINCIPAL
# ============================================================

def main():
    print("\n====================================")
    print("VIDEXGEN - CREANDO ESCENA BASE")
    print("====================================")

    clear_scene()

    create_environment()
    create_r6_character()
    create_lighting()
    create_camera()
    configure_render()

    save_scene()

    print("\nESCENA BASE CREADA CORRECTAMENTE")
    print("Blender 5.3.1")
    print("Personaje: R6")
    print("Resolucion: 1080x1920")
    print("Motor: Eevee Next")
    print("====================================")


if __name__ == "__main__":
    main()
