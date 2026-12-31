"""Mide cuánto resbala el pie de apoyo al caminar y correr (0 = nada).

blender -b --python-exit-code 1 -P pruebas/medir_pies.py
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import actuacion as act  # noqa: E402

config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT / config["paths"]["blender_scene"]))
actor = act.crear_elenco([("prota", (1, 0, 0), (0, 0, 1), (1, 0.5, 0.3), "felipacho")])["prota"]

for nombre, correr in (("caminar", False), ("correr", True)):
    dur, dist, fps = 3.0, 12.0 if not correr else 24.0, 30
    peor, altura, anterior = 0.0, [], {}
    for f in range(1, int(dur * fps)):
        pose, hecho = act.marcha((f - 1) / fps, dur, dist, correr, config["visual"])
        actor.aplicar(pose, Vector((0, -hecho, 0)), 0.0, f)
        bpy.context.view_layer.update()
        for lado in "id":
            pierna = actor.piezas[f"pierna_{lado}"]
            suela = pierna.matrix_world @ Vector((0, 0, -act.LARGO))
            apoyado = pose[f"alza_{lado}"] < 0.01 and pose["salto"] < 0.01
            if apoyado and lado in anterior:
                peor = max(peor, abs(suela.y - anterior[lado]))
            if apoyado:
                anterior[lado] = suela.y
                altura.append(min((o.matrix_world @ Vector(e)).z
                                  for o in (pierna, *pierna.children)
                                  for e in o.bound_box))
            else:
                anterior.pop(lado, None)
    print(f"{nombre}: deslizamiento máximo entre cuadros {peor:.3f} u; "
          f"punto más bajo del pie apoyado {min(altura):.2f} a {max(altura):.2f} u")
