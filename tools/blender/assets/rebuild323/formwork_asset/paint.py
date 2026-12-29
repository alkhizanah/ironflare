"""Weathered construction surfaces. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-formwork056-asset"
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


def bolt(c, u, v, r, w, h):
    # Actual 6-flat head, dark washer, stamped recess and pitted highlight.
    a, b = (x - u) * (w / r), (y - v) * (h / r)
    dist = np.hypot(a, b)
    edge = np.maximum(np.abs(a), np.maximum(np.abs(0.5 * a + 0.866 * b), np.abs(0.5 * a - 0.866 * b)))
    c = mix(c, rgb([38, 31, 27], noise(39) * 8), sat((1.56 - dist) * 12))
    c = mix(c, rgb([80, 83, 84], b * 25 - a * 21 + noise(118) * 17), sat((1.34 - dist) * 16))
    c = mix(c, rgb([51, 45, 40], a * 12), sat((1.12 - dist) * 12))
    return mix(c, rgb([98, 104, 109], b * 28 - a * 18 + noise(79) * 16), sat((0.87 - edge) * 18))


def ply(back):
    space(384, 1152)
    out = Image.new("RGB", (4 * W, H))
    for j in range(4):
        grit = noise(W, H)
        curl = x + 0.013 * noise(6, 8) + 0.004 * noise(11, 12) + 0.001 * noise(45, 54)
        eyes = np.zeros_like(x)
        for _ in range(9):
            a, b = rng.random(2)
            u = (x - a) * rng.uniform(16, 35)
            v = (y - b) * rng.uniform(17, 49)
            ring = np.hypot(u, v)
            curl += 0.047 * u * np.exp(-(ring**2) * 0.63)
            eyes += np.exp(-(ring**2) * 0.48) * (np.sin(ring * 11) * 17 - 27)
        bands = np.sin(curl * 176 + noise(5, 9) * 3.17 + noise(20, 8) * 0.72) * 6
        grit2 = noise(160, 26)
        fibers = noise(39, 12) * 6 + grit2 * 6 + grit * 10 + noise(7, 7) * 4 + bands + eyes
        edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y) * 3)
        dark = 22 * np.exp(-edge * 42)
        fill = rgb(([81, 59, 46] if back else [83, 53, 36]), fibers - dark + rng.uniform(-1, 2))
        grit3 = noise(145, 260)
        wear = sat(
            (
                noise(82, 81) * 0.71
                + grit3 * 0.46
                + grit * 0.38
                + noise(22, 32) * 0.35
                + np.exp(-edge * 25) * 0.95
                + np.exp(-y * 19) * 1.21
                - 2.03
            )
            * 3
        )
        drips = sat((noise(97, 9) + grit3 * 0.17 - 1.94) * 1.8) * sat((noise(8, 25) + 0.18) * 1.5)
        c = mix(fill, rgb([170, 160, 149], grit * 24 + grit2 * 11), wear + drips * 0.67)
        out.paste(Image.fromarray(np.uint8(c.clip(0, 255))), (j * W, 0))
    out.save(OUT / (("reverse" if back else "ply") + ".jpg"), quality=96, subsampling=0)


def finish():
    space(512, 512)
    grain = noise(W, H)
    chips = noise(46) * 0.73 + noise(99) * 0.53 + grain * 0.32 + noise(17) * 0.36
    yellow = rgb([230, 151, 4], fbm(7, 6) * 8 + grain * 13)
    scale = rgb([73, 58, 41], grain * 21 + noise(100) * 14)
    c = mix(yellow, scale, sat((chips - 1.35) * 3.1))
    save("ochre", mix(c, rgb([191, 176, 138], grain * 15), sat((noise(45) + grain * 0.5 - 1.81) * 2)))
    save("iron", rgb([95, 87, 78], fbm(7, 5) * 10 + grain * 17))
    save("zinc", mix(rgb([192, 188, 185], fbm(17, 5) * 8 + grain * 16), scale, sat((chips - 1.67) * 3.5)))
    save("ribs", mix(rgb([96, 81, 62], fbm(9, 5) * 13 + grain * 25), yellow, sat((chips - 0.25) * 1.23)))
    save(
        "plank", rgb([192, 165, 128], noise(15, 88) * 14 + noise(40, 183) * 14 + grain * 13 + fbm(5, 4) * 9)
    )
    space(128, 128)
    grain = noise(128)
    c = rgb([65, 59, 55], grain * 10 + (y - x) * 20)
    d = np.hypot(x - 0.5, y - 0.5)
    c += ((d > 0.412) * (d < 0.475) * (y - x) * 70 - 47 * sat((d - 0.47) * 80))[..., None]
    save("washer", bolt(c, 0.5, 0.5, 0.025, 0.14, 0.14))
    plate = rgb([119, 109, 94], grain * 13 + fbm(8, 4) * 11)
    for a in (0.185, 0.815):
        for b in (0.185, 0.815):
            plate = bolt(plate, a, b, 0.019, 0.3, 0.3)
    save("hinge", plate)
    c = rgb([104, 97, 87], grain * 24 + (x + y - 0.9) * 11)
    for u in (0.27, 0.73):
        c = bolt(c, u, 0.5, 0.024, 0.185, 0.16)
    save("keeper", c)
    space(512, 128)
    save(
        "thread",
        mix(
            rgb([192, 188, 185], noise(512) * 19 + fbm(15, 3) * 9),
            rgb([116, 107, 93], 52 * np.sin(x * 114 * np.pi + y * 6.283) + noise(256) * 11),
            sat((0.213 - x) * 125),
        ),
    )


if __name__ == "__main__":
    ply(False)
    ply(True)
    finish()
