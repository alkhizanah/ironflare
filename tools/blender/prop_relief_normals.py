"""Bake eight HD prop normal maps. Pass input and output props directories.

Run once on original albedo-only GLBs. Coordinates in a 288-unit UV chart,
with V increasing down. Requires Pillow, NumPy and construction_relief.py.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from construction_relief import bevel, block, bolt, ramp, repeat, weld

KITS = {
    "construction": {"barrier": 512, "crane": 768, "gravel": 352, "sign": 512},
    "alpine": {"cairn": 512, "finger": 512, "rope": 384, "wayfinder": 512},
}


def details(name, patch):
    if name == "barrier":
        # Pressed recesses in the blow-moulded sections, with reflector beds.
        for x, y, rot in [
            (144, 146.4, 0),
            (178, 146.4, 0),
            (24.5, 241.5, 0),
            (58.7, 241.5, 0),
            (106.8, 240.5, 0),
            (140.8, 240.5, 0),
            (72.4, 135.8, 1),
            (72.4, 170, 1),
        ]:

            def slot(u, v, rot=rot):
                if rot:
                    u, v = v, u
                return 0.26 * block(u, v, 16, 7, 1.25, 5) - 0.75 * block(u, v, 14.8, 5.9, 1.6, 4.5)

            patch(x, y, 17, 17, slot)
        for x, y, rot in [(161, 126.6, 0), (41, 261, 0), (124, 221, 0), (52, 153, 1)]:
            patch(
                x,
                y,
                9 if rot else 35,
                35 if rot else 9,
                lambda u, v, rot=rot: 0.22 * block(*((v, u) if rot else (u, v)), 33, 8, 0.9, 1.5),
            )
    elif name == "crane":
        for a, b, c, d in [(66, 69, 282, 78), (107, 52, 238, 67), (131, 143, 237, 160), (24, 181, 96, 197)]:
            h = (d - b) / 2
            patch(
                (a + c) / 2,
                b + h,
                (c - a) / 2,
                h,
                lambda x, y, h=h: (
                    weld((abs(y) - h + 1.15) * 1.6, x) + bolt(repeat(x, 22), abs(y) - h + 3, 0.85)
                ),
            )
        patch(
            48,
            168.5,
            29,
            8.5,
            lambda x, y: 0.17 * block(repeat(x + y, 5), repeat(x - y, 5), 1.65, 0.65, 0.45, 0.5),
        )
        for x in (147, 172, 200, 257):
            patch(
                x,
                241 if x != 257 else 244,
                12,
                13,
                lambda u, v: (
                    0.32 * block(u, v, 10, 11, 0.8)
                    - 0.28 * block(u, v, 8, 9, 0.7)
                    + bolt(abs(u) - 8.85, abs(v) - 9.8, 0.8)
                ),
            )
    elif name == "sign":
        patch(
            80.6,
            54.4,
            79.4,
            53.3,
            lambda x, y: 0.32 * block(x, y, 78, 52, 1.2, 3) - 0.25 * block(x, y, 76, 50, 1.1, 2),
        )
        for x in (4.5, 156.2):
            for y in (4.8, 106.2):
                patch(x, y, 3, 3, lambda u, v: bolt(u, v, 1.45))
        for y in (145, 261):
            patch(
                172,
                y,
                52,
                8,
                lambda u, v: 0.45 * block(u, v, 49, 4, 1.7, 3) + bolt(u - 29, v, 2) + bolt(u + 29, v, 2),
            )
    elif name == "finger":
        patch(121.5, 102, 120.5, 29, lambda x, y: -0.28 * ramp(1 - abs(repeat(y, 14.5))))
        for a, b, c in [
            (63, 145, 166),
            (170, 145, 275),
            (63, 170, 165),
            (170, 170, 268),
            (1, 195, 102),
            (105, 195, 208),
            (1, 218.5, 95),
            (97, 218.5, 195),
        ]:
            w = (c - a) / 2
            patch(
                a + w,
                b,
                w,
                10.5,
                lambda x, y, w=w: (
                    bolt(x + w - 12, y, 1.65)
                    - 0.28 * ramp(1 - abs(abs(y) - 8)) * ramp(w - x - 12)
                    - 0.32 * ramp(1 - abs(x - w + 8 + abs(y) * 0.85)) * ramp(8 - abs(y))
                ),
            )
    elif name == "rope":
        # Rounded wire bundles and a finer second lay along their helix.
        def lay(x, y):
            t = x + (y + 98.5) % 66.375 - 1
            return 0.86 * np.sqrt(np.maximum(0, 1 - (repeat(t, 9) / 4.5) ** 2)) + 0.038 * np.cos(t * 4.41)

        patch(95, 188.5, 94, 98.5, lay)
        for x in (12, 25, 193, 206):
            patch(x, 44, 5, 43, lambda u, v: 0.5 * block(u, v, 3, 42, 1.3) - 0.18 * block(u, v, 1, 42, 0.7))
    elif name == "wayfinder":
        patch(134, 40.5, 133, 39.5, lambda x, y: -0.27 * ramp(1 - abs(repeat(y, 19.75))))
        for a, b, c, d, e in [(126, 131, 282, 195, 223), (83, 160, 211, 124, 153), (1, 191, 114, 33, 62)]:
            w = (c - a) / 2
            patch(
                a + w,
                b,
                w,
                12,
                lambda x, y, w=w: -0.25 * ramp(1 - abs(abs(y) - 9)) * ramp(x + w - 20) * ramp(w - x - 3),
            )
            for x in (d, e):
                patch(x, b, 4, 4, lambda u, v: bolt(u, v, 2.1))
        for x in (138, 162, 186, 210):
            patch(x, 102, 4, 4, lambda u, v: bolt(u, v, 1.75))


def bake(name, size, im):
    ss = 2
    k = size * ss / 288
    grid = np.arange(size * ss + 1, dtype="f") / k
    z = np.zeros((len(grid), len(grid)), dtype="f")

    def patch(x, y, w, h, fn):
        a, b = grid.searchsorted([x - w, x + w])
        c, d = grid.searchsorted([y - h, y + h])
        u = grid[None, a:b] - x
        v = grid[c:d, None] - y
        z[c:d, a:b] += fn(u, v) * ramp(np.minimum(w - abs(u), h - abs(v)) / 0.75)

    details(name, patch)
    if name in ("cairn", "gravel", "finger", "wayfinder"):
        # Match local splits and stone fissures. Smooth snow, ignore broad changes in tone.
        lum = im.convert("L").resize(z.shape)

        def blur(channel, radius):
            return np.asarray(channel.filter(ImageFilter.GaussianBlur(radius * k)), dtype="f")

        band = blur(lum, 0.3) - blur(lum, 1.65)
        if name == "gravel":
            alpha = im.getchannel("A").resize(z.shape)
            z += 0.69 * blur(alpha, 0.88) / 255 + 0.006 * band * blur(alpha, 0.4) / 255
        else:
            snow = ramp((212 - blur(lum, 1.5)) / 60)
            z += np.clip(band, -38, 38) * snow * (0.008 if name == "cairn" else 0.0036)
    # Integrate the two face normals of every high-resolution quad.
    dx = np.diff(z, axis=1)
    dy = np.diff(z, axis=0)
    xy = np.stack((dx[1:] + dx[:-1], dy[:, 1:] + dy[:, :-1]), axis=-1)
    return xy.reshape(size, ss, size, ss, 2).mean((1, 3)) * (-0.5 * k)


def process(src, dst, name, size):
    raw = src.read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])
    data = raw[n + 28 :]
    views = doc["bufferViews"]
    assert len(doc["materials"]) == len(doc["images"]) == len(doc["textures"]) == 1
    assert "normalTexture" not in doc["materials"][0]
    view = views[doc["images"][0]["bufferView"]]
    start = view.get("byteOffset", 0)
    im = Image.open(io.BytesIO(data[start : start + view["byteLength"]])).convert("RGBA")
    normal = Image.new("RGB", (size, size), (128, 128, 255))
    bevel(doc, data, [normal, normal], 1.1 if name in ("cairn", "gravel") else 1.7)
    xyz = (np.asarray(normal, dtype="f") - 128) / 127
    xyz[:, :, :2] += bake(name, size, im)
    xyz /= np.linalg.norm(xyz, axis=-1, keepdims=True)
    buf = io.BytesIO()
    Image.fromarray(np.rint((xyz + 1) * 127.5).astype("u1")).save(
        buf, "JPEG", quality=79, subsampling=0, optimize=True
    )
    payload = buf.getvalue()
    doc["materials"][0]["normalTexture"] = {"index": 1}
    doc["textures"].append({"source": 1})
    doc["images"].append({"bufferView": len(views), "mimeType": "image/jpeg"})
    views.append({"buffer": 0, "byteLength": len(payload), "byteOffset": len(data)})
    data += payload + b"\0" * (-len(payload) % 4)
    doc["buffers"][0]["byteLength"] = len(data)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(data), len(meta), b"JSON")
        + meta
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
    print(name, size, len(payload))


if __name__ == "__main__":
    src, dst = map(Path, sys.argv[1:])
    for kit, names in KITS.items():
        for name, size in names.items():
            f = Path(kit) / (name + ".hd.glb")
            process(src / f, dst / f, name, size)
