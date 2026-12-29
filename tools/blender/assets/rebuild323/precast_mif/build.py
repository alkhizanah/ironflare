"""Six hollow planks, 18 open cylindrical voids and four cast-in steel lifts."""

from pathlib import Path
import sys
from math import pi, tau, cos, sin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilewall_mif"))
from assembly import atlas, chart, tint, block, build, face, X, Y, Z, V, np, quad

atlas(
    "070",
    {
        "cast faces": (0.84, 0, 0.16),
        "open cuts": (0.9, 0, 0.15),
        "oak": (0.82, 0, 0.18),
        "lift steel": (0.57, 0.47, 0.21),
    },
    768,
    4,
)
cores = (-0.21, 0, 0.21)


def finish(key, rgb, u, v, noise, g):
    h, w = u.shape
    n = 0.57 * noise(max(3, w // 26), max(3, h // 36)) + 0.47 * noise(w // 6, h // 6) + 0.24 * g
    if key.startswith("end"):
        # Aggregate occurs only at the two saw planes. The chart apertures mark
        # the actual entrances of the eighteen hollow cores, including on Low.
        a = (u - 0.5) * 0.72
        b = (v - 0.5) * 0.18
        d = np.minimum.reduce([np.hypot(a - s, b) for s in cores]) - 0.0545
        rocks = noise(w // 2, h // 4) + g * 0.31
        tint(rgb, [102, 84, 71], (rocks - 0.89) * 2.75)
        tint(rgb, [139, 99, 68], (-rocks - 1.17) * 2.7)
        rgb[:] += (
            n * 11
            + g * 12
            + 39 * np.exp(-abs(d - 0.005) * 322)
            - 58 * np.exp(-abs(d - 0.001) * 286)
        )[..., None]
        return np.clip(127 + d * 208000, 0, 255).astype("uint8")
    if key in ("dunnage", "grain"):
        if key == "grain":
            distance = np.hypot((u - 0.16) * 2, (v - 0.67) * 0.72)
            split = (abs(u - 0.72 + 0.035 * n) < 0.007) * (v < 0.69)
        else:
            distance = v + 0.036 * np.sin(u * 18) + 0.02 * noise(7, 9)
            split = (abs(v - 0.4 + 0.025 * n) < 0.015) * (u < 0.4)
        rgb[:] += (np.sin(distance * 137) * 8 + g * 10 + 10 * n - 66 * split)[..., None]
        rgb[:] -= (22 * np.exp(-np.minimum(v, 1 - v) * 11))[..., None]
        return
    if key == "void":
        rgb[:] *= (0.67 + 0.42 * np.exp(-np.minimum(u, 1 - u) * 24))[..., None]
        rgb[:] += (n * 7 + g * 5)[..., None]
        return
    if key == "loop":
        rgb[:] += (g * 14 + n * 19)[..., None]
        return
    rgb[:] += (g * 5.8 + n * 7.2 + 3 * noise(16, 18))[..., None]
    pinholes = np.clip((noise(w // 2, h // 2) + g * 0.34 - 2.29) * 2, 0, 1)
    rgb[:] += (np.roll(pinholes, 1, axis=0) * 23 - 77 * pinholes)[..., None]
    if key.startswith("deck"):
        length = float(key[4:])
        x = (u - 0.5) * length
        y = (v - 0.5) * 0.684
        hole = np.hypot((abs(x) - (length / 2 - 0.50)) / 0.124, y / 0.053)
        rgb[:] += (14 * np.exp(-abs(hole - 1.12) * 9) - 53 * np.exp(-abs(hole - 1) * 7))[..., None]
        return np.clip(127 + 1650 * (hole - 1), 0, 255).astype("uint8")
    if key.startswith("side"):
        rgb[:] += (10 * np.exp(-(1 - v) * 10) - 12 * np.exp(-v * 17))[..., None]
        tint(rgb, [111, 87, 66], np.exp(-np.minimum(u, 1 - u) * 34) * (0.27 + 0.13 * n))


chart("end dry", (0, 0, 272, 146), "open cuts", (161, 145, 124), finish)
chart("end damp", (272, 0, 272, 146), "open cuts", (136, 127, 111), finish)
chart("void", (544, 0, 224, 146), "cast faces", (174, 162, 148), finish)
chart("deck3.0", (0, 146, 768, 150), "open cuts", (201, 187, 170), finish)
chart("deck3.9", (0, 296, 768, 150), "open cuts", (201, 187, 170), finish)
for i in range(3):
    chart(
        "side" + str(i),
        (0, 446 + 47 * i, 768, 47),
        "cast faces",
        [(176, 162, 145), (179, 165, 150), (181, 166, 152)][i],
        finish,
    )
chart("body", (0, 587, 768, 95), "cast faces", (174, 163, 150), finish)
chart("dunnage", (0, 682, 462, 86), "oak", (147, 110, 74), finish)
chart("grain", (462, 682, 638 - 462, 86), "oak", (132, 97, 61), finish)
chart("loop", (638, 682, 130, 86), "lift steel", (90, 79, 68), finish)


def hook(cx, cy, tier):
    # Flared recess beneath the oval cut. The two feet disappear into the floor.
    n = (6, 10, 12)[tier]
    tip = V((cx, cy, 0.757))
    for i in range(n):
        a, b = tau * i / n, tau * (i + 1) / n
        face(
            [(cx + 0.158 * cos(t), cy + 0.067 * sin(t), 0.78) for t in (a, b)] + [tip],
            "void",
            Z,
            [(0.15, i / n), (0.15, (i + 1) / n), (0.72, (i + 0.5) / n)],
        )
    sides = (3, 4, 5)[tier]
    r = 0.012
    h = 0.84631 - r
    profile = [(-0.085, 0.758), (-0.038, h), (0.038, h), (0.085, 0.758)]
    if tier == 2:
        profile = [
            (-0.085, 0.758),
            (-0.053, h - 0.014),
            (-0.038, h),
            (0.038, h),
            (0.053, h - 0.014),
            (0.085, 0.758),
        ]
    pts = [V((cx + dx, cy, z)) for dx, z in profile]

    def radial(k, j):
        if k == 0 or k == len(pts) - 1:
            d = Z if k == 0 else -Z
            miter = 1
        else:
            enter = (pts[k] - pts[k - 1]).normalized()
            leave = (pts[k + 1] - pts[k]).normalized()
            d = (enter + leave).normalized()
            miter = d.dot(enter)
        return d.cross(Y) * (cos(tau * j / sides) / miter) + Y * sin(tau * j / sides)

    for i in range(len(pts) - 1):
        for j in range(sides):
            norms = [radial(i + t, j + s) for s, t in quad]
            vs = [pts[i + t] + r * norms[k] for k, (s, t) in enumerate(quad)]
            face(vs, "loop", norms[0] + norms[1], [(s, (j + t) / sides) for s, t in quad], norms)


def plank(a, b, cy, z, layer, tier):
    # Formed long arrises, but the saw cuts remain square to the length.
    profile = [
        (-0.342, 0),
        (0.342, 0),
        (0.36, 0.018),
        (0.36, 0.162),
        (0.342, 0.18),
        (-0.342, 0.18),
        (-0.36, 0.162),
        (-0.36, 0.018),
    ]
    for sign, x in ((-1, a), (1, b)):
        face(
            [(x, cy + y, z + h) for y, h in profile],
            "end damp" if sign < 0 else "end dry",
            X * sign,
            [(0.5 + y / 0.72, h / 0.18) for y, h in profile],
        )
    for i, (y, h) in enumerate(profile):
        yy, hh = profile[(i + 1) % 8]
        key = "body" if i in (0, 4) else "side" + str(layer)
        if i == 4 and layer == 2:
            key = "deck" + str(round(b - a, 1))
        pts = [(a, cy + y, z + h), (b, cy + y, z + h), (b, cy + yy, z + hh), (a, cy + yy, z + hh)]
        if layer == 1 and cy < 0 and i == 4:
            # Only the left portion lies below the short upper plank. Split
            # at the end of its bearing and continue the texture across it.
            edge = 1.20
            u = (edge - a) / (b - a)
            c, d = (edge,cy+y,z+h), (edge,cy+yy,z+hh)
            face([pts[0],c,d,pts[3]],key,Z,[(0,0),(u,0),(u,1),(0,1)])
            face([c,pts[1],pts[2],d],key,Z,[(u,0),(1,0),(1,1),(u,1)])
        else:
            face(pts, key, V((0, hh - h, y - yy)))
    # Ring polygons circumscribe the cut circle. The little extra clearance at
    # each corner disappears behind the lip, never obstructing the through-hole.
    n = (6, 11, 16)[tier]
    r = 0.055 / cos(pi / n)
    for hole in cores:
        for j in range(n):
            normals = [-Y * cos(tau * (j + t) / n) - Z * sin(tau * (j + t) / n) for s, t in quad]
            pts = [
                V((b if s else a, cy + hole, z + 0.09)) - normals[i] * r
                for i, (s, t) in enumerate(quad)
            ]
            face(pts, "void", normals[0], [(s, (j + t) / n) for s, t in quad], normals)
    if layer == 2:
        for x in (a + 0.5, b - 0.5):
            hook(x, cy, tier)


def model(tier):
    for layer in range(3):
        z = 0.26 * layer
        for x in (-1.325, 1.325):
            block(
                (x, 0, z + 0.04), (0.25, 1.44, 0.08), "dunnage", over={"f": "grain", "b": "grain"}
            )
        # A short extension under the stepped end lets the front plank bear
        # securely while retaining the original two aligned support stacks.
        if layer == 2:
            block(
                (1.011, -0.372, z + 0.04),
                (0.378, 0.414, 0.08),
                "dunnage",
                "e",
                {"f": "grain", "b": "grain"},
            )
        for cy in (-0.38, 0.38):
            left = -1.884 if layer == 1 else -2.004
            right = (0.996 if cy < 0 else 1.896) if layer == 2 else 2.004
            plank(left, right, cy, z + 0.08, layer, tier)


def between_slabs(poly):
    # A narrow 8 cm gap between concrete planks receives little skylight.
    # Preserve the light on the exposed bevel, timber and lifting eyes.
    if poly.material_index == 0 and abs(poly.normal.z) > .99:
        if poly.normal.z < 0:
            return .11
        if poly.center.x > 1.2:
            return 1.
        if poly.center.z < .6:
            return .17 if poly.center.z < .3 else .24
    return 1.


build(model, browser_shade=between_slabs)
