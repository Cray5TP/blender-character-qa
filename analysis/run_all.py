"""Runs selftest.py and bench.py on every Blender given and writes analysis/results.json + analysis/selftest-<ver>.log.
  python analysis/run_all.py path/to/blender-5.3.0/blender.exe path/to/blender-5.2.4/blender.exe"""
import json
import pathlib
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERE = ROOT / "analysis"
KEEP = ("PASS", "SKIP", "SELFTEST_OK", "QA OK", "QA SHEET")   # drop Blender's own start-up noise from the saved log

results = {}
for exe in sys.argv[1:]:
    ver = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.split()[1]
    s_json, b_json = HERE / f"selftest-{ver}.json", HERE / f"bench-{ver}.json"
    r = subprocess.run([exe, "-b", "--factory-startup", "--python", str(ROOT / "selftest.py"), "--", "--json", str(s_json)],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(KEEP)]
    (HERE / f"selftest-{ver}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert r.returncode == 0 and any(ln.startswith("SELFTEST_OK") for ln in lines), r.stdout[-1500:]
    subprocess.run([exe, "-b", "--factory-startup", "--python", str(HERE / "bench.py"), "--", str(b_json)],
                   capture_output=True, text=True, check=True)
    s, b = json.loads(s_json.read_text()), json.loads(b_json.read_text())
    planted = s["planted"]
    results[ver] = {
        "blender": s["blender"],
        "clean_scenes": len(s["clean"]), "false_positives": sum(not c["ok"] for c in s["clean"]),
        "planted_problems": len(planted), "planted_found": sum(p["detected"] for p in planted),
        "qa_seconds_clean_median": statistics.median(c["seconds"] for c in s["clean"]),
        "qa_seconds_clean_max": max(c["seconds"] for c in s["clean"]),
        "clean_detail": [{"scene": c["scene"], "ok": c["ok"], "seconds": c["seconds"]} for c in s["clean"]],
        "planted_detail": [{"plant": p["plant"], "scene": p["scene"], "detected": p["detected"], "failed_checks": p["failed_checks"]} for p in planted],
        "bench": b,
    }
    s_json.unlink()
    b_json.unlink()
(HERE / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
print(json.dumps(results, indent=1))
