"""Last Alpine prop pass: scanned timber, stone, snow and steel on one atlas.

Input is the finished prop directory from finish.py and equipment.py. Every
board, log, beam, stone and drift is found again from the mesh and laid on its
own swatch, so grain follows the timber and joints fall on real edges. Vertex
count, order, positions, indices, bounds, AO and LOD sidecars stay as they are.
The output is stamped and a stamped file is refused as input.
"""
import argparse
import json
import struct
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import finish as old

STAMP = "alpinekit detail"
SIZE = 1024
LUMA = np.array([.22, .66, .12])
BROWN = range(4)
GREY = range(6, 8)
SCANNED_TREES = {"spruce", "larch", "rowan", "pine", "pines", "dwarf"}
RECT = {f"board{i}": (0, 768 + 32 * i, 1024, 32) for i in (*BROWN, *GREY)}
RECT.update(
    log=(0, 896, 1024, 64),
    masonry=(0, 0, 256, 192), bark=(256, 0, 128, 192), end=(384, 0, 128, 112), cut=(384, 112, 128, 80),
    panel=(512, 0, 320, 192), panelgrey=(832, 0, 192, 192), rock=(0, 192, 512, 192), slates=(512, 192, 256, 192), tin=(768, 192, 256, 128),
    beam0=(768, 320, 256, 32), beam1=(768, 352, 256, 32), front=(0, 384, 256, 96), lime=(0, 480, 256, 96),
    snow=(256, 384, 384, 192), block=(640, 384, 128, 96), ice=(640, 480, 128, 96), glass=(768, 384, 256, 192),
    paint=(0, 576, 256, 128), slat0=(0, 704, 256, 32), slat1=(0, 736, 256, 32), shutter=(256, 576, 128, 192),
    tank=(384, 576, 256, 128), canvas=(384, 704, 128, 64), bough=(512, 704, 128, 64), plate=(640, 576, 128, 192),
    rail=(768, 576, 256, 96), liftglass=(768, 672, 128, 96), firn=(896, 672, 128, 96),
)
THIN = (32, 64)
LOG_HOUSES = {"barn", "cabin", "logcabin"}
GUTTER = {name: 1.5 if w > 200 and h in THIN else 4 for name, (_, _, w, h) in RECT.items()}


def noise(shape, cells, seed):
    rng = np.random.default_rng(seed)
    small = Image.fromarray(np.uint8(rng.integers(0, 256, cells)))

    return np.asarray(small.resize(shape[::-1], Image.Resampling.BICUBIC), float) / 127.5 - 1


def grade(texels, mean, gain=1.0, keep=.35):
    value = texels @ LUMA
    hue = texels / np.maximum(value, 1)[..., None]
    hue /= hue.mean((0, 1))
    level = np.clip(1 + gain * (value / value.mean() - 1), .12, 1.75)[..., None]

    return np.asarray(mean, float) * level * hue ** keep


def rows(height, points, values):
    return np.interp(np.arange(height) + .5, points, values)[:, None, None]


def nails(texels, pitch, across, size=1.35):
    height, width = texels.shape[:2]
    y, x = np.mgrid[:height, :width] + .5
    near = (x + pitch / 2) % pitch - pitch / 2

    for at in across:
        r = np.hypot(near, (y - at) * 1.1)
        texels *= np.interp(r, [0, size, size * 1.8, size * 4], [.24, .34, .78, 1])[..., None]

    return texels


def boards(photo):
    out = {}
    plan = {0: (0, (141, 104, 78)), 1: (3, (131, 95, 71)), 2: (4, (150, 113, 85)), 3: (8, (125, 90, 67)), 6: (9, (164, 157, 149)), 7: (1, (174, 165, 153))}

    for i, (source, tone) in plan.items():
        a = grade(photo[source * 32:source * 32 + 32], tone, 1.55 if source in (0, 1, 3, 8, 9) else 1.3, .3)
        a *= 1 + .10 * noise((32, 1024), (2, 26), 40 + i)[..., None]
        a *= rows(32, [0, 1.2, 2.2, 3.4, 5, 25, 28.5, 30, 31, 32], [.26, .34, 1.34, 1.22, 1, .97, .84, .55, .28, .22])
        out[f"board{i}"] = nails(a, 128, (9, 23))

    trunk = photo[384:576, 0:512]
    trunk = np.concatenate([trunk, trunk[::-1, ::-1]], axis=1)
    trunk = np.asarray(Image.fromarray(trunk).resize((1024, 64), Image.Resampling.LANCZOS), float)
    trunk = grade(trunk, (139, 104, 80), 1.75, .1) * (1 + .12 * noise((64, 1024), (4, 18), 60)[..., None])
    out["log"] = trunk * rows(64, [0, 4, 12, 44, 56, 64], [.80, 1.04, 1.06, .98, .78, .50])

    return out


def panel(photo, tone, width, count, seed):
    rng = np.random.default_rng(seed)
    timber = np.concatenate([photo[k * 32 + 2:k * 32 + 30] for k in (0, 1, 2, 3, 8, 9)])
    timber = grade(timber, tone, 1.45, .3 if width > 200 else .08)
    out = np.zeros((184, width, 3))
    edges = np.linspace(0, width, count + 1).round().astype(int)

    for left, right in zip(edges, edges[1:]):
        wide = right - left
        lane = rng.integers(0, 6) * 28
        start = rng.integers(0, 1024 - 368)
        strip = timber[lane + 1:lane + 27, start:start + 368].transpose(1, 0, 2)
        strip = np.asarray(Image.fromarray(np.uint8(np.clip(strip, 0, 255))).resize((wide, 184), Image.Resampling.LANCZOS), float)
        x = (np.arange(wide) + .5)[None, :, None]
        strip *= np.interp(x, [0, 1.2, 2.4, 4, wide - 4, wide - 1.5, wide], [.24, .4, 1.28, 1, .95, .66, .26])
        strip *= rng.uniform(.80, 1.16) * (1 + rng.uniform(-.04, .04, 3))
        out[:, left:right] = strip

    y = np.arange(184)[:, None]

    for at in (22, 92, 162):
        for left, right in zip(edges, edges[1:]):
            for k in (.28, .72):
                r = np.hypot(np.arange(width)[None] - (left + (right - left) * k), y - at)
                out *= np.interp(r, [0, 1, 2, 4], [.25, .42, .85, 1])[..., None]

    return out


def slats(photo):
    out = {}

    for i, source in enumerate((392, 520)):
        a = grade(photo[source:source + 44, 0:512], ((146, 109, 82), (134, 100, 76))[i], 1.7, .1)
        a = np.asarray(Image.fromarray(np.uint8(np.clip(a, 0, 255))).resize((256, 32), Image.Resampling.LANCZOS), float)
        a *= rows(32, [0, 1.5, 3, 5, 26, 29, 31, 32], [.42, .62, 1.3, 1, .96, .8, .45, .3])
        y, x = np.mgrid[:32, :256] + .5

        for at in (17, 239):
            r = np.hypot(x - at, y - 16)
            a *= (1 - .72 * np.exp(-r * r / 26))[..., None]
            a *= (1 - .3 * np.exp(-((x - at) / 2.2) ** 2) * np.clip((y - 16) / 12, 0, 1))[..., None]
            head = r < 3.1
            a[head] = [96, 98, 98]
            a[head & (y < 15)] = [188, 192, 194]

        out[f"slat{i}"] = a

    return out


def rusted(photo, shape, box, base, amount, seed):
    x, y, w, h = box
    crop = Image.fromarray(photo[y:y + h, x:x + w]).resize(shape[::-1], Image.Resampling.LANCZOS)
    scan = np.asarray(crop, float)
    red = np.clip((scan[..., 0] - scan[..., 2]) / 70, 0, 1)
    grit = scan @ LUMA
    grit = (grit - grit.mean()) / 90
    steel = np.asarray(base, float) * (1 + .22 * grit + .05 * noise(shape, (5, 9), seed))[..., None]
    mask = np.clip((red - 1 + amount) / .22, 0, 1)[..., None]

    return steel * (1 - mask) + np.array([146, 92, 60.]) * (1 + .5 * grit)[..., None] * mask


def steel(photo):
    out = {}

    for i in range(2):
        a = rusted(photo, (32, 256), (0, 960 + 128 * i, 256, 60), (198, 201, 204), .38, 3 + i)
        x = np.arange(256) + .5
        streak = noise((32, 256), (1, 60), 9 + i)[..., None]
        a *= 1 + .10 * streak
        a *= rows(32, [0, 1.2, 2.4, 4, 26, 29, 31, 32], [.5, 1.24, 1.2, 1, .93, .8, .5, .34])

        for at in (10, 246):
            a *= np.interp(abs(x - at), [0, .8, 2, 5], [.45, .62, 1.16, 1])[None, :, None]

            for row in (9, 23):
                yy, xx = np.mgrid[:32, :256] + .5
                r = np.hypot(xx - at - (6 if at < 128 else -6), yy - row)
                a *= np.interp(r, [0, 1.6, 2.2, 3.6], [1.18, .92, .42, 1])[..., None]

        out[f"beam{i}"] = a

    a = rusted(photo, (184, 120), (20, 970, 150, 230), (196, 199, 202), .34, 21)
    y, x = np.mgrid[:184, :120] + .5
    edge = np.minimum.reduce((x, 120 - x, y, 184 - y))
    a *= np.interp(edge, [0, 1.5, 3, 6, 14], [.4, 1.2, 1.12, .9, 1])[..., None]

    for cx in (10, 110):
        for cy in (10, 65, 119, 174):
            r = np.hypot(x - cx, y - cy)
            a *= np.interp(r, [0, 1.7, 2.4, 5], [1.22, 1, .4, 1])[..., None]
            a *= (1 - .24 * np.exp(-((x - cx) / 2) ** 2) * np.exp(-np.maximum(y - cy, 0) / 20) * (y > cy))[..., None]

    out["plate"] = a
    a = rusted(photo, (120, 248), (0, 1000, 256, 190), (178, 184, 190), .27, 31)
    x = np.arange(248) + .5
    phase = x % 31
    a *= np.interp(phase, [0, 1.4, 3, 5, 9, 27, 30, 31], [.45, 1.32, 1.25, .62, 1, .96, .82, .5])[None, :, None]
    out["tin"] = a

    return out


def stone(photo):
    cliff = np.asarray(Image.fromarray(photo[384:768, 512:1024]).resize((504, 184), Image.Resampling.LANCZOS), float)
    cliff = grade(cliff, (140, 136, 132), .82, .34)
    cliff *= 1 + .10 * noise((184, 504), (4, 9), 5)[..., None]
    grit = crust(photo, (88, 120), (40, 20, 330, 230), 2.2) @ LUMA
    y, x = np.mgrid[:88, :120] + .5
    speck = np.random.default_rng(14).normal(0, 1, (88, 120))
    value = 186 * (1 + 1.5 * (grit / grit.mean() - 1) + .035 * speck + .09 * noise((88, 120), (7, 9), 24) + .05 * noise((88, 120), (18, 24), 25))
    edge = np.minimum.reduce((x, 120 - x, y, 88 - y)) + 2.4 * noise((88, 120), (14, 20), 8)
    value *= np.interp(edge, [0, 2, 4.5, 8, 16], [.46, .72, 1.12, 1.05, 1])
    block = value[..., None] * (np.array([1.0, .985, .96]) + .03 * noise((88, 120), (5, 7), 26)[..., None] * [1, 0, -1])

    return {"rock": cliff, "block": block}


def crust(photo, shape, box, gain, floor=-.7):
    x, y, w, h = box
    crop = Image.fromarray(photo[768 + y:768 + y + h, 512 + x:512 + x + w]).convert("L").resize(shape[::-1], Image.Resampling.LANCZOS)
    level = np.asarray(crop, float)
    level = (level - np.asarray(crop.filter(ImageFilter.GaussianBlur(9)), float)) / 62
    value = 230 + 60 * gain * np.clip(level, floor, .42)
    cold = np.clip((232 - value) / 70, 0, 1)[..., None]

    return value[..., None] * (1 - cold * [.16, .08, 0]) * [.985, .995, 1.01]


def snow(photo):
    a = crust(photo, (184, 376), (0, 0, 512, 256), 1., -.26) + 5 * noise((184, 376), (7, 5), 12)[..., None]
    sparkle = np.random.default_rng(4).random((184, 376)) > .992

    return np.where(sparkle[..., None], 255, a)


def painted(photo):
    scan = np.asarray(Image.fromarray(photo[960:1216, 0:256]).resize((248, 120), Image.Resampling.LANCZOS), float)
    red = np.clip((scan[..., 0] - scan[..., 2]) / 70, 0, 1)
    y, x = np.mgrid[:120, :248] + .5
    edge = np.minimum.reduce((x, 248 - x, y, 120 - y))
    value = 214 * (1 + .05 * noise((120, 248), (6, 12), 2) + .035 * noise((120, 248), (3, 80), 6))
    chips = np.clip((red - .86 + .52 * np.exp(-edge / 5)) / .16, 0, 1)
    rim = np.clip(np.asarray(Image.fromarray(np.uint8(chips * 255)).filter(ImageFilter.GaussianBlur(1.4)), float) / 255 - chips, 0, 1)
    value *= 1 + .22 * rim
    rgb = value[..., None] * np.interp(edge, [0, 1.5, 3, 6], [.62, 1.1, 1.05, 1])[..., None]

    return rgb * (1 - chips[..., None]) + np.array([104, 84, 74.]) * chips[..., None]


def firn(photo):
    a = crust(photo, (88, 120), (0, 0, 300, 220), 1.25)
    y, x = np.mgrid[:88, :120] + .5
    edge = np.minimum.reduce((x, 120 - x, y, 88 - y)) + 2.2 * noise((88, 120), (12, 16), 18)
    a *= np.interp(edge, [0, 2, 5, 9, 18], [.62, .84, 1.07, 1.03, 1])[..., None]
    cut = np.abs((y + .12 * x + 2 * noise((88, 120), (5, 7), 3)) % 29 - 14.5)

    return a * np.interp(cut, [0, 1.2, 3], [.86, 1.04, 1])[..., None] * [.97, .99, 1.02]


def swatches():
    with TemporaryDirectory() as folder:
        old.make_atlas(Path(folder), props_only=True, equipment=True)
        before = np.asarray(Image.open(Path(folder) / "alpine.jpg").convert("RGB"), float)

    winter = np.asarray(Image.open(HERE / "winter.jpg").convert("RGB"), float)
    photo = np.asarray(Image.open(HERE / "photo.jpg").convert("RGB"))
    cell = lambda i: winter[i // 4 * 256 + 9:i // 4 * 256 + 247, i % 4 * 256 + 9:i % 4 * 256 + 247]
    relief = lambda a, depth=16, radius=6, strength=1.: old.surface_relief(a, depth=depth, radius=radius, strength=strength).astype(float)
    out = {**boards(photo), **slats(photo), **steel(photo), **stone(photo)}
    out.update(panel=panel(photo, (130, 95, 72), 312, 15, 77), panelgrey=panel(photo, (163, 156, 147), 184, 9, 78),
               snow=snow(photo), firn=firn(photo), paint=painted(photo))
    out["bark"] = relief(cell(1) * [1.03, .98, .93])
    ring = cell(2)[20:224, 4:234]
    out["end"] = relief(ring)
    out["cut"] = relief(cell(2)[60:170, 45:205] * [.96, .90, .82])
    wall = relief(cell(4), 18, 5, 1.25)
    out["masonry"] = grade(wall, (148, 146, 143), 1.25, .5)
    slate = np.asarray(Image.fromarray(np.uint8(cell(6))).resize((124, 92), Image.Resampling.LANCZOS))
    slate = np.tile(slate, (2, 2, 1)).astype(float)
    slate *= 1 + .16 * noise((184, 248), (13, 11), 15)[..., None]
    out["slates"] = relief(np.clip(slate, 0, 255), 12, 3)
    x, y, w, h = old.RECT["lime"]
    out["lime"] = before[y + 6:y + h - 6, x + 6:x + w - 6]
    x, y, w, h = old.RECT["chalet"]
    out["front"] = before[y + 6:y + h - 6, x + 6:x + w - 6]
    grain = cell(3)[:, :, :] @ LUMA
    grain = np.asarray(Image.fromarray(np.uint8(grain)).resize((248, 88), Image.Resampling.LANCZOS), float)
    out["grain"] = (grain - grain.mean())[..., None]

    for name in ("glass", "liftglass", "shutter", "canvas", "ice", "bough", "rail"):
        x, y, w, h = old.RECT[name]
        out[name] = before[y + 6:y + h - 6, x + 6:x + w - 6]

    out["tank"] = before[774:914, 774:1018]
    means = {key: before[y + 8:y + h - 8, x + 8:x + w - 8].mean((0, 1)) for key, (x, y, w, h) in old.RECT.items()}

    return out, means


def compose():
    tiles, means = swatches()
    grain = tiles.pop("grain")
    sheet = np.zeros((SIZE, SIZE, 3), np.uint8)
    now = {}

    for name, (x, y, w, h) in RECT.items():
        pad = 0 if GUTTER[name] < 4 else 4
        tile = np.uint8(np.clip(tiles[name], 0, 255))
        fitted = np.asarray(Image.fromarray(tile).resize((w - 2 * pad, h - 2 * pad), Image.Resampling.LANCZOS), float)

        if name in ("front", "lime"):
            fitted = fitted + .55 * grain
        if name in ("glass", "shutter", "rail", "tank"):
            fitted = np.asarray(Image.fromarray(np.uint8(np.clip(fitted, 0, 255))).filter(ImageFilter.UnsharpMask(1.2, 70, 0)), float)

        fitted = np.clip(fitted, 0, 255)
        now[name] = fitted.mean((0, 1))
        sheet[y:y + h, x:x + w] = np.pad(fitted, ((pad, pad), (pad, pad), (0, 0)), mode="edge")

    return Image.fromarray(sheet), means, now


def unit(v):
    return v / max(1e-9, np.linalg.norm(v))


def hashed(*values):
    return np.sin(np.round(np.asarray(values, float) * 8) @ np.array([12.9898, 78.233, 37.719, 9.151])[:len(values)]) * 43758.5453 % 1


def oriented(points, normal):
    c = points - points.mean(0)
    a = np.cross(normal, [0, 1, 0]) if abs(normal[1]) < .985 else np.array([1., 0, 0])
    a = unit(a)
    b = np.cross(normal, a)
    flat = np.c_[c @ a, c @ b]
    best = None

    for i in range(len(flat)):
        for j in range(i):
            d = flat[i] - flat[j]

            if np.hypot(*d) < 1e-5:
                continue

            d = d / np.hypot(*d)
            r = np.c_[flat @ d, flat @ [-d[1], d[0]]]
            size = np.ptp(r, axis=0)
            area = size.prod() - 1e-5 * size.max()

            if best is None or area < best[0]:
                best = (area, size, d)

    _, size, d = best
    along = a * d[0] + b * d[1]
    across = a * -d[1] + b * d[0]

    if size[1] > size[0]:
        along, across, size = across, along, size[::-1]
    if along @ [1, .3, .7] < 0:
        along = -along
    if across @ [.02, -1, .03] < 0:
        across = -across

    return along, across, size


def unwrapped(data):
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    prim, = doc["meshes"][0]["primitives"]
    pos, norm, col = (old.accessor(doc, data, 28 + length, prim["attributes"][k]) for k in ("POSITION", "NORMAL", "COLOR_0"))
    index = old.accessor(doc, data, 28 + length, prim["indices"]).astype("<u2")
    count = len(pos)
    step = float(np.abs(pos).max() / 32767)
    blocks = [np.zeros((count, 4), kind) for kind in ("<i2", "i1", "u1")]
    blocks[0][:, :3] = np.rint(pos / step)
    blocks[1][:, :3] = np.rint(norm * 127)
    blocks[2][:] = np.rint(col / (257 if col.dtype.itemsize == 2 else 1))
    blocks[2][:, 3] = 255
    blocks += [np.zeros((count, 2), "<u2"), index]
    views, body = [], bytearray()

    for i, block in enumerate(blocks):
        view = {"buffer": 0, "byteOffset": len(body), "byteLength": block.nbytes, "target": 34963 if i == 4 else 34962}
        views.append(view | ({"byteStride": 8 >> i} if i < 2 else {}))
        body += block.tobytes() + b"\0" * (-block.nbytes % 4)

    kinds = ((5122, "VEC3", 0), (5120, "VEC3", 1), (5121, "VEC4", 1), (5123, "VEC2", 1), (5123, "SCALAR", 0))
    accessors = [{"bufferView": i, "componentType": kind, "count": index.size if i == 4 else count, "type": shape} | ({"normalized": True} if unitary else {})
                 for i, (kind, shape, unitary) in enumerate(kinds)]
    accessors[0] |= {"min": blocks[0][:, :3].min(0).tolist(), "max": blocks[0][:, :3].max(0).tolist()}
    quantized = ["KHR_mesh_quantization"]
    doc = {
        "extensionsUsed": quantized, "extensionsRequired": quantized, "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "scale": [step] * 3}], "materials": doc["materials"],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2, "TEXCOORD_0": 3}, "indices": 4, "material": 0}]}],
        "buffers": [{"byteLength": len(body)}], "bufferViews": views, "accessors": accessors,
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    return bytearray(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)) + struct.pack("<I4s", len(text), b"JSON") + text
                     + struct.pack("<I4s", len(body), b"BIN\0") + bytes(body))


def welded(mesh):
    parent = list(range(len(mesh.groups)))
    edges = {}

    def root(i):
        while parent[i] != i:
            i = parent[i]

        return i

    for i, ids in enumerate(mesh.groups):
        face = tuple(np.rint(mesh.norm[ids[0]] / 6).astype(int))
        spots = sorted({tuple(p) for p in np.rint(mesh.points[ids] * 500).astype(int)})

        for a in range(len(spots)):
            for b in range(a):
                other = edges.setdefault((face, spots[b], spots[a]), i)

                if other != i:
                    parent[root(i)] = root(other)

    groups = {}

    for i, ids in enumerate(mesh.groups):
        groups.setdefault(root(i), []).append(ids)

    return [np.concatenate(g) for g in groups.values()]


def upright(face):
    n = face["n"]

    if abs(n[1]) > .96:
        return face["along"], face["across"]

    level = unit(np.cross([0, 1, 0], n))
    fall = np.cross(n, level)

    return level, fall if fall[1] < 0 else -fall


class Mesh:
    def __init__(self, path):
        self.data = bytearray(path.read_bytes())
        self.bare = b"TEXCOORD_0" not in self.data

        if self.bare:
            self.data = unwrapped(self.data)

        length = struct.unpack_from("<I", self.data, 12)[0]
        self.doc = json.loads(self.data[20:20 + length])
        self.name = path.name.split(".")[0]
        prim, = self.doc["meshes"][0]["primitives"]
        read = lambda i: old.accessor(self.doc, self.data, 28 + length, i)
        self.pos, self.norm, self.col, self.uv = (read(prim["attributes"][k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
        self.points = self.pos * np.array(self.doc["nodes"][0]["scale"])
        self.groups = old.components(read(prim["indices"]), len(self.pos))

        if self.bare:
            self.groups = welded(self)
        self.tex = self.uv.astype(float) * SIZE / 65535
        self.level = path.name.count(".lod") and int(path.name.split(".lod")[1][0])

    def key(self, group):
        if self.bare:
            return "bare"

        u, v = np.median(self.tex[group], axis=0)

        for name, (x, y, w, h) in old.RECT.items():
            if x <= u < x + w and y <= v < y + h:
                return "equip" if name == "base" else name

        raise ValueError(f"{self.name}: vertices outside the known atlas")


def solids(mesh, faces):
    where = {}
    parent = list(range(len(faces)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for i, face in enumerate(faces):
        for v in face["ids"]:
            where.setdefault(tuple(np.round(mesh.points[v] * 500).astype(int)), []).append((i, v))

    for spot in where.values():
        for i, _ in spot[1:]:
            parent[root(i)] = root(spot[0][0])

    bodies = {}

    for i in range(len(faces)):
        bodies.setdefault(root(i), []).append(i)

    return where, list(bodies.values())


def tube(mesh, faces, body):
    sides = [faces[i] for i in body if faces[i]["flat"] and faces[i]["size"][0] > 1.6 * faces[i]["size"][1]]

    if len(sides) < 5:
        return None

    axis = max(sides, key=lambda f: f["size"][0])["along"]
    sides = [f for f in sides if abs(f["along"] @ axis) > .97]
    turns = {tuple(np.round(f["n"] * 3).astype(int)) for f in sides}
    wide = np.array([f["size"][1] for f in sides])

    if len(turns) < 5 or np.percentile(wide, 90) > 1.7 * np.percentile(wide, 10) or np.median(wide) < .012:
        return None

    center = np.mean([mesh.points[f["ids"]].mean(0) for f in sides], axis=0)
    radius = np.median([np.linalg.norm(np.cross(mesh.points[f["ids"]].mean(0) - center, axis)) for f in sides])

    if radius > .75:
        return None

    above = np.array([0, 1., 0]) if abs(axis[1]) < .7 else np.array([.3, .2, 1.])
    rel = np.concatenate([mesh.points[f["ids"]] for f in sides]) - center
    rel -= np.outer(rel @ axis, axis)
    up = unit(rel[np.argmax(rel @ above)])

    return axis, center, {id(f) for f in sides}, up


def place(mesh, ids, name, u, v):
    x, y, w, h = RECT[name]
    g = GUTTER[name]
    side = 2 if g < 4 else g
    mesh.uv[ids, 0] = np.rint((x + side + np.clip(u, 0, 1) * (w - 2 * side)) * 65535 / SIZE)
    mesh.uv[ids, 1] = np.rint((y + g + np.clip(v, 0, 1) * (h - 2 * g)) * 65535 / SIZE)


def window(values, span, seed):
    length = np.ptp(values)
    share = min(1., length / span)

    return (values - values.min()) / max(length, 1e-6) * share + (1 - share) * seed


def held(values, span):
    t = values / span
    shift = np.floor(t.min() + 1e-6)

    if t.max() - shift > 1:
        shift = t.max() - 1

    t = t - shift

    return t if t.min() >= 0 else (t - t.min()) / max(np.ptp(t), 1e-6)


def soften(mesh, faces, where):
    result = mesh.norm.astype(float)

    for spot in where.values():
        if len(spot) < 2:
            continue

        drift = [v for i, v in spot if faces[i]["round"] == "snow"]

        if len(drift) > 1:
            mesh.col[drift, :3] = np.rint(mesh.col[drift, :3].astype(float).mean(0))

        for kind, limit, blend in (("snow", .2, 1.), ("rock", .60, .55), ("tube", .55, 1.)):
            members = [(faces[i], v) for i, v in spot if faces[i]["round"] == kind]

            for face, v in members:
                near = [(f["n"], f["area"]) for f, _ in members if f["n"] @ face["n"] > limit and (kind != "tube" or f["body"] == face["body"])]
                mean = unit(sum(n * a for n, a in near))
                result[v] = 127 * unit(face["n"] * (1 - blend) + mean * blend)

        bevels = [(faces[i], v) for i, v in spot if faces[i]["bevel"]]

        for face, v in bevels:
            near = [faces[i] for i, _ in spot if not faces[i]["bevel"] and not faces[i]["round"] and faces[i]["n"] @ face["n"] > .5]

            if near:
                result[v] = 127 * unit(max(near, key=lambda f: f["area"])["n"] + .35 * face["n"])

    mesh.norm[:] = np.clip(np.rint(result), -127, 127)


def survey(mesh, means):
    faces = []

    for ids in mesh.groups:
        pts = mesh.points[ids]
        n = mesh.norm[ids].astype(float)
        mean = unit(n.mean(0))
        flat = (n @ mean / 127).min() > .985
        key = mesh.key(ids)
        color = mesh.col[ids, :3].astype(float)
        along, across, size = oriented(pts, mean)
        faces.append({
            "ids": ids, "n": mean, "flat": flat, "key": key, "along": along, "across": across, "size": size,
            "area": max(size.prod(), 1e-7), "seen": np.clip(color * 1.55, 0, 235) if key == "bare" else means.get(key, np.array([190, 190, 185.])) * color / 255, "col": color,
            "bevel": False, "round": "", "mid": pts.mean(0), "body": -1,
        })

    return faces


def material(mesh, face):
    key, seen, name = face["key"], face["seen"], mesh.name
    tone = np.median(seen, axis=0)
    spread = np.ptp(tone)

    if key == "bare":
        pole = np.median(mesh.points[mesh.points[:, 1] > 7.1], axis=0)

        if face["mid"][1] > 5.3 and np.hypot(*(face["mid"] - pole)[[0, 2]]) > .12:
            return "flag"
        if tone[0] > 1.12 * tone[2]:
            return "wood"
        if face["mid"][1] < .7:
            return "masonry"

        return "slates" if face["n"][1] > .3 and face["area"] > .05 and face["mid"][1] < 4.9 else "steel"

    if key in ("timber", *old.FINISHES) and key != "chalet":
        return "greywood" if name in ("patrol", "fence") else "wood"
    if key == "zinc":
        return "greywood" if name == "fence" else "tin"
    if key == "paint":
        if name == "firepit" and tone[0] > tone[2] * 1.5:
            return "flame"
        if name == "base" and face["area"] > 7 and abs(face["n"][1]) < .3:
            return "greywood"
        if name == "base" and tone @ LUMA < 200 and 3 < face["mid"][1] < 5.2 and abs(face["n"][2]) > .9 and abs(face["mid"][0]) < 3.6 and .4 < face["size"][1] < .6:
            return "greywood"
        if spread < 34 and tone @ LUMA < 176:
            return "steel"

        return "paint"
    if key == "masonry":
        hewn = name in ("firepit", "trough", "starthut", "bench", "chalet", "lookout", "cairn", "top", "flood", "pylon")
        slab = name == "base" and np.hypot(*(face["mid"][[0, 2]] - [0, 1.7])) > 1.2

        return "block" if hewn and face["size"][0] < 1.3 or slab else "masonry"
    if key == "snow":
        return "snow"

    if key == "gneiss" and name in ("flood", "pylon", "top", "base", "mast", "wayfinder", "finger"):
        return "block"

    return {"gneiss": "rock", "chalet": "front", "lime": "lime"}.get(key, key)


def recolor(mesh, face, level, hue=None, mix=0.):
    value = face["seen"] @ LUMA
    tint = value[:, None] / level * 255 * np.ones(3)

    if hue is not None:
        tint = tint * hue
    if mix:
        chroma = face["seen"] / np.maximum(value, 1)[:, None]
        tint = tint * (1 + mix * (chroma - 1))

    mesh.col[face["ids"], :3] = np.clip(np.rint(tint), 0, 255)


def timber(mesh, face, now, role):
    ids, (length, width), mid = face["ids"], face["size"], face["mid"]
    pts = mesh.points[ids]
    seed = hashed(*mid, 1)
    pool = BROWN if role == "wood" else GREY
    name = f"board{pool[int(seed * 997) % len(pool)]}"
    u = pts @ face["along"]
    v = pts @ face["across"]
    level = now["board0" if role == "wood" else "board6"] @ LUMA * (1.1 if role == "wood" else 1)
    vary = 1 + .16 * (hashed(*mid, 2) - .5)
    hue = np.array([1, 1 + .05 * (hashed(*mid, 3) - .5), 1 + .10 * (hashed(*mid, 4) - .5)]) * vary
    warm = 0 if role == "wood" else .85 if mesh.name == "patrol" else .25

    if face["tube"]:
        axis, center, _, up = face["tube"]
        side = np.cross(axis, up)
        rel = pts - center
        angle = np.abs(np.arctan2(rel @ side, rel @ up)) / np.pi
        body = hashed(*center, 5)
        radius = np.median(np.linalg.norm(np.cross(rel, axis), axis=1))
        name = "log" if role == "wood" else f"board{pool[int(body * 997) % len(pool)]}"
        place(mesh, ids, name, window(pts @ axis, max(4., 52 * radius), body), angle if abs(axis[1]) < .7 else .16 + .60 * angle)
        recolor(mesh, face, now[name] @ LUMA * 1.06, hue, warm)
    elif width < .032 and length > .12:
        face["bevel"] = True
        place(mesh, ids, name, window(u, 5., seed), np.full(len(ids), .085))
        recolor(mesh, face, level * .9, hue, warm)
    elif mesh.level and mesh.name in LOG_HOUSES and .18 < width < .9 and .02 < -face["n"][1] < .12:
        place(mesh, ids, "log", window(u, max(4., 17 * width), hashed(*mid, 6)), .08 + .84 * (v - v.min()) / width)
        recolor(mesh, face, now["log"] @ LUMA * 1.06, hue)
    elif mesh.level == 2 and mesh.name in LOG_HOUSES and width >= .9 and .001 < -face["n"][1] < .02:
        x, y, w, h = RECT["board0"]
        boards = min(6, max(2, round(width / .4)))
        mesh.uv[ids, 0] = np.rint((x + 2 + window(u, 17 * width / boards, hashed(*mid, 6)) * (w - 4)) * 65535 / SIZE)
        mesh.uv[ids, 1] = np.rint((y + 1.5 + (v - v.min()) / width * (boards * h - 3)) * 65535 / SIZE)
        recolor(mesh, face, now["board0"] @ LUMA * 1.1, hue)
    elif length < .36 and width > .035 and length < 2.3 * width and face["flat"]:
        place(mesh, ids, "cut", .5 + (u - u.mean()) / .42, .5 + (v - v.mean()) / .42)
        recolor(mesh, face, (now["cut"] @ LUMA) * 1.04, hue, warm)
    elif mesh.name in ("bench", "picnic", "toboggan", "chair", "skirack") and length > .7 and .045 < width < .3:
        name = f"slat{int(seed * 997) % 2}"
        place(mesh, ids, name, (u - u.min()) / length, (v - v.min()) / width)
        recolor(mesh, face, now[name] @ LUMA * 1.12, hue)
    elif mesh.name == "skis":
        place(mesh, ids, "log", window(u, 7., hashed(*mid, 6)), .1 + .4 * seed + .2 * (v - v.min()) / width)
        recolor(mesh, face, now["log"] @ LUMA * 1.06, hue)
    elif .24 < width <= .66 and role == "wood" and abs(face["along"][1]) > .8:
        place(mesh, ids, "log", window(u, max(4., 17 * width), hashed(*mid, 6)), .08 + .76 * (v - v.min()) / width)
        recolor(mesh, face, now["log"] @ LUMA * 1.06, hue)
    elif .30 < width <= .66:
        first = pool[int(seed * 997) % (len(pool) - 1)]
        x, y, w, h = RECT[f"board{first}"]
        mesh.uv[ids, 0] = np.rint((x + 2 + window(u, max(5., 16 * width), hashed(*mid, 6)) * (w - 4)) * 65535 / SIZE)
        mesh.uv[ids, 1] = np.rint((y + 1.5 + (v - v.min()) / width * (2 * h - 3)) * 65535 / SIZE)
        recolor(mesh, face, level, hue, warm)
    elif width <= .66:
        t = (v - v.min()) / width

        if width < .07:
            t = .3 + .4 * seed + (t - .5) * width / .16

        if seed > .5:
            u = -u

        place(mesh, ids, name, window(u, max(5., 32 * width), hashed(*mid, 6)), t)
        recolor(mesh, face, level, hue, warm)
    else:
        across, along = v, u

        gable = mesh.name == "base" and mid[1] > 3 and abs(face["n"][2]) > .9

        if gable or abs(face["n"][1]) < .3 and length < 1.5 * width and abs(face["along"][1]) < .5:
            across, along = u, v

        name, span, count = ("panel", 4.6, 15) if role == "wood" else ("panelgrey", 2.8, 9)
        place(mesh, ids, name, window(across, span, round(seed * count) / count), window(along, 3.4, seed))
        recolor(mesh, face, now[name] @ LUMA * (1.08 if role == "wood" else 1), hue, warm)


def metal(mesh, face, now):
    ids, (length, width), mid = face["ids"], face["size"], face["mid"]
    pts = mesh.points[ids]
    seed = hashed(*mid, 1)
    u, v = pts @ face["along"], pts @ face["across"]
    name = f"beam{int(seed * 997) % 2}"

    if face["tube"]:
        axis, center, _, up = face["tube"]
        rel = pts - center
        angle = np.abs(np.arctan2(rel @ np.cross(axis, up), rel @ up)) / np.pi
        place(mesh, ids, name, window(pts @ axis, 2.6, hashed(*center, 2)), .17 + .62 * angle)
    elif width < .032:
        face["bevel"] = True
        place(mesh, ids, name, window(u, 2.6, seed), np.full(len(ids), .06))
    elif length > 1.9 * width and width < .5:
        t = (v - v.min()) / width
        place(mesh, ids, name, window(u, 2.6, seed), t if width > .055 else .35 + .3 * t)
    else:
        name = "plate"
        place(mesh, ids, name, (v - v.min()) / max(width, .5), (u - u.min()) / max(length, .7))

    recolor(mesh, face, now[name] @ LUMA * .96, None, .2)


def ground(mesh, face, extent):
    pts, n = mesh.points[face["ids"]], face["n"]
    x, y, z = pts.T

    if abs(n[1]) > .55:
        return x, z
    if abs(n[0]) > abs(n[2]):
        return z, -y

    return x, -y


def spread_snow(mesh, faces):
    if not faces:
        return

    pts = mesh.points[np.concatenate([f["ids"] for f in faces])]
    norm = mesh.norm[np.concatenate([f["ids"] for f in faces])].astype(float) / 127
    top = pts[:, 1].max()
    lean = {}

    for p, n in zip(np.rint(pts * 500).astype(int), norm):
        lean.setdefault(tuple(p), []).append(n[[0, 2]])

    lean = {p: np.mean(n, axis=0) for p, n in lean.items()}

    def unrolled(p):
        side = np.array([lean[tuple(k)] for k in np.rint(p * 500).astype(int)])

        return p[:, [0, 2]] + side * (top - p[:, 1])[:, None]

    flat = unrolled(pts)
    turn = [1, 0] if np.ptp(flat[:, 1]) > np.ptp(flat[:, 0]) else [0, 1]
    flat = flat[:, turn]
    low, size = flat.min(0), np.ptp(flat, axis=0)
    span = np.clip(max(size[0], 2 * size[1]), 1.3, 5.2)

    for face in faces:
        spots = unrolled(mesh.points[face["ids"]])[:, turn] - low
        face["drift"] = [held(spots[:, 0], span), held(spots[:, 1], span / 2)]


def dress(mesh, means, now):
    faces = survey(mesh, means)
    where, bodies = solids(mesh, faces)

    for number, body in enumerate(bodies):
        round_body = tube(mesh, faces, body)

        for i in body:
            faces[i]["body"] = number
            faces[i]["tube"] = round_body if round_body and id(faces[i]) in round_body[2] else None

        spread_snow(mesh, [faces[i] for i in body if faces[i]["key"] == "snow"])

    extent = np.ptp(mesh.points, axis=0).max()

    for face in faces:
        ids, (length, width) = face["ids"], face["size"]
        pts, key = mesh.points[ids], face["key"]
        role = material(mesh, face)
        seed = hashed(*face["mid"], 1)
        u, v = pts @ face["along"], pts @ face["across"]

        if role in ("wood", "greywood"):
            timber(mesh, face, now, role)
        elif role == "steel":
            metal(mesh, face, now)
        elif role == "rock":
            face["round"] = "rock"
            place(mesh, ids, "rock", *map(held, ground(mesh, face, extent), (1.7, 1.15)))
            recolor(mesh, face, now["rock"] @ LUMA * .93, None, .35)
        elif role == "snow" and mesh.name == "fort" and len(ids) == 4:
            place(mesh, ids, "snow", held(window(u, 3.25, seed), 1.0), .5 + (v - v.mean()) / 1.63)
            recolor(mesh, face, now["snow"] @ LUMA * .985, None, .9)
        elif role == "snow":
            face["round"] = "snow"
            place(mesh, ids, "snow", *face["drift"])
            recolor(mesh, face, now["snow"] @ LUMA * .985, None, .9)
        elif role == "flame":
            top = np.clip(pts[:, 1] / max(mesh.points[:, 1].max(), .1), 0, 1)[:, None]
            place(mesh, ids, "paint", .5 + .04 * (u - u.mean()), .5 + .04 * (v - v.mean()))
            mesh.col[ids, :3] = np.rint(np.array([255, 96, 20]) * (1 - top) + np.array([255, 214, 92]) * top)
        elif role == "flag":
            cloth = np.array([196, 92, 44.] if face["seen"].mean() > 150 else [62, 66, 60.])
            place(mesh, ids, "canvas", window(u, 1.6, seed), window(v, .8, seed))
            mesh.col[ids, :3] = np.clip(np.rint(cloth / now["canvas"] * 255), 0, 255)
        elif role == "paint":
            level = now["paint"] @ LUMA

            if face["tube"]:
                face["round"] = "tube"

            if width < .032:
                face["bevel"] = length > .12
                place(mesh, ids, "paint", window(u, 1.6, seed), np.full(len(ids), .5))
            elif length < .25:
                place(mesh, ids, "paint", window(u, 1.6, .2 + .6 * seed), window(v, .8, .2 + .6 * hashed(*face["mid"], 2)))
            elif length > 5 * width:
                place(mesh, ids, "paint", .08 + .84 * (u - u.min()) / length, .3 + .4 * (v - v.min()) / width)
            elif length < 1.2 and not (mesh.name == "finger" and length > .5):
                place(mesh, ids, "paint", .1 + .8 * window(u, 1.6, seed), .1 + .8 * window(v, .8, hashed(*face["mid"], 2)))
            else:
                place(mesh, ids, "paint", (u - u.min()) / length, (v - v.min()) / width)

            tint = face["seen"] / level * 255
            value = (tint @ LUMA)[:, None]
            mesh.col[ids, :3] = np.clip(np.rint(value + (tint - value) * 1.12), 0, 255)
        elif role in ("masonry", "block"):
            level = now[role] @ LUMA

            u, v = (pts @ axis for axis in upright(face))

            if role == "block":
                span = max(np.ptp(u), 1.36 * np.ptp(v))
                place(mesh, ids, "block", window(u, span, seed), window(v, span / 1.36, hashed(*face["mid"], 2)))
            else:
                place(mesh, ids, "masonry", window(u, 1.9, seed), window(v, 1.4, hashed(*face["mid"], 2)))

            recolor(mesh, face, level * (1.08 if role == "block" else 1), None, .5)
        elif role == "slates":
            a, b = (pts @ axis for axis in upright(face))
            place(mesh, ids, "slates", window(a, 4., seed), window(b, 3., hashed(*face["mid"], 2)))
            recolor(mesh, face, now["slates"] @ LUMA)
        elif role == "tin":
            u, v = (pts @ axis for axis in upright(face))
            place(mesh, ids, "tin", window(u, 2.8, round(seed * 8) / 8), window(v, 1.6, seed))
            recolor(mesh, face, now["tin"] @ LUMA, None, .4)
        elif role == "end":
            x, y, w, h = old.RECT["end"]
            st = (mesh.tex[ids] - [x + 6.5, y + 6.5]) / [w - 13, h - 13]
            place(mesh, ids, "end", *st.T)
            recolor(mesh, face, now["end"] @ LUMA * .93, np.array([1.03, .99, .93]) * (.88 + .24 * seed))
        elif role == "bark":
            if face["tube"]:
                axis, center, _, up = face["tube"]
                rel = pts - center
                angle = np.abs(np.arctan2(rel @ np.cross(axis, up), rel @ up)) / np.pi
                place(mesh, ids, "bark", .06 + .88 * angle, window(pts @ axis, 1.8, hashed(*center, 3)))
                face["round"] = "tube"
            else:
                u, v = (pts @ axis for axis in upright(face))
                place(mesh, ids, "bark", window(u, .9, seed), window(v, 1.8, seed))
            recolor(mesh, face, now["bark"] @ LUMA)
        elif role == "equip":
            tank = mesh.tex[ids]

            if mesh.name == "drum":
                place(mesh, ids, "tank", (tank[:, 0] - 774.5) / 243, (tank[:, 1] - 774.5) / 139)
            else:
                name = f"slat{int(seed * 997) % 2}"
                place(mesh, ids, name, (u - u.min()) / length, (v - v.min()) / width)
                value = face["col"] @ LUMA * 120 / (now[name] @ LUMA)
                mesh.col[ids, :3] = np.clip(np.rint(value[:, None] * np.ones(3)), 0, 255)
        else:
            source = "chalet" if role == "front" else key
            x, y, w, h = old.RECT[source]
            st = (mesh.tex[ids] - [x + 6.5, y + 6.5]) / [w - 13, h - 13]
            place(mesh, ids, role, *st.T)

        if face["tube"] and role in ("wood", "greywood", "steel"):
            face["round"] = "tube"

    soften(mesh, faces, where)


def stamp(mesh, target):
    length = struct.unpack_from("<I", mesh.data, 12)[0]
    body = bytes(mesh.data[20 + length:])
    mesh.doc.setdefault("asset", {})["generator"] = STAMP
    text = json.dumps(mesh.doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    head = struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(body)) + struct.pack("<I4s", len(text), b"JSON")
    target.write_bytes(head + text + body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("textures", type=Path)
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate output directory")

    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    atlas, means, now = compose()
    atlas.save(args.textures / "alpine.jpg", quality=86, optimize=True)
    old.write_etc(args.textures / "alpine.etc", atlas)

    for path in sorted(args.source.glob("*.glb")):
        name = path.name.split(".")[0]

        if name in SCANNED_TREES or args.only and name not in args.only.split(","):
            continue

        head = path.read_bytes()
        length = struct.unpack_from("<I", head, 12)[0]
        doc = json.loads(head[20:20 + length])

        if doc.get("images"):
            continue
        if doc.get("asset", {}).get("generator") == STAMP:
            raise SystemExit(f"{path}: already carries this pass, start from the equipment.py output")

        mesh = Mesh(path)
        dress(mesh, means, now)
        stamp(mesh, args.output / path.name)


if __name__ == "__main__":
    main()
