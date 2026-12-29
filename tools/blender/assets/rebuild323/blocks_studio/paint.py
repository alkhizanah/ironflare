import numpy as np
from numpy import exp
from PIL import Image


def field(w, h, seed):
    rng = np.random.default_rng(seed)

    def noise(nx, ny=None):
        a = rng.standard_normal((ny or nx, nx)).astype("f")
        return np.asarray(Image.fromarray(a).resize((w, h), Image.Resampling.BICUBIC))

    v, u = np.mgrid[:h, :w].astype("f")
    return (u + 0.5) / w, (v + 0.5) / h, noise, rng


def mix(a, b, w):
    t = np.clip(w, 0, 1)[..., None]
    return a * (1 - t) + np.asarray(b, np.float32) * t


def bell(x, span):
    return exp(-((x / span) ** 2))


PANEL = "Formwork faces"
STONE = "Exposed stone and core"


def slab(w, h, seed, face):
    u, v, n, r = field(w, h, seed)
    x = (u - 0.5) * (1.60 if face else 0.86)
    z = (v - 0.5) * 0.84 + 0.395
    grit = n(w, h)
    sand = n(w // 3, h // 3)
    mid = n(w // 15, h // 15)
    pore = n(w // 2, h // 2)
    flow = n(w // 9, 6)
    tint = n(8, 5)
    grain = 0.045 * mid + 0.044 * sand + 0.069 * grit + 0.024 * tint + 0.021 * flow
    strength = 1 + grain
    # A cast skin with dark bugholes, pale lips and long traces from water
    # leaking down the plywood joints near the top of each mold.
    stains = np.clip(flow + 0.64 * n(w // 51, 4) - 0.53, 0, 1)
    strength -= stains * (0.057 + 0.137 * bell(z - 0.79, 0.274))
    strength -= 0.13 * bell(z, 0.11) + 0.059 * bell(z - 0.789, 0.057)
    strength -= 0.15 * bell(abs(x) - (0.78 if face else 0.41), 0.026)
    strength += 0.053 * bell(abs(x) - (0.753 if face else 0.39), 0.012)
    for _ in range(w // 4):
        i, j = r.integers(6, w - 6), r.integers(6, h - 6)
        p = np.s_[j - 6 : j + 7, i - 6 : i + 7]
        distance = np.hypot((u[p] * w - i) * r.uniform(0.7, 1.2), (v[p] * h - j))
        rad = r.uniform(0.51, 2.14)
        strength[p] -= np.clip((rad - distance + 0.48) * 1.61, 0, 1) * r.uniform(0.32, 0.99)
        strength[p] += 0.143 * bell(distance - rad - 0.57, 0.71)
    if face:
        # Hairline stain along the recessed horizontal batten.
        d = np.maximum(abs(x) - 0.638, abs(z - 0.568) - 0.022)
        turn = np.clip((z - 0.568) / 0.021, -1, 1)
        strength -= 0.115 * np.clip(-d * 550, 0, 1)
        strength -= 0.305 * bell(d + 0.003, 0.003) * (0.59 + 0.41 * turn)
        strength += 0.187 * bell(d - 0.004, 0.004) * (0.55 - 0.45 * turn)
        mouth = np.maximum(abs(x) - 0.099, abs(z - 0.262) - 0.071)
        strength -= 0.31 * bell(mouth, 0.014) + 0.42 * np.clip(-mouth * 49, 0, 1)
        strength += 0.12 * bell(mouth - 0.019, 0.008)
    concrete = strength[..., None] * (
        np.float32([135, 126, 117]) + r.uniform(-4, 4) + (6 if seed in (84512, 84513) else 0)
    )
    concrete = mix(concrete, [122, 92, 62], np.clip(0.17 * stains + 0.18 * n(12, 8) - 0.17, 0, 0.29))
    # Aggregate only shows at fractured high spots and eroded edges.
    zone = bell(z, 0.08) + bell(z - 0.79, 0.048) + bell(abs(x) - (0.78 if face else 0.41), 0.038)
    if face:
        zone += bell(mouth, 0.03)
    else:
        zone += 0.26 * bell(v - 0.8, 0.16)
    crust = np.clip((zone + 0.31 * mid + 0.24 * sand + 0.183 * tint - 0.854) * 1.94, 0, 1)
    chips = (0.79 + 0.21 * pore + 0.17 * mid + 0.19 * grit)[..., None] * [115, 95, 75]
    concrete = mix(concrete, chips, 0.91 * crust)
    for _ in range(w):
        i, j = r.integers(7, w - 7), r.integers(7, h - 7)
        if zone[j, i] + 0.33 * tint[j, i] < 0.57:
            continue
        p = np.s_[j - 6 : j + 6, i - 6 : i + 6]
        dx = u[p] * w - i
        dy = v[p] * h - j
        rad = r.uniform(1, 4.2)
        dist = np.hypot(dx * r.uniform(0.75, 1.31), dy) + 0.29 * sand[p]
        sil = np.clip(rad + 0.53 - dist, 0, 1)
        concrete[p] *= 1 - 0.35 * bell(dist - rad, 0.92)[..., None]
        pebble = r.choice([[186, 151, 101], [67, 61, 53], [154, 151, 142], [199, 188, 176], [111, 100, 83]])
        concrete[p] = mix(
            concrete[p], (1 + 0.29 * dy[..., None] / rad + 0.14 * grit[p][..., None]) * pebble, sil
        )
    concrete *= (1 - 0.115 * bell(z, 0.124) - 0.185 * bell(z, 0.025))[..., None]
    return concrete


def panels():
    return np.concatenate([slab(832, 432, 84509 + k, True) for k in range(5)])


def extras():
    raw = np.concatenate([slab(512, 512, 48699 + k, False) * (1.095, 0.918)[k] for k in range(2)], axis=1)
    u, v, n, _r = field(1024, 512, 65491)
    # Upper tile row includes aggregate for six crowns, a narrow cast ring
    # and a depth ramp from the chipped lip to the blind back of each core.
    top = slab(1024, 512, 32481, False)
    dirt = n(512, 256) * 0.132 + n(1024, 512) * 0.11 + n(19, 10) * 0.038
    col = (1 + dirt - 0.23 * bell(v - 0.05, 0.094))[..., None] * [162, 151, 139]
    fragments = n(145, 52)
    col = mix(col, [223, 200, 155], np.clip(fragments + 1.4 * dirt - 1.09, 0, 0.77))
    col = mix(col, [64, 57, 48], np.clip(-fragments - 1.01, 0, 0.84))
    top[v < 0.21] = col[v < 0.21]
    core = (1 + dirt)[..., None] * np.clip(1.2 - (u - 0.69) * 3.1, 0.37, 1.05)[..., None] * [80, 70, 62]
    top[(u > 0.69) & (v > 0.22)] = core[(u > 0.69) & (v > 0.22)]
    return np.concatenate((raw, top))


maps = {PANEL: (panels, 0.97, 0.113), STONE: (extras, 0.94, 0.126)}
