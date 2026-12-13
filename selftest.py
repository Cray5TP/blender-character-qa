"""Self test, headless, CPU only (about 1 minute):
  blender -b --factory-startup --python selftest.py -- [--json out.json]

1. clean scenes (several body shapes, trousers + generated tunic): QA must report NOTHING (0 false positives)
   and the generated tunic must be a healthy mesh (4 open loops, 0 non-manifold edges, 0 edge spikes)
2. planted problems (garment shrunk into the body, broken fit, hole, trousers showing through the tunic,
   no garment): QA must fail, and the check that fails must be the expected one
3. check_patch on a complete and a damaged patch
4. the command line: exit code 0 on a clean scene, 1 on a planted one, and `passes` writes mask + depth + info
5. overpaint.py against a simulated ComfyUI server (needs `python` with Pillow on PATH; skipped otherwise)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402

from bcqa import demo, garment, model_qa  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_JSON = argv[argv.index("--json") + 1] if "--json" in argv else None
passed = []


def ok(name):
    passed.append(name)
    print("PASS", name, flush=True)


CLEAN = [dict(build=b, shoulder=s, height=h) for b, s, h in
         [(1.0, 1.0, 1.75), (0.85, 1.0, 1.75), (1.15, 1.0, 1.75), (1.0, 0.9, 1.75), (1.0, 1.1, 1.75), (1.0, 1.0, 1.9)]]
PLANTED = [(plant, dict(build=b)) for plant in ("poke", "short", "hole", "bulge") for b in (0.9, 1.0, 1.15)] + \
          [("nogarment", dict(build=1.0))]

metrics = {"blender": bpy.app.version_string, "clean": [], "planted": []}

# 1. clean scenes -------------------------------------------------------------------------
for kw in CLEAN:
    body, rig, parts = demo.build_scene(**kw)
    rep = model_qa.run_all(body)
    fails = [c for c in rep["checks"] if not c["ok"]]
    assert not fails, f"false positive on clean scene {kw}: {fails}"
    mr = garment.mesh_report(parts["tunic"])
    assert mr == {"open_loops": 4, "nonmanifold": 0, "spikes": 0}, (kw, mr)
    metrics["clean"].append({"scene": kw, "ok": rep["ok"], "seconds": rep["seconds"], "checks": len(rep["checks"]), "mesh": mr})
ok(f"{len(CLEAN)} clean scenes: 0 false positives, healthy tunic mesh")

# 2. planted problems ---------------------------------------------------------------------
found = 0
for plant, kw in PLANTED:
    body, rig, parts = demo.build_scene(plant=plant, **kw)
    rep = model_qa.run_all(body)
    failed = [c["check"] for c in rep["checks"] if not c["ok"]]
    hit = any(f.startswith(demo.PLANTS[plant]) for f in failed)
    found += hit
    metrics["planted"].append({"plant": plant, "scene": kw, "detected": hit, "failed_checks": failed, "seconds": rep["seconds"]})
    assert not rep["ok"] and hit, f"planted '{plant}' {kw} not reported by '{demo.PLANTS[plant]}': {failed}"
ok(f"{len(PLANTED)} planted problems: {found} found by the expected check")

# 3. check_patch --------------------------------------------------------------------------
model_qa.check_patch("full", 100, 100)
try:
    model_qa.check_patch("damaged", 90, 100)
    raise SystemExit("damaged patch not reported")
except model_qa.QAError:
    pass
ok("check_patch")

# 4. command line ---------------------------------------------------------------------------
tmp = tempfile.mkdtemp(prefix="bcqa_self_")
blender = bpy.app.binary_path
cli = os.path.join(HERE, "bcqa", "cli.py")


def run_cli(blend, *args):
    cmd = [blender, "-b"] + ([blend] if blend else ["--factory-startup"]) + ["--python", cli, "--"] + list(args)
    return subprocess.run(cmd, capture_output=True, text=True)


assert run_cli(None, "demo", "--out", f"{tmp}/clean.blend").returncode == 0
assert run_cli(None, "demo", "--out", f"{tmp}/bad.blend", "--plant", "poke").returncode == 0
r = run_cli(f"{tmp}/clean.blend", "qa", "--json", f"{tmp}/clean.json")
assert r.returncode == 0 and json.load(open(f"{tmp}/clean.json"))["ok"], r.stdout[-600:]
r = run_cli(f"{tmp}/bad.blend", "qa", "--json", f"{tmp}/bad.json")
assert r.returncode == 1 and not json.load(open(f"{tmp}/bad.json"))["ok"], r.stdout[-600:]
assert run_cli(None, "demo", "--out", f"{tmp}/nog.blend", "--plant", "nogarment").returncode == 0
r = run_cli(f"{tmp}/nog.blend", "fit", "--out", f"{tmp}/fitted.blend")
assert r.returncode == 0 and '"open_loops": 4' in r.stdout, r.stdout[-600:]
assert run_cli(f"{tmp}/fitted.blend", "qa").returncode == 0
r = run_cli(f"{tmp}/clean.blend", "passes", "--out", f"{tmp}/shot.png", "--size", "256")
assert r.returncode == 0, r.stdout[-600:] + r.stderr[-600:]
info = json.load(open(f"{tmp}/shot_info.json"))["hero_box"]
assert info[2] > info[0] and info[3] > info[1], info
for suffix in ("", "_mask", "_depth"):
    assert os.path.getsize(f"{tmp}/shot{suffix}.png") > 1000, suffix
ok("command line: demo / fit / qa (exit 0 and 1) / passes")

# 5. overpaint against a simulated server -------------------------------------------------
py = shutil.which("python") or shutil.which("python3")
if py and subprocess.run([py, "-c", "import PIL"], capture_output=True).returncode == 0:
    r = subprocess.run([py, os.path.join(HERE, "tests", "test_overpaint.py")], capture_output=True, text=True)
    assert r.returncode == 0 and "OVERPAINT_SIM_OK" in r.stdout, r.stdout[-800:] + r.stderr[-800:]
    ok("overpaint.py vs simulated ComfyUI server")
else:
    print("SKIP overpaint test (no python with Pillow on PATH)")

shutil.rmtree(tmp, ignore_errors=True)
metrics["checks_passed"] = len(passed)
if OUT_JSON:
    json.dump(metrics, open(OUT_JSON, "w"), indent=1)
print("SELFTEST_OK", len(passed), "groups on Blender", bpy.app.version_string,
      f"| clean false positives 0/{len(CLEAN)} | planted found {found}/{len(PLANTED)}")
