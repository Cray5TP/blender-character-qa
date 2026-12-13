"""Overpaint: repaint ONLY the character in a Blender render with a diffusion model, so the rest of the frame
stays pure Blender. A depth ControlNet (the Blender depth pass) pins pose and composition, a mask (the Blender
character area) limits where pixels may change, and a neon-artifact check rejects broken results.

Talks to a running ComfyUI server through its HTTP API only (it never edits the server's settings).
Needs Pillow in the Python that runs it (this is plain Python, not Blender's).

  python overpaint.py shot.png "a woman in a green wool coat, 35mm photo" [--denoise 0.5] [--wide-denoise 0.38] [--seed 7]

Reads shot_mask.png, shot_depth.png and shot_info.json ({"hero_box": [x0, y0, x1, y1]}) next to the render
(`blender -b scene.blend --python bcqa/cli.py -- passes --out shot.png` writes them). Result: shot_ai.png.
"""
import argparse
import io
import json
import os
import time
import urllib.request
import uuid

from PIL import Image, ImageFilter

SERVER = "http://127.0.0.1:8188"
CKPT = "RealVisXL_V5.0_fp16.safetensors"
CONTROLNET = "controlnet-depth-sdxl-1.0-small.fp16.safetensors"
STYLE = "photo, natural skin texture, realistic fabric, soft overcast light, muted colors, "
NEG = ("cartoon, anime, cgi, 3d render, video game, plastic skin, mannequin, doll, wax, painting, illustration, "
       "deformed, bad anatomy, extra limbs, extra fingers, blurry face, lowres, jpeg artifacts, oversaturated, text, watermark")
MIN_VRAM_MB = 1500    # wait until ComfyUI has this much free GPU memory; broken output is caught by the neon check anyway
MAX_NEON = 0.02       # max fraction of neon green/cyan pixels inside the mask; above this the result is broken
POLL_S = 2


def call(path, payload=None, raw=False):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(SERVER + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
    return body if raw else json.loads(body)


def upload(img, name):
    """Upload a PIL image as a ComfyUI input (multipart)."""
    buf = io.BytesIO()
    img.save(buf, "PNG")
    b = uuid.uuid4().hex
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + buf.getvalue() + \
        f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(SERVER + "/upload/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["name"]


def graph(img, mask, depth, prompt, denoise, seed, cstrength=0.75):
    return {
        "ck": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CKPT}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"text": STYLE + prompt, "clip": ["ck", 1]}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["ck", 1]}},
        "img": {"class_type": "LoadImage", "inputs": {"image": img}},
        "mimg": {"class_type": "LoadImage", "inputs": {"image": mask}},
        "mask": {"class_type": "ImageToMask", "inputs": {"image": ["mimg", 0], "channel": "red"}},
        "dimg": {"class_type": "LoadImage", "inputs": {"image": depth}},
        "cn": {"class_type": "ControlNetLoader", "inputs": {"control_net_name": CONTROLNET}},
        "apply": {"class_type": "ControlNetApplyAdvanced", "inputs": {
            "positive": ["pos", 0], "negative": ["neg", 0], "control_net": ["cn", 0], "image": ["dimg", 0],
            "vae": ["ck", 2], "strength": cstrength, "start_percent": 0.0, "end_percent": 0.85}},
        "enc": {"class_type": "VAEEncode", "inputs": {"pixels": ["img", 0], "vae": ["ck", 2]}},
        "lm": {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["enc", 0], "mask": ["mask", 0]}},
        "ks": {"class_type": "KSampler", "inputs": {
            "model": ["ck", 0], "seed": seed, "steps": 32, "cfg": 5.0, "sampler_name": "dpmpp_2m_sde",
            "scheduler": "karras", "positive": ["apply", 0], "negative": ["apply", 1],
            "latent_image": ["lm", 0], "denoise": denoise}},
        "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["ck", 2]}},
        "out": {"class_type": "PreviewImage", "inputs": {"images": ["dec", 0]}},
    }


def run(g):
    pid = call("/prompt", {"prompt": g, "client_id": "bcqa"})["prompt_id"]
    while True:
        time.sleep(POLL_S)
        h = call(f"/history/{pid}")
        if pid in h:
            st = h[pid]["status"]
            if st.get("status_str") != "success":
                raise SystemExit("ComfyUI failed: " + json.dumps(st.get("messages", [])[-2:])[:1500])
            im = h[pid]["outputs"]["out"]["images"][0]
            q = f"/view?filename={im['filename']}&subfolder={im['subfolder']}&type={im['type']}"
            return Image.open(io.BytesIO(call(q, raw=True))).convert("RGB")


def fit(size, long_side):
    """Scale to `long_side` on the long edge, rounded to multiples of 8 (SDXL latent grid)."""
    w, h = size
    s = long_side / max(w, h)
    return (round(w * s / 8) * 8, round(h * s / 8) * 8)


def wait_vram(limit_min=30):
    for _ in range(limit_min * 6):
        dev = call("/system_stats")["devices"][0]
        free = dev["vram_free"] // 2**20
        if free >= MIN_VRAM_MB:
            return free
        print(f"GPU free memory {free} MB < {MIN_VRAM_MB} MB - waiting", flush=True)
        time.sleep(10)
    raise SystemExit("GPU memory never freed up - overpaint stopped (no broken result is produced)")


def neon_ratio(img, mask):
    """Fraction of over-saturated bright green/cyan pixels inside the mask (a typical diffusion failure)."""
    hsv = img.convert("HSV").resize((256, 256))
    m = mask.convert("L").resize((256, 256))
    inside = bad = 0
    for (h, s, v), mv in zip(hsv.getdata(), m.getdata()):
        if mv > 128:
            inside += 1
            bad += s > 170 and v > 150 and 50 <= h <= 140   # PIL hue is 0-255: green..cyan
    return bad / max(1, inside)


def pass_region(beauty, mask, depth, box, long_side, prompt, denoise, seed, tag):
    """Repaint `box`: shrink to SDXL size, repaint, scale back and paste only inside the (softened) mask.
    A broken result is retried once with another seed; if it is broken again nothing is saved."""
    crop = [b.crop(box) for b in (beauty, mask, depth)]
    size = fit(crop[0].size, long_side)
    small = [c.resize(size, Image.Resampling.LANCZOS) for c in crop]
    names = [upload(im, f"bcqa_{tag}_{k}.png") for im, k in zip(small, ("img", "mask", "depth"))]
    for attempt in range(2):
        wait_vram()
        out = run(graph(*names, prompt, denoise, seed + attempt * 101))
        r = neon_ratio(out, small[1])
        print(f"{tag}: neon pixels {r:.1%}", flush=True)
        if r <= MAX_NEON:
            break
    else:
        raise SystemExit(f"{tag}: overpaint result is broken (neon {r:.1%}) - not saved")
    out = out.resize(crop[0].size, Image.Resampling.LANCZOS)
    soft = crop[1].convert("L").filter(ImageFilter.MaxFilter(5)).filter(
        ImageFilter.GaussianBlur(max(2, crop[0].width // 400)))
    beauty.paste(Image.composite(out, crop[0], soft), box[:2])
    return names


def gpu_lock(path):
    """Optional cross-process lock file so two tools do not share one GPU at the same time."""
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"bcqa overpaint {time.strftime('%H:%M:%S')}".encode())
            os.close(fd)
            return
        except FileExistsError:
            if time.time() - os.path.getmtime(path) > 2 * 3600:   # stale lock
                os.remove(path)
            time.sleep(10)


def overpaint(src, prompt, denoise=0.5, wide_denoise=0.38, seed=7, hero_only=False, lock=None, comfy_input=None):
    base = src[:-4]
    beauty = Image.open(src).convert("RGB")
    mask = Image.open(base + "_mask.png").convert("RGB")
    depth = Image.open(base + "_depth.png").convert("RGB")
    info = json.load(open(base + "_info.json"))
    W, H = beauty.size
    t0 = time.time()
    if lock:
        gpu_lock(lock)
    used = []
    try:
        if not hero_only:   # 1) whole frame, lightly: distant people
            used += pass_region(beauty, mask, depth, (0, 0, W, H), 1280, prompt, wide_denoise, seed, "wide")
        # 2) the main character, larger: face and cloth texture
        x0, y0, x1, y1 = info["hero_box"]
        pad = 0.08 * max(x1 - x0, y1 - y0)
        box = (int(max(0, x0 - pad)), int(max(0, y0 - pad)), int(min(W, x1 + pad)), int(min(H, y1 + pad)))
        used += pass_region(beauty, mask, depth, box, 1024, prompt, denoise, seed + 1, "hero")
    finally:
        if lock and os.path.exists(lock) and open(lock, encoding="utf-8", errors="ignore").read().startswith("bcqa"):
            os.remove(lock)
    if comfy_input:   # remove our temporary uploads from the server's input folder
        for n in set(used):
            try:
                os.remove(os.path.join(comfy_input, n))
            except OSError:
                pass
    out = base + "_ai.png"
    beauty.save(out)
    print(f"SAVED {out} ({time.time() - t0:.0f}s)")
    return out


def main(argv=None):
    global SERVER, CKPT, CONTROLNET, STYLE, NEG, MIN_VRAM_MB
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("src")
    p.add_argument("prompt")
    p.add_argument("--denoise", type=float, default=0.5)
    p.add_argument("--wide-denoise", type=float, default=0.38)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--hero-only", action="store_true", help="skip the whole-frame pass, repaint only the main character")
    p.add_argument("--server", default=SERVER)
    p.add_argument("--ckpt", default=CKPT)
    p.add_argument("--controlnet", default=CONTROLNET)
    p.add_argument("--style", default=STYLE)
    p.add_argument("--negative", default=NEG)
    p.add_argument("--min-vram", type=int, default=MIN_VRAM_MB, help="free GPU MB to wait for")
    p.add_argument("--lock", help="optional lock file path to serialize GPU use")
    p.add_argument("--comfy-input", help="ComfyUI input folder; our temporary uploads are deleted from it afterwards")
    a = p.parse_args(argv)
    SERVER, CKPT, CONTROLNET, STYLE, NEG, MIN_VRAM_MB = a.server, a.ckpt, a.controlnet, a.style, a.negative, a.min_vram
    overpaint(a.src, a.prompt, a.denoise, a.wide_denoise, a.seed, a.hero_only, a.lock, a.comfy_input)


if __name__ == "__main__":
    main()
