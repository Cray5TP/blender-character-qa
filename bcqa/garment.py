"""One-piece tunic generated directly from a character body (Blender 5.x).

A garment made of separate torso and sleeve parts opens a seam at the shoulder when the arm moves.
Here the tunic is built as ONE mesh: a shell lifted off the body skin (torso, shoulders, arms)
plus a skirt that continues from the hip ring down to the knee. There is no seam to open.
Bone weights are copied from the body vertices, so the garment moves exactly like the body.

Requirements for the body: a mesh child of an armature with Mixamo-style bone names
(`mixamorig:Hips`, ...; change `PRE` for another prefix) and a vertex group called `body`
(the real skin; helper shapes such as joint boxes must not be in it).

    tunic, belt = make_tunic(body, rig)     # body in rest pose, before any pose is applied
    mesh_report(tunic)                      # open loops / non-manifold edges / edge spikes
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

PRE = "mixamorig:"   # bone-name prefix of the rig
TOP_BONES = ("Hips", "Spine", "Spine1", "Spine2", "LeftShoulder", "RightShoulder",
             "LeftArm", "RightArm", "LeftForeArm", "RightForeArm")
ARM_BONES = ("LeftArm", "RightArm", "LeftForeArm", "RightForeArm")
EASE_TORSO = 0.014   # distance lifted off the body (m); a loose tunic
EASE_ARM = 0.010
KNEE_FLARE = 1.30    # knee circumference / hip circumference
SKIRT_RINGS = 14
SKIRT_EASE = 0.02    # skirt clearance over the legs (m)
NECK_R = 0.085       # neck opening radius (m)
NECK_DROP = 0.05     # the opening reaches this far below the neck bone head
MAX_EDGE_TURN = 75   # max turn (degrees) at one boundary vertex; more than this is a saw tooth


def _dominant(body):
    """Per vertex: name of the strongest bone, or None if the vertex is not on the `body` skin group."""
    names = {g.index: g.name[len(PRE):] for g in body.vertex_groups if g.name.startswith(PRE)}
    skin = body.vertex_groups["body"].index
    dom = []
    for v in body.data.vertices:
        bones = [e for e in v.groups if e.group in names]
        on_skin = any(e.group == skin and e.weight > 0 for e in v.groups)
        dom.append(names[max(bones, key=lambda e: e.weight).group] if bones and on_skin else None)
    return dom


def _boundary_loops(faces):
    """Group the open edges of a face list into closed loops of vertex indices."""
    count = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            count[k] = count.get(k, 0) + 1
    nbr = {}
    for (a, b), c in count.items():
        if c == 1:
            nbr.setdefault(a, []).append(b)
            nbr.setdefault(b, []).append(a)
    seen, loops = set(), []
    for s in nbr:
        if s in seen:
            continue
        loop, cur, prev = [s], s, None
        seen.add(s)
        while True:
            nxt = [n for n in nbr[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            loop.append(cur)
            seen.add(cur)
        loops.append(loop)
    return loops


def _body_bvh(body, rig):
    """BVH of the body plus every garment already on the same rig (trousers, boots, ...):
    the skirt must wrap the outside of those, not only the bare legs."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    V, F = [], []
    for ob in [body] + [o for o in rig.children if o.type == "MESH" and o is not body and not o.hide_render]:
        ev = ob.evaluated_get(dg)
        m = ev.to_mesh()
        F += [[i + len(V) for i in p.vertices] for p in m.polygons]
        V += [ob.matrix_world @ v.co for v in m.vertices]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(V, F)


def _outer_radius(bvh, c, z, a, far=1.0):
    """Distance from the centre axis to the outermost body surface in direction `a` at height z (0 if none)."""
    d = Vector((math.cos(a), math.sin(a), 0))
    hit = bvh.ray_cast(Vector((c.x, c.y, z)) + d * far, -d, far)
    return far - hit[3] if hit[0] is not None else 0.0


def _smooth_edges(F, V, iters=6):
    """Smooth open-edge loops by averaging with loop neighbours (vertex order and connectivity unchanged)."""
    for L in _boundary_loops(F):
        if len(L) < 6:
            continue
        for _ in range(iters):
            new = [(V[L[k - 1]] + V[L[k]] * 2 + V[L[(k + 1) % len(L)]]) / 4 for k in range(len(L))]
            for i, p in zip(L, new):
                V[i] = p


def edge_spikes(ob):
    """Number of boundary vertices that turn more than MAX_EDGE_TURN degrees (0 is healthy)."""
    V = [v.co for v in ob.data.vertices]
    n = 0
    for L in _boundary_loops([list(p.vertices) for p in ob.data.polygons]):
        for k in range(len(L)):
            a = V[L[k]] - V[L[k - 1]]
            b = V[L[(k + 1) % len(L)]] - V[L[k]]
            if a.length > 1e-6 and b.length > 1e-6 and math.degrees(a.angle(b)) > MAX_EDGE_TURN:
                n += 1
    return n


def _fill_small(F, V, W, max_len=16):
    """Close open loops clearly smaller than the neck / sleeve / hem loops with a centre vertex + triangle fan.
    A single n-gon is sometimes removed by mesh.validate()."""
    for L in _boundary_loops(F):
        if not 3 <= len(L) <= max_len:
            continue
        ci = len(V)
        V.append(Vector(np.mean([V[i][:] for i in L], axis=0)))
        w = {}
        for i in L:
            for g, val in W[i].items():
                w[g] = w.get(g, 0.0) + val / len(L)
        W.append(w)
        for a, b in zip(L, L[1:] + L[:1]):
            F.append([a, b, ci])


def _fix_normals(ob):
    """Fill leftover tiny holes and make every face point outward, so the thickness grows away from the body."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=16)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def _attach(ob, rig):
    ob.parent = rig
    ob.matrix_parent_inverse = rig.matrix_world.inverted()
    m = ob.modifiers.new("arm", "ARMATURE")
    m.object = rig


def _rest_shape(body):
    """Vertices and normals of the rest-pose body WITH shape keys. MASK and SUBSURF modifiers change
    vertex numbering, so they are switched off for a moment. Using the raw v.co (basis shape) differs
    from the shaped body and let the torso poke through by 1-3 cm."""
    mods = [m for m in body.modifiers if m.type in ("MASK", "SUBSURF") and m.show_viewport]
    for m in mods:
        m.show_viewport = False
    bpy.context.view_layer.update()
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(dg)
        m = ev.to_mesh()
        co = [v.co.copy() for v in m.vertices]
        nr = [v.normal.copy() for v in m.vertices]
        ev.to_mesh_clear()
    finally:
        for m_ in mods:
            m_.show_viewport = True
        bpy.context.view_layer.update()
    if len(co) != len(body.data.vertices):
        raise RuntimeError(f"tunic: vertex count mismatch {len(co)} != {len(body.data.vertices)}")
    return co, nr


def make_tunic(body, rig, name="tunic"):
    """Build a one-piece tunic (+ belt) for `body` on `rig`. Returns (tunic, belt) objects."""
    me, mw = body.data, body.matrix_world
    rest_co, rest_nr = _rest_shape(body)
    dom = _dominant(body)
    hips = rig.matrix_world @ rig.pose.bones[PRE + "Hips"].head
    knee = rig.matrix_world @ rig.pose.bones[PRE + "LeftLeg"].head
    cut = hips.z - 0.03                                  # cut the torso shell above the crotch and continue as skirt
    neck = rig.matrix_world @ rig.pose.bones[PRE + "Neck"].head

    def in_neckline(p):
        """Round neck opening; cutting along bone borders left a saw-tooth neckline."""
        return math.hypot(p.x - neck.x, (p.y - neck.y) * 1.15) < NECK_R and p.z > neck.z - NECK_DROP

    keep_v = set()
    for v in me.vertices:
        p = mw @ rest_co[v.index]
        if dom[v.index] in TOP_BONES and (dom[v.index] in ARM_BONES or p.z > cut) and not in_neckline(p):
            keep_v.add(v.index)
    faces = [list(p.vertices) for p in me.polygons if all(i in keep_v for i in p.vertices)]
    used = sorted({i for f in faces for i in f})
    remap = {old: new for new, old in enumerate(used)}
    V, W = [], []
    for old in used:
        v = me.vertices[old]
        ease = EASE_ARM if dom[old] in ARM_BONES else EASE_TORSO
        V.append(mw @ (rest_co[old] + rest_nr[old] * ease))
        W.append({body.vertex_groups[e.group].name: e.weight for e in v.groups
                  if body.vertex_groups[e.group].name.startswith(PRE) and e.weight > 0.001})
    F = [[remap[i] for i in f] for f in faces]
    _fill_small(F, V, W)   # one-quad holes left along the cut line

    # Hip ring = the large loop horizontally closest to the hip bone (a wrist loop can have a similar
    # height in A-pose, so height alone picks the wrong loop).
    def score(L):
        cen = Vector(np.mean([V[i][:] for i in L], axis=0))
        return math.hypot(cen.x - hips.x, cen.y - hips.y) + abs(cen.z - cut) if len(L) > 20 else 99
    loops = _boundary_loops(F)
    hip_loop = min(loops, key=score)
    c = Vector(np.mean([V[i][:] for i in hip_loop], axis=0))
    ring0 = sorted(hip_loop, key=lambda i: math.atan2(V[i].y - c.y, V[i].x - c.x))
    prev, n = ring0, len(ring0)
    hem_z = knee.z + 0.03
    body_bvh = _body_bvh(body, rig)
    far = 1.8 * max(math.hypot(V[i].x - c.x, V[i].y - c.y) for i in ring0)   # ignore hands/arms far from the hip axis
    for j in range(1, SKIRT_RINGS + 1):
        t = j / SKIRT_RINGS
        z = c.z + (hem_z - c.z) * t
        angles = [math.atan2(V[i].y - c.y, V[i].x - c.x) for i in ring0]
        flare = [math.hypot(V[i].x - c.x, V[i].y - c.y) * (1 + (KNEE_FLARE - 1) * t ** 1.3) for i in ring0]
        # The skirt must wrap the legs: at every height shoot rays from outside towards the axis and take the
        # outermost leg surface + SKIRT_EASE. Five rays between neighbouring vertices keep thighs from
        # sticking out between two ring vertices.
        legs = []
        for k, a in enumerate(angles):
            lo = (angles[k - 1] + a) / 2 if k else a - (angles[1] - a) / 2
            hi = (angles[k + 1] + a) / 2 if k < n - 1 else a + (a - angles[k - 1]) / 2
            legs.append(max(_outer_radius(body_bvh, c, z, lo + (hi - lo) * s / 4, far) for s in range(5)) + SKIRT_EASE)
        r_all = [max(f, lo_) for f, lo_ in zip(flare, legs)]
        r_all = [max(r_all[(k + d) % n] for d in (-2, -1, 0, 1, 2)) for k in range(n)]    # no dents
        ring = []
        for k, i in enumerate(ring0):
            dx, dy = V[i].x - c.x, V[i].y - c.y
            a = angles[k]
            r = r_all[k] + 0.006 * t * math.sin(a * 7)   # hem ripple
            ring.append(len(V))
            V.append(Vector((c.x + math.cos(a) * r, c.y + math.sin(a) * r, z)))
            side = max(-1.0, min(1.0, dx / max(1e-6, math.hypot(dx, dy))))   # +X = character's left
            follow = 0.55 * t
            W.append({PRE + "Hips": 1 - follow * abs(side),
                      PRE + "LeftUpLeg": follow * max(side, 0.0),
                      PRE + "RightUpLeg": follow * max(-side, 0.0)})
        for k in range(n):
            F.append([prev[k], prev[(k + 1) % n], ring[(k + 1) % n], ring[k]])
        prev = ring
    _fill_small(F, V, W)   # small gaps where the hip ring meets the skirt
    _smooth_edges(F, V)    # neck / sleeve / hem edges as smooth lines

    tm = bpy.data.meshes.new(name)
    tm.from_pydata([v[:] for v in V], [], F)
    tm.validate()
    tm.polygons.foreach_set("use_smooth", [True] * len(tm.polygons))
    ob = bpy.data.objects.new(name, tm)
    for coll in body.users_collection:
        coll.objects.link(ob)
    for i, w in enumerate(W):
        for g, val in w.items():
            if val > 0:
                (ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)).add([i], val, "REPLACE")
    _fix_normals(ob)
    uv = tm.uv_layers.new()   # cloth grain: angle around the body x height
    co = np.array([tm.vertices[l.vertex_index].co[:] for l in tm.loops])
    ang = np.arctan2(co[:, 1] - c.y, co[:, 0] - c.x)
    uv.data.foreach_set("uv", np.stack([(ang + math.pi) * 0.55, co[:, 2]], 1).ravel())
    _attach(ob, rig)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness, sol.offset = 0.003, 1.0
    sub = ob.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    belt = _belt(ob, rig, c, V, ring0)
    return ob, belt


def _belt(tunic, rig, c, V, ring0):
    """Belt: a leather band (4 mm thick, 3 cm wide) just above the hip ring."""
    z = c.z + 0.07
    pts = []
    for i in ring0:
        a = math.atan2(V[i].y - c.y, V[i].x - c.x)
        r = math.hypot(V[i].x - c.x, V[i].y - c.y) + 0.010
        pts.append((c.x + math.cos(a) * r, c.y + math.sin(a) * r))
    n = len(pts)
    BV = [(x, y, z - 0.015) for x, y in pts] + [(x, y, z + 0.015) for x, y in pts]
    BF = [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)]
    me = bpy.data.meshes.new("belt")
    me.from_pydata(BV, [], BF)
    me.validate()
    ob = bpy.data.objects.new("belt", me)   # the name must not contain a garment key (see model_qa.GARMENT_KEYS)
    for coll in tunic.users_collection:
        coll.objects.link(ob)
    ob.vertex_groups.new(name=PRE + "Hips").add(list(range(len(BV))), 1.0, "REPLACE")
    _fix_normals(ob)
    _attach(ob, rig)
    s = ob.modifiers.new("thick", "SOLIDIFY")
    s.thickness, s.offset = 0.004, 1.0
    return ob


def mesh_report(ob):
    """Open loops (neck + two sleeves + hem = 4 is healthy), non-manifold edges (0) and edge spikes (0)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    nonman = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return {"open_loops": len(_boundary_loops(faces)), "nonmanifold": nonman, "spikes": edge_spikes(ob)}
