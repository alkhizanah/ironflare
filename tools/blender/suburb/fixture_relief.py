"""Bake the Japan street fixtures from clean HD GLBs into a separate directory.

python3 fixture_relief.py BEFORE_DIR OUTPUT_DIR  # NumPy, Pillow
Use original src/client/assets/props/japan from 8da270e498a1 as BEFORE_DIR.
Coordinates are in 1024 atlas units. The offline surfaces use two vertices per
texel along each axis plus a guard ring for centered tangent evaluation.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def bevel(d, width=1):
    t = np.clip(0.5 - d * (0.5 / width), 0, 1)
    return t * t * (3 - 2 * t)


def rim(d, w=1.3):
    return np.sqrt(np.maximum(0, 1 - (d / w) ** 2))


def box(x, y, l, t, r, b, radius):
    u = abs(x - (r + l) / 2) - (r - l) / 2 + radius
    v = abs(y - (t + b) / 2) - (b - t) / 2 + radius
    return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - radius


def surface(name, normal):
    s = normal.shape[0] // 1024
    vertices = 0
    touched = np.zeros(normal.shape[:2], dtype=bool)

    def patch(l, t, r, b, model):
        nonlocal vertices
        x = (np.arange(2 * s * l - 1, 2 * s * r + 1, dtype="f") + 0.5)[None, :] / (2 * s)
        y = (np.arange(2 * s * t - 1, 2 * s * b + 1, dtype="f") + 0.5)[:, None] / (2 * s)
        z = model(x, y)
        # Taper at chart boundaries. Positive V points down the embedded JPEG.
        z = (
            z
            * np.clip(np.minimum(x - l, r - x) * 0.5, 0, 1)
            * np.clip(np.minimum(y - t, b - y) * 0.5, 0, 1)
        )
        vertices += z.size
        region = normal[t * s : b * s, l * s : r * s]
        touched[t * s : b * s, l * s : r * s] = True
        for axis, dh in enumerate((z[1:-1, 2:] - z[1:-1, :-2], z[2:, 1:-1] - z[:-2, 1:-1])):
            region[..., axis] -= (
                region[..., 2] * s * dh.reshape((b - t) * s, 2, (r - l) * s, 2).mean((1, 3))
            )

    def bolt(cx, cy, r):
        def head(x, y):
            u, v = abs(x - cx), abs(y - cy)
            d = np.hypot(u, v)
            hexagon = np.maximum(u, u * 0.5 + v * 0.866)
            return (
                0.34 * rim(d - r, 0.95)
                + 0.7 * bevel(hexagon - 0.65 * r, 0.75)
                - 0.32 * bevel(d - 1, 0.7)
            )

        m = r + 3
        patch(cx - m, cy - m, cx + m, cy + m, head)

    def pressed(l, t, r, b, radius, height):
        def profile(x, y):
            d = box(x, y, l, t, r, b, radius)
            return height * (bevel(d, 1.5) - 0.4 * rim(d - 1.8, 1.1))

        patch(l - 5, t - 5, r + 5, b + 5, profile)

    def pole(l, t, r, b):
        def rolled(x, y):
            d = np.minimum(y - t, b - y)
            return 0.35 * rim(d - 7, 1.7) + 0.22 * bevel(d - 11, 1.5) + 0.15 * rim(x - l - 8)

        patch(l, t, r, b, rolled)

    if name == "greenhouse":
        for t, b, pitch, right in [(4, 287, 103, 617), (294, 488, 114, 683), (495, 688, 114, 683)]:

            def sheet(x, y, t=t, b=b, pitch=pitch):
                u = x / pitch
                seam = abs(u - np.rint(u)) * pitch
                flute = 0.074 * np.cos(2 * np.pi * 24 * u)
                return (
                    flute
                    + 0.38 * rim(seam, 2.6)
                    + 0.15 * rim(seam - 3.4, 0.85)
                    + 0.22 * rim(np.minimum(y - t, b - y) - 5)
                )

            patch(4, t, right, b, sheet)
        for x in range(347, 990, 116):
            patch(x - 6, 947, x + 6, 988, lambda u, v, x=x: -0.38 * rim(u - x, 1.6))
    elif name == "kanji":
        for x in (379, 570):
            pressed(x + 5, 98, x + 141, 995, 3, 0.43)
            for cx in (x + 12, x + 134):
                for cy in (106, 987):
                    bolt(cx, cy, 3)
        for cx in (754, 781, 814, 841):
            for cy in (146, 248):
                bolt(cx, cy, 6)
        for x in (75, 144, 196, 260):
            patch(x - 6, 65, x + 6, 1002, lambda u, v, x=x: 0.32 * rim(u - x, 2.3))
    elif name == "lamp":
        for rect in [
            (4, 277, 185, 625),
            (197, 415, 385, 625),
            (411, 286, 598, 644),
            (411, 659, 608, 1015),
        ]:
            pole(*rect)
        for x in (5, 140):

            def cloth(u, v, x=x):
                d = np.minimum(v - 637, 1018 - v)
                return (
                    0.24 * rim(d - 16, 1.8)
                    + 0.13 * rim(d - 20)
                    + 0.53 * np.exp(-0.031 * d) * np.sin(0.21 * (u - x) + 0.025 * d)
                )

            patch(x, 637, x + 125, 1018, cloth)
        patch(
            638,
            761,
            680,
            849,
            lambda u, v: 0.12 * np.cos(1.58 * u) * bevel(box(u, v, 639, 762, 679, 848, 6), 2),
        )
        for a in range(6):
            bolt(round(190 + 45 * np.cos(a * np.pi / 3)), round(158 + 45 * np.sin(a * np.pi / 3)), 4)
    elif name in ("span", "longspan"):
        # Winding counts measured on each original cable wrap. Use the same
        # handedness and pitch for the three smaller wires of a strand.
        wraps = (
            [
                (5, 4, 316, 1020, -6, 26, 2.977),
                (325, 4, 520, 1020, -5, 37, -2.365),
                (531, 4, 727, 1020, 5, -37, 2.77),
                (737, 4, 931, 1020, -5, 37, -2.851),
            ]
            if name == "longspan"
            else [
                (6, 5, 767, 240, 24, 5, 2.737),
                (5, 248, 415, 1020, -6, 16, 2.796),
                (425, 248, 659, 1020, -5, 24, -2.882),
                (671, 248, 905, 1020, -5, 24, 3.131),
            ]
        )
        for l, t, r, b, nx, ny, phase in wraps:

            def strands(x, y, l=l, t=t, r=r, b=b, nx=nx, ny=ny, phase=phase):
                a = (x - l) * nx / (r - l) + (y - t) * ny / (b - t) + phase / (2 * np.pi)
                u = 3 * a
                return 0.5 * rim(u - np.rint(u), 0.51)

            patch(l, t, r, b, strands)
    elif name == "signal":
        for cy in (613, 671, 728):

            def fresnel(x, y, cy=cy):
                d = np.hypot(x - 987.5, y - cy)
                return 0.47 * rim(d - 23.4, 1.35) + bevel(d - 21) * (
                    0.105 * np.cos(d * 1.55) + 0.65 * (1 - (d / 22) ** 2)
                )

            patch(960, cy - 27, 1015, cy + 27, fresnel)
        for x in (827, 922):
            for y in (73, 167):
                bolt(x, y, 8)
        for x, y in [(19, 124), (166, 124), (339, 120), (487, 120)]:
            bolt(x, y, 4)
            bolt(x, y + 52, 4)
        for x in (69, 163, 260):
            patch(
                x - 41,
                376,
                x + 41,
                458,
                lambda u, v, x=x: 0.46 * rim(np.hypot(u - x, v - 417) - 34, 1.6),
            )
        pressed(565, 771, 598, 836, 4, 0.6)
        pole(5, 501, 162, 1018)
        pole(293, 666, 452, 1017)
    elif name == "tower":
        for row, (t, b) in enumerate(((3, 190), (198, 364), (374, 540))):
            for x in (75, 147, 222, 296, 368, 442, 514, 589, 661, 735):

                def reveal(u, v, x=x):
                    return -0.23 * rim(u - x, 1.15) + 0.08 * rim(u - x - 1.6, 0.85)

                if x in (147, 514, 661):
                    top, bottom = [(70, 122), (257, 310), (433, 486)][row]
                    patch(x - 5, t, x + 5, top - 3, reveal)
                    patch(x - 5, bottom + 3, x + 5, b, reveal)
                elif row == 0 and x == 442:
                    patch(x - 5, t, x + 5, 70, reveal)
                else:
                    patch(x - 5, t, x + 5, b, reveal)
            for x in (790, 852, 923, 985):
                for y in (58 + 176 * row, 112 + 176 * row, 166 + 176 * row):

                    def recess(u, v, x=x, y=y):
                        d = np.hypot(u - x, v - y)
                        return -0.58 * bevel(d - 1.5, 1.05) + 0.084 * rim(d - 2.45, 0.6)

                    patch(x - 6, y - 6, x + 6, y + 6, recess)
            for left, right in ((111, 164), (298, 351), (477, 530), (659, 712)):
                top, bottom = [(70, 122), (257, 310), (433, 486)][row]
                pressed(left, top, right, bottom, 1, -0.58)
            if row:
                top = 280 + 176 * (row - 1)
                pressed(810, top, 848, top + 51, 1, -0.58)
            else:
                for left, right in ((224, 270), (415, 458), (599, 641)):
                    # Open at the bottom where these doors meet the foundation.
                    def jamb(u, v, left=left, right=right):
                        return -0.56 * bevel(box(u, v, left, 73, right, 205, 1), 1.5)

                    patch(left - 4, 68, right + 4, 193, jamb)
    elif name == "vending":
        pressed(24, 765, 247, 903, 5, 0.53)
        for x in (34, 237):
            bolt(x, 775, 3)
            bolt(x, 893, 3)
        for x in (32, 145):
            for y in range(522, 588, 11):

                def vent(u, v, x=x, y=y):
                    d = box(u, v, x, y, x + 94, y + 5, 2)
                    return bevel(d, 1.3) * (0.32 + 0.1 * (v - y)) - 0.32 * rim(v - y - 6, 1) * bevel(
                        d - 1
                    )

                patch(x - 4, y - 3, x + 98, y + 10, vent)
        for x in (279, 461):
            pressed(x + 4, 557, x + 144, 797, 3, -0.21)
        for x in (247, 322, 675, 750):
            for j in range(6):
                y = (17 if x < 400 else 550) + 15 * j
                pressed(x, y - 2, x + 56, y + 2, 2, -0.54)
        pressed(932, 649, 962, 658, 2, -0.55)
        pressed(928, 675, 960, 688, 2, 0.49)
    local = normal[touched]
    local *= 127.5 / np.maximum(np.linalg.norm(local, axis=1, keepdims=True), 1)
    normal[touched] = local
    return vertices


def bake(src, dst):
    raw = src.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    body = raw[28 + size :]
    idx = doc["materials"][0]["normalTexture"]["index"]
    image = doc["images"][doc["textures"][idx]["source"]]
    view = doc["bufferViews"][image["bufferView"]]
    offset = view["byteOffset"]
    assert image["mimeType"] == "image/jpeg" and 0 <= len(body) - offset - view["byteLength"] < 4
    original = Image.open(io.BytesIO(body[offset:]))
    assert original.size == (
        (2048, 2048) if src.stem.split(".")[0] in ("greenhouse", "tower", "vending") else (1024, 1024)
    )
    normal = np.array(original, dtype="f") - 127.5
    vertices = surface(src.name.split(".")[0], normal)
    output = io.BytesIO()
    Image.fromarray((normal + 128).clip(0, 255).astype("uint8")).save(
        output, "JPEG", qtables=original.quantization, subsampling=0, optimize=True
    )
    view["byteLength"] = output.tell()
    body = body[:offset] + output.getvalue()
    doc["buffers"][0]["byteLength"] = len(body)
    body += bytes(-len(body) % 4)
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    length = 28 + len(header) + len(body)
    dst.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, length, len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(body), b"BIN\0")
        + body
    )
    print(src.name, vertices, "surface vertices,", length - len(raw), "bytes")


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    if source.resolve() == target.resolve():
        raise ValueError("Keep original assets in a separate source folder")
    target.mkdir(parents=True, exist_ok=True)
    for name in ["greenhouse", "kanji", "lamp", "longspan", "signal", "span", "tower", "vending"]:
        filename = name + ".hd.glb"
        bake(source / filename, target / filename)
