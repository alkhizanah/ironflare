"""Granite, quartz and snow albedos for #009, all procedural. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-cairn009-asset"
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


def granite(name, color, seed):
    space(1536, 768)
    mic = noise(1420)
    rough = fbm(74, 4)
    iron = fbm(9, 6)
    cloud = fbm(4, 5)
    bed = fbm(16, 5)
    # Interlocking angular feldspar and darker biotite, at two scales.
    cleavage = noise(163) + noise(335) * 0.64 + mic * 0.24
    crystals = noise(242, 143) + noise(466, 213) * 0.76 + mic * 0.29
    value = cloud * 10 + bed * 10 + mic * 10 + rough * 8 + cleavage * 10 + crystals * 12
    a = rgb(color, value)
    stain = sat((iron + bed * 0.42 + rough * 0.17 - 0.36) * 0.75)
    a += stain[..., None] * [24, 7, -12]
    a += sat((-iron + 0.4 * bed - 0.32) * 0.94)[..., None] * [-11, -4, 5]
    mica = sat((-0.76 - crystals + 0.26 * bed + 0.19 * rough) * 4)
    a = mix(a, rgb([37, 34, 33], rough * 8 + mic * 12), mica * 0.84)
    quartz = sat((cleavage * 0.92 + 0.68 * rough + 0.33 * cloud - 1.72) * 3.4)
    a = mix(a, rgb([194, 188, 174], mic * 15 + crystals * 8), quartz * 0.69)
    # Oblique quartz stringers and fine splintered joints, broken by mineral clusters.
    warp = fbm(9, 6) * 0.046 + mic * 0.003
    v = np.sin(6.2832 * ((seed % 3 + 2) * x + 1 * y + warp))
    a += sat((0.142 - abs(v)) * 9)[..., None] * sat(iron + 0.14)[..., None] * [43, 41, 40]
    for i in range(3):
        w = fbm(14, 5) * 0.023 + mic * 0.002
        crack = (i + 1) * x + (i - 1) * y + w + rng.random()
        crack -= np.round(crack)
        mask = sat(fbm(5, 6) * 0.85 - 0.18)
        a *= 1 - 0.65 * (mask * sat((0.013 - abs(crack)) * 110))[..., None]
        a += (mask * sat((0.012 - abs(crack - 0.023)) * 105))[..., None] * 33
    # Muted lichen/patina in sheltered flecks, dark matrix below the lower arris.
    patina = fbm(28, 5) + rough * 0.34
    a = mix(a, rgb([136, 140, 91], rough * 17 + mic * 15), sat((patina - 2.67) * 3) * 0.89)
    a *= 1 - (0.31 * np.exp(-y * 8) + 0.08 * np.exp(-(1 - y) * 16))[..., None]
    save(name, a)


def snow():
    space(512, 512)
    fine = noise(500)
    crystal = fbm(36, 5)
    c = rgb([220, 226, 243], fbm(9, 4) * 7 + fine * 11 + crystal * 10)
    # Shadowed clusters and slushy snow along the skirt.
    c -= sat(-crystal - 1.12)[..., None] * [37, 31, 24]
    wet = rgb([82, 72, 67], crystal * 19 + fine * 10 + fbm(12, 5) * 14)
    fringe = sat((y + fbm(34, 5) * 0.068 + fine * 0.044 - 0.137) * 9)
    save("rime", mix(wet, c, fringe))
    save("powder", c)


if __name__ == "__main__":
    granite("feldspar", [93, 83, 76], 1)
    granite("biotite", [70, 63, 57], 2)
    granite("vein", [122, 113, 107], 3)
    snow()
