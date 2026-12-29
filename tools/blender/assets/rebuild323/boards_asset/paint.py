"""Original albedos for #006. Both sides of each deck share one sheet.
Coordinates use a bottom-left origin to match the UVs in build.py.
"""

import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

out = Path(os.environ["TMPDIR"]) / "if-boards006-asset"
out.mkdir(exist_ok=True)
r = np.random.default_rng(606)


def domain(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    x = (x + 0.5) / w
    y = 1 - (y + 0.5) / h


def noise(u, v=None):
    v = v or u
    src = r.standard_normal((v, u)).astype("f")
    return np.asarray(Image.fromarray(src).resize((W, H), Image.Resampling.BICUBIC))


def save(k, c):
    Image.fromarray(np.clip(c, 0, 255).astype("uint8")).save(out / (k + ".jpg"), quality=96, subsampling=0)


def color(rgb, n):
    return np.asarray(rgb, dtype="f") + n[..., None]


def sat(v):
    return np.clip(v, 0, 1)


def mix(a, b, m):
    return a + (b - a) * sat(m)[..., None]


def deck(name, rgb):
    domain(320, 1536)
    sheets = []
    for front in (True, False):
        # Edge abrasion, cuts through the lacquer, and granular snow caught near the ends.
        grit = noise(W, H)
        wax = noise(125, 24)
        chips = noise(41, 200) + noise(98, 486) * 0.69 + grit * 0.38
        layer = noise(9, 48) * 0.58 + noise(22, 114) * 0.43
        rim = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y) * 4.8)
        scratch = Image.new("L", (W, H))
        p = ImageDraw.Draw(scratch)
        for i in range(500):
            a, b = r.uniform(0, W), r.uniform(0, H)
            p.line(
                (a, b, a + r.normal(0, 6), b + r.normal(0, 30)),
                fill=int(r.uniform(12, 101)),
                width=int(r.choice([1, 1, 1, 2])),
            )
        rgb0 = color(rgb, layer * 7 + wax * 5 + grit * 8 + noise(3, 15) * 4)
        if front:
            stripe = (abs(x - 0.5) < 0.348) & (abs(y - 0.485 - (x - 0.5) * 0.16) < 0.032)
            rgb0 = mix(rgb0, color([235, 231, 216], chips * 7), stripe * sat((2.7 - chips) * 3))
            for h in (0.265, 0.666):
                rgb0 *= 1 - 0.46 * np.exp(-(((x - 0.5) / 0.423) ** 4 + ((y - h) / 0.047) ** 4))[..., None]
        else:
            rgb0 *= 0.9
        abrasion = sat((0.026 - rim + 0.016 * chips + 0.007 * layer) * 120) + sat(
            (chips + layer * 0.55 - 3.21) * 3
        )
        c = mix(rgb0, color([184, 125, 65], wax * 15 + chips * 10), abrasion)
        c = mix(c, color([234, 188, 111], grit * 15), sat((0.012 - rim) * 300))
        c = mix(c, color([57, 54, 47], grit * 6), sat((0.006 - rim) * 300))
        c += np.array(scratch)[..., None] * 0.83
        ice = sat(
            noise(14, 70)
            + noise(27, 112) * 0.65
            + chips * 0.71
            + grit * 0.5
            - 3.25
            + 1.75 * sat((abs(y - 0.5) - 0.35) * 9)
        )
        sheets.append(mix(c, color([240, 247, 252], grit * 8), ice * 1.82))
    save(name, np.concatenate(sheets, axis=1))


def rack():
    domain(1024, 160)
    grit = noise(W, H)
    oxide = noise(113, 16) + noise(241, 43) * 0.78 + grit * 0.55
    edge = np.minimum(y, 1 - y)
    age = noise(26, 5) + noise(42, 8) * 0.62
    c = color([62, 61, 61], age * 7 + grit * 11 + noise(241, 26) * 8)
    c = mix(
        c,
        color([143, 88, 48], grit * 15),
        sat((oxide + age * 0.46 + sat((0.15 - edge) * 6) * 2.1 - 2.37) * 1.75),
    )
    c = mix(c, color([184, 172, 150], oxide * 9), sat((0.038 - edge + 0.017 * oxide) * 48))
    c = mix(c, color([211, 219, 222], grit * 7), sat(oxide + age * 0.6 - 3.2) * 1.5)
    save("oxide", c)
    # Zinc edge bands and a split hardwood lamination.
    grain = noise(8, 78) + noise(205, 95) * 0.47
    c = color([187, 127, 64], grain * 14 + grit * 8)
    c = mix(c, color([53, 42, 32], age * 8), ((y > 0.41) & (y < 0.51)).astype("f"))
    c = mix(c, color([156, 166, 168], grit * 11), (edge < 0.16).astype("f"))
    save("laminate", c)
    domain(256, 256)
    grain = noise(47) + noise(256) * 0.76
    save("powder", color([226, 235, 244], noise(6) * 4 + grain * 5 + noise(22) * 3))
    save("alloy", color([158, 157, 150], noise(8) * 8 + grain * 14 + noise(4, 125) * 6))
    save("rubber", color([29, 28, 28], noise(6) * 4 + grain * 4 + sat(grain - 2.4) * 36))
    d = np.maximum(abs(x - 0.5), abs(y - 0.5))
    c = color([53, 50, 49], grain * 9 + noise(6) * 9)
    c = mix(c, color([118, 101, 87], grain * 13), sat((d - 0.39) * 22))
    c = mix(c, color([177, 177, 168], grain * 14), sat((0.157 - np.hypot(x - 0.5, y - 0.5)) * 60))
    c *= 1 - 0.69 * ((abs(x - y) < 0.033) & (abs(x - 0.5) < 0.082))[..., None]
    save("boss", c)


def binding():
    domain(512, 128)
    grain = noise(175, 46) + noise(W, H) * 0.85
    edge = np.minimum(y, 1 - y)
    leather = color([94, 57, 38], noise(32, 6) * 8 + grain * 10 + noise(7, 2) * 8)
    leather = mix(leather, color([48, 31, 24], grain * 4), sat((0.115 - edge) * 15))
    seam = (abs(edge - 0.124) < 0.021) & ((x * 42) % 1 < 0.57)
    leather = mix(leather, color([214, 166, 108], grain * 5), seam.astype("f"))
    save("hide", leather)
    # A central ratchet strip with serrations, a lever and a return spring.
    c = leather
    teeth = (x > 0.29) & (x < 0.775) & (edge > 0.296)
    c = mix(c, color([68, 67, 61], grain * 4), teeth.astype("f"))
    c = mix(c, color([211, 206, 189], grain * 10), (teeth & ((x * 50) % 1 < 0.46)).astype("f"))
    buckle = (x > 0.55) & (x < 0.68) & (edge > 0.186)
    c = mix(c, color([192, 191, 184], grain * 9), buckle.astype("f"))
    c = mix(c, color([45, 44, 45], grain * 6), ((x > 0.564) & (x < 0.669) & (edge > 0.245)).astype("f"))
    c = mix(c, color([162, 158, 147], grain * 10), ((x > 0.594) & (x < 0.644) & (edge > 0.354)).astype("f"))
    save("ratchet", c)
    domain(384, 384)
    grit = noise(W, H)
    c = color([36, 35, 34], noise(38) * 4 + grit * 6)
    d = np.maximum(abs(x - 0.5) * 1.62, abs(y - 0.5) * 1.7)
    c += sat((d - 0.62) * 8)[..., None] * 29
    for a, b in [(0.24, 0.24), (0.74, 0.24), (0.24, 0.76), (0.74, 0.76)]:
        dist = np.hypot(x - a, y - b)
        c = mix(c, color([12, 11, 11], grit * 4), sat((0.063 - dist) * 260))
        c = mix(c, color([139, 140, 135], grit * 11), sat((0.04 - dist) * 260))
        c = mix(c, color([29, 27, 25], grit * 4), sat((0.017 - dist) * 260))
    save("cuff", c)
    # The back of the open rack is studded at each welded crossing.
    domain(2048, 56)
    grit = noise(W, H)
    edge = np.minimum(y, 1 - y)
    c = color([55, 54, 53], grit * 13 + noise(238, 6) * 9 + noise(65, 2) * 6)
    c = mix(c, color([164, 149, 133], grit * 10), sat((0.085 - edge + grit * 0.015) * 25))
    for h in [0.575, 0.875, 1.175, 1.475, 1.775]:
        dx = (x * 1.610 + 0.499 - h) / 0.033
        dy = y - 0.5
        d = np.hypot(dx, dy)
        c = mix(c, color([32, 28, 26], grit * 5), sat((0.52 - d) * 23))
        c = mix(c, color([159, 152, 143], grit * 8 + dx * 115), sat((0.345 - d) * 30))
        c = mix(c, color([56, 54, 48], grit * 5), sat((0.13 - d) * 47))
    save("spine", c)
    domain(256, 320)
    grit = noise(W, H)
    rim = np.maximum(np.abs(x - 0.5) * 1.9, np.abs(y - 0.55) * 2.02)
    c = color([35, 33, 32], noise(28) * 3 + grit * 6 + sat((rim - 0.78) * 11) * 13)
    for i in [-1, 1]:
        u = x - 0.5 - i * (0.166 + 0.15 * (y - 0.63))
        d = np.hypot(u * 1.1, np.maximum(0, abs(y - 0.62) - 0.103))
        c = mix(c, color([96, 91, 89], grit * 7), sat((0.103 - d) * 72))
        c = mix(c, color([11, 14, 15], grit * 4), sat((0.083 - d) * 98))
    c = mix(c, color([163, 156, 153], grit * 7), sat((0.982 - rim) * 123) * sat((rim - 0.942) * 98))
    save("shield", c)


if __name__ == "__main__":
    deck("glacier", [50, 155, 181])
    deck("vermilion", [200, 59, 38])
    deck("cobalt", [35, 95, 153])
    rack()
    binding()
