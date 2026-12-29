"""13 driven piles. The buried toe is intentionally 7.2 metres below the game origin."""

import sys
from pathlib import Path
from math import sin, cos, tau

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assembly import atlas, chart, tint, block, face, build, X, Y, Z, quad, np

atlas("068", {"mill scale": (0.69, 0.39, 0.21), "weathered iron": (0.77, 0.22, 0.22)})
pitch = 8 / 13
toe = -7.2
head = 0.37
levels = (-1, -3.4, -5.8)
ties = (-3.2, -0.6, 2, 3.5)


def patina(key, rgb, u, v, noise, g):
    wall = key in ("fold", "edge")
    w, h = u.shape[1], u.shape[0]
    n = (
        noise(max(3, w // 38), max(4, h // 37)) * 0.5
        + noise(w // 13, h // 13) * 0.39
        + noise(w // 4, h // 4) * 0.45
        + g * 0.36
    )
    scale = noise(w // 3, max(4, h // 19)) * 0.56 + noise(w // 8, max(3, h // 73)) * 0.46
    rgb[:] += (n * 10 + scale * 6 + 7 * g)[..., None]
    if wall:
        # Oxides track burrs on the folded corners and capillary rise at the toe.
        s = (u * 13) % 1 if key == "fold" else u
        fold = np.minimum.reduce([abs(s - 0.16), abs(s - 0.34), abs(s - 0.66), abs(s - 0.84)])
        high = np.exp(-fold * 75)
        tide = 0.112 + noise(11, 1) * 0.019 + noise(42, 1) * 0.013 + 0.022 * n
        wet = np.clip((tide - v) * 16 + 0.46, 0, 1)
        rust = np.clip((n + 0.34 * scale + high * 0.62 + wet * 0.93 - 1.24) * 2.9, 0, 1)
        tint(rgb, [146, 105, 74], rust * 0.88)
        tint(rgb, [89, 71, 55], wet * (0.70 + 0.13 * n))
        tint(rgb, [148, 115, 84], wet * np.clip(n * 1.42 + scale - 0.15, 0, 1) * 0.89)
        rgb[:] += (high * 32 - 18 * np.exp(-v * 39) - 15 * np.exp(-(1 - v) * 65))[..., None]
        if key == "edge":
            rgb[:] += (21 * np.exp(-abs(u - 0.5) * 35))[..., None]
    else:
        tint(rgb, [89, 73, 67], (n + 0.22 * scale - 0.38) * 0.78)
        tint(rgb, [174, 121, 79], (-n + 0.22 * scale - 0.68) * 0.94)
        border = np.minimum.reduce([u * w, (1 - u) * w, v * h, (1 - v) * h])
        rgb[:] += (np.exp(-border * 0.58) * 41 + 4 * g)[..., None]
        if key in ("plate", "post"):
            for cx in (0.265, 0.735):
                for cy in (0.265, 0.735) if key == "plate" else (0.054, 0.946):
                    x = (u - cx) * (0.38 if key == "plate" else 0.31)
                    z = (v - cy) * (0.38 if key == "plate" else 2.65)
                    d = np.hypot(x, z)
                    tint(rgb, [45, 32, 24], np.exp(-np.hypot(x - 0.012, z + 0.019) * 22) * 1.65)
                    tint(rgb, [174, 131, 99], (d < 0.046) * 0.94)
                    tint(rgb, [65, 51, 43], (d < 0.038) * 0.96)
                    tint(rgb, [146, 112, 88], (d < 0.032) * (0.52 + z * 18))
        if key.startswith("web"):
            rgb[:] -= (26 * np.exp(-np.minimum(v, 1 - v) * 14))[..., None]


chart("fold", (0, 0, 928, 744), "mill scale", (88, 89, 88), patina)
chart("edge", (928, 0, 96, 744), "mill scale", (78, 78, 76), patina)
for i in range(3):
    chart("web" + str(i), (0, 744 + i * 56, 768, 56), "weathered iron", (155, 125, 101), patina)
chart("lip", (0, 912, 768, 42), "weathered iron", (146, 103, 73), patina)
chart("cap", (0, 954, 768, 70), "weathered iron", (111, 85, 71), patina)
chart("post", (768, 744, 69, 280), "weathered iron", (139, 94, 59), patina)
chart("plate", (837, 744, 187, 185), "weathered iron", (153, 107, 79), patina)
chart("bracket", (837, 929, 95, 95), "weathered iron", (91, 58, 39), patina)
chart("bolt", (932, 929, 92, 95), "mill scale", (92, 71, 56), patina)


def curtain(tier):
    # Both sides have real steel returns. Offset the inner skin instead of closing the
    # back with a flat wall. Interlocks stand proud of the flats at the crown.
    line = [(-4, 0.098)]
    for i in range(13):
        x = -4 + pitch * i
        for u, y in ((0.16, 0.098), (0.34, -0.198), (0.66, -0.198), (0.84, 0.098)):
            if tier:
                sign = 1 if u in (0.16, 0.34) else -1
                line.extend(
                    [
                        (x + u * pitch - 0.012, y + (0.018 * sign if u in (0.34, 0.84) else 0)),
                        (x + u * pitch + 0.012, y + (-0.018 * sign if u in (0.16, 0.66) else 0)),
                    ]
                )
            else:
                line.append((x + u * pitch, y))
    line.append((4, 0.098))
    for a, b in zip(line, line[1:]):
        for side, d in [(-1, 0), (1, 0.018)]:
            p = [(x, y + d, z) for (x, y), z in ((a, toe), (b, toe), (b, head), (a, head))]
            face(p, "fold", side * Y, [((x + 4) / 8, (z - toe) / (head - toe)) for x, y, z in p])
        if tier == 2:
            face(
                [(x, y + d, toe) for (x, y), d in ((a, 0), (b, 0), (b, 0.018), (a, 0.018))],
                "edge",
                -Z,
            )
    for i in range(13):
        x = -4 + (i + 0.5) * pitch
        profile = [(-0.026, -0.197), (-0.016, -0.224), (0.014, -0.224), (0.026, -0.197)]
        if tier == 2:
            profile.insert(2, (0.004, -0.237))
        for (a, b), (c, d) in zip(profile, profile[1:]):
            face(
                [(x + a, b, toe), (x + c, d, toe), (x + c, d, head), (x + a, b, head)],
                "edge",
                -Y,
                [(0.3 + 0.08 * u, v) for u, v in quad],
            )
    # Rolled locks and short retaining tabs visible edge-on.
    for sign in (-1, 1):
        x = 3.946 * sign
        block((x, -0.054, -3.416), (0.068, 0.344, 7.568), "edge", "tu")
        for z in np.linspace(-6.92, 0.02, 7):
            block(
                (x + sign * 0.038, -0.058, z),
                (0.032, 0.114, 0.119),
                "bracket",
                "w" if sign > 0 else "e",
                {"e": "lip", "w": "lip"},
            )
        block((x + sign * 0.034, -0.048, -3.416), (0.021, 0.034, 7.568), "bracket", "tu")
    block((0, -0.062, 0.42), (8, 0.364, 0.12), "cap")


def bolt(x, y, z, tier):
    n = 4 if tier <= 1 else 6

    def ring(r, depth):
        return [
            (x + r * cos(tau * i / n + 0.23), y - depth, z + r * sin(tau * i / n + 0.23))
            for i in range(n)
        ]

    a, b = ring(0.043, 0), ring(0.032, 0.031)
    if tier == 0:
        for j in range(n):
            face([a[j - 1], a[j], (x, y - 0.032, z)], "bolt", -Y)
        return
    face(b, "bolt", -Y)
    for j in range(n):
        face([a[j - 1], a[j], b[j], b[j - 1]], "bolt")


def support(x, z):
    pts = [(-0.196, z - 0.518), (-0.552, z - 0.196), (-0.196, z - 0.196)]
    for s in (-1, 1):
        face([(x + s * 0.046, y, h) for y, h in pts], "bracket", s * X)
    for j in (0, 1, 2):
        a, b = pts[j - 1], pts[j]
        face([(x + s * 0.046, y, h) for s, (y, h) in ((-1, a), (1, a), (1, b), (-1, b))], "bracket")


def wales(tier):
    for i, z in enumerate(levels):
        for s in (-1, 1):
            block((0, -0.393, z + 0.17 * s), (8, 0.424, 0.05), "lip")
        block((0, -0.43, z), (8, 0.048, 0.29), "web" + str(i), "tu")
        for x in ties:
            # Attach the seat to the nearest projecting pan beneath each anchor.
            support(-4 + (int((x + 4) / pitch) + 0.5) * pitch, z)
            block((x, -0.543, z), (0.38, 0.198, 0.375), "bracket", "b", {"f": "plate"})
            for dx in (-0.089, 0.089):
                for dz in (-0.089, 0.089):
                    bolt(x + dx, -0.641, z + dz, tier)
    for x in (-2.48, 1.52):
        for y in (-0.733, -0.612):
            block((x, y, -2.20), (0.31, 0.034, 2.65), "bracket", over={"f": "post"})
        block((x, -0.67, -2.20), (0.047, 0.095, 2.65), "bracket", "fb")


def model(tier):
    curtain(tier)
    wales(tier)


build(model)
