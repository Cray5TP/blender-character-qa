"""Command line for the tools. Run inside Blender; everything after `--` is ours:

  blender -b --factory-startup --python bcqa/cli.py -- demo   --out demo.blend [--plant poke|short|hole|bulge|nogarment]
  blender -b demo.blend        --python bcqa/cli.py -- fit    [--body NAME] --out fitted.blend
  blender -b fitted.blend      --python bcqa/cli.py -- qa     [--body NAME] [--garments a,b] [--json report.json] [--sheet sheet.png]
  blender -b fitted.blend      --python bcqa/cli.py -- passes --out shot.png            (inputs for overpaint.py)

`qa` exits with code 1 when any check fails, so it can gate a render pipeline.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy  # noqa: E402

from bcqa import demo, garment, model_qa  # noqa: E402


def find_body(name=None):
    """The body: --body NAME, else the mesh that has a `body` vertex group and an armature."""
    if name:
        return bpy.data.objects[name]
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and "body" in o.vertex_groups and o.find_armature():
            return o
    sys.exit("no body found: pass --body NAME (needs a `body` vertex group and an armature)")


def build_demo(a):
    demo.build_scene(build=a.build, plant=a.plant, stage=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
    print("SAVED", a.out)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="cli.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--out", required=True)
    d.add_argument("--build", type=float, default=1.0)
    d.add_argument("--plant", default="none", choices=["none"] + list(demo.PLANTS))
    for n in ("fit", "qa", "passes"):
        s = sub.add_parser(n)
        s.add_argument("--body")
        s.add_argument("--prefix", default=garment.PRE, help="bone-name prefix of the rig")
        s.add_argument("--out", required=(n != "qa"))
    sub.choices["qa"].add_argument("--garments", help="comma-separated garment object names (default: name contains tunic/pants/robe/...)")
    sub.choices["qa"].add_argument("--json")
    sub.choices["qa"].add_argument("--sheet")
    sub.choices["passes"].add_argument("--size", type=int, default=640)
    a = p.parse_args(argv)
    if a.cmd == "demo":
        return build_demo(a)
    garment.PRE = a.prefix
    body = find_body(a.body)
    rig = body.find_armature()
    if a.cmd == "fit":
        tunic, belt = garment.make_tunic(body, rig)
        print("FIT", json.dumps(garment.mesh_report(tunic)))
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
    elif a.cmd == "qa":
        names = a.garments.split(",") if a.garments else None
        rep = model_qa.run_all(body, names=names)
        for c in rep["checks"]:
            print(("PASS " if c["ok"] else "FAIL ") + c["check"] + ": " + c["message"])
        if a.json:
            with open(a.json, "w") as f:
                json.dump(rep, f, indent=1)
        if a.sheet:
            model_qa.turnaround([(body.name, rig)], os.path.abspath(a.sheet))
        print("QA", "OK" if rep["ok"] else "FAILED", f'({rep["seconds"]} s)')
        sys.exit(0 if rep["ok"] else 1)
    elif a.cmd == "passes":
        from bcqa import passes
        print("PASSES", passes.render_passes(rig, os.path.abspath(a.out), (a.size, a.size)))


main()
