import numpy as np

KIT = "islands"
UV_SCALE = 64
TILE = {32: 0.8, 33: 0.5, 35: 0.25, 36: 0.5}
PANES = {33}
STRAND = 0.5
ROCK = {"rock", "outcrop", "cave1"}
STONE = {"quay", "swall"}
CLAY = {"pot", "jar"}
CLOTH = {"sack", "nets", "rope", "laundry", "parasol", "awning"}
FURNITURE = {"chair", "taverna", "kafe", "barrel", "crates"}
STRAW = {"hay", "haystack"}
METAL = {"solar", "lamp", "bollard", "light", "pipes", "ac", "wire", "tank"}
FOLIAGE = {"bush", "rbush", "shrub", "cypress", "geranium", "basil", "bougain", "olive", "pine", "lemon"}
POTS = {"geranium", "basil", "shrub"}
CONIFERS = {"pine", "cypress"}
PROPS = sorted(FOLIAGE | ROCK | STONE | CLAY | CLOTH | FURNITURE | STRAW | METAL | {"block", "parapet", "stair", "arch", "windmill", "boathouse", "cube1", "cube1b", "cube1c", "cube1p", "cube2", "cube2b", "cube2c", "cube3", "dome1", "dome2"})


def stats(rgb):
    hi = float(max(rgb))
    lo = float(min(rgb))

    return hi, lo, (hi - lo) / max(hi, 1e-4)


def classify(name, rgb, normal, centre):
    r, g, b = (float(x) for x in rgb)
    hi, lo, sat = stats(rgb)
    ny = abs(float(normal[1]))
    leafy = g > r * 1.05 and g > b * 1.1 and sat > 0.2
    cool = b > r * 1.1 and sat > 0.2
    warm = r > b * 1.25
    wood = warm and hi < 0.5 and sat > 0.3

    if hi < 0.1:
        return 0

    if name in ROCK:
        if leafy:
            return 0

        return 30 if name == "cave1" and hi > 0.75 and sat < 0.15 else 24

    if name in CLAY:
        return 18 if warm else 15

    if name in STRAW:
        return 33

    if name == "nets":
        if hi < 0.1:
            return 0

        if warm and sat > 0.5:
            return 15

        if wood and hi < 0.4 and abs(float(normal[1])) > 0.9:
            return 4

        return 35

    if name in FOLIAGE:
        if name == "lemon" and r > 0.6 and g > 0.5 and b < 0.4:
            return 64

        if name in POTS and float(centre[1]) < (0.22 if name == "shrub" else 0.5) and not leafy:
            return 14 if name == "shrub" and sat < 0.2 else 18

        if not leafy and (sat < 0.3 or (warm and hi < 0.62 and sat < 0.5)):
            return 11

        return 36 if name in CONIFERS else 32

    if name in CLOTH:
        return 4 if wood and name == "parasol" and hi < 0.4 else 23

    if name in METAL:
        if name in ("lamp", "bollard") and sat < 0.3 and hi > 0.5:
            return 30

        return 3 if hi < 0.3 else 15

    if name in FURNITURE:
        if cool or leafy:
            return 17 if name in ("taverna", "kafe") else 4

        return 4 if warm else 3

    if leafy and not cool:
        return 0

    if cool or (leafy and sat > 0.3):
        dome = name.startswith("dome") and 0.12 < ny < 0.995

        return 30 if dome or ny > 0.95 else 17

    if name in STONE:
        if wood and hi < 0.4:
            return 4

        return 30 if ny > 0.7 else 14

    if warm and sat > 0.17:
        if hi > 0.42:
            return 30

        return 4 if sat > 0.3 else 14

    if sat < 0.2:
        return 30 if hi > 0.45 else 14

    return 30


def uv(name, layer, points, normal, rect):
    if name != "haystack":
        return None

    c = points.mean(0)
    mid = np.arctan2(c[2], c[0])
    a = np.arctan2(points[:, 2], points[:, 0])
    a = mid + (a - mid + np.pi) % (2 * np.pi) - np.pi

    return np.stack([a * 0.9 / STRAND, points[:, 1] / STRAND], 1)


def lum(c):
    return c @ np.array([0.3, 0.59, 0.11])


def toward(c, amount):
    y = lum(c)[:, None]

    return y + (c - y) * amount


def recolour(name, c, layer, normal):
    if name in STONE and normal[1] > 0.7:
        return toward(c, 0.95) * 1.12

    if layer == 30:
        return toward(c, 0.9) * 1.05

    if layer == 17:
        return toward(c, 0.9)

    if layer in (14, 24, 4, 18):
        return toward(c, 0.75) * np.array([1.02, 1.0, 0.97])

    if layer == 23:
        return toward(c, 0.8)

    return toward(c, 0.88)
