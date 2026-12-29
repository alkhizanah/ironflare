"""Alpine A-frame. Paint grain-aligned boards, glass and individual roof slopes.
All swatches are generated directly in sRGB. No photographs are sampled.
"""

from pathlib import Path
from os import environ
import numpy as np
from PIL import Image

out = Path(environ["TMPDIR"]) / "alpine_asset"
out.mkdir(exist_ok=True)
rng = np.random.default_rng(367)


def setup(n):
    global N, U, V
    N = n
    V, U = np.mgrid[:n, :n].astype("f") / n
    V = 1 - V


def noise(x, y=None):
    y = y or x
    grid = rng.standard_normal((y, x)).astype("f")
    padded = np.pad(grid, 2, mode="wrap")
    return np.asarray(
        Image.fromarray(padded).transform(
            (N, N), Image.Transform.AFFINE, (x / N, 0, 2, 0, y / N, 2), Image.Resampling.BICUBIC
        )
    )


def fbm(size=6, octaves=5, ratio=1):
    return sum(noise(int(size * ratio * 2**i), size * 2**i) * 0.68**i for i in range(octaves))


def paint(base, f):
    return np.array(base, dtype="f") + f[..., None]


def mix(a, b, f):
    t = np.clip(f, 0, 1)[..., None]
    return a * (1 - t) + b * t


def write(name, rgb):
    im = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))
    im.save(out / (name + ".jpg"), quality=95, subsampling=0)


def wood():
    setup(1024)
    for name, n, col in [
        ("oak", 0, [151, 110, 78]),
        ("fir", 12, [142, 106, 81]),
        ("deck", 8, [142, 102, 76]),
    ]:
        y = V + 0.0029 * noise(4, 24) + 0.0011 * noise(9, 31)
        knot = np.zeros_like(U)
        for _ in range(24):
            x0, y0 = rng.uniform(0.03, 0.97, 2)
            if n:
                y0 = (np.floor(y0 * n) + rng.uniform(0.2, 0.8)) / n
            x = (U - x0) * 22
            z = (V - y0) * 68
            r = (x * x + z * z) ** 0.5
            y += 0.022 * z * np.exp(-0.7 * r * r)
            knot += np.exp(-0.78 * r * r) * (-66 + 28 * np.sin(18 * r))
        grain = (
            np.sin(y * 1190 + noise(3, 31) * 3 + noise(6, 28)) * 10
            + noise(11, 348) * 12
            + noise(12, 107) * 10
        )
        f = grain * 0.85 + knot * 0.84 + noise(7, 54) * 8 + noise(3, 30) * 6 + fbm(4) * 5 + noise(N) * 8
        if n:
            v = (V + 0.00045 * noise(9, 19)) * n
            seam = np.minimum(v % 1, 1 - v % 1)
            f += rng.normal(0, 14, n)[np.floor(v).astype(int) % n]
            f += -96 * np.exp(-seam * 15) + 41 * np.exp(-(((v % 1 - 0.055) / 0.022) ** 2))
            for x in [0.063, 0.94]:
                r = np.hypot(U - x, ((v + 0.36) % 1 - 0.5) / n)
                f += np.where(r < 0.0037, -84, np.where(r < 0.006, 18, 0))
        f -= np.clip(noise(6, 250) - 1.5, 0, 1) * 48
        rgb = mix(paint(col, f), paint([172, 158, 141], f * 0.8), (noise(5, 26) - 0.32) * 0.24)
        write(name, rgb)
        if n == 12:
            write("door", rgb * 0.77)
        if name == "oak":
            write("heart", rgb * [0.68, 0.62, 0.58])
            write("char", rgb[::2, ::2] * 0.41)


def architecture():
    setup(384)
    low = fbm(5)
    grain = noise(N)
    metal = 4 * low + grain * 6 + 5 * noise(6, 128) + np.clip(noise(91) - 1.35, 0, 1) * 21
    for key, col in [
        ("iron", [72, 74, 77]),
        ("black", [41, 39, 38]),
        ("tin", [105, 107, 110]),
        ("brass", [178, 134, 81]),
    ]:
        write(key, paint(col, metal))
    write("snow", paint([224, 232, 243], low * 4 + 2 * noise(60) + grain * 3))
    setup(768)
    low = fbm(4)
    grain = noise(N)
    # Stratified dry fieldstone. The dark mortar seam is bevelled on its upper edge.
    chip = fbm(11, 6)
    stone = paint([107, 99, 92], 9 * low + 10 * chip + grain * 11)
    y = V * 9 + low * 0.051 + chip * 0.035
    x = U * 4 + np.floor(y) * 0.413 + chip * 0.025
    d = np.minimum(abs((x + 0.5) % 1 - 0.5) * 1.7, abs((y + 0.5) % 1 - 0.5))
    tone = rng.uniform(-22, 24, (9, 4))[np.floor(y).astype(int) % 9, np.floor(x).astype(int) % 4]
    write(
        "slate",
        stone + (tone - 53 * np.exp(-d * 13) + 32 * np.exp(-(((y % 1 - 0.88) / 0.05) ** 2)))[..., None],
    )
    # A continuous reflected alpine skyline across the mullions, with soft broken clouds.
    sky = paint([43, 56, 73], V * 23 - 18 + np.clip(fbm(5, 6) * 10 - 2, -11, 52) + grain * 2)
    for i in [0, 1]:
        skyline = (
            0.46
            - i * 0.17
            + 0.095 * np.cos(U * 13 + i * 4)
            + noise(20, 1) * 0.036
            + noise(80, 1) * 0.011
            + noise(205, 1) * 0.005
        )
        facet = fbm(10, 6, 2)
        snow = (V - skyline) * 7 + facet * 0.33 + 0.55
        mountains = paint([31 - 7 * i, 39 - 8 * i, 50 - 10 * i], facet * 3 + np.clip(snow, 0, 1) * 76)
        sky = mix(sky, mountains, (skyline - V) * 1000)
    write("glass", sky)
    folds = abs(U - 0.5)
    tie = 0.34 + 0.08 * V - 0.035 * np.cos(V * 5.8)
    fabric = paint(
        [211, 202, 193],
        np.sin((folds - tie) * 125) * 24
        + noise(130, 5) * 10
        + grain * 6
        + np.where(abs(V - 0.31) < 0.014, -52, 0),
    )
    write("drape", mix(sky, fabric, (folds - tie) * 800))


def slopes():
    setup(1280)
    for side in [1, 2]:
        # U runs along the eave. V increases upslope. The lee of each double fold traps loose powder.
        large = fbm(4)
        crush = fbm(14, 6)
        grit = noise(N)
        q = (U * 9) % 1
        shadow = np.exp(-q * 18) * -32 + np.exp(-(1 - q) * 34) * 21
        base = paint([69, 72, 78], shadow + noise(9, 4) * 4 + grit * 5 + noise(448, 7) * 4 + large * 3)
        seam = np.minimum(q, 1 - q)
        edge = np.minimum(U, 1 - U)
        banks = (
            np.exp(-seam * 11) * (0.68 + noise(13, 8) * 0.29 + V**4 * 0.47) + np.exp(-edge * 64) * 0.5
        )
        banks += np.exp(-seam * 3.8) * np.maximum(0, noise(15, 7) + 0.2) * 0.46 * V**3
        cover = V**24 * 0.97 + (1 - V) ** 25 * 0.92 + large * 0.047 + crush * 0.145 + banks - 0.795
        snow = paint([224, 231, 239], large * 4 + grit * 4 + crush * 2)
        metal = base - (np.exp(-abs(cover) * 10) * 15)[..., None]
        write("slope" + str(side), mix(metal, snow, (cover + grit * 0.19) * 12 + 0.43))
        if side == 1:
            seamDust = V**4 * 0.7 + np.exp(-U * 40) + fbm(5, 4) * 0.29 + grit * 0.19 - 0.67
            write(
                "fold",
                mix(paint([81, 84, 88], grit * 6 + large * 4), snow, seamDust * 10 + 0.21)[::2, ::4],
            )


if __name__ == "__main__":
    wood()
    architecture()
    slopes()
