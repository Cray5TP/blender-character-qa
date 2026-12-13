"""Measurements for the README, run inside Blender (CPU, Eevee for the two render timings):
  blender -b --factory-startup --python analysis/bench.py -- analysis/bench-<version>.json
- sensitivity: smallest planted problem the QA still reports (shrink factor, hole radius, trouser bulge)
- QA time per scene (median of 3 repeats on the default mannequin), garment build time, vertex counts
- render time: 4-view turnaround sheet and the 3 overpaint passes
Nothing here is estimated; every number is a perf_counter reading on this machine."""
import json
import os
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import bpy  # noqa: E402

from bcqa import demo, garment, model_qa, passes  # noqa: E402

out_path = sys.argv[sys.argv.index("--") + 1]
res = {"blender": bpy.app.version_string}


def detected(body, check):
    return any(not c["ok"] and c["check"].startswith(check) for c in model_qa.run_all(body)["checks"])


# sensitivity sweeps ---------------------------------------------------------------------------
sweep = {"poke": [], "hole": [], "bulge": []}
for k in (0.99, 0.98, 0.97, 0.96, 0.94, 0.92, 0.88):
    body, rig, parts = demo.build_scene()
    demo.plant_penetration(parts["tunic"], k)
    sweep["poke"].append({"shrink": k, "detected": detected(body, "person")})
for r in (0.03, 0.05, 0.07, 0.10, 0.16):
    body, rig, parts = demo.build_scene()
    demo.plant_hole(parts["tunic"], (0.17, -0.03, 1.38), r)
    sweep["hole"].append({"radius_m": r, "detected": detected(body, "exposure")})
for d in (0.005, 0.01, 0.02, 0.04, 0.06):
    body, rig, parts = demo.build_scene()
    demo.plant_bulge(parts["pants"], d, 0.6)
    sweep["bulge"].append({"push_m": d, "detected": detected(body, "layering")})
res["sensitivity"] = sweep

# timing ---------------------------------------------------------------------------------------
t0 = time.perf_counter()
body, rig, parts = demo.build_scene()
res["scene_build_s"] = round(time.perf_counter() - t0, 2)       # mannequin + trousers + tunic
t0 = time.perf_counter()
tunic, belt = garment.make_tunic(body, rig, "tunic2")
res["make_tunic_s"] = round(time.perf_counter() - t0, 2)
res["body_vertices"], res["tunic_vertices"] = len(body.data.vertices), len(tunic.data.vertices)
bpy.data.objects.remove(tunic)
bpy.data.objects.remove(belt)
ts, per_check = [], {}
for _ in range(3):
    rep = model_qa.run_all(body)
    ts.append(rep["seconds"])
    for c in rep["checks"]:
        per_check.setdefault(c["check"], []).append(c["seconds"])
res["qa_seconds_median"] = statistics.median(ts)
res["qa_seconds_by_check"] = {k: statistics.median(v) for k, v in per_check.items()}
res["qa_polys"] = {o.name: len(o.data.polygons) for o in (body, parts["pants"], parts["tunic"])}

demo.add_stage(rig)
d = tempfile.mkdtemp(prefix="bcqa_bench_")
t0 = time.perf_counter()
model_qa.turnaround([("m", rig)], os.path.join(d, "sheet.png"), res=270)
res["turnaround_4_views_270x405_s"] = round(time.perf_counter() - t0, 2)
t0 = time.perf_counter()
passes.render_passes(rig, os.path.join(d, "shot.png"), (512, 512))
res["passes_3_renders_512_s"] = round(time.perf_counter() - t0, 2)
json.dump(res, open(out_path, "w"), indent=1)
print("BENCH", json.dumps(res))
