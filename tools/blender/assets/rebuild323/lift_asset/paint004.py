"""Material studies for the ski station. Shared A-frame timber, dedicated metalwork and signage."""

from pathlib import Path
import os, sys
from PIL import Image, ImageDraw
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "alpine_asset"))
import paint as p

p.out = Path(os.environ["TMPDIR"]) / "lift_asset"
p.out.mkdir(exist_ok=True)
p.wood()
p.architecture()


def recolor(name, base, old, contrast):
    rgb = np.asarray(Image.open(p.out / (name + ".jpg"))).astype("f")
    p.write(old, (rgb - rgb.mean(axis=(0, 1))) * contrast + np.float32(base))


recolor("fir", [100, 91, 85], "weather", 1.02)
recolor("oak", [159, 113, 74], "oak", 1.05)
recolor("slate", [126, 115, 99], "slate", 1.02)
recolor("glass", [46, 60, 72], "glass", 0.83)
p.setup(512)
x, y = p.U, p.V


def relief(d):
    return -75 * np.exp(-d * 129) + 26 * np.exp(-(((d - 0.018) / 0.006) ** 2))


strata = p.fbm(5, 5)
grain = p.noise(p.N)
chip = p.fbm(37, 4)
p.write(
    "concrete", p.paint([154, 148, 143], 8 * strata + 10 * chip + 8 * grain + 5 * p.noise(66, 14))
)
p.write(
    "snow", p.paint([223, 228, 237], 4 * strata + 1.8 * chip + 1.7 * grain + 2 * p.noise(5, 130))
)
for label, col in [
    ("steel", [75, 76, 77]),
    ("tin", [147, 149, 150]),
    ("blue", [78, 111, 135]),
    ("black", [35, 34, 34]),
]:
    patches = p.noise(6, 19) + 0.26 * chip
    oxidation = (patches > 1.76) * 0.37
    a = p.paint(col, 5 * strata + 4 * p.noise(12, 150) + 3 * chip + 5 * grain)
    a = p.mix(a, p.paint([99, 69, 54], grain * 10 + chip * 9), oxidation)
    p.write(label, a)
# Horizontal expanded metal strands, marginal angle irons and bolts on the boarding ramps.
s = np.minimum(x, 1 - x)
q = np.minimum(np.abs(((x + y) * 23) % 1 - 0.5), np.abs(((x - y) * 23) % 1 - 0.5))
table = np.where(s < 0.043, 23 + relief(abs(s - 0.037)), np.where(q < 0.155, 15 + q * 118, -26))
p.write("tread", p.paint([81, 75, 66], table + grain * 6 + strata * 9 + chip * 4))
# Blue enamel mountain plaque, recessed edge, screw heads and snow facets. Draw at double size.
im = Image.new("RGB", (2048, 492), (48, 81, 117))
d = ImageDraw.Draw(im)
for peak in [(86, 539, 233, 961), (1090, 1477, 198, 1929), (532, 1029, 56, 1476)]:
    l, c, h, r = peak
    d.polygon([(l, 423), (c, h), (r, 423)], (231, 232, 227))
    d.polygon([(c, h), (c + 51, 344), (c + 147, 326), (r, 423)], (158, 180, 203))
    d.polygon([(l, 423), (c - 125, h + 131), (c - 214, 390), (c, 414)], (199, 214, 226))
for margin, c in [(6, (20, 30, 45)), (10, (93, 118, 143)), (21, (30, 63, 92))]:
    d.rectangle([margin, margin, 2047 - margin, 491 - margin], outline=c, width=4)
for xx in (42, 2006):
    for yy in (42, 450):
        d.ellipse((xx - 12, yy - 10, xx + 12, yy + 14), (23, 31, 36))
        d.ellipse((xx - 9, yy - 11, xx + 10, yy + 8), (175, 176, 170))
v = np.float32(im.resize((1024, 246), Image.Resampling.LANCZOS))
p.write("sign", v + np.tile((strata * 4 + grain * 3 + chip * 3)[:246, :, None], (1, 2, 1)))
# Sharpen the recesses between the planks while muting the large wood knots.
for key, mid, amount in [
    ("weather", [95, 90, 86], 0.61),
    ("oak", [145, 103, 65], 0.67),
    ("heart", [103, 72, 53], 0.78),
]:
    raw = np.float32(Image.open(p.out / (key + ".jpg")))
    vv, uu = np.mgrid[: raw.shape[0], : raw.shape[1]].astype("f") / raw.shape[0]
    rhythm = (vv * 12) % 1
    cracks = -52 * np.exp(-np.minimum(rhythm, 1 - rhythm) * 16) + 24 * np.exp(
        -(((rhythm - 0.929) / 0.026) ** 2)
    )
    value = (raw - raw.mean(axis=(0, 1))) * amount + np.float32(mid)
    if key == "weather":
        value += cracks[:, :, None]
    p.write(key, value)
# Compress before packing. These identical JPEG streams are shared by every tier.
for key in (
    "oak",
    "fir",
    "weather",
    "heart",
    "concrete",
    "tin",
    "steel",
    "blue",
    "black",
    "glass",
    "tread",
    "slate",
    "snow",
    "sign",
):
    path = p.out / (key + ".jpg")
    img = Image.open(path)
    max_edge = {
        "weather": 768,
        "oak": 768,
        "tin": 256,
        "blue": 320,
        "black": 192,
        "concrete": 384,
        "steel": 384,
        "sign": 768,
    }.get(key, 512)
    img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    img.save(path, quality=91, optimize=True)
