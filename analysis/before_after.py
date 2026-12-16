"""Before/after for the garment QA: the same render of a planted fault, as-is vs with the QA verdict next to it.

  blender -b --factory-startup --python analysis/make_renders.py     (writes assets/src/img/*.png and assets/src/data.js)
  python analysis/before_after.py
"""
import json
import sys
import re
import textwrap
import textwrap
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

KO = "--ko" in sys.argv  # Korean twin: python analysis/before_after.py --ko -> before-after.ko.png
W, PAD, PH = 1600, 40, 620  # canvas width, padding, panel image height
BG, PANEL, FG, DIM = (24, 24, 27), (39, 39, 42), (244, 244, 245), (161, 161, 170)


def _font(size, bold=False):
    if KO:  # Noto Sans KR 가변 글꼴(기본이 Thin이라 굵기 지정), 없으면 아래 폴백
        try:
            f = ImageFont.truetype("C:/Windows/Fonts/NotoSansKR-VF.ttf", size)
            f.set_variation_by_name("Bold" if bold else "Regular")
            return f
        except OSError:
            pass
    if KO:  # Hangul-capable system font (Windows: Malgun Gothic)
        for n in ("malgunbd.ttf" if bold else "malgun.ttf", "NanumGothic.ttf", "NotoSansCJK-Regular.ttc"):
            try:
                return ImageFont.truetype(n, size)
            except OSError:
                pass
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / name), size)


def grid(imgs, cols=2, w=380, h=300):
    """Tile images into a grid of cells (each fitted into w x h on white)."""
    rows = -(-len(imgs) // cols)
    g = Image.new("RGB", (cols * w, rows * h), "white")
    for i, im in enumerate(imgs):
        im = im.convert("RGB")
        im.thumbnail((w - 8, h - 8))
        g.paste(im, ((i % cols) * w + (w - im.width) // 2, (i // cols) * h + (h - im.height) // 2))
    return g


def compose(before, after, cap_before, cap_after, out):
    """Two labelled panels on a dark background, a short caption under each."""
    pw = (W - 3 * PAD) // 2
    ims = []
    for im in (before, after):
        im = im.convert("RGB")
        im.thumbnail((pw - 24, PH - 24))
        ims.append(im)
    ph = max(im.height for im in ims) + 24
    canvas = Image.new("RGB", (W, PAD + 70 + ph + 120), BG)
    d = ImageDraw.Draw(canvas)
    for k, (im, label, cap, col) in enumerate(zip(ims, (("이전", "이후") if KO else ("Before", "After")), (cap_before, cap_after),
                                                  ((239, 120, 70), (52, 211, 153)))):
        x = PAD + k * (pw + PAD)
        d.text((x, PAD), label, font=_font(34, True), fill=col)
        d.rounded_rectangle((x, PAD + 70, x + pw, PAD + 70 + ph), 12, fill=PANEL)
        canvas.paste(im, (x + (pw - im.width) // 2, PAD + 70 + (ph - im.height) // 2))
        d.multiline_text((x, PAD + 70 + ph + 18), "\n".join(textwrap.wrap(cap, 44 if KO else 62)), font=_font(19), fill=DIM, spacing=6)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)

ROOT = Path(__file__).resolve().parents[1]
render = Image.open(ROOT / "assets" / "src" / "img" / "poke.png").convert("RGB")
qa = json.loads(re.search(r"const QA = (.*?);\n", (ROOT / "assets" / "src" / "data.js").read_text(encoding="utf-8")).group(1))["poke"]

card = Image.new("RGB", (620, render.height), (30, 30, 33))
d = ImageDraw.Draw(card)
d.text((24, 24), f"qa_run_all: {'PASS' if qa['ok'] else 'FAIL'}  ({qa['seconds']:.1f} s)", font=_font(28, True), fill=(239, 120, 70))
y = 90
for c in qa["checks"]:
    d.text((24, y), ("PASS " if c["ok"] else "FAIL ") + c["check"], font=_font(24, True), fill=(244, 244, 245))
    msg = textwrap.fill(c["message"].split(": ", 1)[-1], 34)
    d.multiline_text((24, y + 36), msg, font=_font(22), fill=(161, 161, 170), spacing=6)
    y += 36 + 30 * (msg.count("\n") + 1) + 34
after = Image.new("RGB", (render.width + card.width, render.height))
after.paste(render, (0, 0))
after.paste(card, (render.width, 0))
compose(render, after,
        "몸을 뚫고 들어간 옷의 렌더예요. 자동 검사가 없으면 사람이 직접 찾아야 해요" if KO else "Render of a garment that pokes into the body: no automatic check, a person has to spot it",
        "같은 장면에 심은 결함이에요. model_qa.run_all()이 렌더 시간을 쓰기 전에 검사 3개를 실패로 판정해요" if KO else "Same scene, planted fault: model_qa.run_all() fails 3 checks before any render time is spent",
        ROOT / "assets" / ("before-after.ko.png" if KO else "before-after.png"))
