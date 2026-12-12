import numpy as np

KIT = "lab"
UV_SCALE = 64
PANES = {10}
PROPS = ["lab_big", "lab_mid", "lab_low", "lab_tall"]

SHELL = {
    "lab_big": (40, 20, 8.3, 13),
    "lab_mid": (32, 16, 8.3, 16),
    "lab_low": (24, 16, 4.3, 30),
    "lab_tall": (24, 16, 12.3, 19),
}

LOOKS = {
    "lab_big": ((0.84, 0.84, 0.8), (0.76, 0.77, 0.74), (0.12, 0.46, 0.48), (0.3, 0.62, 0.62)),
    "lab_mid": ((0.62, 0.36, 0.27), (0.56, 0.32, 0.24), (0.88, 0.86, 0.8), (0.84, 0.8, 0.72)),
    "lab_low": ((0.88, 0.82, 0.68), (0.82, 0.76, 0.62), (0.84, 0.44, 0.16), (0.92, 0.6, 0.3)),
    "lab_tall": ((0.66, 0.71, 0.78), (0.6, 0.65, 0.72), (0.9, 0.9, 0.86), (0.56, 0.78, 0.86)),
}

ACCENT = (0.86, 0.5, 0.16)
SOLAR = (0.15, 0.22, 0.31)
LIGHT = (0.98, 0.98, 0.95)

TILE = {13: 2.4, 5: 2.4, 16: 1.0, 30: 3.0, 3: 2.0, 15: 1.4, 19: 5.0}

NONE = 64


def fit(rgb, c):
    c = np.asarray(c, np.float32)
    s = float(np.clip(np.dot(rgb, c) / np.dot(c, c), 0.3, 1.1))

    return float(np.linalg.norm(rgb - c * s)) / max(float(np.linalg.norm(rgb)), 0.08)


def family(name, rgb):
    panel, panel_b, teal, teal_l = LOOKS[name]
    cands = {"panel": (panel, panel_b), "band": (teal, teal_l, ACCENT), "solar": (SOLAR,)}
    best = None
    err = 0.09

    for key, cols in cands.items():
        for c in cols:
            e = fit(rgb, c)

            if e < err:
                err = e
                best = key

    return best


def shell(name, normal, centre):
    w, d, top, _ = SHELL[name]
    x, y, z = centre
    ax = np.abs(normal)

    if y < 0.25 or y > top + 1.1:
        return False

    if ax[0] > 0.7 and abs(x) > w / 2 - 0.32:
        return normal[0] * x > 0

    if ax[2] > 0.7 and abs(z) > d / 2 - 0.32:
        return normal[2] * z > 0

    if ax[1] < 0.3 and (abs(x) > w / 2 - 0.32 or abs(z) > d / 2 - 0.32):
        return True

    return False


def classify(name, rgb, normal, centre):
    rgb = np.asarray(rgb, np.float32)
    lum = float(rgb @ np.array([0.3, 0.59, 0.11], np.float32))
    w, d, top, mat = SHELL[name]
    fam = family(name, rgb)

    if lum > 0.9 and fit(rgb, LIGHT) < 0.04:
        return NONE

    if fam == "solar":
        return 10

    sat = (rgb.max() - rgb.min()) / max(float(rgb.max()), 1e-4)

    if fam == "band" and (sat > 0.2 or shell(name, normal, centre)):
        return 15

    if shell(name, normal, centre) and (fam == "panel" or sat < 0.12):
        return mat

    x, y, z = centre

    if y < 0.25 and (abs(x) > w / 2 - 0.35 or abs(z) > d / 2 - 0.35):
        return 5

    if normal[1] > 0.7:
        return 5

    if normal[1] < -0.7:
        return 30

    if y > top + 0.05:
        return 15

    return 30


def recolour(name, rgb3, layer, normal):
    lum = rgb3 @ np.array([0.3, 0.59, 0.11], np.float32)
    grey = np.stack([lum * 1.035, lum, lum * 0.93], 1)
    k = {13: 0.22, 5: 0.25, 16: 0.15, 30: 0.12, 3: 0.12, 15: 0.14}.get(layer, 0.0)

    return (rgb3 + (grey - rgb3) * k) * (1.12 if layer != NONE else 1.0)
