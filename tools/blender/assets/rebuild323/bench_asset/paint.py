"""A larch cutting list, granite, cold steel and powder. All RGB art is procedural."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "bench_asset"
DEST.mkdir(exist_ok=True)
rng = np.random.default_rng(936)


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


def dot(x, y, r):
    r2 = np.hypot(x, y) / r
    value = 90 + 88 * np.sqrt(np.maximum(0, 1 - r2 * r2)) - 40 * x / r + 43 * y / r - 78 * (r2 > 0.88)
    return np.clip(value, 25, 229), np.clip((1 - r2) * 40, 0, 1)


def larch():
    grid(1792, 176)
    strips = []
    for row in range(8):
        length = 1.98 if row < 3 else 1.94
        breadth = 0.16 if row < 3 else 0.11
        X = (U - 0.5) * length
        Y = (V - 0.5) * breadth
        grit = noise(W, H)
        # Deform grain around knots. Two low frequency flows give split grain without identical bands.
        flow = V + 0.023 * noise(6, 5) + 0.009 * noise(16, 11) + 0.004 * noise(32, 12)
        stain = 0
        for i in range(7):
            x0, y0 = rng.uniform(0.013, 0.987), rng.uniform(0.06, 0.96)
            d = rng.uniform(0.5, 1.5)
            x = (U - x0) * 55 * d
            y = (V - y0) * 13 * d
            r = np.hypot(x, y)
            flow += y * 0.145 * np.exp(-((x * 0.62) ** 2 + y * y) * 0.92)
            stain += np.exp(-r * r * 1.66) * (-66 + 28 * np.sin(r * 20))
            stain -= 15 * np.exp(-np.hypot(0.48 * x, y * 3))
        grain = np.sin(143 * flow + 1.8 * noise(5, 6)) * 8 + np.sin(411 * flow + 2.2 * noise(7, 6)) * 6
        coarse = fbm(4, 5)
        fibers = fbm(17, 46, 3)
        value = grain + stain + 9.1 * coarse + 6.8 * fibers + 11 * grit + 4 * noise(100, 86)
        end = np.minimum(U, 1 - U)
        side = np.minimum(V, 1 - V)
        cracks = np.maximum(0, noise(20, 65) + noise(6, 36) * 0.59 - 1.58)
        value -= 40 * cracks + 13 * np.clip(fbm(10, 12, 3) - 0.77, 0, 1)
        value += 22 * np.exp(-side * 22) + 21 * np.exp(-end * 99)
        col = np.asarray([131, 91, 49]) + [2, 8, -4, 0, 7, -6, -17, 2][row]
        rgb = mix(
            paint(col, value),
            paint([160, 145, 128], value * 0.8),
            (0.34 * fbm(7, 12, 3) - 0.17 + np.exp(-side * 17) * 0.59 + np.exp(-end * 73) * 0.68),
        )
        # Spalted longitudinal splits and short edge checks break up reflected light.
        fissure = noise(8, 64) * 0.72 + noise(17, 42) * 0.39 + noise(39, 52) * 0.27
        rgb -= (62 * np.clip(fissure - 1.15, 0, 1))[..., None]
        if row < 6:
            # Bolt compression rings and damp tannin stains. These line up with both steel straps.
            dx = abs(X) - 0.76
            rad = np.hypot(dx, Y)
            rgb -= (26 * np.exp(-rad * 23) + 34 * np.exp(-(((rad - 0.017) / 0.004) ** 2)))[..., None]
            bolt, inside = dot(dx, Y, 0.0158)
            rgb = mix(rgb, paint([1, 2, 3], bolt), inside)
        if row < 3:
            # Snow over the joints, a few loose crumbs and compression streaks in the swept opening.
            y = Y + [-0.25, -0.07, 0.11][row]
            mass = np.maximum.reduce(
                [
                    1 - np.hypot((X + 0.723) / 0.245, (y + 0.069) / 0.231),
                    1 - np.hypot((X + 0.291) / 0.765, (y - 0.136) / 0.05),
                    1 - np.hypot((X - 0.69) / 0.148, (y + 0.216) / 0.062),
                ]
            )
            crumb = fbm(94, 18, 4) + grit * 0.53
            swept = np.exp(-(((X + 0.12) / 0.41) ** 2))
            ridge = 1.84 * np.exp(-side * 18) * (0.57 + 0.43 * np.sin(X * 18 + row * 5)) + 0.42 * swept
            wet = np.maximum(np.exp(-abs(mass) * 2.6), np.exp(-side * 16))
            rgb *= 1 - 0.31 * wet[..., None]
            depth = np.maximum(mass + crumb * 0.112, crumb * 0.32 + ridge - 1.76)
            rgb = mix(rgb, paint([218, 228, 238], grit * 4 + crumb * 2), depth * 10)
        if row == 5:
            dust = (V - 0.926) * 17 + fbm(38, 7, 3) * 0.213 + grit * 0.139
            rgb = mix(rgb, paint([221, 228, 238], grit * 4), dust * 3)
        im = image(rgb)
        brush = ImageDraw.Draw(im, "RGBA")
        for j in range(125):
            xx = int(rng.uniform(-15, W))
            yy = int(rng.uniform(3, H - 3))
            l = rng.uniform(8, 145)
            h = rng.uniform(-4, 4)
            brush.line(
                [(xx, yy), (xx + 0.63 * l, yy + h), (xx + l, yy + h * 0.67)],
                fill=(40, 23, 12, int(rng.uniform(32, 151))),
                width=int(rng.choice([1, 1, 2])),
            )
            if j % 5 == 0:
                brush.line([(xx, yy + 1), (xx + 0.44 * l, yy + 1 + h * 0.8)], fill=(240, 216, 172, 71))
        strips.append(im)
    atlas = Image.new("RGB", (W, H * len(strips)))
    for i, strip in enumerate(strips):
        atlas.paste(strip, (0, H * (len(strips) - 1 - i)))
    write("Larch", atlas)


def grain():
    grid(384, 384)
    f = fbm(4, 5, 4)
    g = noise(W, H)
    r = np.hypot(U - 0.26, V * 0.88 + 0.19) + f * 0.012
    t = (
        12 * np.sin(141 * r)
        + 10 * np.sin(r * 296)
        + 6 * f
        + g * 12
        + np.sin(np.arctan2(V + 0.19, U - 0.26) * 254) * 7
    )
    write("Crosscut", image(paint([146, 105, 63], t)))


def metal():
    grid(320, 768)
    dirt = fbm(7, 16)
    grit = noise(W, H)
    val = 4 * dirt + grit * 7 + fbm(18, 75, 3) * 6 + 19 * np.exp(-np.minimum(U, 1 - U) * 29)
    rgb = mix(
        paint([57, 56, 54], val),
        paint([111, 75, 48], val * 0.9),
        np.maximum(0, fbm(9, 31, 4) - 2) * 0.76,
    )
    # Left half is a drilled back strap with embedded bolt caps. Right is untreated steel and bright washers.
    X = (U * 2 - 0.5) * 0.084
    for z in [0.366, 0.635, 0.795, 0.955]:
        y = V * 0.66 + 0.337 - z
        r = np.hypot(X, y)
        rgb -= (48 * np.exp(-r * 50))[..., None]
        light, t = dot(X, y, 0.0165)
        rgb = mix(rgb, paint([0, 3, 4], light * 0.85), t)
    rgb = mix(rgb, paint([147, 149, 149], val * 0.61), (U > 0.78).astype("f"))
    write("Oxidized steel", image(rgb))


def stone():
    grid(640, 640)
    rock = fbm(5, 5)
    freckles = fbm(73, 75, 4)
    grit = noise(W, H)
    edge = fbm(10, 10, 4)
    tone = 6.0 * rock + 7 * freckles + grit * 8 + np.clip(edge - 1.65, 0, 1) * 15
    chip = mix(
        paint([75, 70, 61], tone),
        paint([114, 107, 94], tone * 0.7),
        (freckles * 0.76 + 0.28 * rock - 1.3),
    )
    write("Granite", image(chip))
    grid(384, 384)
    write("Powder", image(paint([220, 230, 244], fbm(6, 6) * 5.4 + noise(W, H) * 3.6)))


larch()
grain()
stone()
metal()
