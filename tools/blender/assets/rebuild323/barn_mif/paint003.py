"""Original wood, cut rings, fractured granite, snow, glass and hardware for 003."""

import sys
from math import cos, sin
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "alpine_mif"))
import paint as alpine
from paint import photo, exp, tone, mix, noise, grain

D = alpine.D = Path("/home/siduck/ssd/tmp/barn_mif_003")
D.mkdir(exist_ok=True)
R = np.random.default_rng(311)
u = R.uniform


def grid(res):
    global x, y, n
    alpine.canvas(res)
    x, y, n = alpine.x, alpine.y, res


def logwood():
    grid(1024)
    g = grain()
    # Exposed core has irregular gray patches, long splits and distorted annual rings.
    g = mix(g, g * np.float32([0.75, 0.83, 0.94]), 0.55 + 0.35 * noise(18, 7))
    g *= np.clip(1 + 0.066 * noise(83, 9) + 0.058 * noise(7, 4) + 0.036 * noise(110, 34), 0.75, 1.23)[
        :, :, None
    ]
    for j in range(55):
        k = u(0.003, 0.995)
        a = u(0, 0.92)
        b = a + u(0.033, 0.41)
        z = np.maximum(0, np.sin(np.pi * np.clip((y - a) / (b - a), 0, 1)))
        path = x - k - 0.0016 * np.sin(y * 52 + j) - 0.00036 * np.sin(y * 224 + j)
        width = u(0.00062, 0.00195) * z
        dark = exp(path / (width + 0.00001)) * z
        light = exp((path - width * 1.7) / 0.001) * z
        g *= np.clip(1 - dark * 0.84 + light * 0.32, 0.15, 1.5)[:, :, None]
    gray = g.mean(axis=2)
    g = 0.61 * g + 0.39 * tone((1.09, 0.965, 0.853), gray)
    g *= np.float32([0.965, 0.95, 0.944])
    photo("Pine", g)
    photo("Shade", np.asarray(Image.fromarray(np.uint8(np.clip(g * 0.624, 0, 255))).resize((384, 512))))
    photo(
        "Joinery",
        np.asarray(
            Image.fromarray(np.uint8(np.clip(g * np.float32([1.116, 1.146, 1.146]), 0, 255))).resize(
                (512, 768)
            )
        ),
    )
    grid(512)
    rad = np.hypot(x - 0.47, y - 0.535) + 0.007 * noise(8) + 0.0025 * noise(37) + 0.001 * noise(86)
    col = (
        1
        + 0.11 * noise(64)
        + 0.066 * noise(19)
        + 0.092 * noise(n)
        + 0.075 * np.sin(rad * 316)
        + 0.044 * np.sin(rad * 156)
    )
    col -= 0.33 * np.maximum(rad - 0.385, 0) * 8 + 0.34 * exp((rad - 0.46) / 0.012)
    for t, L in [(2.217, 0.43), (0.49, 0.28), (-1.8, 0.37), (-0.623, 0.19), (2.79, 0.155)]:
        s = (x - 0.47) * cos(t) + (y - 0.535) * sin(t)
        d = (y - 0.535) * cos(t) - (x - 0.47) * sin(t) + 0.013 * noise(11) + 0.002 * noise(74)
        w = 0.0015 + np.clip((s - 0.46 + L) / L, 0, 1) * 0.014
        col *= 1 - 0.85 * exp(d / w) * np.clip((s + L - 0.46) * 35, 0, 1)
    photo("Growth", tone((126, 91, 64), col))


def stones():
    grid(768)
    # Distorted Voronoi cells with individually varied minerals and mortar recess.
    xx = x * 6.2 + noise(12, 17) * 0.13 + 0.056 * noise(39) + 0.014 * noise(153)
    yy = y * 9 + 0.128 * noise(14, 21) + 0.047 * noise(47) + 0.017 * noise(108)
    i = np.floor(xx).astype("i")
    j = np.floor(yy).astype("i")
    samples = R.uniform(0.07, 0.93, (18, 18, 3)).astype("f")
    first = second = np.full(x.shape, 100.0)
    hue = 0
    for a in [-1, 0, 1]:
        for b in [-1, 0, 1]:
            sx, sy, c = samples[(i + a) % 18, (j + b) % 18].transpose(2, 0, 1)
            r = (np.abs(xx - i - a - sx) ** 2.46 + np.abs(yy - j - b - sy) ** 2.46) ** 0.4065
            hue = np.where(r < first, c, hue)
            second = np.minimum(np.maximum(r, first), second)
            first = np.minimum(r, first)
    gap = second - first
    fine = 0.082 * noise(69) + 0.081 * noise(188) + 0.101 * noise(n) + 0.08 * noise(12)
    f = np.clip(
        1
        + 0.32 * (hue - 0.5)
        + fine
        - 0.61 * exp(gap / 0.054)
        - 0.19 * exp(gap / 0.18)
        + 0.19 * exp((gap - 0.097) / 0.051),
        0.26,
        1.45,
    )
    g = mix(tone((90, 95, 101), f), tone((144, 129, 111), f), 0.29 + hue * 0.56 + 0.12 * noise(18))
    g *= np.clip(1 + 0.082 * np.gradient(gap, axis=0) * 20, 0.61, 1.28)[:, :, None]
    photo("Fieldstone", g)
    photo("Granite", tone((120, 111, 101), 1 + fine + 0.095 * noise(6) + 0.06 * noise(331)))


def surface():
    grid(512)
    f = 1 + 0.021 * noise(9) + 0.018 * noise(24) + 0.018 * noise(62) + 0.024 * noise(n)
    photo("Snow", tone((217, 228, 243), f))
    # Irregular wind crust along the roof plane, with small eroded edges.
    ripple = noise(9, 5) + noise(36, 13) * 0.47 + noise(107, 42) * 0.21
    catch = 0.042 * noise(9, 2) + 0.018 * noise(37, 3) + 0.013 * noise(114, 26)
    bank = 0.024 + catch
    wind = 1 + 0.033 * ripple + 0.034 * noise(26, 46) + 0.046 * noise(n) + 0.025 * noise(154, 46)
    wind -= 0.154 * exp((y - 0.977 + bank) / 0.034) + 0.069 * exp((y - 0.045) / 0.042)
    photo("Crust", tone((211, 222, 239), wind))
    grid(384)
    f = 0.08 * noise(12) + 0.074 * noise(49) + 0.062 * noise(n)
    photo(
        "Oxide",
        mix(
            tone((52, 49, 49), 1 + f),
            tone((136, 87, 52), 1 + f),
            np.maximum(0, noise(35) + 0.34 * noise(n) - 1.25),
        ),
    )
    photo(
        "Ice", tone((162, 186, 209), 1 + 0.064 * noise(84, 3) + 0.024 * noise(n) + 0.16 * np.sin(22 * x))
    )
    g = mix(tone((54, 68, 84), 1 + 0.051 * noise(17)), (134, 155, 174), y * 0.52 + 0.11 * noise(8))
    im = Image.fromarray(np.uint8(g))
    p = ImageDraw.Draw(im)
    for i in range(13):
        xc = u(-40, n + 40)
        h = u(0.22, 0.91) * n
        dark = u(0.7, 1.17)
        c = tuple(round(a * dark) for a in [30, 38, 48])
        for j in range(28):
            t = j / 27
            z = n - h + h * t
            w = h * (0.015 + t * 0.22) * u(0.74, 1.17)
            p.polygon(
                [(xc, z - h * 0.087), (xc - w, z + h * 0.1), (xc, z + h * 0.068), (xc + w, z + h * 0.1)],
                c,
            )
    g = np.asarray(im) * np.float32(
        (
            1
            + 0.028 * noise(n)
            + 0.021 * noise(83, 23)
            - 0.43 * exp(np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) / 0.049)
        )[:, :, None]
    )
    photo("Glass", g)


if __name__ == "__main__":
    logwood()
    stones()
    surface()
