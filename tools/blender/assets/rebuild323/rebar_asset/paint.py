"""Weathered construction surfaces. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-rebar071-asset"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(90919)


def space(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    x = (x + 0.5) / w
    y = 1 - (y + 0.5) / h


def noise(u, v=None):
    v = v or max(1, round(u * H / W))
    arr = np.pad(rng.standard_normal((v, u)).astype("f"), 2, mode="wrap")
    image = Image.fromarray(arr).transform(
        (W, H), Image.Transform.AFFINE, (u / W, 0, 2, 0, v / H, 2), Image.Resampling.BICUBIC
    )
    return np.asarray(image)


def fbm(n, count):
    return sum(noise(n * 2**i) * 0.68**i for i in range(count))


def sat(f):
    return np.clip(f, 0, 1)


def rgb(col, v):
    return np.array(col, dtype="f") + v[..., None]


def mix(a, b, m):
    return a + (b - a) * sat(m)[..., None]


def save(name, c):
    Image.fromarray(np.clip(c, 0, 255).astype("uint8")).save(
        OUT / (name + ".jpg"), quality=96, subsampling=0
    )


# The UV seam follows a narrow rolled longitudinal land on the steel.
for name, pitch, colour in (("oxide", 24, (87, 55, 39)), ("roll", 20, (104, 79, 64))):
    space(256, 1024)
    grain = noise(W, H)
    rust = fbm(5, 4)
    s = ((x + 0.25) % 0.5) - 0.25
    t = (y * pitch - abs(s) * 3.0 + 0.05 * noise(8, 12)) % 1
    ridge = np.exp(-(((t - 0.46) / 0.126) ** 2))
    under = np.exp(-(((t - 0.30) / 0.111) ** 2))
    web = np.exp(-(((abs(s) - 0.23) / 0.014) ** 2))
    d = 7 * rust + noise(77, 175) * 14 + grain * 17 + 50 * ridge - 39 * under + 31 * web
    c = rgb(colour, d) + rust[..., None] * [4, 1, -2]
    c = mix(c, rgb([53, 46, 44], d * 0.69), sat((noise(24, 79) + rust * 0.44 - 1) * 1.6) * 0.75)
    save(name, c)
space(256, 256)
d = np.hypot(x - 0.5, y - 0.5)
s = fbm(12, 4) * 11 + noise(256) * 24 + noise(8, 112) * 7
save(
    "sheared", mix(rgb([132, 103, 81], s), rgb([95, 60, 42], s), sat((d - 0.381) * 21 + noise(39) * 0.19))
)
space(128, 512)
grain = 11 * fbm(6, 4) + noise(128) * 16
save("zinc", rgb((145, 143, 140), grain + 18 * np.exp(-np.minimum(x, 1 - x) * 66)))
save("hoop", rgb((93, 57, 39), grain + 21 * np.cos(y * 112 * np.pi + 9 * x)))
space(256, 1024)
u = x + 0.012 * fbm(6, 4) + 0.004 * noise(11, 79)
vein = np.sin(u * 96 + 2.6 * noise(2, 5))
crack = sat((noise(220, 8) + noise(101, 46) * 0.63 - 1.5) * 1.5)
save(
    "larch",
    rgb((127, 96, 71), noise(256) * 16 + noise(84, 7) * 13 + noise(11, 3) * 10 + vein * 8 - 40 * crack),
)
space(256, 160)
for i in range(4):
    a = x - (0.19 + 0.13 * i)
    b = (y - (-0.13 + 0.08 * i)) * 0.63
    rings = np.sin(138 * (np.hypot(a, b) + 0.003 * fbm(8, 3)))
    split = abs(x - 0.46 - (y - 0.5) * (0.21 - i * 0.12) + 0.008 * noise(1, 13))
    t = sat((0.013 - split) * 180) * sat((y - 0.16) * 3.4)
    save("end" + str(i), rgb((101, 76, 55), rings * 11 + fbm(12, 4) * 13 + noise(256) * 19 - 66 * t))
# Two overlapping wire turns with a pinched twist and two separately cut tails.
from PIL import ImageDraw

im = Image.new("RGBA", (256, 256), (50, 40, 34, 0))
pen = ImageDraw.Draw(im)
for dx, dy in ((0, 0), (7, 7)):
    pen.ellipse((23 + dx, 17 + dy, 158 + dx, 143 + dy), outline=(39, 32, 27, 255), width=15)
    pen.arc((26 + dx, 21 + dy, 154 + dx, 140 + dy), 155, 337, fill=(116, 101, 85, 255), width=4)
for tip in [(239, 207), (205, 235)]:
    pen.line([(125, 130), (145, 156), (161, 155), tip], fill=(39, 33, 28, 255), width=13)
    pen.line(
        [(128, 130), (147, 153), (163, 152), (tip[0] + 2, tip[1] - 5)], fill=(91, 81, 71, 255), width=3
    )
im.save(OUT / "lash.png")
