"""Independent grain fields, worn crosscuts and joinery for trough."""

import math
import os
from pathlib import Path

import numpy as np
from PIL import Image

D = Path(os.environ["TMPDIR"]) / "trough_mif"
D.mkdir(exist_ok=True)
g = np.random.default_rng(20111)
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


def crosscut():
    # Dendritic checks cross the year rings from an off-axis pith. Individual logs
    # have their own sapwood, staining, age, moisture, saw direction and edge chips.
    dx = 2 * x - 1
    dy = 2 * y - 1
    a, b = dx - u(-0.18, 0.18), dy - u(-0.14, 0.14)
    theta = np.arctan2(b, a)
    rho = (
        np.hypot(a, b) * (1 + u(0.012, 0.039) * np.sin(3 * theta + u(-3, 3)))
        + 0.009 * noise(6)
        + 0.004 * noise(44)
    )
    r = np.hypot(dx, dy) + 0.012 * noise(43) + 0.012 * noise(14) + 0.006 * noise(N)
    pitch = u(32, 39)
    phase = (rho * pitch + 0.28 * np.sin(rho * 11) + 0.6 * noise(4)) % 1
    cut = u(-2, 2)
    ripples = np.sin((a * np.sin(cut) + b * np.cos(cut)) * 186 + noise(8))
    lines = (
        1
        - 0.39 * bell((phase - 0.15) / 0.10)
        + 0.061 * bell((phase - 0.34) / 0.18)
        + 0.045 * ripples
    )
    lines += 0.132 * noise(N) + 0.037 * noise(103) + 0.035 * noise(10) + 0.063 * noise(4)
    heart = mix(
        tint((117, 86, 60), lines),
        tint((149, 121, 93), lines),
        (0.37 + rho * 0.43 + 0.21 * noise(4)),
    )
    hue = g.uniform(0.81, 1.095)
    ray = np.zeros_like(x)
    for j in range(g.integers(19, 24)):
        t = u(-math.pi, math.pi)
        forward = a * np.cos(t) + b * np.sin(t)
        cross = b * np.cos(t) - a * np.sin(t) + 0.007 * noise(9) + 0.003 * noise(78)
        foot = u(-0.02, 0.11) if j < 3 else u(0.25, 0.71)
        length = u(0.45, 1.16) if j < 3 else 1.04
        width = u(0.0034, 0.0093) * np.clip((forward - foot) * 7, 0.1, 1)
        ray = np.maximum(
            ray,
            bell(cross / width)
            * np.clip((forward - foot) * 95, 0, 1)
            * np.clip((length - forward) * 29, 0, 1),
        )
    heart *= (
        hue
        * (1 - 0.87 * ray - 0.37 * bell(rho / 0.028) - 0.15 * bell((r - 0.853) / 0.046))[..., None]
    )
    umber = tint((45, 32, 24), 1 + 0.29 * noise(N) + 0.21 * noise(45) + 0.17 * noise(11))
    umber += bell((r - 0.962) / 0.012)[..., None] * 31
    return mix(heart, umber, ((r - 0.941) * 172))


def timber(base, greys, width, num, planks=0):
    # X follows the trunk, Y is the developed cross section. Fibres bend around
    # the off-center heart of each knot. Coarse adze scars leave the light wood.
    fibre = y + 0.006 * noise(8, 11) + 0.0019 * noise(27, 57) + 0.0007 * noise(51, 237)
    knots = 0
    for k in range(num):
        a, b = u(0, 1, 2)
        i = (x - a) / u(0.004, 0.014)
        j = (y - b) / u(0.008, 0.025)
        d = i * i + j * j
        fibre += j * 0.026 * np.exp(-d * 0.41)
        knots += np.exp(-d * 0.73) * (0.49 + 0.28 * np.cos(d * 6.1))
    z = (
        1
        + 0.127 * np.sin(width * fibre + 0.7 * noise(8, 45))
        + 0.093 * noise(33, 197)
        + 0.129 * noise(66, 234)
    )
    z += (
        0.08 * noise(94, 40)
        + 0.096 * noise(448, 236)
        + 0.071 * noise(31, 56)
        + 0.092 * noise(7, 39)
    )
    z -= knots
    splits = noise(13, 213) + 0.44 * noise(78, 292) + 0.32 * noise(311)
    z -= 0.45 * np.maximum(0, splits - 1.09)
    z += 0.14 * np.maximum(0, -splits - 0.94)
    # Split heartwood and streaky, sun-bleached sapwood.
    grey = 0.38 + 0.17 * noise(6, 16) + 0.1 * noise(21, 57) + 0.112 * noise(53, 157)
    wood = mix(tint(base, z), tint(greys, z), grey)
    marks = noise(23, 47) + 0.6 * noise(68, 77) + 0.47 * noise(97, 170) + 0.21 * noise(331)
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
save("Snow", tint((241, 251, 255), snow))
grid(576)
save("Grain", crosscut() * [0.62, 0.59, 0.58])
grid(1152, 736)
trunk = timber((132, 79, 42), (110, 84, 64), 1315, 17)
# A dark tide mark develops on the lower part of the peeled trunk.
wet = np.clip((abs(y - 0.5) - 0.14 + 0.021 * noise(9, 24) + 0.008 * noise(81, 103)) * 5.5, 0, 1)
dry = trunk * (0.52 + 0.48 * wet[..., None])
for a, b in ((0.318, 0.115), (0.692, 0.87)):
    dx = (x - a) * 24
    dy = (y - b) * 21
    r = np.hypot(dx, dy) + noise(89, 74) * 0.027
    dry *= (
        1
        + (
            -0.42 * bell(r / 0.61)
            + 0.31 * bell((r - 0.57) / 0.067)
            - 0.29 * bell((r - 0.76) / 0.04)
            + 0.17 * bell((r - 0.92) / 0.074)
        )[..., None]
    )
for y0 in [0.043, 0.158, 0.185, 0.298, 0.746, 0.827, 0.937]:
    dy = y - y0 + 0.003 * noise(13, 2)
    dry *= 1 - (0.72 * bell(dy / 0.0023) * np.clip(1.3 + noise(7, 3), 0.16, 1))[..., None]
save("Log", dry * [0.811, 0.914, 1.115])
grid(640, 416)
adze = timber((68, 44, 31), (66, 53, 41), 1100, 6)
adze *= np.minimum(0.94, 0.49 + np.abs(y - 0.5) * 1.3)[..., None]
save("Adzed", adze * [1.59, 1.74, 1.87])
grid(768, 352)
save("Wood", timber((110, 67, 35), (110, 81, 54), 545, 6))
grid(640, 384)
sleepers = timber((54, 37, 26), (64, 53, 45), 831, 21)
for off in (0.128, 0.307, 0.445, 0.555, 0.765, 0.859):
    sleepers *= (1 - 0.7 * bell((y - off + 0.003 * noise(13, 3)) / 0.003))[..., None]
for off in (0.206, 0.32, 0.65, 0.802):
    sleepers *= (
        1
        - (0.73 * bell((x - off + 0.006 * noise(4, 19)) / 0.0029) * np.clip(0.84 + noise(7), 0, 1))[
            ..., None
        ]
    )
save("Sleeper", sleepers * [1.12, 1.30, 1.49])
grid(192)
galv = tint([122, 128, 135], 1 + 0.12 * noise(13) + 0.16 * noise(83) + 0.14 * noise(162))
galv = mix(
    galv, tint([103, 70, 46], 1 + 0.18 * noise(53)), (noise(19) + 0.37 * noise(102) - 1.1) * 0.6
)
save("Steel", galv * 0.80)
save("Black", galv * 0.29)
save("Rivet", galv * 1.14)
grid(448, 144)
b = np.hypot((x - 0.069) * 4, y - 0.51)
pool = tint((31, 28, 24), 1 + 0.12 * noise(71, 17) + 0.087 * noise(13, 83))
pool += (np.sin(b * 92 + noise(6) * 0.37) * np.exp(-4 * b) * 42 + 5 * noise(16, 57))[..., None]
save("Water", pool)
