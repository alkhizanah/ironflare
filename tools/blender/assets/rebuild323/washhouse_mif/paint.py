"""Independent grain fields, worn crosscuts and joinery for washhouse."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

D = Path(os.environ["TMPDIR"]) / "washhouse_mif"
D.mkdir(exist_ok=True)
g = np.random.default_rng(20112)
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
    im.save(D / (key + ".jpg"), quality=89, subsampling=2, optimize=True)


def tint(color, z):
    return np.float32(color) * z[..., None]


def mix(a, b, m):
    return a + (b - a) * np.clip(m, 0, 1)[..., None]


def bell(x):
    return np.exp(-x * x)


def timber(base, greys, width, num, planks=0):
    # X follows the trunk, Y is the developed cross section. Fibres bend around
    # the off-center heart of each knot. Coarse adze scars leave the light wood.
    fibre = y + 0.0028 * noise(8, 11) + 0.0019 * noise(27, 57) + 0.0007 * noise(51, 237)
    knots = 0
    for k in range(num):
        a, b = u(0, 1, 2)
        i = (x - a) / u(0.004, 0.014)
        j = (y - b) / u(0.004, 0.014)
        d = i * i + j * j
        fibre += j * 0.011 * np.exp(-d * 0.41)
        knots += np.exp(-d * 0.73) * (0.49 + 0.28 * np.cos(d * 6.1))
    z = (
        1
        + 0.127 * np.sin(width * fibre + 0.7 * noise(8, 45))
        + 0.062 * noise(9, 321)
        + 0.082 * noise(25, 292)
    )
    z += (
        0.043 * noise(144, 108)
        + 0.096 * noise(448, 236)
        + 0.036 * noise(11, 145)
        + 0.067 * noise(4, 84)
    )
    z -= knots
    splits = noise(8, 513) + 0.44 * noise(78, 292) + 0.32 * noise(311)
    z -= 0.31 * np.maximum(0, splits - 1.09)
    z += 0.14 * np.maximum(0, -splits - 0.94)
    # Split heartwood and streaky, sun-bleached sapwood.
    grey = 0.38 + 0.17 * noise(6, 16) + 0.12 * noise(21, 57) + 0.112 * noise(53, 157)
    wood = mix(tint(base, z), tint(greys, z), grey)
    marks = noise(12, 86) + 0.6 * noise(68, 77) + 0.47 * noise(97, 170) + 0.21 * noise(331)
    wood = mix(wood, tint(np.float32(base) * 1.40, z), (marks - 1.22) * 0.86)
    if planks:
        phase = (y * planks + 0.023 * noise(21, 63)) % 1
        seam = np.minimum(phase, 1 - phase)
        wood *= (
            (0.57 + 0.43 * np.clip((seam - 0.018) * 9, 0, 1))
            - 0.43 * bell(seam / 0.024)
            + 0.27 * bell((phase - 0.061) / 0.024)
        )[..., None]
    return wood


grid(352)
snow = 1 + 0.019 * noise(7) + 0.038 * noise(33) + 0.047 * noise(127) + 0.028 * noise(289)
snow -= 0.085 * np.maximum(0, noise(16) + 0.46 * noise(53) + 0.36 * noise(138) - 1.22)
save("Snow", tint((251, 254, 255), snow))


def faces(key, base, grey, boards, resolution, wet=True):
    grid(*resolution)
    wood = timber(base, grey, 107 * boards, boards * 4, boards)
    vary = g.uniform(0.85, 1.13, boards)
    plank = np.minimum(boards - 1, (y * boards).astype(int))
    wood *= vary[plank, ..., None]
    if wet:
        stain = np.clip(1.0 - x * 4.1 + 0.13 * noise(7, 24) + 0.08 * noise(47, 122), 0, 1)
        wood = mix(wood, wood * [0.64, 0.73, 0.85] + [7, 6, 7], stain)
        wood *= np.clip(0.55 + (1 - x) * 4.3, 0.55, 1)[..., None]
    save(key, wood)


faces("Board", (136, 99, 68), (121, 104, 88), 16, (816, 1008))
faces("Door", (123, 87, 60), (119, 94, 74), 20, (720, 1248))
faces("Siding", (78, 53, 36), (71, 54, 45), 15, (576, 672), False)
grid(768, 432)
save("Joinery", timber((107, 74, 53), (105, 84, 66), 754, 16))
save("Trim", timber((137, 111, 90), (149, 128, 106), 913, 11))
grid(192)
blot = noise(14) + noise(67) * 0.76 + noise(164) * 0.42
save(
    "Strap",
    mix(
        tint([53, 47, 45], 1 + blot * 0.12),
        tint([124, 76, 46], 1 + 0.16 * noise(92)),
        (blot - 1.13) * 0.7,
    ),
)
save("Latch", tint([177, 180, 188], 1 + 0.11 * blot))
save("Black", tint([21, 18, 16], 1 + blot * 0.15))
save("Lantern", tint([125, 157, 134], 1 + 0.092 * blot + 0.08 * noise(6)))
save("Zinc", tint([70, 75, 82], 1 + 0.075 * blot + 0.093 * noise(5, 66)))
grid(896, 144)
stone = tint(
    (94, 89, 84), 1 + 0.12 * noise(151, 31) + 0.21 * noise(744, 123) + 0.105 * noise(54, 15)
)
seams = np.minimum(abs(((x * 11 + noise(89, 11) * 0.022) % 0.999) - 0.5), 0.46)
stone *= np.clip(0.4 + 13 * seams, 0.4, 1)[..., None]
save("Sill", stone)
grid(1152, 576)
crust = tint(
    (221, 231, 242), 0.976 + 0.048 * noise(12, 6) + 0.053 * noise(162, 84) + 0.066 * noise(869, 512)
)
zinc = tint((66, 71, 79), 1 + 0.089 * noise(12, 45) + 0.09 * noise(268, 92))
deposit = noise(5, 5) + 0.48 * noise(27, 14) + 0.29 * noise(91, 43) + 0.14 * noise(504, 191)
coverage = np.clip(0.98 + (deposit - 0.3) * 0.53 + np.minimum(y, 1 - y) * 3.5, 0, 1)
save("Roof", mix(zinc, crust, coverage))
# Compacted snow and overlapping boot impressions along the shared tread.
grid(1600, 144)
wet = noise(17, 4) + 0.7 * noise(85, 13) + 0.56 * noise(249, 38)
compacted = tint(
    [205, 210, 221], 1 + 0.11 * noise(119, 17) + 0.087 * noise(843, 92) + 0.063 * noise(33, 4)
)
bare = tint([73, 61, 53], 1 + 0.36 * noise(651, 68) + 0.16 * noise(35, 7))
track = mix(compacted, bare, (wet + 0.85 * np.cos((x - 0.154) * np.pi * 8) - 0.31) * 1.09)
px = (x - 0.5) * 9.3
py = (y - 0.5) * 0.65
for i in range(39):
    dx = px - (-4.43 + i * 0.232 + u(-0.17, 0.17))
    dy = py - u(-0.216, 0.216)
    a = u(-0.49, 0.51) if i % 4 else u(0.98, 2.24)
    f = dx * np.cos(a) + dy * np.sin(a)
    s = dx * np.sin(a) - dy * np.cos(a)
    toe = np.hypot((f - 0.054) / 0.103, s / 0.062)
    heel = np.hypot((f + 0.088) / 0.05, s / 0.056)
    boot = np.clip((1 - np.minimum(toe, heel) + 0.052 * noise(889, 72)) * 11, 0, 1)
    sole = np.minimum((f + 0.5 * abs(s)) % 0.043, (-f - 0.5 * abs(s)) % 0.043)
    track *= 1 - boot[..., None] * (0.19 + np.clip((0.013 - sole) * 210, 0, 1) * 0.39)[..., None]
# Loose powder buries the edges of the compacted path. Let only the
# centre of each doorstep keep the dark tread impressions.
ridge = np.cos(2 * np.pi * px / 2.1)
feather = np.maximum((y - .52) * 4, (np.abs(px) - 4.03) * 2.4)
feather += .20 * noise(81, 13) + .12 * noise(277, 51) + .18 * ridge
track = mix(track, compacted, np.maximum(feather, .93 * ridge - .16))
save("Track", track)
