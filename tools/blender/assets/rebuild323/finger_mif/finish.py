"""Author wood grain, weathered whitewash and enamel, snow and galvanized iron."""

from pathlib import Path
import os
import numpy as np
from PIL import Image

D = Path(os.environ["TMPDIR"]) / "finger_mif"
D.mkdir(exist_ok=True)
g = np.random.default_rng(1507)
u = g.uniform


def grid(n, h=None):
    global N, x, y
    N = n
    h = h or n
    y, x = (np.mgrid[:h, :n].astype("f") + 0.5) / np.float32([h, n])[:, None, None]


def noise(w, h=None):
    a = g.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize(x.shape[::-1], Image.Resampling.BICUBIC))


def save(key, arr):
    im = Image.fromarray(np.clip(arr, 0, 255).astype("B"))
    im.save(D / (key + ".jpg"), quality=92, subsampling=1, optimize=True)


def tint(color, z):
    return np.float32(color) * z[..., None]


def mix(a, b, m):
    return a + (b - a) * np.clip(m, 0, 1)[..., None]


def bell(x):
    return np.exp(-x * x)


def timber():
    # Long split fibres, resin-filled knots, rain discoloration and dry cracks.
    r = x + 0.004 * noise(10, 3) + 0.0011 * noise(22, 9)
    cavities = 0
    for j in range(25):
        a, b = u(0, 1, 2)
        dx = (x - a) / u(0.006, 0.021)
        dz = (y - b) / u(0.006, 0.014)
        d = dx**2 + dz**2
        r += 0.016 * dx * np.exp(-d * 0.24)
        cavities += np.exp(-d * 0.38) * (0.37 + 0.19 * np.sin(d * 3.1))
    wave = r * 326 + 0.4 * noise(45, 6) + noise(27, 8)
    cracks = np.maximum(noise(164, 7) + 0.31 * noise(297, 53) + 0.26 * noise(N) - 1.02, 0)
    z = (
        1
        + 0.203 * np.sin(wave)
        + 0.082 * np.sin(wave * 2.24)
        + 0.074 * noise(192, 27)
        + 0.073 * noise(N)
        + 0.117 * noise(62, 7)
        + 0.056 * noise(16, 3)
        - cavities
        - 0.54 * cracks
    )
    wood = mix(
        tint((117, 85, 58), z),
        tint((99, 87, 75), z),
        0.248 + 0.18 * noise(19, 5) + 0.14 * noise(98, 32),
    )
    # Fine bleached ridges and deep seasoning checks follow the vertical grain.
    scars = noise(90, 11) + 0.39 * noise(225, 20) + 0.18 * noise(400, 92)
    wood = mix(wood, tint((49, 32, 21), 1 + 0.12 * noise(270)), (scars - 1.21) * 1.08)
    wood += np.maximum(0, -1.16 - scars)[..., None] * 41
    grey = noise(89, 71) + 0.55 * noise(246, 440) + 0.38 * noise(201, 1010)
    wood *= np.clip(1 + 0.128 * grey[..., None], 0.42, 1.62)
    # Reserve the bottom UV strip for the dark cap, including a narrow rebate.
    trim = (1 - 0.29 * (y > 0.893)) * (1 - 0.48 * bell((x - 0.283) / 0.009) * (y > 0.893))
    return wood * trim[..., None]


def blade(index):
    # Random, anisotropic chipped edge masks computed in local plank coordinates.
    # x and y are texture coordinates measured from the upper inside corner.
    h = 0.18 if index == 3 else 0.20
    L = [0.695, 0.695, 0.668, 0.655][index]
    a, b = x * L, y * h

    cut = 0.084
    dist = np.minimum.reduce([a, L - a, b, h - b, (b + L - a - cut) * 0.707])
    fibres = b + 0.0014 * noise(4, 12) + 0.0008 * noise(8, 58)
    striae = 0.09 * noise(13, 64) + 0.11 * noise(16, 160) + 0.106 * noise(100, 104)
    old = 1 + striae + 0.16 * np.sin(fibres * 1068) + 0.113 * noise(12, 8)
    larch = tint((112, 77, 46), old)
    texture = (
        0.65 * noise(9, 5) + 0.64 * noise(56, 29) + 0.66 * noise(171, 69) + 0.51 * noise(343, 104)
    )
    wear = 0.010 + 0.0105 * texture + 0.003 * noise(270, 133) + 0.003 * noise(8, 51)
    wear += 0.012 * np.exp(-b / 0.024) + 0.018 * np.exp((b - h) / 0.03) + 0.003 * np.sin(43 * a)
    # Small flakes of the original whitewash survive near the dark eaves.
    bare = np.maximum((wear - dist) * 370 + 0.5, (texture - 2.18) * 1.79)
    white = (
        1 + 0.036 * striae + 0.033 * noise(204, 128) + 0.022 * noise(23, 7) + 0.021 * noise(9, 87)
    )
    white -= 0.08 * np.exp(-a / 0.10) + 0.08 * np.exp(-dist.clip(0) / 0.024)
    white -= 0.071 * np.maximum(0, noise(8, 54) + 0.39 * noise(31, 92) - 1.12)
    # Narrow checks originate at the exposed end grain.
    for k in range(8):
        root = u(0.022, h - 0.021)
        line = fibres - root + 0.001 * noise(17, 3)
        white -= (
            0.37 * bell(line / u(0.0005, 0.0015)) * np.clip((a - L + u(0.024, 0.345)) * 26, 0, 1)
        )
    return mix(tint((215, 205, 193), white), larch, bare)


grid(384, 1024)
save("Larch", timber())
grid(432, 128)
save(
    "Whitewash",
    np.concatenate([np.concatenate([blade(i), blade(i)], axis=1) for i in range(4)], axis=0),
)
grid(384)
t = 1 + 0.022 * noise(10) + 0.025 * noise(28) + 0.035 * noise(155) + 0.023 * noise(N)
# Powder ridges cast short cool shadows into compressed snow.
clumps = noise(26) + 0.63 * noise(62) + 0.43 * noise(138)
crust = noise(39) + 0.62 * noise(81) + 0.48 * noise(157)
t += 0.025 + 0.105 * (clumps - np.roll(clumps, 4, axis=0))
t -= 0.093 * np.maximum(0, crust - np.roll(crust, 2, axis=1) - 0.66)
t -= 0.135 * np.maximum(0, clumps - 1.02)
t -= 0.106 * bell((np.maximum(abs(x - 0.5), abs(y - 0.5)) - 0.076) / 0.024)
save("Snow", tint((247, 253, 255), t) * np.float32((1, 1.006, 1.022)))
grid(256, 152)
scratches = noise(21, 14) + 0.54 * noise(98, 56) + 0.35 * noise(210, 111)
metal = tint((90, 137, 162), 1 + 0.06 * noise(6, 3) + 0.05 * noise(160, 90))
dist = np.minimum.reduce((x, 1 - x, y * 0.6, (1 - y) * 0.6))
metal += 42 * bell((dist - 0.014) / 0.009)[..., None]
metal -= 30 * bell((dist - 0.031) / 0.011)[..., None]
wear = np.maximum((scratches - 1.12) * 1.7, (0.009 + 0.008 * scratches - dist) * 72)
metal = mix(metal, tint((74, 49, 30), 1 + 0.185 * noise(120, 85)), wear)
save("Enamel", metal)
grid(288, 96)
scratches = noise(19, 12) + 0.72 * noise(90, 36) + 0.44 * noise(231, 87)
metal = tint((59, 56, 55), 1 + 0.08 * noise(8, 4) + 0.11 * noise(162, 84))
metal = mix(metal, tint((111, 67, 39), 1 + 0.25 * noise(243)), (scratches - 1.95) * 1.4)
metal += (34 * bell((y - 0.041) / 0.018) - 16 * bell((y - 0.976) / 0.031))[..., None]
# UV area of the galvanized locking bolt and the small iron screw at the shaft.
for px, rad, base in [(0.833, 0.015, (158, 158, 155)), (0.127, 0.007, (94, 85, 76))]:
    a = (x - px) * 0.218 / rad
    b = (y - 0.50) * 0.064 / rad
    r = np.hypot(a, b)
    metal = mix(metal, tint((23, 18, 16), 1 + 0.05 * noise(80)), (1.27 - r) * 12)
    metal = mix(metal, tint(base, 1 - 0.31 * b + 0.12 * noise(100)), (1.0 - r) * 17)
    metal = mix(metal, tint(np.float32(base) * 0.61, 1 + 0.22 * b), (r < 0.89) * (r > 0.73) * 1.0)
    metal = mix(metal, tint(base, 1 - 0.68 * b + 0.08 * noise(111)), (r < 0.71) * 1.0)
save("Iron", metal)
