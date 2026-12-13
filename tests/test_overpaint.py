"""overpaint.py against a SIMULATED ComfyUI server (no GPU, no models). Plain Python + Pillow:
  python tests/test_overpaint.py
Checks: the repaint lands only inside the mask, a neon-green (broken) result is retried with another seed,
a result that stays broken is not saved, and the whole-frame + hero passes both run."""
import http.server
import io
import json
import os
import sys
import tempfile
import threading

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from bcqa import overpaint  # noqa: E402

GOOD, NEON = (200, 120, 60), (0, 255, 40)
state = {"prompts": 0, "neon_first": 0, "always_neon": False}


def png(rgb):
    b = io.BytesIO()
    Image.new("RGB", (64, 64), rgb).save(b, "PNG")
    return b.getvalue()


class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, data, ctype="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/system_stats"):
            self._send(json.dumps({"devices": [{"vram_free": 8 << 30}]}).encode())
        elif self.path.startswith("/history/"):
            self._send(json.dumps({self.path.split("/")[-1]: {"status": {"status_str": "success"},
                       "outputs": {"out": {"images": [{"filename": "o.png", "subfolder": "", "type": "temp"}]}}}}).encode())
        elif self.path.startswith("/view"):
            bad = state["always_neon"] or state["neon_first"] > 0
            if state["neon_first"] > 0:
                state["neon_first"] -= 1
            self._send(png(NEON if bad else GOOD), "image/png")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        self.rfile.read(n)
        if self.path == "/upload/image":
            self._send(json.dumps({"name": "up.png"}).encode())
        elif self.path == "/prompt":
            state["prompts"] += 1
            self._send(json.dumps({"prompt_id": f"p{state['prompts']}"}).encode())


def scene(d):
    """beauty: grey 160x160; mask: white square (40..120); depth: grey; hero box around the square."""
    Image.new("RGB", (160, 160), (90, 90, 90)).save(f"{d}/s.png")
    m = Image.new("RGB", (160, 160), (0, 0, 0))
    m.paste((255, 255, 255), (40, 40, 120, 120))
    m.save(f"{d}/s_mask.png")
    Image.new("RGB", (160, 160), (128, 128, 128)).save(f"{d}/s_depth.png")
    json.dump({"hero_box": [40, 40, 120, 120]}, open(f"{d}/s_info.json", "w"))
    return f"{d}/s.png"


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    overpaint.SERVER = f"http://127.0.0.1:{srv.server_address[1]}"
    overpaint.POLL_S = 0
    n = 0
    with tempfile.TemporaryDirectory() as d:
        # 1) good server: both passes run, pixels change only inside the mask
        src = scene(d)
        out = overpaint.overpaint(src, "test")
        im = Image.open(out)
        assert state["prompts"] == 2, state                      # wide + hero
        inside, outside = im.getpixel((80, 80)), im.getpixel((10, 10))
        assert max(abs(a - b) for a, b in zip(inside, GOOD)) < 12, inside      # repainted
        assert outside == (90, 90, 90), outside                                 # untouched
        n += 3
        # 2) first result is neon: it is retried once and the good one is used
        state.update(prompts=0, neon_first=1)
        src = scene(d)
        overpaint.overpaint(src, "test", hero_only=True)
        assert state["prompts"] == 2, state                      # retry happened
        assert max(abs(a - b) for a, b in zip(Image.open(src[:-4] + "_ai.png").getpixel((80, 80)), GOOD)) < 12
        n += 2
        # 3) always neon: refused, no output file
        state.update(prompts=0, always_neon=True)
        src = scene(d)
        os.remove(src[:-4] + "_ai.png")
        try:
            overpaint.overpaint(src, "test", hero_only=True)
            raise AssertionError("broken result was saved")
        except SystemExit as e:
            assert "broken" in str(e), e
        assert not os.path.exists(src[:-4] + "_ai.png")
        n += 2
    # 4) pure helpers
    assert overpaint.fit((1920, 1080), 1024) == (1024, 576) and overpaint.fit((100, 300), 800)[1] == 800
    n += 1
    print(f"OVERPAINT_SIM_OK {n} checks (simulated ComfyUI server, not a real model)")


main()
