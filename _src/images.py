"""Make responsive WebP/AVIF copies of the site photos (run when photos change).

Needs Pillow with WebP and AVIF support (Pillow 11.3+). build.py itself needs nothing
outside the standard library: it only reads the manifest this script writes.

Usage:  python _src/images.py            (from the repo root; --small = only logo + client logos)
Output: assets/img/v3/<id>-<width>.avif|.webp, assets/img/v3/og-<id>.jpg,
        _src/images.json (sizes for width/height attributes).
Originals are never changed or deleted.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "img", "v3")
WIDTHS = (480, 800, 1200, 1600)

# id: (source, crop box as fractions (left, top, right, bottom) or None)
PHOTOS = {
    "hero-wide": ("assets/images/hero-pipes.jpg", (0, 0.27, 1, 0.69)),
    "hero-tall": ("assets/images/hero-pipes.jpg", (0, 0.22, 1, 0.78)),
    "pipes-flanged": ("assets/images/works-xl.jpg", None),
    "pipes-crane-yard": ("assets/img/y4.jpeg", None),
    "pipes-single": ("assets/img/q22.jpeg", None),
    "pipes-wrapped": ("assets/img/1e2.jpeg", None),
    "lowbed-drill": ("assets/img/323.jpeg", None),
    "pipes-loading": ("assets/img/Gallery_yj.jpeg", None),
    "pipes-ramps": ("assets/img/Gallery_bc.jpg", None),
    "pipes-two-trucks": ("assets/img/Gallery_bf.jpg", None),
    "pipes-blue-truck": ("assets/img/Gallery_xxd.jpeg", None),
    "pipes-site": ("assets/img/Gallery_bb.jpg", None),
    "lowbed-crane": ("assets/img/Gallery_bg.jpg", None),
    "lowbed-sany": ("assets/img/Gallery_b2.jpg", None),
    # Free stock photos (not our fleet); sources and licences in _src/PHOTO_CREDITS.md
    "steel-coil-truck": ("assets/img/stock/steel-coil-truck.jpg", None),
    "container-truck": ("assets/img/stock/container-truck.jpg", None),
    "rebar-bundle": ("assets/img/stock/rebar-bundle.jpg", None),
    "video-poster": ("_src/video-poster.png", None),
}

# Social cards (1200x630). id: (photo id, vertical focus 0..1)
OG = {
    "home": ("hero-wide", 0.5),
    "pipes": ("pipes-flanged", 0.55),
    "lowbed": ("lowbed-sany", 0.55),
    "fleet": ("lowbed-crane", 0.6),
    "projects": ("pipes-ramps", 0.55),
    "about": ("pipes-loading", 0.5),
}


def load(pid):
    src, crop = PHOTOS[pid]
    im = ImageOps.exif_transpose(Image.open(os.path.join(ROOT, src))).convert("RGB")
    if crop:
        w, h = im.size
        im = im.crop((round(crop[0] * w), round(crop[1] * h), round(crop[2] * w), round(crop[3] * h)))
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    poster = os.path.join(ROOT, "_src", "video-poster.png")
    if not os.path.exists(poster):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "3.0", "-i",
                        os.path.join(ROOT, "assets", "media", "xl-loads.mp4"),
                        "-frames:v", "1", poster], check=True)
    manifest = {}
    for pid in PHOTOS:
        im = load(pid)
        widths = [w for w in WIDTHS if w < im.width] + [min(im.width, WIDTHS[-1])]
        widths = sorted(set(widths))
        files = []
        for w in widths:
            h = round(im.height * w / im.width)
            r = im.resize((w, h), Image.LANCZOS)
            r.save(os.path.join(OUT, f"{pid}-{w}.webp"), "WEBP", quality=76, method=6)
            r.save(os.path.join(OUT, f"{pid}-{w}.avif"), "AVIF", quality=55, speed=4)
            files.append([w, h])
        manifest[pid] = {"w": im.width, "h": im.height, "sizes": files}
        print(pid, im.size, widths)
    for oid, (pid, focus) in OG.items():
        im = load(pid)
        scale = 1200 / im.width
        r = im.resize((1200, round(im.height * scale)), Image.LANCZOS)
        if r.height < 630:
            scale = 630 / im.height
            r = im.resize((round(im.width * scale), 630), Image.LANCZOS)
            left = (r.width - 1200) // 2
            r = r.crop((left, 0, left + 1200, 630))
        else:
            top = max(0, min(r.height - 630, round(r.height * focus - 315)))
            r = r.crop((0, top, 1200, top + 630))
        r.save(os.path.join(OUT, f"og-{oid}.jpg"), "JPEG", quality=82, optimize=True, progressive=True)
    with open(os.path.join(ROOT, "_src", "images.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=1)
        f.write("\n")


def small():
    """Header/footer logo at 3x its 32x48 display size, and WebP copies of the two PNG client logos."""
    os.makedirs(OUT, exist_ok=True)
    logo = Image.open(os.path.join(ROOT, "assets", "img", "logo-sm.png")).convert("RGBA").resize((96, 144), Image.LANCZOS)
    logo.quantize(colors=128, method=Image.Quantize.FASTOCTREE).save(os.path.join(OUT, "logo-96.png"), "PNG", optimize=True)
    for name in ("clients_ar", "clients_gr"):
        im = Image.open(os.path.join(ROOT, "assets", "img", name + ".png")).convert("RGBA")
        im.save(os.path.join(OUT, name + ".webp"), "WEBP", quality=85, method=6)
    print("small images done")


if __name__ == "__main__":
    if "--small" in sys.argv:
        sys.exit(small())
    main()
    sys.exit(small())
