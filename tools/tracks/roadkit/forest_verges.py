import numpy as np


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def swell(x, z, a, b, phase=0.0):
    return np.cos(x / a + phase) * np.sin(z / b - phase)


def lattice(ix, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iz.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise(x, z, cell, seed):
    u, v = x / cell, z / cell
    iu, iv = np.floor(u), np.floor(v)
    fu, fv = u - iu, v - iv
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    a = lattice(iu, iv, seed) * (1 - fu) + lattice(iu + 1, iv, seed) * fu
    b = lattice(iu, iv + 1, seed) * (1 - fu) + lattice(iu + 1, iv + 1, seed) * fu
    return a * (1 - fv) + b * fv


def crags(x, z, seed):
    wx = x + 46 * (noise(x, z, 83, seed + 7) - 0.5) + 15 * (noise(x, z, 31, seed + 9) - 0.5)
    wz = z + 46 * (noise(x, z, 91, seed + 8) - 0.5) + 15 * (noise(x, z, 29, seed + 10) - 0.5)
    total = np.zeros(np.shape(x))
    gain = np.ones(np.shape(x))
    for k, (cell, turn, share) in enumerate(((128, 0.5, 0.56), (61, 1.3, 0.28), (29, 2.2, 0.16))):
        c, s = np.cos(turn), np.sin(turn)
        r = 1 - np.abs(noise(wx * c + wz * s, wz * c - wx * s, cell, seed + k) * 2 - 1)
        r = r * r * gain
        total += share * r
        gain = np.clip(r * 1.6, 0.25, 1)
    return total


CLIFFS = (
    (700, 830, -1, 9, 7), (1010, 1170, 1, 15, 9.5), (1235, 1405, -1, 21, 6), (1470, 1640, 1, 24, 9.5),
    (1690, 1850, -1, 17, 7), (1930, 2070, 1, 20, 9.5), (2110, 2235, -1, 23, 6), (2365, 2470, -1, 19, 6),
    (2560, 2700, 1, 11, 7), (3290, 3400, 1, 7, 7),
)

DROPS = ((1235, 1430, 1, 12), (1470, 1650, -1, 17), (1700, 1850, 1, 13), (1920, 2080, -1, 19), (2110, 2440, 1, 14),
         (2735, 3110, -1, 7.8))

HUMPS = ((40, 200, -1, 4.0), (430, 640, 1, 4.6), (430, 610, -1, 3.0), (880, 1000, 1, 5.0), (2480, 2560, 1, 4.0),
         (2700, 2900, 1, 5.5), (2600, 2715, -1, 2.6), (3110, 3270, 1, 3.4), (3300, 3490, -1, 3.4))


def span(at, a, b, ease):
    return smooth(a, a + ease, at) * smooth(b, b - ease, at)


def forest_verges(x, z, distance, side, lap, road_height, surface, width):
    at = lap * 3494.0
    edge = distance - width
    rough = noise(x, z, 9, 3)
    broad = noise(x, z, 34, 5)
    lift = np.zeros(x.shape)
    fall = np.zeros(x.shape)

    for a, b, way, height, toe in CLIFFS:
        here = span(at, a, b, 34) * (side * way > 0)
        front = toe + 5.5 * (broad - 0.4)
        lower = smooth(front, front + 5.5, edge)
        upper = smooth(front + 8 + 5 * rough, front + 15 + 5 * rough, edge)
        profile = height * (0.56 * lower + 0.44 * upper) * (0.62 + 0.62 * broad) + 3.2 * (rough - 0.5) * lower
        lift = np.maximum(lift, here * profile * smooth(150, 64, edge))

    for a, b, way, height in HUMPS:
        here = span(at, a, b, 40) * (side * way > 0)
        lift = np.maximum(lift, here * height * (0.35 + 1.1 * broad) * smooth(3.2, 13, edge) * smooth(90, 34, edge))

    for a, b, way, depth in DROPS:
        here = span(at, a, b, 45) * (side * way > 0)
        target = road_height - depth * smooth(4.2, 30, edge)
        fall = np.maximum(fall, here * np.maximum(surface - target, 0) * smooth(105, 58, edge))

    rim = (np.abs(x) ** 4 + np.abs(z) ** 4) ** 0.25
    open_land = smooth(34, 84, edge) * smooth(5.0, 9.0, surface)
    hills = open_land * (3 + 17 * crags(x, z, 11)) * (0.35 + 0.65 * smooth(120, 330, rim))
    outer = smooth(455, 575, rim) * smooth(36, 110, edge) * smooth(1.0, 6.0, surface)
    peaks = outer * (8 + 62 * crags(x, z, 23))
    keep = smooth(2.6, 5.4, edge)
    raised = keep * lift + hills + peaks
    beds = raised / 9.5 + 1.1 * noise(x, z, 57, 31) + 0.08 * rough
    ledge = np.floor(beds) + smooth(0.22, 1.0, beds - np.floor(beds)) - beds
    bench = smooth(6, 15, raised) * smooth(5, 14, edge) * (0.35 + 0.75 * noise(x, z, 70, 37))
    return surface - keep * fall + raised + ledge * 9.5 * bench * 0.62
