import json
import math
import struct
from pathlib import Path

import numpy as np

DEST = Path(__file__).resolve().parents[2] / "src/client/assets/cars/veloce"
FINISHES = (
    ("Pearl", "d8dcdf", 0.30, 0.22),
    ("Rubber", "232529", 0.00, 0.73),
    ("Bronze", "b6916e", 0.84, 0.25),
    ("Graphite", "13171c", 0.36, 0.48),
    ("Rotor", "928e8b", 0.70, 0.46),
    ("Silver", "d6dbe0", 0.92, 0.23),
    ("Turbine", "414349", 0.62, 0.33),
)
RUBBER, BRONZE, GRAPHITE, ROTOR, SILVER, TURBINE = range(1, 7)
TAU = math.tau


def material(name, rgb, metal, rough):
    color = [v / 255 for v in bytes.fromhex(rgb)] + [1]
    return {
        "name": name,
        "pbrMetallicRoughness": {"baseColorFactor": color, "metallicFactor": metal, "roughnessFactor": rough},
    }


def point(r, depth, a, offset=0):
    c, s = math.cos(a), math.sin(a)
    return -depth, r * c - offset * s, r * s + offset * c


def normal(a, slope, twist=0):
    return point(math.sin(slope), math.cos(slope) * math.cos(twist), a, math.cos(slope) * math.sin(twist))


def vertex(p, n, light=1, uv=None):
    shade = round(255 * light)
    return p, n, uv or (0.5 + p[1], 0.5 + p[2]), (shade, shade, shade, 255)


class Wheel:
    def __init__(self):
        self.faces = {}

    def face(self, mat, *corners):
        faces = self.faces.setdefault(mat, [])
        for i in range(1, len(corners) - 1):
            faces.append((corners[0], corners[i], corners[i + 1]))

    def ring(self, mat, count, low, high, uv=None):
        def edge(row, i, v):
            r, depth, tilt, light = row
            u = i / count
            a = u * TAU
            return vertex(point(r, depth, a), normal(a, tilt), light, (u, v) if uv else None)

        v0, v1 = uv or (None, None)
        for i in range(count):
            self.face(mat, edge(low, i, v0), edge(low, i + 1, v0), edge(high, i + 1, v1), edge(high, i, v1))

    def disc(self, mat, count, r, depth, inner, outer, back=False):
        sign = 1 if back else -1
        ctr = vertex((-depth, 0, 0), (sign, 0, 0), inner)

        def edge(i):
            a = -sign * TAU * i / count
            return vertex(point(r, depth, a), (sign, 0, 0), outer)

        for i in range(count):
            self.face(mat, ctr, edge(i + 1), edge(i))

    def tyre(self, count):
        profile = [
            (0.307, 0.135, -0.62, 0.49),
            (0.342, 0.145, 0.19, 0.98),
            (0.370, 0.110, 1.35, 0.81),
            (0.370, -0.110, 1.79, 0.81),
            (0.342, -0.145, 2.95, 0.68),
        ]
        v = (0, 0.09, 0.2, 0.8, 1.0)
        for i, (low, high) in enumerate(zip(profile, profile[1:])):
            self.ring(RUBBER, count, low, high, (v[i], v[i + 1]))
        self.disc(GRAPHITE, count, 0.342, -0.145, 0.47, 0.99, back=True)

    def turbine(self, count):
        self.ring(SILVER, count, (0.291, 0.137, -0.67, 0.60), (0.307, 0.135, 0.82, 1.0))
        for i in range(count):
            for start, end, twist, light0, light1, rise0, rise1 in (
                (0, 0.26, -0.79, 0.48, 0.97, 0, 0.006),
                (0.26, 1, 0.24, 0.94, 0.22, 0.006, 0),
            ):

                def vane(t, outer, rise, light):
                    a = (i + t) * TAU / count + (0.212 if outer else 0)
                    r, d = (0.297, 0.129) if outer else (0.215, 0.117)
                    return vertex(point(r, d + rise, a), normal(a, -0.18 - twist * 0.47, twist), light)

                self.face(
                    TURBINE,
                    vane(start, False, rise0, light0),
                    vane(end, False, rise1, light1),
                    vane(end, True, rise1, light1),
                    vane(start, True, rise0, light0),
                )
        self.ring(BRONZE, count, (0.200, 0.122, -0.60, 0.78), (0.221, 0.126, 0.70, 1.0))
        self.ring(GRAPHITE, count, (0.196, 0.056, -1.57, 0.29), (0.200, 0.122, -1.29, 0.92))
        self.disc(GRAPHITE, count, 0.196, 0.056, 0.35, 0.68)

    def brake(self, rear):
        radius = 0.151 if rear else 0.162
        self.ring(ROTOR, 24, (0.073, 0.062, -0.05, 0.33), (radius, 0.062, 0.12, 0.55))
        for i in range(5):
            for j in range(3):
                a = TAU * (i + 0.25 + j * 0.086) / 5
                r = radius - 0.014 - 0.012 * j
                holes = [
                    vertex(point(r + dr, 0.0626, a, t), (-1, 0, 0), 0.50)
                    for dr, t in ((-0.003, -0.002), (-0.002, 0.003), (0.003, 0.002), (0.002, -0.003))
                ]
                self.face(GRAPHITE, *holes)

    def spokes(self, far):
        for i in range(5):
            a = i * TAU / 5
            if far:
                section = ((-1, -0.013, 0.52, -0.69), (0, 0, 1, 0), (1, -0.013, 0.52, 0.69))
                stations = ((0.036, 0.021, 0.122), (0.211, 0.017, 0.126))
            else:
                section = (
                    (-1, -0.042, 0.26, -1.46),
                    (-0.77, 0, 1.0, -0.39),
                    (-0.42, -0.002, 0.77, 0.34),
                    (0, -0.013, 0.14, 0),
                    (0.42, -0.002, 0.77, -0.34),
                    (0.77, 0, 1.0, 0.39),
                    (1, -0.042, 0.26, 1.46),
                )
                stations = ((0.052, 0.031, 0.116), (0.131, 0.015, 0.111), (0.206, 0.024, 0.123))

            def row(r, w, d):
                return [
                    vertex(point(r, d + delta, a, t * w), normal(a, 0.08 if r < 0.12 else -0.12, tilt), light)
                    for t, delta, light, tilt in section
                ]

            for low, high in zip(stations, stations[1:]):
                left, right = row(*low), row(*high)
                for j in range(len(section) - 1):
                    self.face(BRONZE, left[j], left[j + 1], right[j + 1], right[j])

    def hub(self):
        self.ring(BRONZE, 20, (0.037, 0.136, -0.43, 1), (0.071, 0.112, 1.19, 0.56))
        self.disc(GRAPHITE, 20, 0.037, 0.136, 0.54, 0.92)
        for i in range(5):
            a = TAU * (i + 0.5) / 5
            mid = vertex(point(0.051, 0.1335, a), (-1, 0, 0), 0.26)

            def corner(j):
                angle = j * TAU / 6
                p = point(0.051 + 0.008 * math.cos(angle), 0.130, a, 0.008 * math.sin(angle))
                return vertex(p, normal(a + angle, 0.91), 0.90)

            for j in range(6):
                self.face(SILVER, mid, corner(j + 1), corner(j))
        for s in (-1, 1):
            coords = ((0.014, 0.015 * s), (0.014, 0.010 * s), (-0.014, 0), (-0.004, 0.009 * s))
            icon = [vertex((-0.1365, y, z), (-1, 0, 0), 0.92) for y, z in coords]
            self.face(BRONZE, *(icon if s > 0 else icon[::-1]))

    def build(self, far, rear):
        n = 16 if far else 40
        self.tyre(n)
        if far:
            self.ring(SILVER, n, (0.219, 0.125, -0.36, 0.24), (0.307, 0.135, 0.51, 0.64))
            self.ring(BRONZE, n, (0.197, 0.105, -0.41, 0.67), (0.219, 0.125, 0.35, 0.94))
            self.disc(GRAPHITE, n, 0.197, 0.105, 0.96, 0.57)
            self.disc(BRONZE, 12, 0.061, 0.125, 0.23, 0.91)
        else:
            self.turbine(n)
            self.brake(rear)
            self.hub()
        self.spokes(far)

    def write(self, path, budget):
        blob = bytearray()
        views, accessors, prims = [], [], []

        def add(data, dtype, shape, **extra):
            a = np.array(data, dtype=dtype)
            views.append(
                {
                    "buffer": 0,
                    "byteOffset": len(blob),
                    "byteLength": a.nbytes,
                    "target": 34963 if shape == "SCALAR" else 34962,
                }
            )
            blob.extend(a.tobytes())
            blob.extend(bytes(-len(blob) % 4))
            accessors.append(
                {
                    "bufferView": len(views) - 1,
                    "count": len(a),
                    "type": shape,
                    "componentType": {"<f4": 5126, "<u2": 5123, "u1": 5121}[dtype],
                    **extra,
                }
            )
            return len(accessors) - 1

        tris = sum(map(len, self.faces.values()))
        assert tris <= budget, (tris, budget)
        for mat, faces in sorted(self.faces.items()):
            verts = {}
            indices = [verts.setdefault(v, len(verts)) for face in faces for v in face]
            p, n, uv, colors = zip(*verts)
            xyz = np.array(p, dtype="<f4")
            triangles = xyz[np.array(indices).reshape(-1, 3)]
            cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
            assert np.all(np.linalg.norm(cross, axis=1) > 1e-9)
            assert np.allclose(np.linalg.norm(n, axis=1), 1)
            normals = np.array(n)[np.array(indices).reshape(-1, 3)]
            assert np.all(np.sum(cross * normals.mean(axis=1), axis=1) > 0)
            attrs = {
                "POSITION": add(p, "<f4", "VEC3", min=xyz.min(0).tolist(), max=xyz.max(0).tolist()),
                "NORMAL": add(n, "<f4", "VEC3"),
                "TEXCOORD_0": add(uv, "<f4", "VEC2"),
                "COLOR_0": add(colors, "u1", "VEC4", normalized=True),
            }
            prims.append({"attributes": attrs, "indices": add(indices, "<u2", "SCALAR"), "material": mat})
        doc = {
            "asset": {"version": "2.0", "generator": "Ironflare Veloce"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": path.stem}],
            "meshes": [{"primitives": prims}],
            "materials": [material(*m) for m in FINISHES],
            "accessors": accessors,
            "bufferViews": views,
            "buffers": [{"byteLength": len(blob)}],
        }
        meta = json.dumps(doc, separators=(",", ":")).encode()
        meta += b" " * (-len(meta) % 4)
        data = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(blob), len(meta), b"JSON")
        path.write_bytes(data + meta + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
        print(path.name, tris, "tris,", path.stat().st_size, "bytes")


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    for rear in (False, True):
        for far in (False, True):
            wheel = Wheel()
            wheel.build(far, rear)
            filename = ("wheelR" if rear else "wheel") + (".far" if far else "") + ".glb"
            wheel.write(DEST / filename, 260 if far else 1095)
