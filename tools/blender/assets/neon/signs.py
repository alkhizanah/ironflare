import math

COLOURS = {
    "teal": (0, 225, 235), "blue": (30, 110, 255), "warm": (255, 140, 40), "pink": (255, 30, 140),
    "yellow": (255, 215, 0), "white": (235, 240, 255), "red": (255, 60, 25), "green": (40, 255, 100),
}


def arc(cx, cy, r, a0, a1, n=20, ry=None):
    ry = r if ry is None else ry

    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def wave():
    out = []

    for k, (y, c) in enumerate(((0.36, "teal"), (0.0, "teal"), (-0.36, "blue"))):
        out.append((c, 0.075, [(-0.78 + 1.56 * i / 36, y + 0.15 * math.sin(i / 36 * 4 * math.pi + k * 0.9)) for i in range(37)]))

    return out


def bowl():
    out = [("warm", 0.085, arc(0, -0.06, 0.66, 180, 360, 24) + [(-0.66, -0.06)]), ("warm", 0.075, [(-0.30, -0.80), (0.30, -0.80)])]

    for x, c in ((-0.30, "white"), (0.0, "pink"), (0.30, "white")):
        out.append((c, 0.06, [(x + 0.07 * math.sin(i / 14 * 2 * math.pi), 0.16 + 0.60 * i / 14) for i in range(15)]))

    return out


def diamond():
    top, mid, low = 0.52, 0.18, -0.72

    return [
        ("pink", 0.08, [(-0.44, top), (0.44, top), (0.76, mid), (0, low), (-0.76, mid), (-0.44, top)]),
        ("pink", 0.05, [(-0.76, mid), (0.76, mid)]),
        ("pink", 0.045, [(-0.76, mid), (-0.40, top), (-0.02, mid), (0.36, top), (0.76, mid)]),
        ("white", 0.05, [(0.36, 0.02), (0.14, -0.26)]),
    ]


def arrow():
    out = []

    for k, c in ((0, "yellow"), (1, "yellow"), (2, "warm")):
        x = -0.56 + 0.46 * k
        out.append((c, 0.10, [(x - 0.10, 0.52), (x + 0.36, 0.0), (x - 0.10, -0.52)]))

    return out


def dots():
    out = []

    for i in range(5):
        for j in range(5):
            if (i * 2 + j) % 4 == 3:
                continue

            k = (i + 4 - j) / 8
            out.append(("pink" if k < 0.36 else "blue" if k < 0.64 else "teal", 0.16 if (i + j) % 2 else 0.115, [(-0.64 + 0.32 * i, -0.64 + 0.32 * j)]))

    return out


def gear():
    pts = []

    for i in range(9):
        a = i * 40

        for r, d in ((0.54, -12), (0.76, -8), (0.76, 8), (0.54, 12)):
            pts.append((r * math.cos(math.radians(a + d + 90)), r * math.sin(math.radians(a + d + 90))))

    return [("warm", 0.075, pts + pts[:1]), ("yellow", 0.07, arc(0, 0, 0.24, 0, 360, 18))]


def cup():
    return [
        ("teal", 0.08, [(-0.48, 0.22), (-0.36, -0.68), (0.26, -0.68), (0.38, 0.22), (-0.48, 0.22)]),
        ("teal", 0.065, arc(0.36, -0.20, 0.28, 82, -112, 14, 0.24)),
        ("pink", 0.06, [(-0.06, 0.24), (0.10, 0.76), (0.34, 0.80)]),
        ("white", 0.05, [(-0.36, -0.06), (0.27, -0.06)]),
    ]


def umbrella():
    rim = []

    for k in range(4):
        rim += arc(-0.555 + 0.37 * k, 0.02, 0.185, 180, 360, 7, -0.10)

    return [
        ("pink", 0.08, arc(0, 0.02, 0.74, 180, 0, 22, 0.66)),
        ("pink", 0.055, rim),
        ("white", 0.06, [(0, -0.02), (0, -0.62)] + arc(0.15, -0.62, 0.15, 180, 360, 9)),
        ("white", 0.06, [(0, 0.68), (0, 0.82)]),
    ]


def bars():
    tall = (0.34, 0.62, 0.92, 0.50, 0.76, 0.28)

    return [("green" if i % 3 else "teal", 0.12, [(-0.65 + 0.26 * i, -0.72), (-0.65 + 0.26 * i, -0.72 + 1.5 * h)]) for i, h in enumerate(tall)]


def ring():
    return [("blue", 0.085, arc(0, 0, 0.72, 0, 360, 36)), ("teal", 0.07, arc(0, 0, 0.42, 0, 360, 26))]


def leaf():
    a = [(-0.50, -0.56), (-0.58, 0.0), (-0.28, 0.44), (0.24, 0.62), (0.62, 0.62), (0.60, 0.18), (0.40, -0.28), (0.0, -0.54), (-0.50, -0.56)]

    return [("green", 0.08, a), ("teal", 0.055, [(-0.74, -0.78), (-0.5, -0.56), (0.0, -0.02), (0.32, 0.32)]), ("teal", 0.05, [(-0.06, -0.08), (0.24, -0.10)]), ("teal", 0.05, [(-0.12, -0.14), (-0.14, 0.20)])]


def coil():
    return [("red", 0.08, [(0.72 * (1 - i / 60) ** 0.8 * math.cos(i / 60 * 5.2 * math.pi), 0.72 * (1 - i / 60) ** 0.8 * math.sin(i / 60 * 5.2 * math.pi)) for i in range(56)])]


FILLS = {
    "wave": [("blue", [(-0.80, 0.10), (-0.40, 0.24), (0.0, 0.10), (0.40, 0.24), (0.80, 0.10), (0.80, -0.62), (-0.80, -0.62)])],
    "bowl": [("red", arc(0, -0.06, 0.62, 180, 360, 20))],
    "diamond": [("pink", [(-0.44, 0.50), (0.44, 0.50), (0.74, 0.18), (0, -0.70), (-0.74, 0.18)])],
    "arrow": [],
    "dots": [],
    "gear": [("red", arc(0, 0, 0.56, 0, 360, 24))],
    "cup": [("teal", [(-0.46, 0.20), (-0.35, -0.66), (0.25, -0.66), (0.36, 0.20)])],
    "umbrella": [("pink", arc(0, 0.02, 0.72, 180, 0, 22, 0.64))],
    "bars": [],
    "ring": [("pink", arc(0, 0, 0.22, 0, 360, 20)), ("teal", arc(0, 0, 0.01, 0, 360, 8))],
    "leaf": [("green", [(-0.50, -0.56), (-0.58, 0.0), (-0.28, 0.44), (0.24, 0.62), (0.62, 0.62), (0.60, 0.18), (0.40, -0.28), (0.0, -0.54)])],
    "coil": [],
}
PANELS = {"wave": (0, 14, 58), "bowl": (52, 8, 6), "diamond": (44, 0, 44), "arrow": (48, 16, 0), "dots": (18, 4, 54), "gear": (50, 6, 14), "cup": (0, 26, 48), "umbrella": (50, 0, 36), "bars": (0, 38, 30), "ring": (0, 8, 56), "leaf": (0, 36, 20), "coil": (54, 4, 20)}
SIGNS = {f.__name__: f() for f in (wave, bowl, diamond, arrow, dots, gear, cup, umbrella, bars, ring, leaf, coil)}
SIGNS = {n: [(c, w * (1.0 if n == "dots" or len(p) == 1 else 1.0 if n == "bars" else 1.75), p) for c, w, p in v] for n, v in SIGNS.items()}
SHEETS = (("wave", "bowl", "diamond", "arrow"), ("dots", "gear", "cup", "umbrella"), ("bars", "ring", "leaf", "coil"))
PLACE = {n: (22 if s == 0 else 23 if s == 1 else 27, k % 2, k // 2) for s, row in enumerate(SHEETS) for k, n in enumerate(row)}
