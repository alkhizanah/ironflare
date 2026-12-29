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


SHELL = "Spun concrete"
BORE = "Cement lining"
EDGE = "Quartz lip"
WOOD = "Sawn oak"


def mineral(w, h, seed):
    u, v, n, r = field(w, h, seed)
    grain = n(w, h)
    sand = n(w // 3, h // 3)
    flow = n(w // 34, h // 34)
    mid = n(w // 11, h // 11)
    tone = 1 + 0.07 * grain + 0.055 * sand + 0.029 * flow + 0.03 * mid + 0.015 * n(8, 7)
    for k in range(w * h // 825):
        i, j = r.integers(4, w - 4), r.integers(4, h - 4)
        tile = np.s_[j - 4 : j + 4, i - 4 : i + 4]
        scale = r.uniform(0.46, 1.93)
        radius = np.hypot(u[tile] * w - i, (v[tile] * h - j) * r.uniform(0.65, 1.24))
        tone[tile] -= np.clip((scale - radius + 0.63) * 1.36, 0, 1) * r.uniform(0.22, 0.93)
        tone[tile] += 0.149 * bell(radius - scale - 0.56, 0.75)
    return u, v, n, r, tone


def shell():
    u, _v, n, _r, tone = mineral(1024, 1280, 4530)
    # Continuous casting seam, scuffed socket land and handling stains.
    tone *= (
        1 - 0.218 * bell(u - 0.451, 0.0033) - 0.182 * bell(u - 0.463, 0.0025) + 0.08 * bell(u - 0.457, 0.004)
    )
    tone *= (
        1 - 0.092 * bell(u - 0.854, 0.024) - 0.221 * bell(u - 0.958, 0.002) + 0.071 * bell(u - 0.955, 0.003)
    )
    tone *= 1 - 0.099 * bell(u - 0.04, 0.043) + 0.118 * bell(u - 0.015, 0.009)
    rust = np.clip(0.62 + 0.23 * n(9, 42) + 0.21 * n(78, 195), 0, 1)
    rust *= bell(u - 0.075, 0.044) + bell(u - 0.948, 0.022) + 0.29 * bell(u - 0.46, 0.069)
    colour = np.float32([153, 145, 136]) * tone[..., None]
    return mix(colour, tone[..., None] * [139, 102, 68], rust * 0.44)


def inside():
    u, _v, n, _r, tone = mineral(736, 768, 94133)
    depth = np.minimum(u, 1 - u) * 2.29
    mult = 0.845 + 0.155 * exp(-depth * 2.9) + 0.038 * n(22, 42)
    return (mult * tone)[..., None] * [175, 163, 151]


def annulus():
    u, v, n, _r, tone = mineral(896, 896, 12216)
    x = u - 0.5
    z = v - 0.5
    radius = np.hypot(x, z) / 0.86
    # Subtle aggregate rims and cast rebates, never a flat white ring.
    chips = n(215, 226)
    cast = n(85, 83)
    scale = (1 + 0.09 * chips + 0.068 * cast) * tone
    scale *= (
        1
        - 0.217 * bell(radius - 0.42, 0.009)
        + 0.086 * bell(radius - 0.438, 0.006)
        - 0.35 * bell(radius - 0.476, 0.006)
        + 0.15 * bell(radius - 0.49, 0.004)
    )
    colour = scale[..., None] * np.float32([168, 157, 144])
    colour = mix(colour, [96, 72, 46], np.clip(chips + 0.33 * cast - 1.64, 0, 1))
    colour = mix(colour, [215, 211, 201], np.clip(-chips + 0.23 * cast - 1.48, 0, 1))
    return colour


def wood():
    u, v, n, _r = field(1024, 384, 6432)
    grit = n(1024, 384)
    fine = n(132, 304)
    warp = n(7, 8)
    rings = np.sin(v * 311 + 0.54 * warp + np.sin(11 * u + 10 * v) + 0.31 * fine)
    tone = (
        1
        + 0.087 * fine
        + 0.149 * grit
        + 0.056 * n(12, 18)
        + 0.052 * n(316, 12)
        + 0.071 * rings
        + 0.051 * n(26, 172)
    )
    tone -= 0.32 * bell(v - 0.238 - 0.013 * warp, 0.004) + 0.249 * bell(v - 0.711 - 0.012 * warp, 0.005)
    for x, y in ((0.33, 0.19), (0.76, 0.61), (0.52, 0.41), (0.82, 0.22)):
        d = np.hypot((u - x) * 3, (v - y) * 0.95)
        tone -= 0.19 * bell(d - 0.058, 0.005) + 0.42 * bell(d, 0.038)
    section = np.hypot(0.83 * (u - 0.837), 0.32 * (v - 0.851))
    end = 1 + 0.11 * grit + 0.08 * np.sin(570 * section + 0.87 * warp) + 0.077 * fine
    end -= 0.39 * bell(u - 0.886 - 0.004 * warp, 0.003) + 0.335 * bell(v - 0.828 - 0.009 * warp, 0.006)
    # Square end grain and a narrow split along the grain on the sleeper.
    board = (v < 0.203) | ((v > 0.47) & (v < 0.57))
    tone *= (
        1
        - 0.27 * bell(v - 0.181, 0.006)
        - 0.29 * bell(v - 0.559, 0.006)
        - 0.22 * bell(v - 0.141 - 0.002 * warp, 0.0018)
    )
    colour = np.where(board[..., None], np.float32([181, 138, 99]), np.float32([156, 126, 86]))
    return np.where(v > 0.75, end, tone)[..., None] * colour


maps = {
    SHELL: (shell, 0.932, 0.12),
    BORE: (inside, 0.96, 0.115),
    EDGE: (annulus, 0.93, 0.129),
    WOOD: (wood, 0.84, 0.146),
}
