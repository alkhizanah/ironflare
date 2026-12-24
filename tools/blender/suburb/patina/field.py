import numpy as np

from core import distance, fbm, hash2, noise, sphere

DIRS = sphere(110)
MINERAL = {2, 4, 10, 26, 28, 48, 18}
WOOD = {8, 22, 24, 34, 46}
METAL = {6, 12, 30, 38}
CLOTH = {14}


def mix(a, b, k):
    return a + (np.asarray(b) - a) * k[..., None]


def coarse(p, n, mask, scene, reach, ground):
    h, w = mask.shape
    step = 2 if h * w > 2500 else 1
    ys = np.minimum(np.arange(0, h + step, step), h - 1)
    xs = np.minimum(np.arange(0, w + step, step), w - 1)
    gy, gx = np.meshgrid(ys, xs, indexing="ij")
    pick = p[gy, gx].reshape(-1, 3)
    vis = scene.visible(pick + n * 0.004, np.broadcast_to(n, pick.shape), DIRS, reach, ground).reshape(gy.shape)
    good = mask[gy, gx]
    num = np.where(good, vis, 0)
    den = good.astype(float)

    for _ in range(2):
        a, b = np.pad(num, 1), np.pad(den, 1)
        num2 = a[1:-1, 1:-1] * 4 + a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]
        den2 = b[1:-1, 1:-1] * 4 + b[:-2, 1:-1] + b[2:, 1:-1] + b[1:-1, :-2] + b[1:-1, 2:]
        num, den = num2 / 8, den2 / 8

    smooth = num / np.maximum(den, 1e-6)
    fy = np.arange(h) / step
    fx = np.arange(w) / step
    y0 = np.minimum(fy.astype(int), len(ys) - 2)
    x0 = np.minimum(fx.astype(int), len(xs) - 2)
    ty = np.clip(fy - y0, 0, 1)[:, None]
    tx = np.clip(fx - x0, 0, 1)[None]
    g = smooth

    return (g[y0][:, x0] * (1 - tx) + g[y0][:, x0 + 1] * tx) * (1 - ty) + (g[y0 + 1][:, x0] * (1 - tx) + g[y0 + 1][:, x0 + 1] * tx) * ty


def shade(r, mask, p, scene, layers, conf, cell):
    n = r.normal
    size = conf["size"]
    h, w = mask.shape
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    u = p @ r.t
    v = p @ r.b
    seed = 11 + int(abs(r.d) * 7) % 5 + (3 if n[0] > 0.5 else 0) + (1 if n[2] < -0.5 else 0)
    vis = coarse(p, n, mask, scene, conf["reach"], conf["ground"])
    edge = distance(mask) * cell
    base = np.broadcast_to(r.rgb, (h, w, 3)).copy()
    lum = base.mean(-1)
    broad = fbm(u / (1.3 * size), v / (1.3 * size), seed + 30) - 0.5
    fine = fbm(u / (0.17 * size), v / (0.17 * size), seed + 40) - 0.5
    upright = abs(n[1]) < 0.6
    height = y - conf["floor"]
    ragged = noise(u / (0.55 * size), u * 0 + 2.5, seed + 50)
    dirt = np.zeros((h, w))
    ledge = np.zeros((h, w))

    if upright:
        off = 0.022 * size
        o = p + n * off
        far = 0.055 * size + cell
        dist, hit = scene.cast(o.reshape(-1, 3), np.array([0, 1.0, 0]), far, 0.0)
        got = (hit >= 0).reshape(h, w)
        lay = np.where(hit >= 0, layers[np.maximum(hit, 0)], 0).reshape(h, w)
        ledge[got] = 1
        ledge[got & np.isin(lay, (30, 6, 12))] = 2
        splash = 0.20 + 0.45 * ragged ** 1.5
        dirt = np.exp(-(np.maximum(height, 0) / (splash * size)) ** 1.35) if conf["grounded"] else dirt

    kind = r.layer

    if kind in MINERAL:
        base = base * (1 + 0.10 * broad)[..., None]

        if upright:
            base = mix(base, base * [0.44, 0.42, 0.37] + [0.008, 0.012, 0.0], np.clip(dirt * conf["splash"], 0, 0.88))
        elif n[1] > 0.6:
            base = mix(base, base * [0.62, 0.61, 0.57], np.clip(conf["dust"] + 1.1 * broad + 0.5 * fine + 1.4 * conf["dust"] * np.exp(-edge / (0.12 * size)), 0, 0.8))

        base *= (1 - 0.12 * conf["edge"] * np.exp(-edge / (0.03 * size)))[..., None]
    elif kind in WOOD:
        board = hash2(v / conf["board"], v * 0 + seed, 70) - 0.5 if upright else hash2(u / conf["board"], u * 0 + seed, 70) - 0.5
        exposed = np.clip((vis - 0.35) * 1.5, 0, 1)
        grey = base.mean(-1, keepdims=True) * [1.08, 1.0, 0.92]
        base = mix(base, grey, np.clip(conf["fade"] * exposed + 0.5 * broad, 0, 0.9))
        base *= (1 + 0.26 * board + 0.16 * fine)[..., None]

        if upright:
            base = mix(base, base * [0.40, 0.39, 0.36], np.clip(dirt * conf["splash"], 0, 0.85))

        base *= (1 - 0.22 * conf["edge"] * np.exp(-edge / (0.012 * size)))[..., None]
    elif kind in METAL:
        base *= (1 + 0.12 * broad + 0.07 * fine)[..., None]
        rim = conf["edge"] * np.exp(-edge / (0.018 * size))
        bite = np.clip(rim * 1.5 + 1.6 * fine + 1.0 * broad - 0.75, 0, 1)

        if upright:
            bite = np.maximum(bite, np.clip(dirt * 1.3 - 0.65 + 1.4 * fine, 0, 1))
            base = mix(base, base * [0.50, 0.46, 0.41], np.clip(dirt * conf["splash"], 0, 0.8))
        elif n[1] > 0.6:
            base = mix(base, base * [0.70, 0.67, 0.61], np.clip(conf["dust"] * 0.85 + broad + 0.6 * fine, 0, 0.7))

        base = mix(base, np.array([0.36, 0.20, 0.115]) * (0.75 + 0.6 * (fine + 0.5))[..., None], np.clip(bite * conf["rust"], 0, 0.92))
    elif kind in CLOTH:
        base *= (1 + 0.14 * broad + 0.10 * fine)[..., None]
        base = mix(base, base * [0.62, 0.59, 0.55], np.clip(0.5 * dirt, 0, 0.6))

    dark = 1 - conf["ao"] * np.clip(1 - vis, 0, 1) ** 1.15
    base *= dark[..., None]

    return np.clip(base, 0.012, 0.99), ledge * mask, vis
