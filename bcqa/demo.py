"""Procedural demo character: a one-piece clay mannequin on a Mixamo-named rig, plus helpers that
plant known garment problems. No downloaded assets; everything is generated from numbers.

    body, rig = build_mannequin(build=1.0)
    pants = make_pants(body, rig)
    plant_penetration(garment, 0.9)      # shrink a garment into the body
"""
import math

import bpy
from mathutils import Vector

from . import garment as G

# joint positions of a 1.75 m character in A-pose, left side (+X); facing -Y. (x, y, z) in metres.
J = {
    "Hips": (0, 0, 0.95), "Spine": (0, 0, 1.05), "Spine1": (0, 0, 1.18), "Spine2": (0, 0, 1.32),
    "Neck": (0, 0, 1.50), "Head": (0, 0, 1.58), "HeadEnd": (0, 0, 1.75),
    "Shoulder": (0.03, 0, 1.44), "Arm": (0.18, 0, 1.44), "ForeArm": (0.303, 0, 1.18),
    "Hand": (0.413, 0, 0.94), "HandEnd": (0.47, 0, 0.80),
    "UpLeg": (0.09, 0, 0.92), "Leg": (0.10, 0, 0.50), "Foot": (0.10, 0, 0.08), "ToeEnd": (0.10, -0.15, 0.03),
}
# skin skeleton: (name, position key or xyz, (radius_x, radius_y))
SKIN = [
    ("pelvis", (0, 0, 0.99), (0.165, 0.115)), ("belly", (0, 0, 1.12), (0.155, 0.105)),
    ("chest", (0, 0, 1.30), (0.175, 0.115)), ("neckbase", (0, 0, 1.47), (0.055, 0.055)),
    ("head", (0, 0, 1.61), (0.085, 0.095)), ("crown", (0, 0, 1.68), (0.06, 0.07)),
]
LIMBS = [  # per side: chain of (position, radius) starting at a torso vertex
    ("arm", [("chest", None), ((0.19, 0, 1.40), 0.05), ((0.303, 0, 1.18), 0.045), ((0.413, 0, 0.94), 0.034),
             ((0.45, 0, 0.84), 0.036)]),
    ("leg", [("pelvis", None), ((0.09, 0, 0.90), 0.085), ((0.10, 0, 0.50), 0.060), ((0.10, 0, 0.09), 0.045),
             ((0.10, -0.12, 0.04), 0.04)]),
]
BONES = [  # name, head, tail, parent
    ("Hips", "Hips", "Spine", None), ("Spine", "Spine", "Spine1", "Hips"), ("Spine1", "Spine1", "Spine2", "Spine"),
    ("Spine2", "Spine2", "Neck", "Spine1"), ("Neck", "Neck", "Head", "Spine2"), ("Head", "Head", "HeadEnd", "Neck"),
    ("Shoulder", "Shoulder", "Arm", "Spine2"), ("Arm", "Arm", "ForeArm", "Shoulder"),
    ("ForeArm", "ForeArm", "Hand", "Arm"), ("Hand", "Hand", "HandEnd", "ForeArm"),
    ("UpLeg", "UpLeg", "Leg", "Hips"), ("Leg", "Leg", "Foot", "UpLeg"), ("Foot", "Foot", "ToeEnd", "Leg"),
]
SIDED = {"Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot"}


def _pt(key, build, height):
    p = Vector(J[key] if isinstance(key, str) else key)
    return Vector((p.x * (1 + (build - 1) * 0.5), p.y, p.z * height / 1.75))


def _bone_name(b, side):
    return G.PRE + (side + b if b in SIDED else b)


def _material(name, rgb, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = rough
    return m


def paint(ob, rgb, rough=0.6):
    ob.data.materials.clear()
    ob.data.materials.append(_material(ob.name + "_mat", rgb, rough))
    return ob


def _segment_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(1e-9, ab.length_squared)))
    return (p - (a + ab * t)).length


def build_mannequin(build=1.0, height=1.75, shoulder=1.0, name="Mannequin"):
    """Return (body, rig). `build` widens the torso/limbs (1.0 = default), `shoulder` widens the shoulders."""
    s = height / 1.75
    verts, edges, radii = [], [], []

    def add(p, r, link=None):
        verts.append(Vector(p) * 1.0)
        radii.append(r)
        if link is not None:
            edges.append((link, len(verts) - 1))
        return len(verts) - 1
    idx = {}
    prev = None
    for nm, p, (rx, ry) in SKIN:
        i = add(_pt(p, build, height), (rx * build, ry * build), None if nm in ("pelvis",) else prev)
        idx[nm], prev = i, i
    for side in (1, -1):
        for _, chain in LIMBS:
            link = None
            for k, (p, r) in enumerate(chain):
                if k == 0:
                    link = idx[p]
                    continue
                q = _pt(p, build, height)
                q.x = q.x * (shoulder if chain is LIMBS[0][1] else 1.0) * side
                rr = r * (1 + (build - 1) * 0.6) * s
                link = add(q, (rr, rr), link)
    me = bpy.data.meshes.new(name)
    me.from_pydata([v[:] for v in verts], edges, [])
    body = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(body)
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.modifier_add(type="SKIN")
    sv = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sv[i].radius = r
    sv[idx["pelvis"]].use_root = True
    bpy.ops.object.modifier_add(type="SUBSURF")
    body.modifiers["Subdivision"].levels = 3
    bpy.ops.object.modifier_apply(modifier="Skin")
    bpy.ops.object.modifier_apply(modifier="Subdivision")
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    paint(body, (0.62, 0.55, 0.5), 0.75)

    # rig
    arm_data = bpy.data.armatures.new(name + "_rig")
    rig = bpy.data.objects.new(name + "_rig", arm_data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    segs = {}
    for b, h, t, par in BONES:
        for side in (("Left", "Right") if b in SIDED else ("",)):
            sx = -1 if side == "Right" else 1
            hp, tp = _pt(h, build, height), _pt(t, build, height)
            hp.x *= sx * (shoulder if b in ("Shoulder", "Arm", "ForeArm", "Hand") else 1)
            tp.x *= sx * (shoulder if b in ("Shoulder", "Arm", "ForeArm", "Hand", "HandEnd") else 1)
            if b == "Foot":
                tp.x = hp.x
            eb = arm_data.edit_bones.new(_bone_name(b, side))
            eb.head, eb.tail = hp, tp
            if par:
                eb.parent = arm_data.edit_bones[_bone_name(par, side if par in SIDED else "")]
            segs[eb.name] = (hp.copy(), tp.copy())
    bpy.ops.object.mode_set(mode="OBJECT")

    # weights: nearest bone segment; below the hip cut the legs own the vertices (arms excluded by |x|)
    cut = _pt("Hips", build, height).z - 0.03
    leg_bones = [n for n in segs if "Leg" in n or "Foot" in n]
    other = [n for n in segs if n not in leg_bones]
    skin = body.vertex_groups.new(name="body")
    groups = {n: body.vertex_groups.new(name=n) for n in segs}
    for v in me.vertices:
        pool = leg_bones if (v.co.z < cut and abs(v.co.x) < 0.26 * build) else other
        best = min(pool, key=lambda n: _segment_dist(v.co, *segs[n]))
        groups[best].add([v.index], 1.0, "REPLACE")
        skin.add([v.index], 1.0, "REPLACE")
    body.parent = rig
    m = body.modifiers.new("arm", "ARMATURE")
    m.object = rig
    bpy.context.view_layer.update()
    return body, rig


def make_pants(body, rig, name="pants", ease=0.012):
    """Trousers: the leg part of the body skin lifted by `ease`, same bone weights."""
    me, mw = body.data, body.matrix_world
    rest_co, rest_nr = G._rest_shape(body)
    dom = G._dominant(body)
    legs = ("LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg")
    keep = {v.index for v in me.vertices if dom[v.index] in legs}
    faces = [list(p.vertices) for p in me.polygons if all(i in keep for i in p.vertices)]
    used = sorted({i for f in faces for i in f})
    remap = {o: n for n, o in enumerate(used)}
    V = [mw @ (rest_co[o] + rest_nr[o] * ease) for o in used]
    tm = bpy.data.meshes.new(name)
    tm.from_pydata([v[:] for v in V], [], [[remap[i] for i in f] for f in faces])
    tm.validate()
    tm.polygons.foreach_set("use_smooth", [True] * len(tm.polygons))
    ob = bpy.data.objects.new(name, tm)
    for coll in body.users_collection:
        coll.objects.link(ob)
    for n, o in enumerate(used):
        for e in me.vertices[o].groups:
            g = body.vertex_groups[e.group].name
            if g.startswith(G.PRE) and e.weight > 0.001:
                (ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)).add([n], e.weight, "REPLACE")
    G._fix_normals(ob)
    G._attach(ob, rig)
    paint(ob, (0.25, 0.28, 0.33), 0.8)
    return ob


# ---- planted problems (used by selftest and the demo figures) -------------------------------

def _centre(ob):
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return sum(vs, Vector()) / len(vs)


def plant_penetration(ob, k=0.88):
    """Scale the garment in X/Y about its centre so it sinks into the body (it is parented to the rig, so the
    mesh data is edited directly)."""
    c = _centre(ob)
    for v in ob.data.vertices:
        w = ob.matrix_world @ v.co
        w = Vector((c.x + (w.x - c.x) * k, c.y + (w.y - c.y) * k, w.z))
        v.co = ob.matrix_world.inverted() @ w
    ob.data.update()


def plant_short(ob, k=0.2):
    """Squash the garment vertically: a broken fit (garment height / body height too small)."""
    z0 = max((ob.matrix_world @ v.co).z for v in ob.data.vertices)
    for v in ob.data.vertices:
        w = ob.matrix_world @ v.co
        w.z = z0 - (z0 - w.z) * k
        v.co = ob.matrix_world.inverted() @ w
    ob.data.update()


def plant_hole(ob, centre, radius=0.16):
    """Delete every face whose centre lies within `radius` of `centre` (world space): a hole / opened seam."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    inv = ob.matrix_world
    kill = [f for f in bm.faces if (inv @ f.calc_center_median() - Vector(centre)).length < radius]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def plant_bulge(ob, dist=0.06, z_min=0.6):
    """Push the vertices of an inner garment outwards so it shows through the outer one."""
    for v in ob.data.vertices:
        if (ob.matrix_world @ v.co).z > z_min:
            v.co += v.normal * dist
    ob.data.update()


def add_stage(rig, view="front", dist=3.0, focus=(0, 0, 0.9)):
    """Floor, sun, fill light, world colour and a camera looking at the character (default: front view)."""
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = "floor"
    floor.data.materials.append(_material("floor_mat", (0.13, 0.14, 0.17), 0.9))
    for nm, kind, en, rot in (("key", "SUN", 3.5, (0.9, 0.2, 0.6)), ("fill", "SUN", 1.2, (1.1, 0, -2.4))):
        li = bpy.data.objects.new(nm, bpy.data.lights.new(nm, kind))
        li.data.energy = en
        li.rotation_euler = rot
        sc.collection.objects.link(li)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("world")
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.20, 0.22, 0.27, 1)
    bg.inputs["Strength"].default_value = 1.0
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    sc.collection.objects.link(cam)
    cam.data.lens = 50
    ang = {"front": 0, "three_quarter": 40, "side": 90, "back": 180}[view]
    a = math.radians(ang - 90)
    cam.location = Vector(focus) + Vector((math.cos(a) * dist, math.sin(a) * dist, 0.15))
    cam.rotation_euler = (Vector(focus) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    return cam


# planted problem -> the QA check that must report it
PLANTS = {"poke": "person", "short": "person", "hole": "exposure", "bulge": "layering", "nogarment": "person"}


def build_scene(build=1.0, shoulder=1.0, height=1.75, plant="none", stage=False, view="front"):
    """Empty scene with a mannequin in trousers + tunic (+ belt), optionally with one planted problem.
    Returns (body, rig, {"pants", "tunic", "belt"})."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body, rig = build_mannequin(build=build, height=height, shoulder=shoulder)
    parts = {}
    if plant != "nogarment":
        parts["pants"] = make_pants(body, rig)
        parts["tunic"], parts["belt"] = G.make_tunic(body, rig)
        paint(parts["tunic"], (0.55, 0.16, 0.14), 0.9)
        paint(parts["belt"], (0.18, 0.1, 0.06), 0.5)
        if plant == "poke":
            plant_penetration(parts["tunic"], 0.88)
        elif plant == "short":
            plant_short(parts["tunic"], 0.2)
        elif plant == "hole":
            plant_hole(parts["tunic"], (0.17 * shoulder, -0.03, 1.38 * height / 1.75), 0.16)
        elif plant == "bulge":
            plant_bulge(parts["pants"], 0.06, 0.6)
    if stage:
        add_stage(rig, view)
    return body, rig, parts
