"""Renders the figure images (Eevee, 16 samples, 540x810) into assets/src/img/ and prints the time per render.
  blender -b --factory-startup --python analysis/make_renders.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import bpy  # noqa: E402

from bcqa import demo, model_qa, passes  # noqa: E402

OUT = os.path.join(ROOT, "assets", "src", "img")
os.makedirs(OUT, exist_ok=True)
times = {}
qa = {}


def shoot(name, plant="none", view="three_quarter", size=(540, 810)):
    t0 = time.perf_counter()
    body, rig, parts = demo.build_scene(plant=plant, stage=True, view=view)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    times[name] = round(time.perf_counter() - t0, 2)
    qa[name] = model_qa.run_all(body)
    return rig


for name, plant in (("clean", "none"), ("poke", "poke"), ("hole", "hole"), ("bulge", "bulge"), ("bare", "nogarment")):
    shoot(name, plant)
rig = shoot("front", "none", "front")
t0 = time.perf_counter()
passes.render_passes(rig, os.path.join(OUT, "pass.png"), (540, 810))
times["passes_3_renders"] = round(time.perf_counter() - t0, 2)
print("RENDER_TIMES", times)
import json  # noqa: E402

with open(os.path.join(ROOT, "assets", "src", "data.js"), "w") as f:   # figure data: QA verdicts of the rendered scenes
    f.write("const QA = " + json.dumps(qa) + ";\nconst TIMES = " + json.dumps(times) + ";\n")
sc = bpy.context.scene
