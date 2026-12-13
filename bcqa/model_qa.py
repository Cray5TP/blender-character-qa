"""Automatic character/garment QA for Blender 5.x. Run it before rendering; any failed check stops the render.

  check_person(body, objs, label)   garment penetration into the body, torso coverage, garment size
  check_exposure(body, objs, label) holes / opened seams: body vertices that are visible but not behind a garment
  check_layering(outer, inner)      inner garment (trousers) showing through the outer one (tunic)
  check_patch(name, faces, expected) a procedurally built cloth patch has no missing faces
  run_all(body)                     every check above on a scene, collected into one report (no stop at first failure)
  turnaround(people, out_png)       front / 3-4 / side / back contact sheet to look at before the render

Each check raises QAError with a measured number in the message, or prints "QA OK ..." and returns the message.
What is NOT checked: hands/fingers, textures, UVs, rig deformation, scale against a reference.
"""
import math
import os
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import garment as G

MAX_POKE = 0.03      # max fraction of garment vertices more than 2 mm inside the body
MIN_COVER = 0.90     # min fraction of torso (waist..shoulder) vertices within 3 cm of a garment surface
MIN_GARMENT = 0.25   # min garment height / body height; smaller means the fit is broken
MIN_PATCH = 0.97
MAX_EXPOSED = 0.01   # max fraction of body vertices that are visible from outside without a garment in front
NECK_OPEN = 0.12     # neck opening radius (m): bare skin this close to the neck bone is by design
GARMENT_KEYS = ("tunic", "pants", "robe", "hood", "dress", "suit", "shirt")   # object-name substrings that mark a garment
OUTER_KEYS = ("tunic", "robe", "dress")
INNER_KEYS = ("pants", "shirt")
TORSO_BONES = ("Hips", "Spine", "Spine1", "Spine2")
COVERED_BONES = TORSO_BONES + ("LeftArm", "RightArm")


class QAError(RuntimeError):
    pass


def _world(ob):
    """World-space vertices and polygons of the evaluated mesh (modifiers included)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world
    V = [mw @ v.co for v in me.vertices]
    F = [p.vertices[:] for p in me.polygons]
    ev.to_mesh_clear()
    return V, F


def garments_of(body, objs, names=None):
    """Garment meshes among objs: explicit `names`, or object names containing one of GARMENT_KEYS."""
    return [o for o in objs if o.type == "MESH" and o is not body and not o.hide_render
            and ((o.name in names) if names else any(k in o.name.lower() for k in GARMENT_KEYS))]


def _merged_bvh(objs):
    V, F = [], []
    for g in objs:
        GV, GF = _world(g)
        F += [[i + len(V) for i in f] for f in GF]
        V += GV
    return BVHTree.FromPolygons(V, F), V, F


def _torso_points(body, bones=TORSO_BONES):
    """Current-pose world positions of the body vertices whose strongest bone weight is a torso bone.
    MASK/SUBSURF modifiers change vertex numbering, so they are switched off while measuring. Picking
    by height would mix in hands and forearms when the arms hang down."""
    masks = [m for m in body.modifiers if m.type in ("MASK", "SUBSURF") and m.show_viewport]
    for m in masks:
        m.show_viewport = False
    bpy.context.view_layer.update()   # re-evaluate with them off so vertex numbers match the original
    try:
        # bone groups only: helper groups ('body', ...) may carry weight 1.0 as well
        names = {g.index: g.name[len(G.PRE):] for g in body.vertex_groups if g.name.startswith(G.PRE)}
        skin = body.vertex_groups.get("body")   # real skin only; helper shapes can have bone weights too
        skin = skin.index if skin else None
        keep = []
        for v in body.data.vertices:
            bones_v = [e for e in v.groups if e.group in names]
            on_skin = skin is None or any(e.group == skin and e.weight > 0 for e in v.groups)
            keep.append(on_skin and bool(bones_v) and names[max(bones_v, key=lambda e: e.weight).group] in bones)
        V, _ = _world(body)
    finally:
        for m in masks:
            m.show_viewport = True
        bpy.context.view_layer.update()
    if len(V) != len(keep):   # a wrong check must not look like a pass
        raise QAError(f"{body.name}: torso vertex count mismatch ({len(V)} != {len(keep)})")
    return [v for v, k in zip(V, keep) if k]


def _outside_neckline(body, pts):
    """A neck opening is a design choice: skin within NECK_OPEN of the neck bone head is not counted."""
    rig = body.find_armature()
    if not rig or G.PRE + "Neck" not in rig.pose.bones:
        return pts
    neck = rig.matrix_world @ rig.pose.bones[G.PRE + "Neck"].head
    return [p for p in pts if (p - neck).length > NECK_OPEN]


VERBOSE = True   # run_all() silences the per-check "QA OK" lines; it reports them itself


def _report(msg):
    if VERBOSE:
        print(msg, flush=True)
    return msg


def check_person(body, objs, label="", names=None):
    garments = garments_of(body, objs, names)
    if not garments:
        raise QAError(f"{label}: no garment found")
    BV, BF = _world(body)
    bz = np.array([v.z for v in BV])
    H = np.ptp(bz)
    bbvh = BVHTree.FromPolygons(BV, BF)
    report, V, F = [], [], []
    for g in garments:
        GV, GF = _world(g)
        ratio = np.ptp([v.z for v in GV]) / H
        if ratio < MIN_GARMENT:
            raise QAError(f"{label}: {g.name} broken fit (garment height {ratio:.2f} x body)")
        inside = 0
        for v in GV:
            co, n, _, _ = bbvh.find_nearest(v)
            if co is not None and (v - co).dot(n) < -0.002:
                inside += 1
        poke = inside / max(1, len(GV))
        if poke > MAX_POKE:
            raise QAError(f"{label}: {g.name} pokes into the body ({poke:.1%} of vertices)")
        report.append(f"{g.name.split('.')[-1]} height {ratio:.2f} poke {poke:.1%}")
        F += [[i + len(V) for i in f] for f in GF]
        V += GV
    gbvh = BVHTree.FromPolygons(V, F)
    torso = _outside_neckline(body, _torso_points(body))
    covered = sum(1 for v in torso if (gbvh.find_nearest(v)[3] or 1.0) < 0.03) / max(1, len(torso))
    if covered < MIN_COVER:
        raise QAError(f"{label}: torso is exposed (coverage {covered:.0%})")
    return _report(f"QA OK {label}: coverage {covered:.0%} | " + " | ".join(report))


def check_exposure(body, objs, label="", views=8, radius=3.0, names=None):
    """Hole / opened-seam check: shoot rays from several directions around the character at torso and
    upper-arm vertices. A vertex that is not hidden by another part of the body but has no garment in
    front of it is a hole."""
    gbvh, _, _ = _merged_bvh(garments_of(body, objs, names))
    BV, BF = _world(body)
    bbvh = BVHTree.FromPolygons(BV, BF)
    pts = _torso_points(body, COVERED_BONES)[::3]
    pts = _outside_neckline(body, pts)
    c = Vector(np.mean([p[:] for p in pts], axis=0))
    seen = exposed = 0
    for i in range(views):
        a = 2 * math.pi * i / views
        for dz in (-0.4, 0.3):
            eye = c + Vector((math.cos(a) * radius, math.sin(a) * radius, dz))
            for p in pts:
                d = p - eye
                dist = d.length
                d.normalize()
                b = bbvh.ray_cast(eye, d, dist + 0.01)
                if b[0] is None or b[3] < dist - 0.005:   # hidden behind another body part: not counted
                    continue
                seen += 1
                exposed += gbvh.ray_cast(eye, d, dist)[0] is None
    r = exposed / max(1, seen)
    if r > MAX_EXPOSED:
        raise QAError(f"{label}: hole or opened seam ({r:.1%} of the body that should be covered is visible)")
    return _report(f"QA OK {label}: exposure {r:.2%} ({seen} sight lines)")


def check_layering(outer, inner, label="", views=8, radius=3.0, above=0.05):
    """Layered clothes: an inner-garment vertex that is more than `above` metres above the outer garment's lowest
    point and is visible from outside without passing through the outer garment is a failure."""
    obvh = _merged_bvh([outer])[0]
    IV, IF = _world(inner)
    ibvh = BVHTree.FromPolygons(IV, IF)
    hem = min(v.z for v in _world(outer)[0]) + above
    pts = [v for v in IV if v.z > hem][::2]
    if not pts:
        return _report(f"QA OK {label}: layering (nothing above the hem)")
    c = Vector(np.mean([p[:] for p in pts], axis=0))
    seen = out = 0
    for i in range(views):
        a = 2 * math.pi * i / views
        for dz in (-0.3, 0.3):
            eye = c + Vector((math.cos(a) * radius, math.sin(a) * radius, dz))
            for p in pts:
                d = p - eye
                dist = d.length
                d.normalize()
                h = ibvh.ray_cast(eye, d, dist + 0.01)
                if h[0] is None or h[3] < dist - 0.005:   # hidden behind another part of the inner garment
                    continue
                seen += 1
                out += obvh.ray_cast(eye, d, dist)[0] is None
    r = out / max(1, seen)
    if r > MAX_EXPOSED:
        raise QAError(f"{label}: {inner.name.split('.')[0]} shows through {outer.name.split('.')[0]} ({r:.1%})")
    return _report(f"QA OK {label}: layering {r:.2%}")


def check_patch(name, faces, expected):
    """A procedurally built patch (flag, banner, cloth strip) must have at least MIN_PATCH of its designed faces."""
    r = faces / max(1, expected)
    if r < MIN_PATCH:
        raise QAError(f"{name}: patch has holes ({faces} of {expected} designed faces = {r:.0%})")
    return _report(f"QA OK {name}: {faces}/{expected} faces")


def run_all(body, objs=None, label="", names=None):
    """Run every check and collect the results. Returns {"label", "ok", "seconds", "checks": [...]}."""
    objs = list(objs if objs is not None else bpy.context.scene.objects)
    label = label or body.name
    results = []

    def run(name, fn, *a, **k):
        t0 = time.perf_counter()
        try:
            msg, ok = fn(*a, **k)[len(f"QA OK {label}: "):], True   # checks return 'QA OK <label>: <numbers>'
        except QAError as e:
            msg, ok = str(e), False
        results.append({"check": name, "ok": ok, "message": msg, "seconds": round(time.perf_counter() - t0, 3)})

    global VERBOSE
    t0 = time.perf_counter()
    gs = garments_of(body, objs, names)
    VERBOSE, was = False, VERBOSE
    try:
        run("person", check_person, body, objs, label, names)
        if gs:
            run("exposure", check_exposure, body, objs, label, names=names)
        for o in [g for g in gs if any(k in g.name.lower() for k in OUTER_KEYS)]:
            for i in [g for g in gs if g is not o and any(k in g.name.lower() for k in INNER_KEYS)]:
                run(f"layering {i.name} in {o.name}", check_layering, o, i, label)
    finally:
        VERBOSE = was
    return {"label": label, "ok": all(r["ok"] for r in results), "seconds": round(time.perf_counter() - t0, 3),
            "checks": results}


def _bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def turnaround(people, out_png, res=360, engine="BLENDER_EEVEE", samples=16):
    """people: [(label, rig)] -> one PNG sheet, one row per character: front, 3/4, side, back.
    The character faces the rig's -Y axis (Mixamo / MPFB convention). Cheap renders (Eevee, 16 samples)."""
    sc = bpy.context.scene
    cam = bpy.data.objects.new("qa_cam", bpy.data.cameras.new("qa_cam"))
    sc.collection.objects.link(cam)
    cam.data.lens = 50
    lamp = None
    if not any(o.type == "LIGHT" for o in sc.objects):   # temporary light so a bare scene is not black
        lamp = bpy.data.objects.new("qa_sun", bpy.data.lights.new("qa_sun", "SUN"))
        lamp.data.energy = 3.0
        lamp.rotation_euler = (math.radians(50), 0, math.radians(30))
        sc.collection.objects.link(lamp)
    old = (sc.camera, sc.render.engine, sc.render.resolution_x, sc.render.resolution_y,
           sc.render.resolution_percentage, sc.render.filepath)
    sc.camera, sc.render.engine = cam, engine
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = res, int(res * 1.5), 100
    if hasattr(sc, "eevee") and hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = samples
    tiles = []
    for label, rig in people:
        meshes = [o for o in rig.children if o.type == "MESH" and not o.hide_render]
        lo, hi = _bbox(meshes)
        c = (lo + hi) / 2
        dist = max(hi.z - lo.z, 0.5) * 1.9
        face = rig.matrix_world.to_3x3() @ Vector((0, -1, 0))
        base = math.atan2(face.y, face.x)
        for deg in (0, 45, 90, 180):
            a = base + math.radians(deg)
            cam.location = c + Vector((math.cos(a) * dist, math.sin(a) * dist, 0.1))
            cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(os.path.dirname(os.path.abspath(out_png)), f"_qa_{label}_{deg}.png")
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tiles.append(p)
    # Blender's Python has no PIL: join the tiles with Blender images + numpy (image rows start at the bottom)
    arrs = []
    for p in tiles:
        im = bpy.data.images.load(p)
        w, h = im.size
        arrs.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
        os.remove(p)
    rows = math.ceil(len(arrs) / 4)
    sheet = np.zeros((h * rows, w * 4, 4), np.float32)
    sheet[..., 3] = 1
    for i, a in enumerate(arrs):
        r = rows - 1 - i // 4
        sheet[r * h:(r + 1) * h, (i % 4) * w:(i % 4 + 1) * w] = a
    out = bpy.data.images.new("qa_sheet", w * 4, h * rows)
    out.pixels = sheet.ravel()
    out.filepath_raw, out.file_format = out_png, "PNG"
    out.save()
    (sc.camera, sc.render.engine, sc.render.resolution_x, sc.render.resolution_y,
     sc.render.resolution_percentage, sc.render.filepath) = old
    bpy.data.objects.remove(cam)
    if lamp:
        bpy.data.objects.remove(lamp)
    print("QA SHEET", out_png, flush=True)
