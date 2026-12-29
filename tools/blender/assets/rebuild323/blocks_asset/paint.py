"""Embedded material charts for the construction blocks."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "blocks_asset"
DEST.mkdir(exist_ok=True)
rng = np.random.default_rng(297042)


def grid(w, h):
    global U, V, W, H
    W, H = w, h
    V, U = np.mgrid[:h, :w].astype("f")
    V = 1 - (V + 0.5) / h
    U = (U + 0.5) / w


def noise(w, h):
    g = rng.standard_normal((h, w)).astype("f")
    return np.asarray(
        Image.fromarray(np.pad(g, 2, mode="wrap")).transform(
            (W, H), Image.Transform.AFFINE, (w / W, 0, 2, 0, h / H, 2), Image.Resampling.BICUBIC
        )
    )


def fbm(w, h, n=5):
    return sum(noise(w * 2**i, h * 2**i) * 0.67**i for i in range(n))


def paint(c, t):
    return np.asarray(c, dtype="f") + t[..., None]


def mix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def image(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))


def write(name, im):
    im.save(DEST / (name + ".jpg"), quality=95, subsampling=0)


def sat(x):
    return np.clip(x, 0.0, 1.0)


def aggregate(rgb, spall, porosity):
    # Split limestone, flint and gravel in broken cement. Stagger rim and core
    # of each inclusion for the shallow undercut left by the casting process.
    tile = Image.new("RGBA", (W, H))
    pen = ImageDraw.Draw(tile)
    stone = [
        (202, 174, 140),
        (136, 120, 103),
        (107, 98, 83),
        (73, 67, 58),
        (178, 140, 100),
        (210, 200, 188),
        (55, 53, 49),
    ]
    for i in range(W * H // 44):
        x, y = rng.integers((W, H))
        if spall[y, x] < 0.12:
            continue
        r = rng.uniform(1.0, 5.8)
        corners = rng.uniform(0.6, 1.2, 7)
        axis = rng.uniform(0.5, 1.3)
        t = np.arange(7) * np.pi * 2 / 7 + i
        pts = list(zip(x + r * corners * np.cos(t), y + r * axis * corners * np.sin(t)))
        pen.polygon([(a, b - 1.6) for a, b in pts], (37, 32, 28))
        pen.polygon([(a, b + 1.3) for a, b in pts], (204, 198, 179))
        pen.polygon(pts, stone[rng.integers(len(stone))])
    chips = np.asarray(tile)
    rgb = mix(rgb, chips[:, :, :3].astype("f"), spall * chips[:, :, 3] / 255)
    dots = Image.new("RGBA", (W, H))
    pen = ImageDraw.Draw(dots)
    for i in range(W * H // 175):
        x, y = rng.integers((W, H))
        r = 0.28 + 2.65 * rng.uniform() ** 6
        if r > 1.55 and rng.uniform() > 0.28 + porosity[y, x]:
            continue
        a, b = r * rng.uniform(0.59, 1.2), r * rng.uniform(0.61, 1.1)
        pen.ellipse((x - a, y - b + 0.7, x + a, y + b + 1.2), (213, 199, 177, 177))
        pen.ellipse((x - a, y - b, x + a, y + b), (61, 49, 38, 174 if r < 1 else 231))
        if r > 1.55:
            pen.ellipse((x - a * 0.74, y - b, x + a * 0.63, y + b * 0.51), (25, 20, 16, 225))
    dots = np.asarray(dots)
    return mix(rgb, dots[:, :, :3].astype("f"), dots[:, :, 3] / 255)


def cast(i, kind):
    end = kind in ("left", "right")
    roof = kind == "bearing"
    grid(320 if end else 640, 320)
    width = 0.82 if end else 1.56
    x = (U - 0.5) * (width + 0.048)
    z = V * 0.848 - 0.024
    edge = width * 0.5 - abs(x)
    grain = noise(W, H)
    fine = fbm(W // 5, H // 5, 3)
    coarse = fbm(W // 27, H // 27, 5)
    bloom = fbm(W // 112, 3, 5)
    drip = fbm(W // 5, 3, 3)
    fleck = fbm(W // 11, H // 11, 3)
    g = grain * 11 + fine * 6.3 + coarse * 3.2 + bloom * 3.0 + drip * 3.1
    f = [-1, 2, 0, -3, 2][i]
    rgb = paint([141, 133, 125], g + f)
    if roof:
        # Contact stain encircling the rough-cast stacking keys.
        r = np.hypot(abs(x) - 0.4, z - 0.40)
        rgb += (-34 * np.exp(-abs(r - 0.175) * 21) + 9 * np.exp(-abs(r - 0.126) * 156))[..., None]
        spall = sat((0.018 - abs(r - 0.184) + 0.016 * coarse + 0.013 * fine) * 47)
        porosity = spall
    else:
        base = 0.104 if i < 3 else 0.071
        foot = sat((base - z + coarse * 0.017 + fleck * 0.021) * 11)
        heel = np.exp(-np.maximum(z, 0) * 10)
        side = np.exp(-np.maximum(edge, 0) * 14)
        head = np.exp(-np.maximum(0.79 - z, 0) * 6)
        rgb -= (29 * heel + 11 * foot + 20 * side + 13 * head)[..., None]
        streak = sat((drip + noise(W // 12, 2) + 0.26 * fine - 0.61) * 1.17) * sat(
            (z - 0.35 + bloom * 0.11) * 2.6
        )
        rgb -= streak[..., None] * np.array([16, 21, 25], dtype="f")
        corner = np.hypot(edge, z)
        spall = (
            sat((0.094 + 0.038 * coarse + 0.022 * fine - corner) * 51)
            + sat((0.017 + 0.017 * coarse + 0.008 * fine - edge) * 50)
            + sat((0.028 + 0.012 * fleck + 0.009 * fine - z) * 51)
        )
        spall += sat((0.015 + 0.011 * coarse + 0.010 * fine - (0.80 - z)) * 50)
        porosity = sat(0.37 * coarse + 0.5 * heel + 0.4 * side + 0.26 * head)
        if not end:
            # Form rebate, with powder caught on its bottom lip.
            dx = abs(x) - 0.635
            h = z - 0.545 + 0.0011 * fine
            d = np.maximum(dx, abs(h) - 0.023)
            rgb += (
                -20 * sat(-d * 481)
                - 53 * np.exp(-abs(d) * 270)
                + 32 * np.exp(-abs(d - 0.006) * 308) * sat(-h * 55)
            )[..., None]
            rgb -= np.exp(-abs(h - 0.016) * 167)[..., None] * sat(-dx * 310)[..., None] * 20
            # Scoured mouth, broken edges and a pale trickle beneath the recess.
            hole = np.maximum(abs(x) - 0.087, abs(z - 0.246) - 0.063)
            spall += sat((0.006 + 0.010 * fleck + 0.006 * fine - hole) * 64)
            rgb += (
                -24 * np.exp(-abs(hole) * 79)
                + 18 * np.exp(-abs(hole - 0.015) * 142) * sat((0.236 - z) * 18)
            )[..., None]
            rgb += (
                sat((0.09 - abs(x) + 0.02 * drip) * 55)[..., None]
                * sat((0.2 - z) * 78)[..., None]
                * sat((z - 0.08) * 9)[..., None]
                * 21
            )
    spall = sat(spall)
    rgb = mix(rgb, paint([91, 80, 68], g * 1.6 + fleck * 15), spall * 0.72)
    rgb = aggregate(rgb, spall, porosity)
    if not roof:
        # Protect the chalky ledge from the dark exposed aggregate on the
        # pocket arch. Let the fresh mortar show between fractured edges.
        if not end:
            lip = sat((0.201 - z) * 55) * sat((z - 0.156) * 78) * sat((0.102 - abs(x)) * 116)
            rgb = mix(rgb, paint([198, 177, 154], g + fine * 12), lip * 0.91)
        rgb -= (np.exp(-np.maximum(z, 0) * 51) * 37 + np.exp(-np.maximum(edge, 0) * 38) * 19)[..., None]
        rgb += dict(left=-7, right=5, front=-3, back=8)[kind]
    rgb += (noise(W, H) * 6 + grain * 5)[..., None]
    return image(rgb)


def main():
    wall = Image.new("RGB", (1920, 1600))
    top = Image.new("RGB", (640, 1600))
    for i in range(5):
        y = (4 - i) * 320
        for pos, k in zip((0, 640, 1280, 1600), ("front", "back", "left", "right")):
            wall.paste(cast(i, k), (pos, y))
        top.paste(cast(i, "bearing"), (0, y))
    write("Concrete", wall)
    write("Crown", top)
    grid(256, 128)
    grit = fbm(22, 11) * 10 + noise(W, H) * 13
    write(
        "Well",
        image(
            paint([52, 46, 40], grit * 0.27)
            + np.exp(-V * 4.7)[..., None] * paint([121, 117, 109], grit)
        ),
    )


main()
