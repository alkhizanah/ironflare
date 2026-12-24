import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import opticpack as op


def picture(folder, name, size):
    path = next(os.path.join(folder, "textures", f) for f in os.listdir(os.path.join(folder, "textures")) if f.endswith(name + ".png"))

    return Image.open(path).convert("RGB")


def borrow(image, box, shift):
    a = np.asarray(image, np.float32).copy()
    x0, y0, x1, y1 = box
    dx, dy = shift
    h, w = y1 - y0, x1 - x0
    y, x = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    k = np.clip(edge / 6, 0, 1)[..., None]
    a[y0:y1, x0:x1] = a[y0:y1, x0:x1] * (1 - k) + a[y0 + dy : y1 + dy, x0 + dx : x1 + dx] * k

    return Image.fromarray(np.uint8(a + 0.5))


def span(image, box):
    a = np.asarray(image, np.float32).copy()
    x0, y0, x1, y1 = box
    y, x = np.mgrid[0 : y1 - y0, 0 : x1 - x0].astype(np.float32)
    u, v = (x / (x1 - x0 - 1))[..., None], (y / (y1 - y0 - 1))[..., None]
    west, east = a[y0:y1, x0 - 6 : x0].mean(1)[:, None], a[y0:y1, x1 : x1 + 6].mean(1)[:, None]
    north, south = a[y0 - 6 : y0, x0:x1].mean(0)[None], a[y1 : y1 + 6, x0:x1].mean(0)[None]
    corner = (1 - u) * (1 - v) * (west[:1] + north[:, :1]) / 2 + u * (1 - v) * (east[:1] + north[:, -1:]) / 2 + (1 - u) * v * (west[-1:] + south[:, :1]) / 2 + u * v * (east[-1:] + south[:, -1:]) / 2
    a[y0:y1, x0:x1] = (1 - u) * west + u * east + (1 - v) * north + v * south - corner

    return Image.fromarray(np.uint8(np.clip(a + 0.5, 0, 255)))


def moved(parts, turn, scale, offset):
    turn = np.array(turn, float)

    return [dict(p, pos=p["pos"] @ turn.T * scale + offset, nrm=p["nrm"] @ turn.T) for p in parts]


def pane(part, facing, centre, reach, bulge, square=False):
    face = op.unit(np.cross(part["pos"][part["tri"][:, 1]] - part["pos"][part["tri"][:, 0]], part["pos"][part["tri"][:, 2]] - part["pos"][part["tri"][:, 0]]))
    keep = op.compact(dict(part, tri=part["tri"][face[:, 2] * facing > 0.35]))
    flat = (keep["pos"][:, :2] - centre) / reach
    keep["nrm"] = op.unit(np.column_stack([flat * bulge, np.full(len(flat), facing)]))
    keep["uv"] = np.column_stack([0.5 + flat[:, 0] * 0.5, 0.5 - flat[:, 1] * 0.5])

    return keep


def box(part):
    return part["pos"][np.unique(part["tri"])]


def ends(part, low, high, keep=True):
    z = part["pos"][:, 2]

    return ((z <= low) | (z >= high)) == keep


def ribs(parts):
    knobs = {}

    for p in parts:
        mid = box(p).mean(0)
        side = int(np.argmax([mid[0], -mid[0], mid[1] - 0.034]))
        knobs.setdefault(side, []).append((p, mid))

    out = []

    for side, members in knobs.items():
        centre = np.mean([m for _, m in members], axis=0)
        axis = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0]][side], float)
        plane = [i for i in range(3) if axis[i] == 0]
        angle = [np.arctan2(*(m - centre)[plane]) for _, m in members]

        for rank, k in enumerate(np.argsort(angle)):
            if rank % 2:
                continue

            p, mid = members[k]
            tri = p["pos"][p["tri"]]
            face = op.unit(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))
            out_way = op.unit((mid - centre) * (axis == 0))
            hidden = (face @ out_way < -0.7) | (face @ axis < -0.7)
            out.append(dict(p, tri=p["tri"][~hidden]))

    return out


def slim(parts, s):
    plan = {436: 70, 156: 62, 76: 32, 62: 16, 60: 14, 56: 18, 36: 10}
    out = ribs([p for p in parts if len(p["tri"]) == 12])

    for p in parts:
        n = len(p["tri"])
        q = box(p)

        if n in (12, 28) or (n == 36 and np.ptp(q[:, 0]) > 0.03 * s):
            continue

        if p.get("tube"):
            out.append(op.reduce(p, 290, lock=lambda c: ends(c, -0.030 * s, 0.023 * s)))
        elif n in (366, 368):
            out.append(op.reduce(p, 130, 0.05, 0.02))
        else:
            out.append(op.reduce(p, plan.get(n, n)))

    return out


def cut(profile, phone):
    return profile[:1] + profile[2:] if phone else profile


def dot(parts, phone):
    parts = moved([i for p in parts for i in op.islands(p)], [[0, 0, -1], [0, 1, 0], [1, 0, 0]], SCALE["Optic_Dot"], [0, 0, 0])
    s = SCALE["Optic_Dot"]
    lift = np.array([0, 0.034 - 0.039 * s, -0.001 * s])
    keep = [op.cup(cut([(-0.0334, 0.01215), (-0.0386, 0.0125), (-0.0393, 0.0131), (-0.0393, 0.0153), (-0.0384, 0.0165), (-0.0322, 0.0165), (-0.0316, 0.0158)], phone), (0, 0.034), 32 if phone else 64, SPOT["Optic_Dot"])]

    for p in parts:
        p["pos"] = p["pos"] + lift
        q = box(p)

        if len(p["tri"]) in (100, 120) and abs(q[:, 0].mean()) < 0.002 * s:
            continue

        if len(p["tri"]) == 672:
            r = np.hypot(p["pos"][:, 0], p["pos"][:, 1] - 0.034)
            z = p["pos"][:, 2]
            under = (r[p["tri"]] < 0.0154 * s).all(1) & (z[p["tri"]] < -0.031 * s).all(1)
            p = dict(p, tri=p["tri"][(r[p["tri"]] > 0.002 * s).all(1) & ~under], tube=True)

        keep.append(p)

    if phone:
        keep = keep[:1] + slim(keep[1:], s)

    sides = 24 if phone else 40
    lenses = [op.disc((-0.0322 - 0.001) * s, 0.01185 * s, -1, (0, 0.034), sides), op.disc((0.0312 - 0.001) * s, 0.01415 * s, 1, (0, 0.034), sides)]

    return op.join(keep), op.join(lenses)


def acog(parts, phone):
    s = SCALE["Optic_Scope2"]
    parts = moved(parts, np.eye(3), s, [-0.0053 * s, 0.034 - 0.8178 * s, 2.5055 * s])
    keep = [op.cup(cut([(-0.0655, 0.0126), (-0.0714, 0.0130), (-0.0722, 0.0137), (-0.0722, 0.0159), (-0.0712, 0.0171), (-0.0592, 0.0171), (-0.0574, 0.0143)], phone), (0, 0.034), 32 if phone else 64, SPOT["Optic_Scope2"])]
    lenses = []

    for p in parts:
        if p["name"].startswith("Circle.002"):
            r = np.hypot(p["pos"][:, 0], p["pos"][:, 1] - 0.034)
            glass = (r[p["tri"]] < 0.02 * s).any(1)
            rear = p["pos"][p["tri"]][:, :, 2].mean(1) < 0
            lenses.append(pane(dict(p, tri=p["tri"][glass & rear]), -1, (0, 0.034), 0.118 * s, 0.45))
            lenses.append(pane(dict(p, tri=p["tri"][glass & ~rear]), 1, (0, 0.034), 0.1327 * s, 0.45))
            under = (p["pos"][p["tri"]][:, :, 2] < (2.5055 - 2.995) * s).all(1)
            p = dict(p, tri=p["tri"][~glass & ~under])

        if phone:
            goal = {"Circle.002": 226, "Cylinder.011": 74, "Cylinder.010": 74, "Cylinder.008": 116, "Cylinder.007": 60, "Cylinder.006": 56, "Cylinder.005": 44, "Cylinder.004": 190, "Cube.010": 24, "Cube.008": 130, "Cube.007": 236, "BezierCurve": 120}
            p = op.reduce(p, next(v for k, v in goal.items() if p["name"].startswith(k)))

        keep.append(p)

    return op.join(keep), op.join(lenses)


def holo(parts, phone):
    s = SCALE["Optic_Holo"]
    parts = moved(parts, np.eye(3), s, [0, 0.034 - 24.4 * s, -10.1 * s])
    keep, lenses = [], []

    for p in parts:
        if p["mat"] == 1:
            for i in op.islands(p):
                facing = -1 if box(i)[:, 2].mean() < -5 * s else 1
                lenses.append(pane(i, facing, (0, 0.034), 18.8 * s, 0.3))

            continue

        if phone:
            for i in op.islands(p):
                n = len(i["tri"])
                keep.append(op.reduce(i, n if n >= 500 else int(n * 0.52)))
        else:
            keep.append(p)

    return op.join(keep), op.join(lenses)


SPOT = {"Optic_Dot": (0.6348, 0.3398, 0.052), "Optic_Scope2": (0.748, 0.709, 0.045)}
RIDGES = {"Optic_Dot": (0.62, 0.92, 2, 0.47), "Optic_Scope2": (0.55, 0.88, 2, 0.42)}
SCALE = {"Optic_Dot": 1.05, "Optic_Scope2": 0.118, "Optic_Holo": 0.00092}
SOURCES = {
    "Optic_Dot": ("3972824c", dot, 1024, ()),
    "Optic_Scope2": ("4675fc83", acog, 1024, (("normal", (2355, 660, 2490, 955), None),)),
    "Optic_Holo": (
        "cc0295f7",
        holo,
        1024,
        (
            ("baseColor", (140, 936, 298, 1016), (0, 104)),
            ("metallicRoughness", (140, 936, 298, 1016), (0, 104)),
            ("baseColor", (6, 1160, 256, 1202), (0, -58)),
            ("metallicRoughness", (6, 1160, 256, 1202), (0, -58)),
            ("baseColor", (626, 1034, 876, 1077), (0, -58)),
            ("metallicRoughness", (626, 1034, 876, 1077), (0, -58)),
            ("normal", (1172, 1050, 1256, 1100), None),
            ("normal", (1238, 1031, 1300, 1052), None),
            ("normal", (1908, 1852, 1950, 1940), None),
            ("normal", (1948, 1918, 1990, 1985), None),
            ("normal", (1236, 350, 1292, 398), None),
        ),
    ),
}


def main():
    source, out = sys.argv[1:3]
    only = sys.argv[3:]

    for name, (uid, make, size, fixes) in SOURCES.items():
        if only and name not in only:
            continue

        folder = os.path.join(source, uid)
        parts = op.read(os.path.join(folder, "scene.gltf"))
        images = {m: picture(folder, m, size) for m in op.MAPS}

        for kind, area, shift in fixes:
            images[kind] = borrow(images[kind], area, shift) if shift else span(images[kind], area)

        images = {m: im if im.size[0] <= size else im.resize((size, size), Image.Resampling.LANCZOS) for m, im in images.items()}

        if name in SPOT:
            images = op.rubber(images, SPOT[name], RIDGES[name])

        glass = op.lens_image(square=name == "Optic_Holo")
        rough, metal = (np.asarray(images["metallicRoughness"], np.float32)[..., 1:].reshape(-1, 2) / 255).mean(0)
        surface = [round(float(rough), 3), round(float(metal), 3)]

        for phone in (False, True):
            body, lens = make(parts, phone)
            path = os.path.join(out, name + (".phone.glb" if phone else ".glb"))
            op.write(path, body, lens, None if phone else images, glass, surface)
            q = body["pos"]
            print(os.path.basename(path), len(body["tri"]), "+", len(lens["tri"]), "=", len(body["tri"]) + len(lens["tri"]), np.round(q.min(0), 4), np.round(q.max(0), 4), os.path.getsize(path))


if __name__ == "__main__":
    main()
