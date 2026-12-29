"""Independent grain fields, worn crosscuts and joinery for a snow-country hut."""

from pathlib import Path
import os, math
import numpy as np
from PIL import Image

D = Path(os.environ["TMPDIR"]) / "logcabin_mif"
D.mkdir(exist_ok=True)
g = np.random.default_rng(20071)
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
    pitch = u(12, 26)
    phase = (rho * pitch + 0.28 * np.sin(rho * 11) + 0.6 * noise(4)) % 1
    cut = u(-2, 2)
    ripples = np.sin((a * np.sin(cut) + b * np.cos(cut)) * 186 + noise(8))
    lines = (
        1
        - 0.265 * bell((phase - 0.15) / 0.10)
        + 0.061 * bell((phase - 0.34) / 0.18)
        + 0.045 * ripples
    )
    lines += 0.085 * noise(N) + 0.037 * noise(103) + 0.035 * noise(10) + 0.063 * noise(4)
    heart = mix(
        tint((117, 86, 60), lines),
        tint((149, 121, 93), lines),
        (0.37 + rho * 0.43 + 0.21 * noise(4)),
    )
    hue = g.uniform(0.81, 1.095)
    ray = np.zeros_like(x)
    for j in range(g.integers(3, 9)):
        t = u(-math.pi, math.pi)
        forward = a * np.cos(t) + b * np.sin(t)
        cross = b * np.cos(t) - a * np.sin(t) + 0.007 * noise(9) + 0.003 * noise(78)
        foot = u(-0.02, 0.11) if j < 3 else u(0.25, 0.71)
        length = u(0.45, 1.16) if j < 3 else 1.04
        width = u(0.009, 0.020) * np.clip((forward - foot) * 7, 0.1, 1)
        ray = np.maximum(
            ray,
            bell(cross / width)
            * np.clip((forward - foot) * 95, 0, 1)
            * np.clip((length - forward) * 29, 0, 1),
        )
    heart *= (
        hue
        * (1 - 0.68 * ray - 0.37 * bell(rho / 0.028) - 0.15 * bell((r - 0.853) / 0.046))[..., None]
    )
    umber = tint((45, 32, 24), 1 + 0.29 * noise(N) + 0.21 * noise(45) + 0.17 * noise(11))
    umber += bell((r - 0.962) / 0.012)[..., None] * 31
    return mix(heart, umber, ((r - 0.941) * 172))


grid(96)
atlas = np.empty((N * 6, N * 6, 3), "f")
for i in range(36):
    j, k = divmod(i, 6)
    atlas[j * N : (j + 1) * N, k * N : (k + 1) * N, :] = crosscut()
save("Rounds", atlas)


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
    grey = 0.38 + 0.17 * noise(6, 16) + 0.12 * noise(21, 57) + 0.112 * noise(53, 157)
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


grid(1152, 576)
save("Pine", timber((84, 61, 45), (81, 72, 68), 1365, 43))
grid(640, 480)
save("Joinery", timber((111, 76, 54), (115, 98, 86), 910, 19))
grid(400, 320)
board = timber((150, 107, 76), (147, 116, 95), 509, 6, 6)
board *= np.clip(0.52 + 4 * np.minimum.reduce([x, 1 - x, y, 1 - y]), 0.52, 1)[..., None]
save("Door", board)
grid(384, 672)
gable = timber((88, 66, 56), (72, 64, 64), 1328, 32, 21)
gable *= np.clip(0.40 + (1.0 - x - abs(2 * y - 1)) * 1.65, 0.37, 1)[..., None]
save("Boards", gable)
grid(352)
snow = 1 + 0.019 * noise(7) + 0.038 * noise(33) + 0.047 * noise(127) + 0.028 * noise(289)
snow -= 0.085 * np.maximum(0, noise(16) + 0.46 * noise(53) + 0.36 * noise(138) - 1.22)
save("Snow", tint((241, 251, 255), snow))
grid(512, 160)
# A course of damp fieldstone with hand-packed joints below a darker cap.
stones = tint(
    (68, 63, 59), 1 + 0.24 * noise(227, 137) + 0.143 * noise(75, 32) + 0.11 * noise(31, 9)
)
row = y * 3.0 + 0.052 * noise(12, 3) + 0.026 * noise(121, 25)
px = (x * 6.4 + np.floor(row) * 0.54 + 0.042 * noise(44, 18)) % 1
py = row % 1
seam = np.minimum.reduce([px, 1 - px, py * 0.58, (1 - py) * 0.58])
stones *= np.clip(0.22 + seam * 14, 0.32, 1)[..., None]
stones += np.clip((0.127 - py) * 8, 0, 1)[..., None] * 29
save("Stone", stones)
grid(192)
iron = tint((41, 40, 43), 1 + 0.081 * noise(7) + 0.15 * noise(171))
iron = mix(
    iron, tint((115, 74, 44), 1 + 0.18 * noise(91)), (noise(18) + 0.73 * noise(117) - 1.84) * 0.54
)
# A small burnished section of the forged metal atlas for exposed fasteners.
iron[:24, :24] = tint((123, 124, 122), 1 + 0.095 * noise(164))[:24, :24]
save("Iron", iron)
# Icy bands on the lower half supply thin highlights on the tapered drips.
grid(128)
save("Rime", tint((130, 154, 179), 0.76 + 0.95 * bell((x - 0.36) / 0.117) + 0.1 * noise(64, 7)))
grid(288)
# Refracted winter mountains and individually branched fir crowns in the panes.
mount = 0.31 + 0.23 * np.sin(7 * x + 0.3) + 0.063 * noise(11, 1) + 0.016 * noise(40, 1)
sky = mix(
    tint((86, 96, 110), 1 + 0.033 * noise(7)),
    tint((68, 75, 84), 1 + 0.089 * noise(28)),
    (y - mount) * 76,
)
for i in range(18):
    a = u(-0.2, 1.05)
    root = u(-0.04, 0.73)
    span = u(0.128, 0.34)
    dy = y - root
    side = np.abs(x - a)
    crown = np.maximum(
        0.0045 - side,
        dy * span * (0.48 + 0.23 * np.sin(115 * y + i) + 0.19 * noise(21, 97) + 0.16 * noise(152))
        - side,
    )
    sky = mix(sky, tint((61, 61, 68), 1 + 0.13 * noise(57)), np.minimum(crown * 221, dy * 139))
sky += np.maximum(0, noise(12, 7) + noise(19, 2) * 0.52)[..., None] * 8
sky *= np.clip(0.66 + 3.71 * np.minimum.reduce((x, 1 - x, y, 1 - y)), 0.54, 1)[..., None]
save("Glass", sky)
