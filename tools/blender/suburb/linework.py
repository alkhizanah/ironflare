"""Overhead wires and the flyover stairs for the Suburb, and the poles without their old wires.

python3 tools/blender/suburb/linework.py SOURCE_FOLDER OUTPUT_FOLDER [poles] [spans] [stairs]

poles reads pole*.glb and pole*.ao from the finished kit in SOURCE_FOLDER, cuts the wire stubs
off and moves the shaft onto the collision centre. spans writes span, longspan and drop with
their .lods files, stairs writes stairs.glb; neither reads anything. AO is baked afterwards.
"""
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

SHAFT = 0.5165
SMOOTH, CONCRETE, PRECAST, STEEL = 2, 10, 26, 30


def pack(path, name, streams, index):
    views, accessors, blob = [], [], bytearray()

    def add(array, kind, target, **extra):
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        code = {"float32": 5126, "uint16": 5123}[array.dtype.name]
        accessors.append({"bufferView": len(views) - 1, "componentType": code, "count": len(array), "type": kind, **extra})

        return len(accessors) - 1

    p, n, uv, c = streams
    p = p.astype(np.float32)
    at = {"POSITION": add(p, "VEC3", 34962, min=p.min(0).tolist(), max=p.max(0).tolist()),
          "NORMAL": add(n.astype(np.float32), "VEC3", 34962),
          "TEXCOORD_0": add(uv.astype(np.float32), "VEC2", 34962),
          "COLOR_0": add(c.astype(np.uint16), "VEC4", 34962, normalized=True)}
    i = add(index.reshape(-1, 1).astype(np.uint16), "SCALAR", 34963)
    blob.extend(b"\0" * (-len(blob) % 4))
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
           "materials": [{"name": "kit", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.9}}],
           "meshes": [{"primitives": [{"attributes": at, "indices": i, "material": 0}]}],
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(blob)) + struct.pack("<II", len(head), 0x4E4F534A) + head
                     + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    print(path.name, "tris", index.size // 3, "verts", len(p), "min", p.min(0).round(3), "max", p.max(0).round(3), "bytes", path.stat().st_size)


def load(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    blob = np.frombuffer(data[28 + size:], np.uint8)
    types = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    widths = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def accessor(index):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        kind = types[a["componentType"]]
        width = widths[a["type"]]
        length = np.dtype(kind).itemsize * width
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        at = start + np.arange(a["count"])[:, None] * view.get("byteStride", length) + np.arange(length)[None]

        return blob[at].reshape(-1).view(kind).reshape(a["count"], width).copy()

    return doc, accessor


def comps(points, triangles):
    unique, inverse = np.unique(np.round(points, 3), axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    joined = inverse[triangles]
    label = np.arange(len(unique))

    while True:
        low = label[joined].min(1)
        next_label = label.copy()

        for corner in range(3):
            np.minimum.at(next_label, joined[:, corner], low)

        if (next_label == label).all():
            return unique, inverse, joined, label

        label = next_label


class Mesh:
    def __init__(self):
        self.p, self.n, self.uv, self.c, self.i = [], [], [], [], []

    def vert(self, p, n, uv, rgb, layer):
        self.p.append(p)
        self.n.append(n)
        self.uv.append(uv)
        self.c.append([min(max(v, 0), 255) * 257 for v in rgb] + [layer * 65535 / 64])

        return len(self.p) - 1

    def face(self, points, normal, uvs, rgb, layer, light=None):
        q = [np.array(p, float) for p in points]
        n = np.array(normal, float)
        n /= np.linalg.norm(n)
        light = light or [1] * len(q)
        turned = np.dot(np.cross(q[1] - q[0], q[2] - q[0]), n) < 0
        base = [self.vert(p, n, uv, np.array(rgb) * k, layer) for p, uv, k in zip(q, uvs, light)]

        for k in range(1, len(q) - 1):
            self.i += [base[0], base[k + 1], base[k]] if turned else [base[0], base[k], base[k + 1]]

    def tube(self, points, radius, sides, rgb, layer, turn=0.0):
        points = [np.array(p, float) for p in points]
        rings = []

        for k, p in enumerate(points):
            d = points[min(k + 1, len(points) - 1)] - points[max(k - 1, 0)]
            d /= np.linalg.norm(d)
            side = np.cross(d, (0, 1, 0)) if abs(d[1]) < 0.9 else np.array((1.0, 0, 0))
            side /= np.linalg.norm(side)
            up = np.cross(side, d)
            ring = []

            for s in range(sides):
                a = turn + s * math.tau / sides
                n = side * math.sin(a) + up * math.cos(a)
                along = np.linalg.norm(p - points[0])
                ring.append(self.vert(p + n * radius, n, (along * 0.625, s / sides * 0.2), np.array(rgb) * (0.86 + 0.14 * n[1]), layer))

            rings.append(ring)

        for a, b in zip(rings, rings[1:]):
            for s in range(sides):
                t = (s + 1) % sides
                quad = [a[s], a[t], b[t], b[s]]
                q = [np.array(self.p[v]) for v in quad]
                out = np.array(self.n[quad[0]]) + np.array(self.n[quad[1]])
                flip = np.dot(np.cross(q[1] - q[0], q[2] - q[0]), out) < 0
                quad = quad[::-1] if flip else quad
                self.i += [quad[0], quad[1], quad[2], quad[0], quad[2], quad[3]]

    def save(self, folder, stem):
        pack(folder / f"{stem}.glb", stem.split(".")[0], (np.array(self.p), np.array(self.n), np.array(self.uv), np.rint(np.array(self.c))), np.array(self.i))


def poles(source, out):
    for path in sorted(source.glob("pole*.glb")):
        doc, acc = load(path)
        q = doc["meshes"][0]["primitives"][0]
        a = q["attributes"]
        p, n, uv, c = (acc(a[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
        i = acc(q["indices"]).reshape(-1, 3).astype(int)

        if abs(p[p[:, 1] < 0.3][:, 0].mean()) < 0.05:
            (out / path.name).write_bytes(path.read_bytes())
            (out / path.name).with_suffix(".ao").write_bytes(path.with_suffix(".ao").read_bytes())
            continue

        shift = SHAFT
        u, inv, j, label = comps(p, i)
        wire = np.zeros(len(u), bool)

        for k in np.unique(label[j]):
            part = label == k
            v = u[part]

            if np.ptp(v[:, 2]) > 1.5:
                wire |= part

        gone = wire[inv]

        if path.name == "pole.lod.glb":
            tri = p[i]
            loose = (np.abs(tri[:, :, 2]).max(1) > 0.7) & (tri[:, :, 1].min(1) > 4.7)
            keep = ~(gone[i].any(1) | loose)
        else:
            keep = ~gone[i].any(1)

        used = np.unique(i[keep])
        remap = np.full(len(p), -1)
        remap[used] = np.arange(len(used))
        ao = path.with_suffix(".ao").read_bytes()
        assert len(ao) == len(p) + 1
        p = p[used] + np.array([shift, 0, 0], np.float32)
        print("  removed", int((~keep).sum()), "of", len(i))
        pack(out / path.name, "pole", (p, n[used], uv[used], c[used]), remap[i[keep]])
        (out / path.name).with_suffix(".ao").write_bytes(ao[:1] + bytes(np.frombuffer(ao[1:], np.uint8)[used]))


WIRES = [(x, z) for z, xs in ((7.7, (0.3, 0.95)), (7.15, (0.15, 0.6, 1.6)), (6.6, (0.25, 1.25))) for x in xs]
GREY, BLACK = (104, 105, 104), (46, 44, 43)
WIDTHS = (0.0125, 0.0175, 0.0245, 0.0345, 0.048, 0.066)
FLATS = (11, 18, 29, 43, 64)
PIXEL = 0.00219
KEPT = (0, 2, 4, 5)


def strand(m, length, x, y, sag, radius, bends, rgb):
    points = []

    for k in range(bends + 1):
        t = k / bends
        points.append((x, y - 4 * sag * t * (1 - t), (t - 0.5) * length))

    m.tube(points, radius, 3, rgb, STEEL)


def steps(out, stem, build, reach):
    for slot, level in enumerate(KEPT):
        m = Mesh()
        build(m, WIDTHS[level], level)
        m.save(out, stem if slot == 0 else f"{stem}.lod{slot}")

    near = [max(f - reach + 8, 2 + k * 5) for k, f in enumerate(FLATS)]
    (out / f"{stem}.lods").write_text(" ".join(f"{near[k] * PIXEL:.5f}" for k in (0, 2, 4)) + "\n")


def spans(source, out):
    def span(length, sag, low):
        def build(m, radius, level):
            bends = (6, 4, 3, 3, 3, 3)[level]

            for x, z in WIRES:
                strand(m, length, x, z + 0.24, sag, radius, bends, GREY)

            strand(m, length, 0.2, 4.92, low, max(0.025, radius), bends, BLACK)

        return build

    steps(out, "span", span(16.38, 0.34, 0.42), 8.6)
    steps(out, "longspan", span(32.76, 0.8, 0.55), 16.6)
    steps(out, "drop", lambda m, radius, level: strand(m, 10, 0, 0, 0.24, radius * 0.9, (4, 3, 2, 2, 2, 2)[level], BLACK), 8)


def stairs(source, out):
    m = Mesh()
    wall, tread, pad, rail = (156, 149, 139), (146, 139, 130), (62, 60, 57), (150, 152, 152)
    plane = lambda x: 0.45 * (6 - x)
    outer, inner, infill = 1.4, 1.28, 1.24
    top, band = 0.82, 0.5
    toe = 6 - band / 0.45
    count = 36
    run = 12 / count
    rise = 5.4 / count
    flat = lambda p: (p[0] / 3.4 + 0.31, (plane(p[0]) + top - p[1]) / 2.7 + 0.02)
    plumb = lambda p: (p[0] / 3.4 + 0.31, 0.98 - p[1] / 2.9)
    across = lambda p: (p[2] / 3.4 + 0.52, p[0] / 3.4)

    for s in (-1, 1):
        o, w, f = s * outer, s * inner, s * infill
        side = [(-6, plane(-6) + top, o), (6, top, o), (6, 0, o), (toe, 0, o), (-6, plane(-6) - band, o)]
        m.face(side, (0, 0, s), [flat(p) for p in side], wall, CONCRETE, [1, 1, 0.8, 0.82, 0.9])
        low = [(0, 0, f), (toe, 0, f), (0, plane(0) - band, f)]
        m.face(low, (0, 0, s), [plumb(p) for p in low], tread, CONCRETE, [0.72, 0.72, 0.6])
        lip = [(toe, 0, o), (0, plane(0) - band, o), (0, plane(0) - band, f), (toe, 0, f)]
        m.face(lip, (-0.45, -1, 0), [across(p) for p in lip], tread, CONCRETE, [0.6] * 4)
        face = [(-6, plane(-6) + top, w), (6, top, w), (6, 0, w), (-6, plane(-6) - 0.1, w)]
        m.face(face, (0, 0, -s), [flat(p) for p in face], wall, CONCRETE, [1, 1, 0.76, 0.76])
        end = [(6, 0, w), (6, 0, o), (6, top, o), (6, top, w)]
        m.face(end, (1, 0, 0), [(p[2] / 3.4 + 0.6, 0.3 - p[1] / 2.9) for p in end], wall, CONCRETE, [0.8, 0.8, 1, 1])
        c0, c1 = s * (inner - 0.04), s * (outer + 0.04)
        a, b = -6, 6.05
        high = lambda x, k: plane(x) + top + k
        cap = {
            (0.45, 1, 0): ([(a, high(a, 0.09), c0), (b, high(b, 0.09), c0), (b, high(b, 0.09), c1), (a, high(a, 0.09), c1)], 1.08),
            (0, 0, s): ([(a, high(a, 0), c1), (b, high(b, 0), c1), (b, high(b, 0.09), c1), (a, high(a, 0.09), c1)], 1.02),
            (0, 0, -s): ([(a, high(a, 0), c0), (b, high(b, 0), c0), (b, high(b, 0.09), c0), (a, high(a, 0.09), c0)], 1.02),
            (1, 0, 0): ([(b, high(b, 0), c0), (b, high(b, 0), c1), (b, high(b, 0.09), c1), (b, high(b, 0.09), c0)], 1.02),
            (-0.45, -1, 0): ([(a, high(a, 0), c0), (b, high(b, 0), c0), (b, high(b, 0), c1), (a, high(a, 0), c1)], 0.6),
        }

        for n, (points, light) in cap.items():
            m.face(points, n, [(p[0] / 1.7 + 0.1, 0.12 + (p[2] - c0) * s + (p[1] - high(p[0], 0))) for p in points], wall, PRECAST, [light] * 4)

        z = s * 1.34
        m.tube([(-5.98, high(-5.98, 0.34), z), (5.72, high(5.72, 0.34), z), (5.9, high(5.9, 0.24), z), (5.9, high(5.9, 0.08), z)], 0.032, 6, rail, STEEL)

        for k in range(6):
            x = -5.4 + k * 1.95
            m.tube([(x, high(x, 0.06), z), (x, high(x, 0.33), z)], 0.018, 3, rail, STEEL)

    for k in range(count):
        front = 6 - k * run
        back = front - run
        y = rise * (k + 0.5)
        under = max(y - rise, 0)
        nose = front - 0.055
        grain = (k * 0.137) % 0.12
        u0, u1 = 0.04 + (k % 5) * 0.02, 0.86 + (k % 5) * 0.02
        m.face([(front, under, -inner), (front, under, inner), (front, y, inner), (front, y, -inner)], (1, 0, 0),
               [(u0, 0.44), (u1, 0.44), (u1, 0.38), (u0, 0.38)], tread, PRECAST, [0.52, 0.52, 0.72, 0.72])
        m.face([(front, y, -inner), (front, y, inner), (nose, y, inner), (nose, y, -inner)], (0, 1, 0),
               [(u0, 0.1), (u1, 0.1), (u1, 0.12), (u0, 0.12)], pad, SMOOTH)
        m.face([(nose, y, -inner), (nose, y, inner), (back, y, inner), (back, y, -inner)], (0, 1, 0),
               [(u0, 0.18 + grain), (u1, 0.18 + grain), (u1, 0.06 + grain), (u0, 0.06 + grain)], tread, PRECAST, [1.06, 1.06, 0.82, 0.82])

    soffit = [(0, plane(0) - band, -outer), (0, plane(0) - band, outer), (-6, plane(-6) - band, outer), (-6, plane(-6) - band, -outer)]
    m.face(soffit, (-0.45, -1, 0), [across(p) for p in soffit], tread, CONCRETE, [0.58, 0.58, 0.7, 0.7])
    stop = [(0, 0, -infill), (0, 0, infill), (0, plane(0) - band, infill), (0, plane(0) - band, -infill)]
    m.face(stop, (-1, 0, 0), [(p[2] / 3.4 + 0.42, 0.98 - p[1] / 2.9) for p in stop], tread, CONCRETE, [0.72, 0.72, 0.56, 0.56])
    head = [(-6, plane(-6) - band, -outer), (-6, plane(-6) - band, outer), (-6, plane(-6), outer), (-6, plane(-6), -outer)]
    m.face(head, (-1, 0, 0), [(p[2] / 3.4 + 0.42, 0.5 - p[1] / 2.9) for p in head], tread, CONCRETE, [0.7] * 4)
    m.save(out, "stairs")


def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    for name in sys.argv[3:] or ["poles", "spans", "stairs"]:
        {"poles": poles, "spans": spans, "stairs": stairs}[name](source, out)


if __name__ == "__main__":
    main()
