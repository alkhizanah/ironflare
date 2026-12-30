"""Rebuild 13 Frontier facade props from round-west-20261230/frontier.

Run python tools/blender/frontier_joinery.py INPUT_FRONTIER OUTPUT_FRONTIER [--check].
Requires Pillow, NumPy, libjpeg-turbo jpegtran with -drop and a writable TMPDIR.
The pre-existing full-resolution atlas outside the edited 16x16 JPEG blocks
remains lossless. Use separate directories for the input and output.
"""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile
import numpy as np
from PIL import Image
from alpine_frontier_relief import buf, decode, encode, get, put, texture, unit

SOURCES = {
    "pane": "5b202150426b80e773ef",
    "casement": "4c4a826a8470e320a040",
    "portal": "2afddb55bf70d3e9ee4c",
    "cornice": "b0fcc6676b281f3a2ff0",
    "house_0": "431983f3b1fc9bd1cb54",
    "house_1": "1819d844d93f3ed07db7",
    "house_10": "c20965ba649ea77fe81e",
    "house_11": "6f07aa21462ca25957c9",
    "house_3": "adadcacae181028c6d8a",
    "house_4": "58871020e5df42010401",
    "house_6": "4d47cba293b9b9eff956",
    "house_7": "f33830f542357d4b48de",
    "house_8": "e0dc853a0e7ab8829ffb",
}
# Atlas pixels, alternating edges of clear lights between wooden sash bars.
SASH = ([41, 136, 149, 245, 283, 379, 393, 487], [49, 191, 204, 358, 379, 533, 546, 683])
WINDOWS = {
    "pane": [SASH],
    "casement": [SASH],
    "house_0": [
        ([797, 836, 841, 878, 893, 931, 936, 973], [1332, 1387, 1392, 1450, 1460, 1519, 1525, 1577]),
        ([1379, 1422, 1427, 1468, 1473, 1517], [1331, 1381, 1386, 1442, 1449, 1504, 1509, 1558]),
        ([1559, 1614, 1619, 1676], [1331, 1381, 1386, 1442, 1449, 1504, 1509, 1558]),
    ],
    "house_1": [([1620, 1750, 1760, 1886, 1896, 2026], [427, 712])],
    "house_10": [
        ([824, 926, 937, 1037], [1245, 1369, 1380, 1503]),
        ([1196, 1274, 1285, 1363], [1246, 1342, 1354, 1450]),
    ],
    "house_11": [
        ([1330, 1422, 1436, 1527], [588, 685, 697, 796]),
        ([1726, 1813, 1826, 1914], [585, 661, 675, 751]),
    ],
    "house_3": [
        ([296, 395, 406, 505], [1181, 1343, 1357, 1518]),
        ([540, 680, 690, 829], [1181, 1319, 1333, 1470]),
    ],
    "house_4": [
        ([415, 563, 577, 723], [1000, 1138, 1150, 1289]),
        ([1719, 1818, 1830, 1929], [1001, 1094, 1106, 1199]),
    ],
    "house_6": [
        ([1590, 1645, 1655, 1707, 1716, 1772], [942, 1004, 1012, 1072, 1081, 1142, 1151, 1212]),
        ([1590, 1709, 1719, 1836, 1846, 1965], [1244, 1363, 1374, 1495]),
    ],
    "house_7": [
        ([15, 117, 131, 232], [1009, 1137, 1151, 1279]),
        ([1676, 1761, 1773, 1850, 1863, 1946], [541, 700, 714, 871]),
    ],
    "house_8": [([1393, 1459, 1467, 1534, 1542, 1604], [933, 1038, 1052, 1156])],
}


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, f):
    return a + (b - a) * f[..., None]


def grid(w, h):
    y, x = np.ogrid[:h, :w]
    return x.astype("f4"), y.astype("f4")


def glass(rgb, height, xs, ys, style):
    # Cool rolled glass keeps the engine's grazing sky reflection. Behind it,
    # narrow gathered curtains vary per building and stay continuous across bars.
    for i, (x0, x1) in enumerate(zip(xs[::2], xs[1::2])):
        for k, (y0, y1) in enumerate(zip(ys[::2], ys[1::2])):
            patch = np.s_[y0:y1, x0:x1]
            old = rgb[patch]
            w, h = x1 - x0, y1 - y0
            x, y = grid(w, h)
            u = (x + x0 - xs[0]) / (xs[-1] - xs[0])
            v = (y + y0 - ys[0]) / (ys[-1] - ys[0])
            d = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
            swing = np.sin(1.6 * style + 3.1 * i + 4.2 * k)
            taper = np.minimum(u, 1 - u) - 0.045 * np.cos(v * 5 + style)
            folds = np.sin(taper * 121 + v * 2) + 0.42 * np.sin(taper * 229 - v * 2.4)
            fabric = smooth((0.21 - 0.05 * np.sin(2 * style) - taper) * 52) * (0.73 + 0.27 * folds)
            # Pull a different dressing behind different fronts. Bare stores
            # and the loft keep a clear view. Other panes use a low cafe
            # curtain or an uneven pair gathered at the sash.
            if style in (0, 5, 6, 7, 9, 12, 14):
                fabric = 0 * folds
            elif style in (8, 11):
                hem = 0.56 + 0.012 * np.sin(29 * u)
                fabric = smooth((v - hem) * 110) * (0.84 + 0.28 * folds)
            else:
                fabric *= 0.92 - 0.32 * smooth((u - 0.39) * 6)
            # Reduce the broad, stretched blotches on the old dark glazing.
            sky = smooth((0.69 - v) * 1.69)
            room = np.array([21, 20, 21]) + np.array([34, 27, 18]) * fabric[..., None]
            shine = np.array([20, 31, 47]) * sky[..., None]
            colour = 0.38 * old + 0.62 * (room + shine) + 3.6 * swing
            dirt = 0.7 * np.sin(x * 0.24 + style) + 0.7 * np.sin(x * 0.13 + y * 0.019)
            colour += ((smooth((y - h + 11 + dirt) / 11) * 5.4) + dirt)[..., None]
            # Shadow of the projecting muntins, a fine stepped putty line
            # and a meniscus along the glass. Apply the corresponding relief.
            shadow = smooth((5.5 - np.minimum(x, y)) / 5.5)
            putty = smooth((1.8 - d) / 1.48)
            colour *= 1 - 0.31 * shadow[..., None]
            colour = mix(colour, np.array([110, 96, 78]), 0.44 * putty)
            rgb[patch] = mix(old, colour, smooth((d + 0.6) / 1.5))
            height[patch] -= 1.74 * smooth(d / 3.6) + 0.27 * np.exp(-(((d - 4) / 1.52) ** 2))


def hardware(rgb, height):
    # A forged escutcheon and ring pull on each of the double entrance doors.
    for u in (209, 302):
        patch = np.s_[312:449, u - 39 : u + 40]
        x, y = grid(79, 137)
        x -= 39
        y -= 56
        d = np.hypot(x, y)
        rim = np.hypot(x, y - 31)
        plate = np.maximum(np.abs(x) - 15, np.abs(y) - 34) + 0.61 * np.maximum(np.abs(x) + np.abs(y) - 40, 0)
        ring = np.abs(rim - 22)
        rivet = np.hypot(x, np.abs(y) - 24)
        for dist, colour, lift in (
            (plate, [47, 39, 32], 1.65),
            (ring - 4.5, [92, 74, 50], 3.8),
            (d - 10, [98, 80, 51], 3.1),
            (rivet - 3, [135, 111, 82], 1.24),
        ):
            alpha = smooth((1.4 - dist) / 2.4)
            rgb[patch] = mix(rgb[patch], np.array(colour), alpha)
            height[patch] += lift * smooth((1.9 - dist) / 4.5)
        height[patch] += 0.047 * (rgb[patch].mean(2) - 61) * smooth((2 - plate) / 3)


def trim(name, rgb, height):
    if name == "portal":
        hardware(rgb, height)
    # Stone drip moulding, with a worn arris. The plain pane uses a
    # dedicated wood strip below the limestone region instead.
    top, left, bottom, right = (868, 8, 1018, 1016) if name == "pane" else (714, 90, 854, 1000)
    band = np.s_[top:bottom, left:right]
    x, y = grid(right - left, bottom - top)
    distance = np.minimum(y, bottom - top - 1 - y)
    profile = smooth(distance / 9) - 0.72 * np.exp(-(((distance - 15) / 3.2) ** 2))
    wear = np.clip((rgb[band].mean(2) - 128) * 0.014, -0.5, 0.5)
    height[band] += 2.55 * profile + 0.64 * wear
    rgb[band] *= 0.85 + 0.14 * profile[..., None]
    if name == "casement":
        # Seat the four iron straps above the painted plank faces.
        for left in (528, 784):
            for top in (110, 549):
                rect = np.s_[top - 7 : top + 50, left - 8 : left + 240]
                x, y = grid(248, 57)
                dist = np.maximum(np.abs(x - 124) - 116, np.abs(y - 27) - 19)
                pin = np.minimum(np.abs(x - 124), np.abs(np.abs(x - 124) - 95))
                head = np.hypot(pin, y - 27)
                height[rect] += 1.85 * smooth((2 - dist) / 5) + 1.5 * smooth((8 - head) / 5)
                rgb[rect] = mix(rgb[rect], np.array([106, 86, 65]), 0.58 * smooth((6 - head) / 3))


def shape(name, j, b, out):
    m = j["meshes"][0]["primitives"][0]
    a = m["attributes"]
    base = get(a["POSITION"], j, b)
    p = base.copy()
    # The five-sided trim boxes omit their backs against the masonry.
    for i, part in enumerate(p.reshape(-1, 20, 3)):
        x, y, z = part.T
        front = z == z.max()
        lower = y == y.min()
        if name == "casement" and i in (3, 4):
            # Hold the hinge line, rotate the shutter tips slightly off the wall.
            z += (np.abs(x) - 0.53) * (0.093 if i == 3 else 0.063)
        if name in ("pane", "casement") and i == 1:
            y[front & ~lower] -= 0.019
        if name == "pane" and i == 2:
            z[front & lower] -= 0.019
        if name == "portal" and 1 <= i <= 8:
            z[front] += 0.018 * np.sin(i * 4.01)
        if name == "portal" and i == 10:
            z[front] += 0.049
            x[lower] *= 0.78
        if name == "portal" and i in (9, 11):
            inside = lower & (np.abs(x) < 0.32)
            x[inside] -= np.sign(x[inside]) * 0.062
        if name == "cornice":
            if i >= 23:
                z[front & lower] -= 0.088
                centre = x.mean()
                x[lower] = centre + (x[lower] - centre) * 0.78
            elif i >= 16:
                z[front & lower] -= 0.066
    assert np.array_equal(base.min(0), p.min(0)) and np.array_equal(base.max(0), p.max(0))
    faces = get(m["indices"], j, b).reshape(-1, 3)

    def normals(q):
        tri = q[faces]
        return np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])

    fn = normals(p)
    assert np.min(np.sum(unit(fn) * unit(normals(base)), axis=1)) > 0.65
    n = np.zeros_like(p)
    for k in range(3):
        np.add.at(n, faces[:, k], fn)
    assert np.all(np.linalg.norm(n, axis=1) > 1e-9)
    put(j, out, a["POSITION"], p)
    put(j, out, a["NORMAL"], unit(n))


def jpeg_patch(source, im, data, rect):
    # Re-encode only the selected 16x16 MCUs. Retain exact frequency
    # coefficients for every other board, brick and shingle on the atlas.
    left, t, r, b = rect
    crop = Image.fromarray(np.clip(data[t:b, left:r] + 0.5, 0, 255).astype("u1"))
    with NamedTemporaryFile(suffix=".jpg", dir=os.environ["TMPDIR"]) as temp:
        crop.save(temp, format="JPEG", qtables=im.quantization, subsampling=2)
        temp.flush()
        return subprocess.run(
            ["jpegtran", "-optimize", "-drop", f"+{left}+{t}", temp.name],
            input=source,
            stdout=subprocess.PIPE,
            check=True,
        ).stdout


def bake(name, source):
    j, b = decode(source)
    out = [buf(i, j, b) for i in range(len(j["bufferViews"]))]
    colour, normal = [texture(j, b, i) for i in range(2)]
    rgb = np.array(colour, dtype="f4")
    nm = np.array(normal, dtype="f4") / 127.5 - 1
    height = np.zeros(rgb.shape[:2], dtype="f4")
    windows = WINDOWS.get(name, [])
    for i, (xs, ys) in enumerate(windows):
        glass(rgb, height, xs, ys, list(SOURCES).index(name) + i)
    if not name.startswith("house_"):
        shape(name, j, b, out)
        trim(name, rgb, height)
    dy, dx = np.gradient(height)
    active = (dx != 0) | (dy != 0)
    n = nm[active]
    n[:, 0] -= dx[active]
    n[:, 1] -= dy[active]
    nm[active] = unit(n)
    y, x = np.nonzero(height != 0)
    rect = (
        max(0, (x.min() - 2) // 16 * 16),
        max(0, (y.min() - 2) // 16 * 16),
        min(colour.width, (x.max() + 18) // 16 * 16),
        min(colour.height, (y.max() + 18) // 16 * 16),
    )
    rects = [rect]
    if name.startswith("house_"):
        rects = [
            (
                (xs[0] - 2) // 16 * 16,
                (ys[0] - 2) // 16 * 16,
                (xs[-1] + 17) // 16 * 16,
                (ys[-1] + 17) // 16 * 16,
            )
            for xs, ys in windows
        ]
    for k, (im, array) in enumerate(((colour, rgb), (normal, nm * 127.5 + 127.5))):
        idx = j["images"][k]["bufferView"]
        for box in rects:
            out[idx] = jpeg_patch(out[idx], im, array, box)
    result = encode(j, out)
    new, bin_data = decode(result)
    original, old = decode(source)
    m = original["meshes"][0]["primitives"][0]
    assert new["meshes"] == original["meshes"]
    for key in (m["indices"], m["attributes"]["COLOR_0"], m["attributes"]["TEXCOORD_0"]):
        assert np.array_equal(get(key, new, bin_data), get(key, original, old))
    for i in range(2):
        texture(new, bin_data, i).load()
    return result, original["accessors"][m["indices"]]["count"] // 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, digest in SOURCES.items():
        rel = name + ".hd.glb"
        source = (args.source / rel).read_bytes()
        if not hashlib.sha256(source).hexdigest().startswith(digest):
            raise ValueError("Unexpected input " + rel)
        result, count = bake(name, source)
        dest = args.dest / rel
        if args.check:
            if dest.read_bytes() != result:
                raise ValueError("Unmatched output " + rel)
        elif not dest.exists() or dest.read_bytes() == source:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(result)
        elif dest.read_bytes() != result:
            raise ValueError("Edited output " + rel)
        print(name, count, len(result) - len(source), flush=True)


if __name__ == "__main__":
    main()
