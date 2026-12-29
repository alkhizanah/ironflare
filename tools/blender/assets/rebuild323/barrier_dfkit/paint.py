from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/barrier_dfkit_045")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(8595)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 0.99999 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=91, subsampling=0
    )


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


# Surface coordinates are metres. The narrow strip at the right holds the end moulding.
def sdf(u, v, hx, hz, r):
    a, b = np.abs(u) - hx + r, np.abs(v) - hz + r
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r


def shell(red):
    canvas(1024, 704)
    end = x > 0.61
    u = np.where(end, (x - 0.805) / 0.59, (x - 0.304) / 0.59)
    z = (y - 0.02) / 0.90
    base = (174, 46, 30) if red else (217, 203, 189)
    speck = noise(W, H)
    fleck = noise(390, 275)
    grain = noise(110, 81)
    a = tone(base, 1 + 0.01 * noise(11, 8) + 0.011 * noise(44, 40) + 0.013 * speck)
    a += np.maximum(0, z - 0.54)[:, :, None] * 14
    # Pale rubbed plastic and randomly broken gouges in the skin
    scar = np.zeros_like(x)
    for _ in range(100):
        i, j = rng.uniform([0, 0], [1, 1])
        length = rng.uniform(0.003, 0.026)
        dx = x - i
        dy = y - j - dx * rng.uniform(-1.25, 1.25)
        scar += exp(dx / length) * (exp((dy - 0.0014) / 0.001) * 0.48 - exp(dy / 0.0015))
    a += ((42 * scar) * (1 + 0.35 * speck))[:, :, None]
    a = mix(a, (81, 68, 55), np.clip(speck * 0.37 + fleck * 0.51 + grain * 0.24 - 1.38, 0, 0.64))
    t = np.where(end, abs(u), abs(u) - 0.459)
    a += (-10 * exp(t / 0.002) + 9 * exp((t - 0.004) / 0.002))[:, :, None]
    w = (0.122 - z + 0.030 * noise(23, 7) + 0.017 * grain + 0.017 * fleck + 0.008 * speck) * 46
    w = np.maximum(w, (fleck + grain * 0.83 + speck * 0.64 - 1.53 - 4 * z) * 1.9)
    mud = tone((80, 62, 49), 1 + 0.13 * grain + 0.16 * fleck + 0.14 * speck + 0.09 * noise(42))
    a = mix(a, mud, np.clip((0.35 - z) * 0.48, 0, 0.22) + np.clip(w, 0, 1))
    a *= 1 - 0.17 * exp(z / 0.025)[:, :, None]

    # Sunk sides have a bright bottom return, occluded upper wall and a dirt line.
    def bevel(d, dz, k):
        nonlocal a
        a *= (
            1
            + (
                (
                    -0.26 * exp((d + 0.004) / 0.009)
                    - 0.14 * exp((d + 0.011) / 0.017)
                    - 0.16 * np.tanh(dz / 0.022) * exp((d + 0.023) / 0.015)
                    + 0.22 * exp((d - 0.007) / 0.006)
                )
                * k
            )[:, :, None]
        )

    # Locking sockets and blackened handle returns
    for height in (0.417, 0.77):
        d = sdf(u, z - height, 0.097, 0.092, 0.024)
        if not red:
            a *= 1 - ((end & (d < 0)) * (0.20 + 0.17 * (z - height) / 0.1))[:, :, None]
            bevel(d, z - height, end)
    for height, dx, wid, dep, r in (
        (0.14, 0.234, 0.132, 0.081, 0.026),
        (0.504, 0.216, 0.177, 0.061, 0.042),
    ):
        d = sdf(abs(u) - dx, z - height, wid, dep, r)
        if height < 0.25:
            dirt = tone((39, 37, 35), 1 + 0.12 * noise(62) + 0.09 * speck + 0.28 * (height - z) / dep)
            a = mix(a, dirt, (~end) * np.clip((-d - 0.005) * 200, 0, 1))
        else:
            a *= (
                1 - ((~end & (d < 0)) * ((0.226 if red else 0.406) + 0.09 * (z - height) / dep))[:, :, None]
            )
        bevel(d, z - height, ~end)
    d = sdf(u, z - 0.749, 0.397, 0.117, 0.032)
    bevel(d, z - 0.749, ~end)
    glass = sdf(u, z - 0.749, 0.367, 0.090, 0.016)
    dots = np.cos(u * 520) * np.cos(z * 605)
    target = (174, 168, 164) if red else (148, 15, 23)
    foil = tone(target, 1 + 0.054 * dots + 0.026 * speck - 0.14 * exp((glass + 0.002) / 0.004))
    a = mix(a, foil, (~end) * np.clip(-glass * 480, 0, 1))
    d = np.hypot(abs(u) - 0.402, z - 0.936) - 0.023
    a = mix(a, (44, 33, 26), ~end * np.clip(-d * 250, 0, 1))
    bevel(d, z - 0.936, ~end)
    a += ((~end) * exp((abs(u) - 0.399) / 0.006) * exp((z - 0.941) / 0.004) * 123)[:, :, None]
    # Rub along the parting line, soil adhering around the lower joint.
    edge = exp((abs(u) - 0.477) / 0.024) * (~end)
    a *= 1 - (0.22 * edge + 0.135 * exp((z - 0.40) / 0.009) + 0.09 * exp((z - 0.235) / 0.008))[:, :, None]
    a += ((~end) * exp((z - 1.006) / 0.008) * 12)[:, :, None]
    if not red:
        a = mix(a, (106, 76, 51), (d < -0.002) * 0.06 + np.clip((0.56 - z), 0, 0.1) * 0.29)
    photo("Traffic" if red else "Chalk", a)


shell(True)
shell(False)
canvas(192, 128)
g = noise(192, 128)
a = tone((34, 31, 28), 1 + 0.07 * g + 0.17 * np.sin(x * 100))
a = mix(
    a,
    tone((186, 95, 1), 1 + 0.05 * g + 0.15 * np.cos(123 * x) * np.sin(y * 156) + 0.14 * np.cos(y * 49)),
    y > 0.48,
)
a = mix(
    a,
    tone((82, 77, 69), 1 + 0.09 * g + 0.74 * np.sin(y * 35) - 0.40 * exp((abs(x - 0.5) - 0.35) / 0.042)),
    y < 0.22,
)
photo("Fittings", a)
