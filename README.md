<p align="center"><img src="assets/hero.png" alt="Catch the broken garment before you render. 13 of 13 planted problems found, 0 of 6 clean scenes flagged." width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-191919?style=flat-square" alt="MIT"></a>
  <img src="https://img.shields.io/badge/Blender-5.2.4_%C2%B7_5.3.0-338ced?style=flat-square" alt="Blender 5.2.4 and 5.3.0">
  <img src="https://img.shields.io/badge/selftest-passing-00a888?style=flat-square" alt="selftest passing">
  <img src="https://img.shields.io/badge/planted_problems_found-13%2F13-00a888?style=flat-square" alt="13 of 13 planted problems found">
</p>

<h1 align="center">🔍 13 of 13 planted garment faults found,<br>0 false alarms, 0.8 s per scene.</h1>

<h3 align="center">Blender 5.x scripts that generate a one-piece garment from a character body, check the result automatically before you render, and repaint only the character with a diffusion model.<br>Measured with planted problems on both Blender 5.2.4 LTS and 5.3.0, headless.</h3>

<br>

<table align="center"><tr>
<td align="center" width="33%"><h2>🎯 13/13</h2><b>planted problems reported</b><br><sub>4 kinds x 3 body builds + a missing garment, by the check that should catch each</sub></td>
<td align="center" width="33%"><h2>✅ 0/6</h2><b>clean scenes flagged</b><br><sub>other builds, shoulder widths and a 1.9 m height</sub></td>
<td align="center" width="33%"><h2>⏱️ 0.79 s</h2><b>QA per fresh scene (median)</b><br><sub>CPU only, 11.7k-vertex body; 0.80 s on 5.2.4</sub></td>
</tr></table>

<p align="center"><a href="#-install">🚀 Install</a> · <a href="#-results">📊 Results</a> · <a href="#%EF%B8%8F-how-it-works">⚙️ How it works</a> · <a href="#%EF%B8%8F-limits">⚠️ Limits</a> · <a href="README.ko.md">🇰🇷 한국어</a></p>

<p align="center"><img src="assets/results.png" alt="Same mannequin: no garment, clean fit, and three planted faults with the QA verdict and the number that tripped each" width="100%"></p>

> [!TIP]
> **Already have a rigged character?** Run `qa` on it first: `blender -b yourfile.blend --python bcqa/cli.py -- qa --body YourBodyMesh`. It exits with code 1 when a check fails, so it can stop a render queue.

<p align="center"><img src="assets/flow.gif" alt="Generate a tunic, QA passes, a shrunk tunic fails QA, then the mask and depth passes for overpaint" width="88%"></p>

## 🌱 New here?

In 3D animation you often put clothes on a 3D character. A coat that sinks into the body, a hole at the shoulder or trousers poking through a tunic only show up after a long render, and then you must render again. These Blender scripts build a simple one-piece garment on a character and check the result with numbers before you render, in under a second. They are for 3D artists who render characters in Blender and want a safety check. The headline "13 of 13" means we deliberately broke the scene in 13 ways and the check caught every one. "0 false alarms" means that in 6 healthy scenes it complained about nothing. Note that we planted the problems ourselves, so real-world results may be less perfect.

## Before → After

<p align="center"><img src="assets/before-after.png" alt="Before and after" width="100%"></p>

The same render of a garment that pokes into the body, as is (left) and with the verdict of `model_qa.run_all()` next to it (right), 3 failed checks in 0.7 s. Made from the repo's own renders: `blender -b --factory-startup --python analysis/make_renders.py`, then `python analysis/before_after.py`.

## 🤔 Why

A garment that sinks into the body, a seam that opens when the arm moves, or trousers that show through a tunic are cheap to find with numbers and expensive to find after an hour of rendering. These three scripts came out of a character pipeline; here they are cleaned up, translated and made runnable from the command line with no downloaded assets.

| Script | Does | Command |
|---|---|---|
| 🧵 `bcqa/garment.py` | builds a one-piece tunic + belt from the body skin and copies the bone weights, so there is no shoulder seam to open | `cli.py -- fit` |
| 🔬 `bcqa/model_qa.py` | garment penetration, torso coverage, garment size, holes, layering, patch face count, turnaround sheet | `cli.py -- qa` |
| 🎨 `bcqa/overpaint.py` | repaints only the character area of a render through ComfyUI (depth ControlNet + mask), rejects neon-artifact results | `python overpaint.py` |
| 🖼️ `bcqa/passes.py` | renders the beauty, mask, depth and bounding box that `overpaint.py` needs | `cli.py -- passes` |
| 🧍 `bcqa/demo.py` | procedural mannequin on a Mixamo-named rig, trousers, and the problem planters used by the selftest | `cli.py -- demo` |

## 🚀 Install

<p align="center"><img src="assets/terminal.gif" alt="demo, qa with exit code 1, and selftest with real output" width="88%"></p>

```sh
git clone https://github.com/Cray5TP/blender-character-qa
cd blender-character-qa
blender -b --factory-startup --python selftest.py        # about 1 minute, CPU only
```

No pip install. The Blender tools need Blender 5.x only. `overpaint.py` runs in a normal Python with Pillow and talks to a ComfyUI server you run yourself (the selftest checks it against a simulated server, so no GPU is needed to test).

```sh
# make a demo character, fit a tunic, check it, render the overpaint inputs
blender -b --factory-startup --python bcqa/cli.py -- demo --out demo.blend --plant nogarment
blender -b demo.blend --python bcqa/cli.py -- fit --out fitted.blend
blender -b fitted.blend --python bcqa/cli.py -- qa --json report.json --sheet sheet.png
blender -b fitted.blend --python bcqa/cli.py -- passes --out shot.png
python bcqa/overpaint.py shot.png "a woman in a green wool coat, 35mm photo" --server http://127.0.0.1:8188
```

`--plant poke|short|hole|bulge` builds a scene with one planted problem; `qa` then fails with the number that tripped.

## 📊 Results

Measured on 2026-12-14, Windows 11, CPU only, Blender 5.3.0 and 5.2.4 LTS, procedural mannequin (11,746 body vertices, 6,070-vertex tunic). Reproduce everything with `python analysis/run_all.py <blender.exe> [<blender.exe> ...]`; raw numbers are in [`analysis/results.json`](analysis/results.json) and the selftest logs next to it.

- **Recall 13/13, false positives 0/6 on both versions.** The planted set: tunic shrunk 12% into the body, tunic squashed (broken fit), a hole at the shoulder, trousers bulging 6 cm through the tunic (each at three body builds) and no garment at all. The check that fails is the expected one in every case.
- **Detection limits.** The QA reports a 4% shrink, a 5 cm hole and a 2 cm bulge, but not 3%, 3 cm and 1 cm. That is by design: the thresholds are 3% poke, 1% exposure and 1% layering.
- **Speed.** QA on a freshly built scene takes a median 0.79 s (max 1.04 s) on 5.3.0 and 0.80 s (max 0.84 s) on 5.2.4. The whole `make_tunic` call is 0.44 s and 0.47 s. The slow part is rendering: a 4-view turnaround sheet at 270x405 (Eevee, 16 samples) took 5.6 s and 7.5 s, the three overpaint inputs at 512x512 took 2.6 s and 5.5 s. All figures in this repo came from renders of 1-4 s each, well under 10 minutes in total.

**How to read the numbers:** "planted problems reported" should be as high as possible (13/13 is all) and "clean scenes flagged" as low as possible (0/6 means no false alarm); a tool that fails the first misses real mistakes, and one that fails the second cries wolf. For QA time, lower is better: 0.79 s is nothing next to the minutes or hours of a render. The detection limits show how small a mistake can be before the tool stays quiet: it reports a 4% shrink but not 3%, which is by design so tiny harmless overlaps do not raise alarms.

<table><tr>
<td width="50%"><img src="assets/fig1-matrix.png" alt="Fig. 1 detection matrix"><br><sub><b>Fig. 1</b> Planted problems x body build on both Blender versions: 13 of 13 found, 6 of 6 clean scenes pass.</sub></td>
<td width="50%"><img src="assets/fig2-sensitivity.png" alt="Fig. 2 detection limits"><br><sub><b>Fig. 2</b> Smallest planted problem still reported: 4% shrink, 5 cm hole, 2 cm bulge.</sub></td>
</tr><tr>
<td><img src="assets/fig3-time.png" alt="Fig. 3 timing"><br><sub><b>Fig. 3</b> QA is under a second; renders dominate. Blue 5.3.0, orange 5.2.4.</sub></td>
<td><img src="assets/fig4-sheet.png" alt="Fig. 4 turnaround sheet"><br><sub><b>Fig. 4</b> The turnaround sheet written by <code>qa --sheet</code>.</sub></td>
</tr></table>

## ⚙️ How it works

- **`make_tunic(body, rig)`** keeps the body vertices whose strongest bone is a torso or arm bone, lifts them 1.4 cm (torso) / 1.0 cm (arms) along the shape-key-aware normals, cuts a round neck opening, closes small holes, then grows a 14-ring skirt from the hip loop. Each skirt ring shoots rays at the legs (and at any garment already on the rig) and sits 2 cm outside the outermost surface. Bone weights are copied from the body, so the tunic follows the body exactly. `mesh_report()` returns open loops (4 is healthy), non-manifold edges and edge spikes.
- **`run_all(body)`** runs these checks and collects the results instead of stopping at the first failure:

  | Check | Fails when | Threshold |
  |---|---|---|
  | `person` | a garment is shorter than 25% of body height, more than 3% of its vertices sit more than 2 mm inside the body, or less than 90% of torso vertices are within 3 cm of a garment | `MIN_GARMENT`, `MAX_POKE`, `MIN_COVER` |
  | `exposure` | rays from 8 directions x 2 heights reach torso/upper-arm vertices with no garment in front, for more than 1% of the sight lines (neck opening excluded) | `MAX_EXPOSED` |
  | `layering` | inner garment (trousers) is visible through the outer one (tunic) above the hem | `MAX_EXPOSED` |
  | `check_patch` | a procedural cloth patch has under 97% of its designed faces | `MIN_PATCH` |

- **`overpaint.py`** waits for free GPU memory, repaints the whole frame lightly and then the character box at 1024 px, pasting back only inside a softened mask. A result with more than 2% neon green/cyan pixels inside the mask is retried once with another seed and never saved if it is still broken.

## 🛠️ Customize

- `--prefix` sets the bone-name prefix (default `mixamorig:`); `--garments tunic,pants` lists garment objects explicitly instead of matching names against `tunic`, `pants`, `robe`, `hood`, `dress`, `suit`, `shirt`.
- Thresholds and ease values are module constants at the top of `model_qa.py` and `garment.py`.
- From Python inside Blender: `from bcqa import garment, model_qa`, then `garment.make_tunic(body, rig)` and `model_qa.run_all(body)`.

## ⚠️ Limits

- **The demo is a clay mannequin** (hands are mitten blobs, no face). `garment.py` was written for a MakeHuman/MPFB body with Mixamo bone names and a `body` vertex group; in this release it is only tested on the mannequin.
- **The QA does not check** hands and fingers, textures, UVs, rig deformation or scale against a reference. It looks at the current pose only.
- **Recall is measured on problems I planted myself**, so it is optimistic; there is no independent set of broken real-world garments. The thresholds were tuned on this body family.
- **`overpaint.py` is verified only against a simulated ComfyUI server** (placement inside the mask, retry on neon output, refusal to save a broken result). I did not run a real diffusion model for this release, so image quality is unmeasured.
- Only the tunic is generated (`make_pants` in `demo.py` is a demo helper). No add-on panel yet, only the command line. One machine, one OS, Blender 5.2.4 and 5.3.0 only.
- Left out of the original scripts: a color-preservation pass for one specific colored cloth, and a project-specific render script.

## 📖 Words used here

- **Blender:** a free 3D program for modelling, animating and rendering. Version "5.2.4 LTS" is a long-term-support release, kept stable for longer.
- **Headless (`-b`):** running Blender without its window, from the command line.
- **Rig / bone weights / Mixamo names:** a rig is the skeleton inside a character that lets it move. Bone weights say how strongly each bone pulls each part of the skin. Mixamo is a popular service whose bone names (like `mixamorig:Hips`) many tools expect.
- **Garment / tunic / skin:** the piece of clothing, here a one-piece tunic with a belt, and the surface of the body it is built from.
- **Mesh / vertex / face / normal:** a mesh is a 3D surface made of corner points (vertices) joined into faces. A normal is the direction a surface points, so "outward".
- **Shape key:** a saved alternative shape of a mesh, such as a smile or a body build.
- **Penetration / poke:** when a garment sinks into the body instead of sitting on it.
- **Non-manifold edge / open loop / hole:** mesh mistakes: an edge shared in a broken way, a gap in the surface's border, or a missing patch.
- **Ray / ray cast:** a straight line shot from a point to see what it hits first. Used here to see whether skin is visible with nothing over it.
- **Layering:** inner clothes (trousers) must not be visible through outer clothes (tunic).
- **Turnaround sheet:** one image showing the character from several sides.
- **QA (quality assurance):** a check made before delivery.
- **Planted problem:** a mistake we put in on purpose, so we know the right answer.
- **Recall / false positive:** recall is the share of real problems the check finds; a false positive is an alarm raised on a healthy scene.
- **Exit code 1 / selftest:** a program tells the system it failed by ending with a non-zero exit code, which can stop an automatic render queue. The selftest runs the tool's own built-in checks.
- **Render / Eevee / samples:** rendering turns the 3D scene into a picture. Eevee is Blender's fast renderer, and samples are how many tries per pixel (more is cleaner and slower).
- **Overpaint / diffusion model / ComfyUI / ControlNet:** an AI image model repaints the render, ComfyUI is the program that runs it, and ControlNet keeps the shape fixed using a depth picture.
- **Mask / depth pass / beauty / bounding box:** a mask marks the character area, a depth pass shows distance from the camera, beauty is the normal render, and a bounding box is the rectangle around the character.
- **Neon artifact:** bright green or cyan blotches that a bad AI result can contain; the tool rejects them.
- **GPU / CPU:** the graphics chip, which AI image models need, versus the main processor, which is all the QA check uses.
- **ms / s / mm / cm / m:** units: milliseconds, seconds, millimetres, centimetres, metres.
- **JSON / CLI / seed / Pillow:** JSON is a text file of data; a CLI is used by typing commands; a seed is the number that makes AI randomness repeatable; Pillow is a Python picture library.
- **MIT:** a licence that lets you use and change the code freely.

## ⭐ If this helped

Star the repo, and open an issue with the QA report of a character that passed but looks wrong; that is the most useful test case.

## 📄 License

MIT. Nothing is downloaded; see [CREDITS.md](CREDITS.md).
