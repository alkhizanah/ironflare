"""Generate 36 individual crosscuts, bark scales, rough fir, frosty roof and forged straps."""

from pathlib import Path
import os, math
import numpy as np
from PIL import Image

D = Path(os.environ["TMPDIR"]) / "cordwood_mif"
D.mkdir(exist_ok=True)
g = np.random.default_rng(1274)
u = g.uniform


def grid(n):
    global N, x, y
    N = n
    y, x = (np.mgrid[:n, :n].astype("f") + 0.5) / n


def noise(w, h=None):
    a = g.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((N, N), Image.Resampling.BICUBIC))


def save(key, arr):
    im = Image.fromarray(np.clip(arr, 0, 255).astype("B"))
    if key in ("Fir", "Bark"):
        im = im.resize((512, 512), Image.Resampling.LANCZOS)
    if key == "Rounds":
        im = im.resize((864, 864), Image.Resampling.LANCZOS)
    im.save(D / (key + ".jpg"), quality=90, subsampling=2, optimize=True)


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
        dz = (y - b) / u(0.009, 0.028)
        d = dx**2 + dz**2
        r += 0.016 * dx * np.exp(-d * 0.24)
        cavities += np.exp(-d * 0.38) * (0.37 + 0.19 * np.sin(d * 3.1))
    wave = r * 920 + 0.4 * noise(45, 6) + noise(27, 8)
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
        - 0.62 * cracks
    )
    wood = mix(
        tint((83, 60, 44), z),
        tint((87, 84, 77), z),
        0.248 + 0.18 * noise(19, 5) + 0.14 * noise(98, 32),
    )
    # Narrow sapwood strip reserved for the freshly installed cross-braces.
    # Match the grain in the whole timber with exposed worn patches and checks.
    wood = mix(wood, tint((121, 86, 60), z), x < 0.113)
    state = g.bit_generator.state
    wear = 0.75 * noise(121, 43) + 0.69 * noise(250, 150) + 0.55 * noise(N) + 0.34 * noise(52, 5)
    wood = mix(wood, tint((189, 162, 125), 1 + 0.18 * noise(N)), (wear - 1.27) * 0.81)
    grain_split = np.clip((noise(151, 17) + 0.31 * noise(113, 84) - 1.46) * 1.6, 0, 1)
    wood *= 1 - 0.57 * grain_split[..., None]
    # A few grains of snow retained above the weathered ledges.
    powder = (noise(67, 80) + 0.7 * noise(322) + 0.69 * noise(512) - 2.32) * 0.53
    wood = mix(wood, tint((201, 206, 219), 1 + 0.13 * noise(N)), powder)
    g.bit_generator.state = state
    return wood


def bark():
    # Joined, longitudinal bark scales based on warped cell boundaries.
    xx = 33 * x + 0.145 * noise(9, 6) + 0.066 * noise(30, 16) + 0.051 * noise(122, 98)
    yy = 7 * y + 0.038 * noise(12, 13) + 0.027 * noise(86)
    cells = g.uniform(size=(33, 17, 3)).astype("f")
    d1 = d2 = np.full(x.shape, 999, dtype="f")
    tone = 0
    for k in (-1, 0, 1):
        for j in (-1, 0, 1):
            a = np.floor(xx) + k
            b = np.floor(yy) + j
            cx, cy, t = cells[a.astype("i") % 33, b.astype("i") % 17].transpose(2, 0, 1)
            d = (xx - a - cx) ** 2 + (yy - b - cy) ** 2
            tone = np.where(d < d1, t, tone)
            d2 = np.minimum(d2, np.maximum(d1, d))
            d1 = np.minimum(d1, d)
    boundary = d2 - d1
    sharp = 1 - 0.76 * np.exp(-boundary * 12) + 0.21 * bell((boundary - 0.132) / 0.035)
    relief = (
        0.20 * noise(N) + 0.108 * noise(307, 110) + 0.09 * noise(117, 83) + 0.098 * noise(37, 9)
    )
    z = (0.83 + 0.36 * tone) * sharp + relief
    return mix(
        tint((112, 83, 61), z),
        tint((121, 117, 110), z),
        0.46 + 0.25 * noise(12, 6) + 0.15 * noise(93, 32),
    )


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
        tint((126, 83, 57), lines),
        tint((160, 128, 99), lines),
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
        width = u(0.004, 0.014) * np.clip((forward - foot) * 7, 0.1, 1)
        ray = np.maximum(
            ray,
            bell(cross / width)
            * np.clip((forward - foot) * 95, 0, 1)
            * np.clip((length - forward) * 29, 0, 1),
        )
    heart *= (
        hue
        * (1 - 0.68 * ray - 0.37 * bell(rho / 0.028) - 0.15 * bell((r - 0.685) / 0.046))[..., None]
    )
    umber = tint((45, 32, 24), 1 + 0.29 * noise(N) + 0.21 * noise(45) + 0.17 * noise(11))
    umber += bell((r - 0.733) / 0.012)[..., None] * 31
    return mix(heart, umber, ((r - 0.711) * 172))


grid(192)
atlas = np.empty((N * 6, N * 6, 3), "f")
for i in range(36):
    j, k = divmod(i, 6)
    atlas[j * N : (j + 1) * N, k * N : (k + 1) * N, :] = crosscut()
save("Rounds", atlas)
grid(640)
w = timber()
save("Fir", w)
b = bark()
# Darken only the freshly fractured arris. Leave the middle of the bark chalky.
charring = 0.65 + 0.35 * np.minimum(1, np.minimum(y, 1 - y) * 10.0)
# Long narrow cracks and icy ridges follow the bark down the log.
state = g.bit_generator.state
fissure = noise(154, 15) + .36 * noise(226, 38) + .22 * noise(448)
b *= (1 - .40 * np.clip(fissure - .74, 0, 1))[..., None]
b = mix(b, tint((177, 164, 150), 1 + .22 * noise(N)),
        .53 * (noise(130, 62) + .66 * noise(261) + .32 * noise(N) - 1.31))
g.bit_generator.state = state
save("Bark", b * charring[..., None])
grid(256)
snow = 1 + 0.021 * noise(7) + 0.013 * noise(32) + 0.027 * noise(96) + 0.021 * noise(N)
save("Rime", tint((243, 253, 255), snow))
crust = noise(12) + 0.6 * noise(51) + 0.6 * noise(N)
old = mix(
    tint((72, 69, 69), 1 + 0.12 * noise(5, 3) + 0.23 * noise(192, 44) + 0.23 * noise(N)),
    tint((133, 81, 47), 1 + 0.15 * noise(N)),
    (crust - 1.32) * 0.65,
)
pits = noise(165, 28) + .36 * noise(256, 66)
old = mix(old, tint((27, 25, 23), 1 + noise(N)*.24), (pits - .98)*.89)
old = mix(old, tint((175, 137, 104), 1 + noise(N)*.25), (-pits - 1.45)*.71)
# Narrow polished bands at the edges. Both bolt heads remain visible even on Low.
edge = np.minimum(y, 1 - y)
old += (47 * bell((edge - 0.023) / 0.016) - 31 * bell((edge - 0.063) / 0.018))[..., None]
for u0, base in [(0.091, [147, 148, 144]), (0.909, [102, 83, 66])]:
    a, b = (x - u0) / 0.037, (y - 0.5) / 0.258
    rr = np.hypot(a, b)
    old = mix(old, tint((33, 29, 27), 1 + 0.07 * noise(N)), (1.16 - rr) * 23)
    old = mix(old, tint(base, 1 - 0.31 * b + 0.08 * noise(N)), (1 - rr) * 21)
    old = mix(old, tint(np.float32(base) * 0.55, 1 + 0.25 * b), (rr < 0.86) * (rr > 0.72) * 1.0)
    old = mix(old, tint(base, 1 - 0.44 * b + 0.08 * noise(N)), (rr < 0.69) * 1.0)
save("Tie", old)
