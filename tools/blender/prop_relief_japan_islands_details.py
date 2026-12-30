"""Additional desktop relief for the same unmodified Japan and Islands asset kits."""

import sys
from pathlib import Path

import numpy as np

from prop_relief_japan_islands import bake, boards, fold, ramp, ridge, stud, tiles

models = {
    201: "islands/arch.hd.glb",
    203: "islands/barrel.hd.glb",
    212: "islands/crates.hd.glb",
    215: "islands/cube1c.hd.glb",
    217: "islands/cube2.hd.glb",
    218: "islands/cube2b.hd.glb",
    220: "islands/cube3.hd.glb",
    222: "islands/dome1.hd.glb",
    223: "islands/dome2.hd.glb",
    235: "islands/outcrop.hd.glb",
    255: "japan/apartment.hd.glb",
    256: "japan/awning.hd.glb",
    259: "japan/bed.hd.glb",
    260: "japan/bench.hd.glb",
    269: "japan/corner.hd.glb",
    270: "japan/crate.hd.glb",
    276: "japan/guardrail.hd.glb",
    278: "japan/konbini.hd.glb",
    284: "japan/meter.hd.glb",
    288: "japan/parlour.hd.glb",
    289: "japan/planter.hd.glb",
    290: "japan/pole.hd.glb",
    291: "japan/postbox.hd.glb",
    293: "japan/ramen.hd.glb",
    294: "japan/rock.hd.glb",
    296: "japan/shop3.hd.glb",
    300: "japan/stairs.hd.glb",
    301: "japan/stonefence.hd.glb",
    307: "japan/wide.hd.glb",
}


def plane(x, y):
    return 0.31 * np.cos(
        x * 0.22 + np.sin(y * 0.012) + 0.39 * np.sin(x * 0.31 + y * 0.04)
    ) + 0.12 * np.cos(x * 0.82 + 0.74 * np.sin(0.034 * y + 0.16 * x))


def plaster(x, y):
    a = x + 0.38 * y + 8.3 * np.sin(y * 0.039) + 6 * np.cos(0.024 * x + 0.011 * y)
    b = y - 0.22 * x + 6.9 * np.sin(x * 0.024) + 4.6 * np.cos(0.043 * y - 0.017 * x)
    return 0.125 * ridge(fold(a + 1.8 * np.sin(0.22 * b), 27), 6, 3) * ridge(
        fold(b, 51), 15, 12
    ) + 0.105 * ridge(fold(b + 0.82 * np.cos(0.26 * a), 17), 4, 2) * ridge(
        fold(a, 29), 8, 6
    )


def door(x, y, w):
    a = fold(x, w)
    return plane(x, y) - 1.12 * ridge(a, 1.85, 3.4) + stud(a - 8, fold(y, 158), 3)


def louvres(x, y, pitch):
    b = fold(y, pitch)
    return 0.102 * pitch * (
        ramp((b + pitch * 0.5) / pitch) - ramp((b + 1.55) / 3.1)
    ) + 0.5 * ridge(b + 2, 1.6, 2)


def inset(x, y, rx, ry):
    d = np.maximum(abs(x) - rx, abs(y) - ry)
    return (
        -1.4 * ramp((2 - d) / 5)
        + 1.06 * ridge(d - 3, 2.5, 3.2)
        + 0.64 * ridge(d + 6, 1.8, 3)
    )


def hinge(x, y):
    return 1.18 * ridge(x, 35, 3) * ridge(y, 7, 3) + stud(abs(x) - 24, y, 3.9)


def shutter(x, y, pitch):
    d = fold(y, pitch)
    return (
        0.89 * ridge(d - 2.6, 2, 2.4)
        - 0.62 * ridge(d, 0.92, 1.72)
        + 0.28 * np.cos(2 * np.pi * d / pitch)
    )


def cast(x, y, pitch, row):
    a = fold(x, pitch)
    b = fold(y, row)
    r = np.hypot(abs(a) - pitch * 0.32, abs(b) - row * 0.36)
    return (
        -0.93 * ridge(a, 1.35, 2.8)
        - 0.8 * ridge(b, 1.2, 2.4)
        - 1.26 * ridge(r, 4.6, 2.6)
        + 0.42 * ridge(r, 2, 2)
        + 0.34 * plaster(x, y)
    )


def stone(seed, radius, amount):
    def sample(x, y):
        h = np.zeros((y.size, x.size), "f4")
        rng = np.random.default_rng(seed)
        extent = int(np.ceil(radius * 2)) + 1

        for i in range(amount):
            cx = rng.integers(extent, x.size - extent)
            cy = rng.integers(extent, y.size - extent)
            left = slice(cx - extent, cx + extent + 1)
            top = slice(cy - extent, cy + extent + 1)
            u = x[:, left] - x[0, cx]
            v = y[top, :] - y[cy, 0]
            theta = rng.uniform(-1.12, 0.75)
            a, b = np.sin(theta), np.cos(theta)
            p, q = a * u + b * v, b * u - a * v
            r = rng.uniform(1.5, radius)
            d = np.maximum(
                np.maximum(abs(p), abs(q) * rng.uniform(1.3, 3.6)),
                abs(0.65 * p + 1.3 * q),
            )
            h[top, left] -= 0.2 * r * ramp((r - d) / (0.64 * r))
        return h

    return sample


def relief(k, patch):
    if k == 201:
        for a in [1860, 1964]:
            patch((a, 32, a + 56, 232), lambda x, y: louvres(x, y - 36, 22))
        patch((868, 699, 1261, 1344), stone(k, 6, 870))
        patch((10, 16, 1675, 664), plaster)
    if k == 203:
        for top in [140, 584]:
            patch(
                (6, top, 635, top + 431),
                lambda x, y: plane(x, y) + 0.62 * ridge(fold(x - 18, 47.85), 3, 4),
            )
        patch(
            (4, 30, 571, 133),
            lambda x, y: (
                stud(fold(x - 20, 52), fold(y - 48, 34), 4.8)
                + 0.8 * ridge(fold(y - 31, 34), 2, 3)
            ),
        )
        patch((679, 215, 953, 488), lambda x, y: boards(x, y - 269, 54))
    if k == 212:
        patch(
            (8, 191, 411, 502), lambda x, y: boards(x - 28, y - 321, 32) + plane(y, x)
        )
        patch(
            (11, 536, 348, 914), lambda x, y: boards(y - 29, x - 44, 31.2) + plane(x, y)
        )
        patch(
            (479, 644, 903, 1003),
            lambda x, y: boards(x - 54, y - 686, 54.2) + plane(y, x),
        )
        patch(
            (478, 408, 756, 630),
            lambda x, y: plane(x, y) + stud(fold(x, 31), fold(y - 425, 184), 3.5),
        )
    if k == 215:

        def panel(x, y):
            a = fold(x - 1872, 104)
            d = np.minimum(
                np.minimum(abs(y - 845) - 70, abs(y - 1016) - 38), abs(y - 1169) - 72
            )
            return inset(a, d, 36, 0) + 0.55 * plane(x, y)

        patch((1808, 735, 2036, 1265), panel)
        patch(
            (1807, 1281, 2016, 1595),
            lambda x, y: (
                hinge(fold(x - 1854, 104), fold(y - 1329, 189)) + 0.65 * plane(x, y)
            ),
        )
        patch((10, 12, 1798, 702), plaster)
    if k == 217:
        patch((647, 1009, 855, 1430), lambda x, y: door(x - 674, y - 1040, 37.5))
        patch(
            (1924, 6, 2008, 482),
            lambda x, y: (
                hinge(x - 1953, abs(fold(y - 139, 241)) - 88) + 0.64 * plane(x, y)
            ),
        )
        patch((8, 11, 1877, 980), plaster)
    if k == 218:
        for x0 in (893, 1001):
            patch((x0, 1015, x0 + 76, 1445), lambda x, y: louvres(x, y - 1036, 13.48))
        patch((649, 1010, 864, 1466), lambda x, y: door(x - 690, y - 1045, 37.4))
        patch((14, 15, 1902, 990), plaster)
    if k == 220:
        patch((8, 1165, 194, 1517), lambda x, y: door(x - 36, y - 1201, 31.5))
        for a in (194, 581):
            patch(
                (a, 1168, a + 121, 1399),
                lambda x, y, a=a: (
                    plane(x, y) + hinge(fold(x - a - 31, 63), fold(y - 1192, 91))
                ),
            )
        patch((4, 12, 2011, 691), plaster)
    if k == 222:

        def panel(x, y):
            a = fold(x - 60, 82)
            d = np.minimum(
                np.minimum(abs(y - 837) - 77, abs(y - 991) - 17), abs(y - 1077) - 56
            )
            return inset(a, d, 29, 0) + 0.53 * plane(x, y)

        patch((9, 744, 191, 1140), panel)
        patch((340, 1053, 415, 1231), lambda x, y: louvres(x, y - 1075, 27.8))
        patch((506, 8, 2039, 581), plaster)
    if k == 223:
        patch((1829, 8, 1992, 680), lambda x, y: door(x - 1853, y - 31, 36.8))
        patch((1874, 928, 1923, 1087), lambda x, y: louvres(x, y - 935, 13.9))
        patch((13, 9, 1813, 931), plaster)
    if k == 235:
        patch((0, 0, 1024, 1024), stone(k, 8.4, 2422))
    if k == 255:
        for top in [11, 358, 710]:
            patch(
                (10, top, 1509, top + 303),
                lambda x, y, top=top: cast(x - 53, y - top, 190, 152),
            )
    if k == 256:

        def fabric(x, y, p):
            b = fold(y, p)
            return (
                0.57 * ridge(b, 3, 3)
                + 0.47 * ridge(b - 1, 1, 1.6) * ridge(fold(x, 6), 1.9, 1.5)
                + 0.88 * np.cos(2 * np.pi * b / p)
            )

        patch((14, 10, 243, 1011), lambda x, y: fabric(x, y - 94, 83.8))
        patch((385, 177, 666, 1008), lambda x, y: fabric(x, y - 240, 71.1))
    if k == 259:
        patch(
            (6, 4, 597, 379),
            lambda x, y: plane(y, x) + stud(fold(x - 21, 466), fold(y - 32, 94), 4),
        )
        patch(
            (614, 194, 1010, 381),
            lambda x, y: plane(x, y) + stud(fold(x - 649, 98), fold(y - 219, 143), 4.5),
        )
    if k == 260:
        for a, b in [(7, 42), (50, 89), (100, 326), (336, 385), (395, 444), (455, 651)]:
            patch(
                (a, 322, b, 982),
                lambda x, y, a=a: plane(x, y) + 0.45 * ridge(fold(x - a, 16), 1.5, 2.6),
            )
        patch((7, 321, 42, 980), lambda x, y: stud(x - 24, abs(y - 651) - 267, 7.2))
    if k == 269:
        patch((308, 1204, 572, 1450), lambda x, y: shutter(x, y - 1221, 8.5))
        patch(
            (222, 1646, 1225, 1758), lambda x, y: tiles(x - 277, y - 1681, 59.83, 39.5)
        )
        patch((12, 9, 1998, 1156), lambda x, y: cast(x - 7, y - 9, 272, 194))
    if k == 270:
        for top in (388, 439, 489, 555):
            patch(
                (11, top - 17, 403, top + 20),
                lambda x, y, top=top: (
                    plane(y, x) + stud(abs(x - 200) - 181, y - top, 4.4)
                ),
            )
        patch(
            (428, 298, 757, 580),
            lambda x, y: plane(x, y) + stud(fold(x - 448, 76), abs(y - 441) - 111, 4.1),
        )
        patch(
            (4, 621, 227, 1011),
            lambda x, y: plane(x, y) + stud(fold(x - 16, 31), abs(y - 815) - 166, 3.8),
        )
    if k == 276:

        def galvanised(x, y):
            b = fold(y - 421, 114.65)
            return (
                1.92 * ridge(abs(b) - 24, 7, 8)
                - 0.63 * ridge(abs(b) - 11, 3, 4)
                + stud(fold(x - 26, 221), b - 56, 6)
            )

        patch((7, 423, 341, 988), galvanised)
        patch((356, 662, 687, 761), lambda x, y: galvanised(x - 45, y - 10))
    if k == 278:
        patch((374, 543, 1044, 989), lambda x, y: shutter(x, y - 564, 14.56))
        patch(
            (212, 1919, 1228, 2025), lambda x, y: tiles(x - 246, y - 1953, 62.7, 36.5)
        )
        patch((8, 7, 1580, 513), lambda x, y: cast(x - 48, y - 9, 264, 206))
    if k == 284:

        def meter(x, y):
            r = np.hypot(x - 428, y - 452)
            vent = fold(y - 550, 24.6)
            return (
                1.2 * ridge(r - 40, 3, 3)
                + 0.71 * ridge(r - 31, 1.7, 2)
                + ridge(x - 448, 58, 6)
                * ridge(y - 575, 35, 5)
                * (1.43 * ridge(vent + 4, 3, 4) - ridge(vent, 2, 3))
                + stud(abs(x - 452) - 99, abs(y - 496) - 124, 4.5)
            )

        patch((340, 360, 565, 641), meter)
        patch((280, 665, 534, 953), lambda x, y: meter(x + 46, y - 301))
    if k == 288:
        patch((428, 9, 1434, 976), lambda x, y: cast(x - 418, y - 15, 169.6, 321))
        patch(
            (1044, 1029, 1987, 1470), lambda x, y: cast(x - 1048, y - 1029, 159.3, 213)
        )
    if k == 289:
        patch((6, 7, 1016, 415), stone(k, 4.4, 884))
        patch(
            (6, 7, 1016, 415),
            lambda x, y: 1.5 * ridge(y - 126, 5, 6) + 0.87 * ridge(y - 353, 4, 5),
        )
    if k == 290:
        patch(
            (114, 1209, 560, 2033),
            lambda x, y: (
                plane(x, y)
                + 1.08 * ridge(fold(x + 1.5 * np.sin(y * 0.032), 59), 2.3, 4)
            ),
        )
        patch(
            (120, 853, 653, 1065),
            lambda x, y: plane(x, y) + stud(fold(x - 212, 202), y - 958, 8.5),
        )
        patch(
            (586, 1439, 830, 2035),
            lambda x, y: plane(x, y) + stud(abs(x - 706) - 73, fold(y - 1560, 235), 8),
        )
    if k == 291:
        patch(
            (10, 747, 374, 986),
            lambda x, y: (
                inset(x - 287, y - 911, 78, 77)
                + stud(abs(x - 285) - 69, abs(y - 910) - 68, 3.4)
            ),
        )
        patch(
            (6, 485, 376, 732),
            lambda x, y: (
                1.2 * ridge(abs(x - 190) - 174, 3, 5)
                + 1.2 * ridge(abs(y - 609) - 105, 3, 5)
            ),
        )
        patch(
            (196, 30, 343, 160),
            lambda x, y: stud(abs(x - 270) - 60, abs(y - 96) - 50, 4.4),
        )
    if k == 293:
        patch((6, 337, 425, 403), lambda x, y: door(x, y - 349, 53.8))
        patch(
            (5, 8, 523, 225),
            lambda x, y: plane(y, x) + stud(abs(x - 260) - 236, fold(y - 37, 65), 4),
        )
        patch((870, 757, 1001, 916), lambda x, y: door(x - 878, y - 778, 33.5))
        patch(
            (12, 526, 584, 909),
            lambda x, y: (
                0.98 * ridge(abs(y - 718) - 172, 3, 4)
                + 0.54 * ridge(fold(x, 6), 1.54, 2) * ridge(abs(y - 718) - 172, 1.5, 2)
            ),
        )
    if k == 294:
        patch((3, 203, 1016, 472), stone(k, 6, 1130))
        patch((3, 827, 1016, 1022), stone(k + 1, 5.8, 865))
    if k == 296:
        for y0 in (9, 488, 907, 1330):
            patch(
                (11, y0, 1222, y0 + 377),
                lambda x, y, y0=y0: cast(x - 8, y - y0, 206, 185),
            )
    if k == 300:

        def step(x, y):
            a = fold(y - 897, 72)
            return -1.12 * ridge(fold(a, 5.9), 1.22, 2.2) * ridge(
                a + 10, 9, 3
            ) + 1.55 * ridge(a, 3.3, 4)

        patch((7, 857, 271, 1123), step)
        patch((205, 1061, 462, 1318), lambda x, y: step(x, y - 203))
        patch((1722, 202, 1907, 1961), lambda x, y: cast(x - 1722, y - 193, 173, 291))
    if k == 301:
        for box in [
            (4, 6, 232, 1019),
            (255, 136, 426, 1013),
            (445, 181, 753, 1010),
            (817, 39, 977, 845),
        ]:
            patch(box, stone(k + box[0], 4.9, 642))
    if k == 307:
        patch((8, 1677, 1176, 2041), lambda x, y: tiles(x - 13, y - 1715, 33.33, 41.68))
        patch((1207, 1219, 1713, 1564), lambda x, y: shutter(x, y - 1244, 15.7))
        patch((7, 575, 1178, 1297), lambda x, y: cast(x - 10, y - 571, 201, 181))


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Keep a pristine source directory")
    for k, name in models.items():
        bake(k, source / name, output / name, relief)
