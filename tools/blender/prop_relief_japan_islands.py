"""Bake sculpted relief onto the tangent-space normals of ten desktop props.
Pass the unmodified props directory and a separate output directory.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

models = {
    206: "islands/boathouse",
    210: "islands/cave1",
    214: "islands/cube1b",
    244: "islands/rope",
    254: "japan/ac",
    257: "japan/barhut",
    263: "japan/blockwall",
    295: "japan/shop2",
    297: "japan/shutter",
    302: "japan/toolshed",
}


def ramp(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def fold(t, pitch):
    return (t + pitch * 0.5) % pitch - pitch * 0.5


def ridge(d, r, bevel):
    return ramp((r + bevel * 0.5 - abs(d)) / bevel)


def stud(x, y, r):
    q = (x * x + y * y) / (r * r)
    return r * (
        0.34 * ramp(1 - q)
        + 0.13 * ridge(q, 1.35, 0.44)
        - 0.13 * ridge(x - 0.36 * y, 0.54, 0.8) * ramp(1 - q)
    )


def tiles(x, y, pitch, row):
    a = fold(x, pitch)
    b = fold(y + 0.033 * a * a / pitch, row)
    return (
        0.043 * pitch * np.cos(2 * np.pi * a / pitch)
        + 0.042 * pitch * ridge(a, pitch * 0.15, pitch * 0.16)
        + 0.059 * row * (ramp((b + row * 0.5) / row) - ramp((b + 2) / 4))
        + 0.022 * row * ridge(b + 3, 2, 2)
    )


def boards(x, y, pitch):
    s = fold(y, pitch)
    return (
        0.032 * pitch * (s / pitch - 0.5 * np.tanh(s / 1.7))
        - 0.83 * ridge(s, 1.6, 2.7)
        + stud(fold(x, 149), s - 7, 2.2)
    )


def relief(k, patch):
    if k == 206:

        def metal(x, y):
            a = fold(x - 1160, 29)
            return (
                1.75 * np.cos(2 * np.pi * a / 29)
                + 0.68 * ridge(a, 3, 3)
                + stud(fold(x - 1160, 87), fold(y - 29, 151), 3.7)
            )

        patch((1158, 4, 2030, 663), metal)
    if k == 210:

        def carved(x, y):
            a = fold(x - 765, 171)
            b = np.where(
                y < 1700,
                abs(y - 1607) - 80,
                np.where(y < 1810, abs(y - 1760) - 33, abs(y - 1910) - 75),
            )
            d = np.maximum(abs(a) - 58, b)
            return (
                -1.6 * ramp((4 - d) / 7)
                + 1.12 * ridge(d - 5, 3, 4)
                + 0.78 * ridge(d + 9, 2, 3)
                + stud(abs(a) - 73, b - 12, 3.2)
            )

        patch((664, 1498, 1035, 2007), carved)
    if k == 214:

        def planks(x, y):
            a = np.minimum(
                np.minimum(abs(x - 1856), abs(x - 1900)),
                np.minimum(abs(x - 1949), abs(x - 2002)),
            )
            return (
                0.92 * ridge(a, 15, 17)
                - 1.48 * ridge(a, 2.5, 5)
                + stud(a - 10, fold(y - 44, 151), 3.6)
            )

        patch((1822, 6, 2037, 555), planks)

        def shutter(x, y):
            a = fold(x - 1874, 106)
            b = np.minimum(
                np.minimum(abs(y - 615), abs(y - 678)),
                np.minimum(abs(y - 727), abs(y - 805)),
            )
            return 1.15 * ridge(a, 36, 3) * ridge(b, 8, 4) + stud(abs(a) - 26, b, 2.7)

        patch((1822, 585, 2023, 856), shutter)
    if k == 244:

        def yarn(x, y):
            a = y + 0.72 * x
            b = a - 0.92 * np.sin(0.31 * x + 0.042 * y)
            return (
                0.19 * np.cos(0.97 * b)
                + 0.087 * np.cos(2.52 * b + 0.24 * x)
                + 0.058 * np.cos(3.9 * b + 0.74 * x)
            )

        for box in [
            (2, 3, 115, 1006),
            (120, 3, 237, 899),
            (241, 3, 384, 780),
            (393, 3, 520, 450),
        ]:
            patch(box, yarn)
    if k == 254:

        def fan(x, y):
            r = np.hypot(x - 527, y - 369)
            return (
                0.98 * ridge(r - 104, 2.4, 3)
                + 0.63 * ridge(r - 98, 1.5, 2.4)
                + stud(abs(x - 527) - 76.5, abs(y - 370) - 77, 4)
            )

        patch((402, 257, 650, 488), fan)

        def vent(x, y):
            s = fold(y - 367, 28)
            return 1.3 * ridge(x - 724, 36, 5) * ridge(y - 395, 40, 5) * (
                ridge(s + 6, 3, 4) - ridge(s, 4, 3)
            ) + stud(abs(x - 722.5) - 45.5, abs(y - 368) - 94, 3.6)

        patch((666, 260, 769, 488), vent)
        patch((790, 48, 894, 248), lambda x, y: vent(x - 119, y + 221))

        def cooler(x, y):
            b = fold(y - 709, 64)
            return (
                0.26 * np.cos(1.63 * x) * (1 - ridge(b, 7, 2))
                + 0.36 * ridge(fold(y - 654, 16), 1, 2)
                + 1.85 * ridge(b, 6, 4)
                + stud(fold(x - 37, 96), b, 4)
            )

        patch((6, 639, 446, 884), cooler)
        patch(
            (10, 345, 385, 482),
            lambda x, y: 1.45 * ridge(fold(x - 43, 60), 7, 6) * ridge(y - 411, 48, 13),
        )
    if k == 257:
        patch((5, 711, 1240, 1269), lambda x, y: tiles(x - 96, y - 781, 78, 72))
        patch((6, 4, 1182, 574), lambda x, y: boards(x, y - 20, 55.4))
        patch((1254, 4, 2029, 1618), lambda x, y: boards(x, y - 46, 55.4))
    if k == 263:

        def aggregate(x, y):
            h = np.zeros((y.size, x.size), "f4")
            rng = np.random.default_rng(263)
            for cx, cy, r, ang in rng.uniform(
                [6, 6, 1.15, 0], [1017, 1017, 3.9, 6.28], (4600, 4)
            ):
                i, j = int(cx * 2), int(cy * 2)
                u, v = x[:, i - 10 : i + 11] - cx, y[j - 10 : j + 11] - cy
                a, b = np.sin(ang), np.cos(ang)
                p, q = a * u + b * v, b * u - a * v
                d = np.maximum(
                    np.maximum(abs(p), abs(q) * 1.45), abs(0.56 * p + 1.08 * q)
                )
                h[j - 10 : j + 11, i - 10 : i + 11] -= (
                    0.24 * r * ramp((r - d) / (0.74 * r))
                )
            return h

        patch((0, 0, 1024, 1024), aggregate)
    if k == 295:
        patch(
            (746, 582, 1503, 1037), lambda x, y: tiles(x - 753, y - 620, 45.11, 42.22)
        )
        patch((460, 1747, 1184, 1898), lambda x, y: tiles(x - 507, y - 1804, 42.87, 50))
        patch((6, 5, 2040, 559), lambda x, y: boards(x, y - 18, 29.1))
    if k == 297:

        def slats(x, y):
            a, b = abs(x - 978) - 233, fold(y - 1361, 24.88)
            return (
                1.13 * ridge(b - 5, 3, 4)
                - 1.02 * ridge(b, 2, 3)
                + 0.55 * ridge(b + 7, 3, 4)
                + 1.4 * ridge(a, 9, 4) * ridge(b, 11, 2)
                + stud(a, b, 3.5)
            )

        patch((498, 1334, 1463, 2015), slats)
    if k == 302:

        def sheet(x, y, w):
            return -2.2 * ridge(fold(x, w), w * 0.23, 8) + stud(
                fold(x - w * 0.5, w * 2), fold(y, 188), 3.8
            )

        patch((7, 136, 754, 571), lambda x, y: sheet(x - 29, y - 164, 45.5))
        patch((6, 584, 368, 1016), lambda x, y: sheet(x - 28, y - 613, 45.5))
        patch((373, 611, 740, 994), lambda x, y: sheet(x - 392, y - 631, 48))


def bake(k, src, dst, sculpt=relief):
    data = src.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    j = json.loads(data[20 : 20 + n])
    buf = data[n + 28 :]
    idx = j["images"][
        j["textures"][j["materials"][0]["normalTexture"]["index"]]["source"]
    ]["bufferView"]
    v = j["bufferViews"][idx]
    start = v.get("byteOffset", 0)
    old = Image.open(io.BytesIO(buf[start : start + v["byteLength"]]))
    nm = np.array(old)
    count = 0

    def patch(rect, surface):
        nonlocal count
        l, t, r, b = rect
        x = np.arange(l * 2, r * 2 + 1, dtype="f4")[None, :] * 0.5
        y = np.arange(t * 2, b * 2 + 1, dtype="f4")[:, None] * 0.5
        h = (
            surface(x, y)
            * ramp(np.minimum(x - l, r - x) / 4)
            * ramp(np.minimum(y - t, b - y) / 4)
        )
        count += 2 * (h.shape[0] - 1) * (h.shape[1] - 1)
        dx = -2 * np.diff(h, axis=1)
        dy = -2 * np.diff(h, axis=0)
        acc = np.zeros((b - t, r - l, 3), "f4")
        for u, v in [(dx[:-1], dy[:, :-1]), (dx[1:], dy[:, 1:])]:
            w = 1 / np.sqrt(1 + u * u + v * v)
            for c, plane in enumerate((u * w, v * w, w)):
                acc[:, :, c] += plane.reshape(b - t, 2, r - l, 2).sum((1, 3))
        normal = nm[t:b, l:r].astype("f4") / 127.5 - 1
        normal[:, :, :2] += acc[:, :, :2] / acc[:, :, 2:]
        normal /= np.linalg.norm(normal, axis=2, keepdims=True)
        nm[t:b, l:r] = np.rint(127.5 * (1 + normal)).clip(0, 255).astype("u1")

    sculpt(k, patch)
    img = io.BytesIO()
    Image.fromarray(nm).save(
        img, "JPEG", qtables=old.quantization, subsampling=0, optimize=True
    )
    body = bytearray()
    for i, view in enumerate(j["bufferViews"]):
        off = view.get("byteOffset", 0)
        chunk = img.getvalue() if i == idx else buf[off : off + view["byteLength"]]
        view.update(byteOffset=len(body), byteLength=len(chunk))
        body += chunk + b"\0" * (-len(chunk) % 4)
    j["buffers"][0]["byteLength"] = len(body)
    q = json.dumps(j, separators=(",", ":")).encode()
    q += b" " * (-len(q) % 4)
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(q) + len(body), len(q), b"JSON")
        + q
        + struct.pack("<I4s", len(body), b"BIN\0")
        + body
    )
    print(k, count, dst.stat().st_size - len(data), flush=True)


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Keep a pristine source directory")
    for k, name in models.items():
        file = name + ".hd.glb"
        bake(k, source / file, output / file)
