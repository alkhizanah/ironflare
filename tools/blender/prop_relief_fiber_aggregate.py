"""Bake geometry for the Construction and Islands fiber and gravel surfaces.
Supply pristine desktop props as the first argument, and a new directory as the second.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from prop_relief_japan_islands import bake, fold, ramp, ridge

models = {
    44: "construction/bag.hd.glb",
    72: "construction/sand.hd.glb",
    73: "construction/sandbags.hd.glb",
    79: "construction/spoil.hd.glb",
    225: "islands/hay.hd.glb",
    226: "islands/haystack.hd.glb",
    233: "islands/nets.hd.glb",
    245: "islands/sack.hd.glb",
}


def albedo(src):
    data = src.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    model = json.loads(data[20 : length + 20])
    tex = model["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    view = model["bufferViews"][
        model["images"][model["textures"][tex]["source"]]["bufferView"]
    ]
    start = length + 28 + view.get("byteOffset", 0)
    im = Image.open(io.BytesIO(data[start : start + view["byteLength"]])).convert("L")
    if im.size != (1024, 1024):
        raise ValueError(src)
    return im


def weave(x, y, pitch):
    a = x + 0.48 * np.sin(y * 0.094 + 0.013 * x) + 0.31 * np.cos(x * 0.104 + y * 0.07)
    b = y + 0.52 * np.cos(x * 0.08 - 0.079 * y) + 0.18 * np.sin(y * 0.153)
    warp = np.cos(np.pi * a / pitch)
    weft = np.cos(np.pi * b / pitch)
    over = warp * weft
    return np.maximum(warp * warp + 0.33 * over, weft * weft - 0.33 * over)


def stitches(d, t, step):
    q = fold(t, step)
    return 0.49 * ridge(d - q * 0.18, 0.8, 1.36) * ridge(
        q, step * 0.33, 1.38
    ) - 0.22 * ridge(abs(q) - step * 0.43, 0.59, 1.12) * ridge(d, 1.1, 1.2)


def cord(x, y, step):
    a = y - 0.68 * x + 0.41 * np.sin(x * 0.72 + 0.09 * y)
    return 0.24 * np.cos(a * 2 * np.pi / step) + 0.09 * np.cos(
        6 * np.pi * a / step + 0.43 * x
    )


def relief_points(x, y, centers, design, radius):
    h = np.zeros((y.size, x.size), "f4")
    v, u = np.mgrid[-radius : radius + 1, -radius : radius + 1].astype("f4") * 0.5
    l, t = int(x.min()), int(y.min())
    for z in range(0, len(centers), 64):
        fields = centers[z : z + 64].T[:, :, None, None]
        px, py = fields[0], fields[1]
        i = ((px - l + u) * 2).astype("i4")
        j = ((py - t + v) * 2).astype("i4")
        a = design(u, v, *fields[2:])
        live = (i >= 0) & (i < x.size) & (j >= 0) & (j < y.size) & (a > 0.001)
        np.maximum.at(h, (j[live], i[live]), a[live])
    return h


def gravel(im, box, scale):
    source = im.crop(box)
    image = np.asarray(source, "f4")
    surround = np.asarray(source.filter(ImageFilter.GaussianBlur(5)), "f4")
    local = np.asarray(source.filter(ImageFilter.GaussianBlur(1.65)), "f4")
    high = np.asarray(source.filter(ImageFilter.MaxFilter(5)), "f4")
    j, i = np.nonzero(
        (image == high) & (image > surround + 53) & (local > surround + 11)
    )
    i = i.astype("i4")
    j = j.astype("i4")
    m = (i > 7) & (j > 7) & (i < image.shape[1] - 8) & (j < image.shape[0] - 8)
    i = i[m]
    j = j[m]
    v, u = np.mgrid[-6:7, -6:7].astype("f4")
    weights = ramp(
        (
            image[j[:, None, None] + v.astype("i4"), i[:, None, None] + u.astype("i4")]
            - surround[j, i, None, None]
            - 19
        )
        / 50
    )
    weights *= ramp((39 - u * u - v * v) / 24)

    def integrate(values):
        return values.sum((1, 2))

    mass = integrate(weights) + 0.01
    a = integrate(weights * u) / mass
    b = integrate(weights * v) / mass
    p = u - a[:, None, None]
    q = v - b[:, None, None]
    angle = 0.5 * np.arctan2(
        integrate(2 * p * q * weights), integrate((p * p - q * q) * weights)
    )
    stones = np.array(
        [
            i + box[0],
            j + box[1],
            a,
            b,
            angle,
            np.clip(np.sqrt(mass / np.pi) * 1.06, 1.24, 5.72),
        ],
        "f4",
    ).T

    def clast(u, v, ax, ay, t, r):
        c = np.cos(t)
        s = np.sin(t)
        p = (u - ax) * c + (v - ay) * s
        q = (v - ay) * c - (u - ax) * s
        d = np.maximum.reduce(
            [
                abs(0.8 * p + 0.51 * q),
                abs(0.62 * p - 0.97 * q),
                abs(q + 0.09 * p),
                abs(0.84 * p),
            ]
        )
        return scale * r * ramp((r - d) / (0.81 * r)) * (1 - 0.17 * p / r)

    return lambda x, y: relief_points(x, y, stones, clast, 14)


def straw(im, box, sideways=False):
    layer = im.crop(box)
    v = np.asarray(layer, "f4")
    local = np.asarray(layer.filter(ImageFilter.GaussianBlur(3)), "f4")
    contrast = v - local
    bright = np.asarray(layer.filter(ImageFilter.MaxFilter(5)), "f4")
    j, i = np.nonzero((v == bright) & (contrast > 58))
    m = (i > 10) & (j > 10) & (i < v.shape[1] - 11) & (j < v.shape[0] - 11)
    i = i[m]
    j = j[m]
    directions = np.linspace(-0.84, 0.84, 11) + (np.pi * 0.5 if sideways else 0)
    scores = []
    for a in directions:
        offsets = np.arange(-8, 9, 2)
        ix = i[:, None] + np.rint(offsets * np.sin(a)).astype("i4")
        iy = j[:, None] + np.rint(offsets * np.cos(a)).astype("i4")
        scores.append(contrast[iy, ix].clip(-22, 80).mean(1))
    score = np.max(scores, axis=0)
    angle = directions[np.argmax(scores, axis=0)]
    stems = np.array([i + box[0], j + box[1], angle, score], "f4").T[score > 30]

    def stem(u, v, t, s):
        p = u * np.sin(t) + v * np.cos(t)
        q = u * np.cos(t) - v * np.sin(t) + 0.005 * p * p
        r = 0.73 + 0.004 * s
        return (
            (0.27 + 0.005 * s)
            * ramp(1.2 - (q / r) ** 2)
            * ramp((9.9 - abs(p)) / 3.8)
            * (0.89 + 0.11 * ridge(p - 2, 1, 1.4))
        )

    return lambda x, y: relief_points(x, y, stems, stem, 21)


def excavation(x, y):
    rng = np.random.default_rng(72)
    cx = rng.integers(579, 813, 3900)
    cy = rng.integers(497, 773, 3900)
    size = rng.uniform(0.48, 1.36, 3900)
    grains = np.column_stack((cx, cy, size)).astype("f4")

    def grit(u, v, s):
        a = np.maximum(abs(u) + 0.3 * abs(v), 0.8 * abs(v - u * 0.3))
        return 0.39 * s * ramp((1.45 * s - a) / (1.19 * s))

    h = relief_points(x, y, grains, grit, 5)
    d = x + 0.16 * (y - 626) - 624
    a = ridge(d, 29, 52) * ridge(y - 630, 106, 68)
    b = ridge(x - 690, 70, 52) * ridge(y - 539, 22, 47)
    c = ridge(x - 700, 66, 36) * ridge(y - 687, 69, 57)
    return h * np.maximum.reduce(np.broadcast_arrays(a, b, 0.75 * c))


def mesh_cord(im, box):
    sample = im.crop(box)
    base = np.asarray(sample.filter(ImageFilter.GaussianBlur(2.1)), "f4")
    levels = np.asarray(sample, "f4")
    cross = ramp((levels - base + 9) / 46) * ramp((base - 7) / 22)
    curve = Image.fromarray(cross).resize(
        (2 * sample.width + 1, 2 * sample.height + 1), Image.Resampling.BICUBIC
    )
    midline = np.asarray(curve, "f4")

    def surface(x, y):
        return (0.49 + 0.11 * np.cos(1.89 * x + 1.4 * y)) * ramp(midline)

    return surface


def sculpt(k, patch, im):
    if k == 44:

        def canvas(x, y):
            u = fold(x - 220, 439)
            v = fold(y - 21, 431.5)
            a = abs(u) - 171
            return (
                0.115 * weave(x, y, 3.98)
                + 0.89 * ridge(a, 4, 4)
                - 0.42 * ridge(abs(a) - 4.6, 1.35, 2.3)
                + stitches(abs(a) - 1.8, y, 6)
                + 0.61 * ridge(v, 3, 5)
                + stitches(v - 3, x, 6)
            )

        patch((4, 4, 878, 863), canvas)

        def handle(x, y):
            u = x - 922
            v = abs(y - 451) - 364
            return (
                0.53 * np.cos((x - 897) * np.pi / 4)
                + stitches(abs(u) - 28, y, 5)
                + stitches(abs(v) - 70, x, 5)
                + stitches(abs(u) - abs(v) * 0.405, y, 5) * ridge(v, 68, 3)
            )

        patch((884, 5, 962, 897), handle)
        box = (573, 875, 864, 1015)
        patch(box, gravel(im, box, 0.19))
    if k in (72, 79):
        box = (1, 1, 1023, 957 if k == 72 else 1023)
        patch(box, gravel(im, box, 0.29 if k == 72 else 0.24))
    if k == 72:
        patch((561, 476, 841, 789), excavation)
    if k == 73:

        def jute(x, y):
            u = fold(x - 84, 170)
            w = fold(y - 36, 72)
            v = (
                y
                + 0.78 * np.sin(0.059 * x + 0.23 * w)
                + 0.41 * np.cos(0.044 * x - 0.17 * w)
            )
            return (
                0.13 * weave(x + 0.39 * np.sin(y * 0.08), v, 2.19)
                + 0.16 * ridge(abs(u) - 74, 2.4, 3.7)
                + 0.43 * stitches(abs(u) - 74, v, 4.8)
            )

        for box in [(3, 3, 1019, 573), (3, 579, 677, 646), (3, 653, 1019, 1019)]:
            patch(box, jute)
    if k == 225:
        for box, side in [((4, 157, 932, 605), False), ((4, 619, 481, 881), True)]:
            patch(box, straw(im, box, side))
        patch((947, 5, 1015, 844), lambda x, y: cord(x, y, 6.3))
    if k == 226:
        for box in [(5, 6, 918, 92), (6, 205, 959, 754)]:
            patch(box, straw(im, box))
        patch((969, 7, 1003, 246), lambda x, y: cord(x, y, 6.6))
    if k == 233:

        def net(x, y):
            u = fold(x - 7, 48.12)
            v = fold(y - 7, 48.12)
            cross = np.cos(np.pi * (x - 7) / 48.12) * np.cos(np.pi * (y - 7) / 48.12)
            a = 1.14 * ridge(u, 2.41, 3.4) + ridge(u, 2.35, 1.9) * cord(x, y, 4.3)
            b = 1.14 * ridge(v, 2.41, 3.4) + ridge(v, 2.35, 1.9) * cord(y, x, 4.3)
            return np.maximum(
                a * (1 + 0.35 * cross), b * (1 - 0.35 * cross)
            ) + 0.58 * ridge(np.hypot(u, v), 3.88, 2)

        patch((2, 2, 300, 300), net)
        patch((307, 4, 340, 719), lambda x, y: cord(x, y, 8.5))
        for box in [(359, 8, 981, 550), (8, 310, 267, 542), (357, 582, 741, 886)]:
            patch(box, mesh_cord(im, box))
    if k == 245:

        def burlap(x, y):
            s = x - 184
            t = fold(y - 9, 376)
            return (
                0.148
                * weave(
                    x + 0.75 * np.sin(0.058 * y) + 1.9 * np.sin(0.012 * y + 0.037 * x),
                    y + 0.91 * np.cos(0.051 * x) + 1.4 * np.cos(0.043 * y - 0.024 * x),
                    3.08,
                )
                + 1.1 * ridge(s, 4.8, 4.5)
                - 0.54 * ridge(s, 1.25, 2)
                + stitches(abs(s) - 3, y, 6.4)
                + 0.54 * ridge(t, 4, 4)
                + stitches(t - 2, x, 6.2)
            )

        patch((3, 2, 825, 390), burlap)
        patch((841, 4, 953, 580), lambda x, y: cord(-x, y, 8.9))


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Keep a pristine source directory")
    for key, name in models.items():
        sourcefile = source / name
        image = albedo(sourcefile)
        bake(
            f"{key:03}",
            sourcefile,
            output / name,
            lambda k, p, image=image: sculpt(int(k), p, image),
        )
