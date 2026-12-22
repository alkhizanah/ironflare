import numpy as np

from core import fbm, hash2, noise

LEAF = 1
ATLAS = 64
GLASS = {16, 18, 20}
METAL = {6, 12, 30, 38, 0}
WOOD = {8, 22, 24, 34, 46}
DIRT = np.array([0.27, 0.24, 0.20])
RUST = np.array([0.36, 0.19, 0.10])


def lerp(a, b, k):
    return a + (b - a) * np.clip(k, 0, 1)[:, None]


def planks(m):
    p, tri = m["p"], m["tri"]
    _, spot = np.unique(np.round(p / 0.001).astype(int), axis=0, return_inverse=True)
    spot = spot.ravel()
    group = np.arange(spot.max() + 1)
    corner = spot[tri]

    while True:
        least = group[corner].min(1)
        fresh = group.copy()

        for i in range(3):
            np.minimum.at(fresh, corner[:, i], least)

        if (fresh == group).all():
            break

        group = fresh

    own = group[spot]
    count = np.maximum(np.bincount(own, minlength=len(group)), 1)
    mid = np.stack([np.bincount(own, p[:, i], len(group)) / count for i in range(3)], 1)[own]

    return hash2(np.round(mid[:, 0] / 0.05) + 17 * np.round(mid[:, 2] / 0.05), np.round(mid[:, 1] / 0.05), 91) - 0.5


def unmoss(rgb):
    lum = rgb.mean(1, keepdims=True)
    green = np.clip((rgb[:, 1] - np.maximum(rgb[:, 0], rgb[:, 2])) / np.maximum(lum[:, 0], 0.02) * 3.2, 0, 1)

    return lerp(rgb, lum * np.array([0.98, 0.97, 0.78]), green * 0.95)


def tone(name, m, cfg):
    p, n, rgb, layer = m["p"], m["n"], m["rgb"].copy(), m["layer"]
    s = cfg["size"]
    u = p[:, 0] * 0.8 + p[:, 2] * 0.6
    w = p[:, 2] * 0.8 - p[:, 0] * 0.6
    high = p[:, 1] - cfg["floor"]
    tall = max(np.ptp(p[:, 1]), 0.05)
    broad = fbm(u / (0.8 * s) + 3, p[:, 1] / (0.8 * s) + w / (0.8 * s), 81) - 0.5
    fine = noise(u / (0.22 * s) + 5, (p[:, 1] + 0.7 * w) / (0.22 * s), 82) - 0.5
    ragged = noise(u / (0.35 * s) + 9, w / (0.35 * s), 83)
    reach = min(0.45 * tall, (0.10 + 0.30 * ragged.mean()) * s * 1.6)
    low = np.exp(-(np.maximum(high, 0) / (reach * (0.6 + 0.8 * ragged))) ** 1.3) if cfg["grounded"] else np.zeros(len(p))
    up = np.clip((n[:, 1] - 0.5) * 2, 0, 1)
    solid = ~np.isin(layer, (LEAF, *GLASS))
    metal = np.isin(layer, tuple(METAL)) & solid
    wood = np.isin(layer, tuple(WOOD))
    sheet = layer == ATLAS

    if name in ("blockwall", "stonefence"):
        rgb[solid] = unmoss(rgb[solid])

    if cfg["rich"] != 1.0:
        grey = rgb.mean(1, keepdims=True)
        warm = np.clip((rgb[:, 0] - rgb[:, 1]) / np.maximum(grey[:, 0], 0.02) * 4, 0, 1)[:, None]
        rgb = np.where(solid[:, None], np.clip(grey + (rgb - grey) * (1 + (cfg["rich"] - 1) * warm), 0.01, 1) * (1 - 0.12 * warm), rgb)

    out = rgb * (1 + (0.16 * broad + 0.10 * fine) * solid)[:, None]

    if wood.any() and cfg["slat"]:
        out *= (1 + cfg["slat"] * planks(m) * wood)[:, None]

    lum = out.mean(1, keepdims=True)
    out = np.where(wood[:, None], lerp(out, lum * np.array([1.06, 1.0, 0.92]), cfg["fade"] * (0.45 + 0.9 * (broad + 0.5)) * (0.4 + 0.6 * np.clip(high / tall, 0, 1) + 0.3 * up)), out)
    out = np.where(solid[:, None], lerp(out, out * np.array([0.82, 0.79, 0.72]), up * (0.35 + 1.2 * broad)), out)
    out = np.where(solid[:, None], lerp(out, np.where(cfg["pale"] and out.mean(1, keepdims=True) < 0.42, DIRT * 1.55, np.minimum(out * 0.55, DIRT)), low * cfg["splash"] * (0.80 if sheet.any() else 0.68)), out)
    bite = np.clip(low * 0.75 + broad * 2.0 + fine * 0.9 - 0.42, 0, 1) * cfg["rust"]
    out = np.where(metal[:, None], lerp(out, RUST * (0.75 + 0.6 * (fine + 0.5))[:, None], bite * 0.85), out)
    m["rgb"] = np.clip(out, 0.012, 1)
