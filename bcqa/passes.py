"""Render the three inputs `overpaint.py` needs from a Blender scene (beauty, character mask, depth) plus the
character's bounding box on screen.

    shot.png          beauty render
    shot_mask.png     white = character (rig children), black = everything else
    shot_depth.png    white = near, black = far (what a depth ControlNet expects)
    shot_info.json    {"hero_box": [x0, y0, x1, y1]} in pixels, y from the top
"""
import json

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from .model_qa import _bbox


def _override_material(kind, near=0.0, far=1.0):
    m = bpy.data.materials.new("bcqa_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    if kind == "mask":
        em.inputs["Color"].default_value = (1, 1, 1, 1)
    else:
        cam = nt.nodes.new("ShaderNodeCameraData")
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.clamp = True
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = near, far
        rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 1.0, 0.0
        nt.links.new(cam.outputs["View Z Depth"], rng.inputs["Value"])
        nt.links.new(rng.outputs["Result"], em.inputs["Color"])
    return m


def render_passes(rig, out_png, res=(640, 640), engine="BLENDER_EEVEE", samples=16):
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    r = sc.render
    old = (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
           sc.view_settings.view_transform, sc.world, r.film_transparent)
    r.engine, (r.resolution_x, r.resolution_y), r.resolution_percentage = engine, res, 100
    if hasattr(sc, "eevee") and hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = samples
    base = out_png[:-4]
    chars = [o for o in rig.children if o.type == "MESH" and not o.hide_render]

    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)

    lo, hi = _bbox(chars)
    cam = sc.camera
    cdist = (cam.matrix_world.translation - (lo + hi) / 2).length
    radius = (hi - lo).length / 2
    sc.view_settings.view_transform = "Standard"
    black = bpy.data.worlds.new("bcqa_black")
    black.use_nodes = True
    next(n for n in black.node_tree.nodes if n.type == "BACKGROUND").inputs["Color"].default_value = (0, 0, 0, 1)
    sc.world = black
    for kind, near, far in (("mask", 0, 1), ("depth", cdist - radius, cdist + 2 * radius)):
        vl.material_override = _override_material(kind, near, far)
        hidden = []
        if kind == "mask":   # only the character is rendered
            hidden = [o for o in sc.objects if o.type in ("MESH", "CURVE") and o not in chars and not o.hide_render]
            for o in hidden:
                o.hide_render = True
        sc.render.filepath = f"{base}_{kind}.png"
        bpy.ops.render.render(write_still=True)
        for o in hidden:
            o.hide_render = False
    vl.material_override = None

    W, H = res
    pts = [world_to_camera_view(sc, cam, o.matrix_world @ Vector(c)) for o in chars for c in o.bound_box]
    box = [max(0, min(p.x for p in pts) * W), max(0, (1 - max(p.y for p in pts)) * H),
           min(W, max(p.x for p in pts) * W), min(H, (1 - min(p.y for p in pts)) * H)]
    with open(base + "_info.json", "w") as f:
        json.dump({"hero_box": [round(v) for v in box]}, f)
    (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
     sc.view_settings.view_transform, sc.world, r.film_transparent) = old
    return base
