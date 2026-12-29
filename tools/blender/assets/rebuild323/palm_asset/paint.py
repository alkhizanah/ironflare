"""Authored 2K atlas. Continuous cicatrices on the trunk and six ages of feather."""

import os
from math import pi, sin
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw

TMP = Path(os.environ["TMPDIR"]) / "if-palm043-asset"


def trunk():
    rng = np.random.default_rng(4300)
    rand = Random(43)

    def noise(x, y):
        data = rng.standard_normal((y, x), dtype=np.float32)
        return np.asarray(Image.fromarray(data).resize((512, 2048), Image.Resampling.BICUBIC))

    y, x = np.mgrid[:2048, :512].astype("f")
    t = y / 2048
    a = (x - 7) / 498 * pi * 2
    band = (
        y
        + np.cos(2 * a - 7 * t) * 3
        + np.sin(5 * a + 9 * t) * 1.43
        + np.sin(a + 23 * t) * 7
        + noise(17, 57) * 1.7
        + noise(165, 335) * 0.63
    )
    stops = [-25]
    while stops[-1] < 2096:
        stops.append(stops[-1] + rand.uniform(0.77, 1.21) * (19 + 25 * stops[-1] / 2048))
    dist = np.interp(band, stops, range(len(stops)))
    cut = dist % 1
    rough = noise(108, 291)
    pepper = noise(512, 2048)
    fade = noise(34, 62)
    vertical = noise(241, 34)
    fissure = Image.new("L", (512, 2048))
    draw = ImageDraw.Draw(fissure)
    for _ in range(1500):
        xx, yy = rand.randrange(512), rand.randrange(2048)
        h = rand.uniform(4, 57)
        draw.line(
            [(xx, yy), (xx + rand.choice((-1, 0, 1)), yy + h * 0.45), (xx + rand.randint(-2, 2), yy + h)],
            rand.randrange(12, 73),
            rand.choice((1, 1, 1, 2)),
        )
    aged = np.exp(-(((cut - 0.125) / 0.113) ** 2)) * (62 + rough * 10)
    lip = np.exp(-(((cut - 0.35) / 0.062) ** 2)) * 19
    gaps = np.clip(1.01 + noise(18, 155) * 0.45, 0.22, 1.19)
    darkroot = np.clip((t - 0.916) / 0.079, 0, 1)
    collar = np.clip((0.123 - t) / 0.055, 0, 1)
    val = (
        119
        + np.sin(2 * pi * (cut - 0.25)) * 9
        + (lip - aged) * gaps
        + rough * 13
        + fade * 12
        + pepper * 19
        + vertical * 8
        - np.asarray(fissure)
    )
    val -= darkroot * (32 + np.sin(11 * a + t * 30) * 16) + collar * (31 + vertical * 18)
    patina = np.clip(noise(14, 33) * 0.83, 0, 1) * 13
    out = np.stack(
        (val + 2 + patina, val - 13 + patina * 0.34 - collar * 6, val - 29 - patina * 0.31 - collar * 9),
        axis=2,
    )
    return Image.fromarray(np.uint8(np.clip(out, 10, 245))).convert("RGBA")


def feather(slot):
    rng = Random(1093 + slot)
    # Midrib runs bottom to top. The oldest have more wind tears, shorter
    # outer blades, and larger intervals of light near the distal end.
    col = np.array(
        [(84, 86, 29), (83, 90, 30), (78, 91, 37), (82, 94, 34), (92, 109, 21), (114, 132, 22)][slot], float
    )
    aa = 3
    image = Image.new("RGBA", (512 * aa, 1024 * aa))
    draw = ImageDraw.Draw(image)

    def poly(points, color):
        draw.polygon(
            [(round(x * aa), round(y * aa)) for x, y in points],
            tuple(np.uint8(np.clip(color, 4, 252))) + (255,),
        )

    for s in (-1, 1):
        count = rng.randint(39, 47)
        for j in range(count - 1, -1, -1):
            t = (j + 0.33 + rng.uniform(-0.27, 0.27)) / count
            base = 938 - 857 * t
            if rng.random() < (0.04 if slot < 3 else 0.019):
                continue
            delt = rng.random()
            length = 224 * (0.49 + 0.54 * sin(pi * t) ** 0.56) * rng.uniform(0.82, 1.1) * (1 - 0.36 * t**6)
            if rng.random() < 0.072:
                length *= rng.uniform(0.4, 0.82)
            sweep = min(base - 10, (84 + 73 * t + 32 * slot / 5 + rng.uniform(-42, 42)) * length / 173)
            curl = sweep * rng.uniform(0.15, 0.76) + rng.uniform(-15, 31)
            width = rng.uniform(18, 30) * (1 - 0.42 * t**4) * (0.95 if slot == 0 else 1)
            tone = col * rng.uniform(0.69, 1.27) * (0.72 + 0.43 * t)
            if (slot < 2 and delt < 0.13) or (slot < 4 and delt < 0.047):
                tone = np.array([152, 119, 49.0]) * rng.uniform(0.75, 1.39)
            center = []
            plus = []
            minus = []
            for k in range(13):
                f = k / 12
                x = 256 + s * length * f
                y = base - sweep * f - sin(pi * f) * curl * 0.46
                w = width * (0.25 + 0.8 * sin(pi * f) ** 0.42) * (1 - f**3)
                center.append((x, y))
                plus.append((x, y - 0.55 * w))
                minus.append((x, y + 0.51 * w))
            poly(plus + minus[::-1], tone * 0.88)
            poly(plus + center[::-1], tone * 1.13)
            poly(
                center + [(x, y + 1.8 * (1 - k / 12)) for k, (x, y) in reversed(list(enumerate(center)))],
                tone * 1.53,
            )
            if slot < 3 and rng.random() < 0.24:
                poly(plus[-4:] + minus[-4:][::-1], tone * np.array([1.48, 1.05, 0.91]))
    for j in range(32):
        t = j / 32
        h = 1019 - 1010 * t
        w = 2.1 + 18 * (1 - t) ** 1.34
        v = 2.1 + 18 * (1 - t - 1 / 32) ** 1.34
        color = np.array([129, 85, 34]) * (1 - t) + np.array([205, 182, 63]) * t
        poly([(256 - w, h), (256 - v, h - 32), (256 + v, h - 32), (256 + w, h)], color * 0.87)
        poly(
            [(256 - w * 0.75, h), (256 - v * 0.75, h - 32), (256 + v * 0.16, h - 32), (256 + w * 0.16, h)],
            color * 1.19,
        )
    im = np.array(image.resize((512, 1024), Image.Resampling.LANCZOS))
    im[:6, :, 3] = im[1020:, :, 3] = im[:, :6, 3] = im[:, -6:, 3] = 0
    # Extrude unassociated color across narrow gutters for mip filtering.
    filled = im[:, :, 3] > 42
    for _ in range(5):
        for axis, step in [(0, 1), (0, -1), (1, 1), (1, -1)]:
            change = ~filled & np.roll(filled, step, axis)
            im[change, :3] = np.roll(im[:, :, :3], step, axis)[change]
            filled |= change
    im[~filled, :3] = col
    print("Leaf", slot, "mask coverage", round((im[:, :, 3] > 99).mean(), 3))
    return Image.fromarray(im)


if __name__ == "__main__":
    atlas = Image.new("RGBA", (2048, 2048))
    atlas.paste(trunk(), (0, 0))
    for i in range(6):
        atlas.paste(feather(i), (512 + (i % 3) * 512, (i // 3) * 1024))
    atlas.save(TMP / "Cocos.png", compress_level=4)
