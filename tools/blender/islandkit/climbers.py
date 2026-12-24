"""Replace printed harbour vines and solid plant crowns in the Islands kit.

Use the frozen mapforge-pass-3/assets input with the pass-2 finishes applied.
Overlay this output on a staging copy of that input before running coastal_detail.py.
All growth uses the original opaque harbour primitive, vertex AO and atlas.
"""

import argparse
import itertools
import json
import struct
from pathlib import Path

import numpy as np
from harbour import ATLAS_SIZE, HERE, accessor, atlas, lime_white, tile_crop
from PIL import Image, ImageDraw, ImageFilter

SKY = np.array([0, 1.0, 0])
OUT = np.array([0.0, 0.0, -1])
LIME = np.array([518.5, 6.5])
WHITE = np.array([2029, 1005])


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def read(path):
    buf = bytearray(path.read_bytes())
    n = struct.unpack_from("<I", buf, 12)[0]
    doc = json.loads(buf[20 : 20 + n])
    [mesh] = doc["meshes"]
    [prim] = mesh["primitives"]

    def attr(i):
        return accessor(doc, buf, 28 + n, i).copy()

    a = {k: attr(i) for k, i in prim["attributes"].items()}
    p = a["POSITION"] * np.array(doc["nodes"][0]["scale"])
    norm = a["NORMAL"].astype(float) / 127
    uv = a["TEXCOORD_0"].astype(float) / 65535 * ATLAS_SIZE
    color = a["COLOR_0"]
    faces = attr(prim["indices"]).reshape(-1, 3)
    ao = np.fromfile(path.with_suffix(".ao"), "B")
    if len(ao) != len(p) + 1 or ao[0] != 2 or np.any(color[:, 3] != 255):
        raise ValueError(path)
    return doc, p, norm, uv, color[:, :3], ao[1:], faces


class Mesh:
    def __init__(self, seed):
        self.positions, self.normals, self.uv, self.colors, self.ao, self.faces = ([] for _ in range(6))
        self.rng = np.random.default_rng(seed)

    def add(self, p, n, uv, color, ao, faces):
        self.faces.extend(np.asarray(faces, int) + len(self.positions))
        self.positions.extend(p)
        self.normals.extend(n)
        self.uv.extend(uv)
        self.colors.extend(color)
        self.ao.extend(ao)

    def keep(self, src, mask):
        _, p, n, uv, c, ao, f = src
        idx, inv = np.unique(f[mask].ravel(), return_inverse=True)
        self.add(p[idx], n[idx], uv[idx], c[idx], ao[idx], inv.reshape(-1, 3))

    def branch(self, line, radius, tip, *, sides=3, leaf=False):
        """A tapered unbroken sweep. End rings meet roots or disappear into sprays."""
        line = np.asarray(line, float)
        radial = None
        points, normals, pigment, tex, faces = [], [], [], [], []
        for i, center in enumerate(line):
            tangent = unit(line[min(i + 1, len(line) - 1)] - line[max(0, i - 1)])
            if radial is None:
                radial = OUT if abs(tangent[2]) < 0.85 else SKY
            radial = unit(radial - tangent.dot(radial) * tangent)
            axis = np.cross(tangent, radial)
            t = i / (len(line) - 1)
            for j in range(sides):
                phase = j * np.pi * 2 / sides
                n = np.cos(phase) * radial + np.sin(phase) * axis
                points.append(center + (radius + t * (tip - radius)) * n)
                normals.append(n)
                pigment.append([83, 95, 36] if leaf else [185, 162, 137])
                tex.append(WHITE if leaf else (529 + 33 * j, 1269 - 228 * t))
                if i:
                    a = (i - 1) * sides + j
                    b = (i - 1) * sides + (j + 1) % sides
                    faces.extend(((a, b, b + sides), (a, b + sides, a + sides)))
        self.add(points, normals, tex, pigment, [240] * len(points), faces)

    def spray(self, stem, tip, width, normal, flower=True, hue=1.0, *, broad=False):
        """A folded bract along a raised vein with uneven, curled shoulders.

        Both windings share one crease. This is the opaque architecture
        material, so gaps in the plant and its shadow are real geometry.
        """
        v = unit(tip - stem)
        cross = unit(np.cross(v, normal))
        face = np.cross(cross, v)
        tilt = np.sin(len(self.faces) * 1.613)
        lateral = width * cross
        depth = width * face
        spine = tip - stem
        p = [
            stem,
            stem + spine * (0.34 + 0.10 * tilt) + lateral * 0.74 - depth * 0.28,
            tip + depth * (0.24 + 0.37 * tilt),
            stem + spine * (0.48 + 0.13 * tilt) - lateral * 0.61 - depth * (0.41 - 0.24 * tilt),
        ]
        n = [
            unit(face - v * 0.31),
            unit(face + cross * 0.54 + v * 0.18),
            unit(face + v * 0.32),
            unit(face - cross * 0.58 - v * 0.16),
        ]
        tex = np.array([[0.5, 0], [0.02, 0.34], [0.5, 1], [0.98, 0.48]])
        if flower:
            tex = [137, 1036] + tex * [108, 230]
            rgb = np.array([[231, 206, 181], [240, 224, 240], [255, 247, 255], [212, 192, 215]])
        else:
            tex = [10, 1036] + tex * [108, 230]
            rgb = np.array([[150, 159, 86], [227, 240, 178], [244, 251, 203], [209, 228, 154]])
        # Give the larger exposed leaves curved shoulders and curling
        # tips. The smaller shoots can share a single fold per side.
        faces = [(0, 2, 1), (0, 3, 2)]
        ao = [196, 238, 231, 222]
        if broad:
            p += [
                stem + spine * 0.68 + lateral * 0.54 - depth * 0.13,
                stem + spine * 0.74 - lateral * 0.49 + depth * (0.07 + 0.14 * tilt),
            ]
            n += [unit(n[1] + n[2]), unit(n[3] + n[2])]
            shoulders = np.array([[0.14, 0.68], [0.87, 0.74]])
            tex = np.vstack((tex, [137 if flower else 10, 1036] + shoulders * [108, 230]))
            rgb = np.vstack((rgb, rgb[[1, 3]]))
            ao += [245, 236]
            faces.extend([(1, 2, 4), (3, 5, 2)])
        self.add(p, n, tex, rgb * hue, ao, faces + [t[::-1] for t in faces])

    def tuft(self, root, normal, radius, pink=True, segments=6):
        """A rosette with three bracts cupping a pale centre."""
        rng = self.rng
        normal = unit(normal)
        u = unit(np.cross(normal, SKY if abs(normal[1]) < 0.94 else OUT))
        v = np.cross(normal, u)
        pitch = rng.uniform(0, 2 * np.pi)
        aspect = rng.uniform(0.65, 0.93)
        center = root + radius * (normal * 0.32 + u * rng.uniform(-0.15, 0.15))
        # Alternate outer tips and inner folds, rather than a convex disc.
        pos, normals = [root, center], [-normal, normal]
        tex = [[0.5, 0.5], [0.5, 0.5]]
        rgb = [[112, 127, 115], [255, 255, 255]] if pink else [[84, 118, 64], [193, 218, 139]]
        faces = []
        for i in range(segments):
            a = pitch + (i + rng.uniform(-0.12, 0.12)) * 2 * np.pi / segments
            x, y = np.cos(a), np.sin(a)
            d = u * x + v * y * aspect
            reach = rng.uniform(0.53, 0.78) if i % 2 else rng.uniform(0.96, 1.23)
            pos.append(center + radius * (d * reach + normal * rng.uniform(-0.17, 0.39)))
            normals.append(unit(normal * 0.76 + d * 0.55))
            tex.append([0.5 + 0.49 * x, 0.5 + 0.49 * y])
            rgb.append(np.array([237, 233, 231] if pink else [174, 224, 109]) * rng.uniform(0.86, 1.15))
            j = (i + 1) % segments + 2
            faces.extend(((1, i + 2, j), (0, j, i + 2)))
        chart = [1708, 743] + np.array(tex) * 135 if pink else [10, 1036] + np.array(tex) * [108, 230]
        self.add(pos, normals, chart, rgb, [176, 248] + [227] * segments, faces)

    def spike(self, base, tip, width, normal, pink=True):
        """Two opposed bracts on one node. The fold has independently tilted
        tips and narrow attachment. Both windings use the same vertices."""
        v = unit(tip - base)
        dx = unit(np.cross(v, normal))
        n = unit(np.cross(dx, v))
        rng = self.rng
        # Petal tips flare out of the shoot; their ridges catch the sky.
        p = [
            base,
            tip + width * dx,
            tip - 0.35 * width * v + 0.07 * width * dx + 0.72 * width * n,
            tip - 0.79 * width * dx + 0.58 * width * v - 0.44 * width * n,
        ]
        normals = [unit(n - 0.4 * v), unit(n + 0.42 * dx), unit(n + 0.43 * v), unit(n - 0.58 * dx)]
        if pink:
            rgb = np.array(
                [[145, 127, 151], [250, 238, 232], [255, 255, 253], [247, 239, 222]]
            ) * rng.uniform(0.91, 1.14)
            tile = np.array([1708, 743])
            length = 134
        else:
            rgb = np.array([[123, 152, 49], [222, 242, 88], [255, 255, 119], [176, 224, 84]]) * rng.uniform(
                0.85, 1.06
            )
            tile = np.array([10, 1036])
            length = np.array([108, 230])
        tex = tile + length * np.array([[0.1, 0.5], [0.76, 1], [0.96, 0.57], [0.93, 0.03]])
        self.add(p, normals, tex, rgb, [192, 240, 240, 240], [(0, 1, 2), (2, 1, 0), (0, 2, 3), (3, 2, 0)])

    def train(self, paths, count, *, outward=OUT, scale=1.0, flower_rate=0.62):
        """Vary angle, growth direction and occlusion along the woody network."""
        rng = self.rng
        spans = [(a, b) for line in paths for a, b in itertools.pairwise(line)]
        lengths = np.array([np.linalg.norm(b - a) for a, b in spans])
        total = lengths.sum()
        for k in range(count):
            dist = (k + rng.uniform(0.08, 0.92)) * total / count
            step = np.searchsorted(lengths.cumsum(), dist)
            a, b = spans[step]
            t = (dist - lengths[:step].sum()) / lengths[step]
            pos = a + t * (b - a)
            tangent = unit(b - a)
            wing = unit(np.cross(tangent, outward))
            petal = rng.random() < flower_rate
            size = rng.uniform(0.115, 0.35 if petal else 0.265) * scale
            growth = unit(
                tangent * rng.uniform(0.03, 0.88)
                + (-1) ** k * wing * rng.uniform(0.38, 1.28)
                + outward * (rng.uniform(0.36, 1.28) if petal else rng.uniform(-0.08, 0.42))
            )
            tip = pos + size * growth
            n = unit(outward + tangent * rng.uniform(-0.57, 0.55) + wing * rng.uniform(-0.45, 0.45))
            self.spray(pos, tip, size * rng.uniform(0.25, 0.56), n, petal, rng.uniform(0.82, 1.12))

    def save(self, src, path):
        doc, old, *_, old_faces = src
        if len(self.faces) > len(old_faces) or len(self.positions) > len(old):
            raise ValueError(
                f"{path.name} {len(self.faces)}/{len(old_faces)} tris, {len(self.positions)}/{len(old)} vertices"
            )
        pos = np.asarray(self.positions)
        scale = max(doc["nodes"][0]["scale"][0], np.abs(pos).max() / 32767)
        doc["nodes"][0]["scale"] = [scale] * 3
        q = np.rint(pos / scale).astype("<i2")
        normal = np.rint(np.asarray(self.normals) * 127).clip(-127, 127).astype("i1")
        uv = np.rint(np.asarray(self.uv) / ATLAS_SIZE * 65535).clip(0, 65535).astype("<u2")
        color = np.rint(self.colors).clip(0, 255).astype("u1")
        indices = np.asarray(self.faces, "<u2").reshape(-1)
        streams = [
            np.pad(q, ((0, 0), (0, 1))),
            np.pad(normal, ((0, 0), (0, 1))),
            uv,
            np.pad(color, ((0, 0), (0, 1)), constant_values=255),
            indices,
        ]
        binary = bytearray()
        for i, stream in enumerate(streams):
            a = doc["accessors"][i]
            view = doc["bufferViews"][a["bufferView"]]
            a["count"] = len(stream)
            if i == 0:
                a["min"], a["max"] = q.min(0).tolist(), q.max(0).tolist()
            view.update(byteOffset=len(binary), byteLength=stream.nbytes)
            binary += stream.tobytes()
            binary += b"\0" * (-len(binary) % 4)
        doc["buffers"][0]["byteLength"] = len(binary)
        header = json.dumps(doc, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        path.write_bytes(
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(binary), len(header), b"JSON")
            + header
            + struct.pack("<I4s", len(binary), b"BIN\0")
            + binary
        )
        path.with_suffix(".ao").write_bytes(bytes([2]) + bytes(self.ao))
        print(
            f"{path.name:<20} {len(old_faces):4}->{len(self.faces):4} triangles, {len(old):4}->{len(q):4} vertices"
        )


def wall_growth(mesh, budget, far=False):
    # Local x is reversed on the front (-Z) elevation. The two branches
    # leave clear sky above the blue shutters. A low whip trails in the gap.
    root = [
        (-1.66, 0, 0.053),
        (-1.49, 0.48, 0.082),
        (-1.60, 0.95, 0.078),
        (-1.35, 1.40, 0.07),
        (-1.42, 1.81, 0.066),
        (-1.19, 2.21, 0.12),
        (-1.47, 2.62, 0.126),
        (-1.29, 3.01, 0.12),
    ]
    spread = [
        root[-2],
        (-1.08, 2.74, 0.115),
        (-0.64, 3.11, 0.104),
        (-0.20, 3.36, 0.106),
        (0.23, 3.37, 0.118),
        (0.56, 3.48, 0.154),
        (0.94, 3.43, 0.11),
        (1.44, 3.69, 0.118),
        (2.02, 3.74, 0.112),
    ]
    whip = [spread[2], (-0.46, 2.77, 0.11), (-0.57, 2.55, 0.12), (-0.42, 2.32, 0.146)]
    drape = [spread[-3], (1.14, 3.23, 0.09), (1.04, 2.88, 0.122), (1.30, 2.53, 0.108)]
    fork = [root[-1], (-1.63, 3.24, 0.103), (-1.77, 3.66, 0.139), (-1.61, 3.76, 0.01), (-1.54, 3.74, -0.31)]
    tail = [fork[1], (-1.94, 2.97, 0.113), (-1.81, 2.61, 0.08), (-1.93, 2.18, 0.11)]
    shoot = [root[3], (-1.04, 1.65, 0.064), (-0.95, 1.99, 0.08)]
    top = [spread[5], (0.22, 3.84, 0.026), (-0.06, 3.98, 0.086), (-0.41, 3.96, 0.09)]
    low = [root[1], (-1.12, 0.77, 0.097), (-0.81, 0.71, 0.084)]
    paths = [root, spread, whip, drape, fork, tail, shoot, top, low]
    if far:
        paths = [
            root[::2],
            spread[::2],
            (spread[2], whip[-1]),
            (spread[-3], drape[-1]),
            (root[-2], fork[2]),
            (fork[2], tail[-1]),
        ]
    lines = [np.array([(x, y, -2.14 - z) for x, y, z in path]) for path in paths]
    if not far:
        # Grow a second, slimmer vine from the same root. Smooth the
        # load-bearing bends without rounding off the trailing tips.
        v = lines[0]
        lines[0] = np.vstack(
            (
                v[:1],
                np.column_stack((0.7 * v[:-1] + 0.3 * v[1:], 0.3 * v[:-1] + 0.7 * v[1:])).reshape(-1, 3),
                v[-1:],
            )
        )
        lines.append(
            v[0:6]
            + np.array(
                [
                    [-0.055, 0, 0.0],
                    [-0.045, 0.06, -0.029],
                    [0.065, 0.028, -0.008],
                    [0.082, -0.06, 0.01],
                    [0.16, 0.15, 0.014],
                    [-0.025, 0.018, -0.01],
                ]
            )
        )
    start = len(mesh.faces)
    for i, path in enumerate(lines):
        mesh.branch(
            path,
            [0.082, 0.057, 0.026, 0.021, 0.042, 0.024, 0.021, 0.019, 0.016, 0.055][i],
            0.032 if i == 0 else 0.009,
            sides=4 if i == 0 and not far else 3,
        )
    # Pack tight bouquets into the forks, leaving exposed wood nearer
    # the root and along the less loaded tips.
    remaining = (budget - len(mesh.faces) + start) // 4
    if remaining <= 0:
        raise ValueError(f"insufficient crown {budget}")
    rng = mesh.rng
    if far:
        for k in (0, 1, 2, 3):
            a = lines[1][k]
            mesh.tuft(a, OUT, 0.32 if k in [1, 2] else 0.26)
        mesh.train(lines[1:6], remaining - 12, scale=1.51, flower_rate=0.68)
        return
    # A dense basal layer of shaded leaves under separate, smaller bracts.
    # The lower shoots stay sparse and taper to olive green.
    main = [lines[1], lines[2], lines[3], lines[4][:3], lines[5], lines[0][-6:]]
    # Silhouette is set by the projecting sprays. Smaller bracts emerge
    # from between them, especially at the junction of the three runners.
    large = [
        (1, 0, 0.25),
        (1, 1, 0.24),
        (1, 2, 0.25),
        (1, 3, 0.17),
        (1, 4, 0.21),
        (1, 5, 0.18),
        (1, 6, 0.20),
        (1, 7, 0.154),
        (2, 1, 0.163),
        (2, 2, 0.152),
        (3, 1, 0.136),
        (4, 0, 0.25),
        (4, 1, 0.24),
        (4, 2, 0.188),
        (5, 1, 0.19),
        (5, 2, 0.158),
        (0, -3, 0.223),
        (0, -4, 0.172),
        (6, 1, 0.10),
    ]
    for k, (line, index, radius) in enumerate(large):
        direction = unit(OUT + rng.uniform(-0.65, 0.65, 3))
        pink = k not in (3, 9, 12, 15, 17, 18)
        mesh.tuft(lines[line][index], direction, radius if pink else 0.72 * radius, pink)
    remaining -= 3 * len(large)
    mesh.train(main, int(remaining * 0.27), scale=0.83, flower_rate=0.42)
    mesh.train(lines[6:9], int(remaining * 0.085), scale=0.59, flower_rate=0.17)
    spans = [(path[i], path[i + 1]) for path in main for i in range(len(path) - 1)]
    tips = [a * 0.34 + b * 0.66 for a, b in spans]
    # A few larger compound sprays dominate at the load-bearing forks.
    tips.extend(
        [
            lines[1][1],
            lines[1][2],
            lines[1][2],
            lines[1][4],
            lines[0][-1],
            lines[1][0],
            lines[1][-2],
            lines[4][1],
            lines[0][-2],
            lines[1][1],
            lines[1][3],
        ]
    )
    for k in range(remaining - int(remaining * 0.27) - int(remaining * 0.085)):
        a = tips[k % len(tips)]
        angle = k * 2.39996
        d = np.array([np.cos(angle), np.sin(angle), -rng.uniform(0.42, 1.22)])
        flower = (k % len(tips)) not in [2, 8, 11, 15, 20] and k % 4 != 1
        size = rng.uniform(0.105, 0.237 if flower else 0.173)
        if flower and k >= len(spans):
            a = a + 0.07 * OUT
        b = a + unit(d) * size
        mesh.spike(a, b, rng.uniform(0.047, 0.099), unit(OUT + rng.uniform(-0.6, 0.6, 3)), flower)


def roof_growth(mesh, budget):
    main = np.array(
        [
            [-1.85, 4.54, 1.91],
            [-1.91, 5.18, 1.98],
            [-1.78, 5.72, 1.94],
            [-1.11, 5.75, 1.74],
            [-0.26, 5.71, 1.86],
            [0.66, 5.73, 1.67],
            [1.66, 5.69, 1.74],
        ]
    )
    side = np.array([main[3], [-1.31, 5.75, 1.24], [-1.72, 5.69, 0.74], [-1.54, 5.72, 0.19]])
    bridge = np.array(
        [main[5], [0.33, 5.73, 1.22], [0.57, 5.7, 0.82], [0.11, 5.72, 0.41], [-0.62, 5.71, 0.19]]
    )
    lines = [main, side, bridge]
    if budget < 150:
        lines = [main[[0, 2, 3, 5, 6]], side[[0, 2, 3]], bridge[[0, 2, 4]]]
    start = len(mesh.faces)
    for path in lines:
        mesh.branch(path, 0.03, 0.012)
    # Place small rosettes at the attachment forks, then intersperse
    # individual leaves down the runners using the remaining allowance.
    first = len(mesh.positions)
    anchors = (main[3], side[2], bridge[2], main[5], bridge[-2], side[1], main[4], main[6])
    for i, node in enumerate(anchors[:8 if budget >= 150 else 3]):
        normal = unit(SKY + np.array([0.31 * np.sin(i), 0, 0.51 * np.cos(i)]))
        for j in range(3):
            angle = 1.73 * i + 2.1 * j
            stem = normal * (0.15 if j == 2 else 0.07)
            tip = node + stem + (0.25 + 0.10 * np.cos(angle * 3.43)) * np.array([np.cos(angle), 0, np.sin(angle)])
            mesh.spray(node, tip, 0.162, normal, i not in (1, 4, 5) and j != 2, 0.89 + 0.12 * j)
    count = (budget - len(mesh.faces) + start) // 4
    # The horizontal shoots wrap the pergola rails. Folds face the sky,
    # and project laterally over the beam instead of adding a tall canopy.
    broad = count // 4 if budget >= 150 else 0
    for k in range(count - broad):
        path = lines[k % 3]
        if k % 3 == 0:
            path = path[2 if budget >= 150 else 1 :]
        j = (k // 3) % (len(path) - 1)
        t = 0.50 + 0.44 * np.sin(1.73 * k)
        a = path[j] * (1 - t) + path[j + 1] * t
        theta = k * 2.4
        reach = (0.52 if budget >= 150 else 0.58) * (1 + 0.21 * np.sin(theta * 3))
        b = a + reach * np.array([np.cos(theta), 0.23 * np.cos(theta * 3), np.sin(theta)])
        # Curl down and through the joists at alternating heights. Group
        # the vivid bracts around forks, leaving exposed lengths of timber.
        face = unit(SKY + np.array([0.49 * np.sin(theta), 0, 0.44 * np.cos(theta)]))
        mesh.spray(a, b, reach * 0.46, face, k % 9 in (0, 1, 7), 0.98 + 0.11 * np.sin(k), broad=k < broad)
    q = np.array(mesh.positions[first:])
    q[:, 1] = np.minimum(q[:, 1], 5.895)
    q[:, [0, 2]] = q[:, [0, 2]].clip(-2.2, 2.2)
    mesh.positions[first:] = list(q)


def limit_reach(mesh, start):
    # The facade is 2.14 m from the pivot. Ease tips approaching a maximum
    # stand-off of 35 cm, preserving the smaller gaps between layers.
    q = np.array(mesh.positions[start:])
    for axis in (0, 2):
        v = q[:, axis]
        a = np.abs(v)
        q[:, axis] = np.sign(v) * np.where(a > 2.36, 2.36 + 0.127 * np.tanh((a - 2.36) / 0.127), a)
    q[:, 1] = np.maximum(q[:, 1], 0)
    mesh.positions[start:] = list(q)


def receiver(mesh, start):
    # Only cube1p can use this front-elevation chart. Its light direction
    # never rotates in villageHouse. Bake a restrained, edge-softened contact
    # and projected occlusion into that vacated chart. No pasted florals.
    src = Image.open(HERE / "harbour_surfaces.jpg").convert("RGB")
    lime = lime_white(tile_crop(src, 1, 0))
    p = np.array(mesh.positions)
    tris = np.array(mesh.faces[start:])
    light = np.array([-0.61, 0.69, -0.39])
    depth = np.maximum(0, -p[:, 2] - 2.14)
    layers = []
    for offset, softness in ((0.12, 2.7), (0.86, 0.69)):
        projected = p[:, :2] + offset * depth[:, None] * light[:2] / light[2]
        xy = (projected * (1 / 4.5, -1 / 3.75) + [0.5, 1]) * 1024
        mask = Image.new("L", (1024, 1024))
        draw = ImageDraw.Draw(mask)
        for t in tris:
            draw.polygon([tuple(v) for v in xy[t]], fill=255)
        shade = mask.resize((512, 512), Image.Resampling.LANCZOS).filter(
            ImageFilter.GaussianBlur(softness * 2)
        )
        layers.append(np.asarray(shade, float) / 255)
    shadow = 0.23 * layers[0] + 0.28 * layers[1]
    return Image.fromarray(
        np.rint(np.array(lime) * (1 - shadow[:, :, None] * [1.0, 0.96, 0.90])).astype("uint8")
    )


def restore(src, front=True):
    # Invert harbour.paint_mesh's "vine" quadrant, including mip padding,
    # before restoring the matching continuous limewash coordinates.
    _, p, n, uv, c, ao, f = src
    vine = ((uv > [1024, 768]) & (uv < [1280, 1024])).all(1)
    if (np.ptp(vine[f].astype(int), axis=1) != 0).any():
        raise ValueError("split chart")
    local = ((uv[vine] - [1030.5, 518.5]) / 499 * 2 - [0, 1] - 0.022) / 0.956
    uv[vine] = LIME + 499 * local.clip(0, 1)
    if front:
        face = vine & (n[:, 2] < -0.91) & (p[:, 2] < -2.13) & (p[:, 1] < 3.75)
        local = p[face, :2] * (1 / 4.5, -1 / 3.75) + [0.5, 1]
        uv[face] = [1030.5, 518.5] + (np.array([0, 1]) + 0.022 + 0.956 * local.clip(0, 1)) * 249.5
        # Continuous pigment across the projected eave and wall contacts.
        plaster = face & (p[:, 2] > -2.15)
        c[plaster] = 247
        ao[plaster] = 224


def terrace(path, out, lod, bare):
    src = read(path)
    restore(src, not bare)
    _, p, _n, uv, _c, _ao, f = src
    mesh = Mesh(3177)
    low = p[f, 1].min(1)
    if lod == 0:
        # The near model splits tiny bevels into many faces at the elevated
        # pergola. Use its existing rectangular post and chimney sections.
        coarse = read(path.with_name("cube1p.lod1.glb"))
        restore(coarse, not bare)
        h = coarse[1][coarse[-1], 1].min(1)
        t = coarse[3][coarse[-1]].mean(1)
        leaf = ((t[:, 0] < 256) & (t[:, 1] > 1024)) | (
            (t[:, 0] > 1680) & (t[:, 0] < 1860) & (t[:, 1] > 730) & (t[:, 1] < 895)
        )
        # Simplify the concealed underside of the plinth below the raised
        # belt. Its front and top ledges stay at exactly the same depths.
        base = coarse[1][coarse[-1], 1].max(1) < 0.31
        mesh.keep(coarse, ((h > 3.12) | base) & ~leaf)
        q = np.abs(p[f][:, :, [0, 2]])
        slat = ((q.min(1) > 2.189) & (q.max(1) < 2.213) & (q.max(1) > 2.211)).any(1)
        mesh.keep(src, (low <= 3.12) & ~slat & (p[f, 1].max(1) >= 0.31))
    else:
        t = uv[f].mean(1)
        leaf = ((t[:, 0] < 256) & (t[:, 1] > 1024)) | (
            (t[:, 0] > 1680) & (t[:, 0] < 1860) & (t[:, 1] > 730) & (t[:, 1] < 895)
        )
        mesh.keep(src, ~leaf)
    available = len(f) - len(mesh.faces)
    sheet = None
    if not bare:
        roof = [282, 122, 110][lod]
        first = len(mesh.positions)
        start = len(mesh.faces)
        wall_growth(mesh, available - roof, far=lod > 0)
        limit_reach(mesh, first)
        if lod == 0:
            sheet = receiver(mesh, start)
        roof_growth(mesh, roof)
    mesh.save(src, out / path.name)
    return sheet


def upper_growth(mesh, budget, lod):
    # The upper storey has a blank face and a planted return on its right.
    # Run both over the sill from behind the same corner of the parapet.
    root = [
        (1.62, 6.6, -1.86),
        (1.7, 7.01, -2.03),
        (1.57, 7.03, -2.27),
        (1.33, 6.54, -2.24),
        (0.87, 6.17, -2.23),
        (0.17, 6.08, -2.27),
        (-0.49, 5.83, -2.22),
        (-0.73, 5.21, -2.218),
        (-0.64, 4.66, -2.226),
    ]
    side = [
        root[2],
        (2.06, 6.94, -2.27),
        (2.25, 6.6, -2.01),
        (2.23, 6.29, -1.67),
        (2.24, 6.38, -0.77),
        (2.26, 6.19, 0.02),
        (2.23, 5.87, 0.59),
    ]
    paths = [
        root,
        side,
        [root[4], (0.93, 5.52, -2.28), (1.21, 5.22, -2.26), (1.23, 4.68, -2.23)],
        [root[6], (-1.02, 6.22, -2.24), (-1.57, 6.29, -2.23), (-1.93, 6.01, -2.24)],
        [root[5], (-0.23, 5.71, -2.24), (-0.05, 5.31, -2.23)],
    ]
    if lod == 2:
        # At the very last LOD keep both runners continuous. Join
        # the bends and put a compact bract on the fork of each runner.
        for path, axis in (
            ([root[2], root[4], root[6], root[8]], OUT),
            ([side[0], side[2], side[4], side[6]], np.array([1.0, 0, 0])),
        ):
            line = np.array(path)
            points, faces = [], []
            for i, a in enumerate(line):
                tangent = line[min(3, i + 1)] - line[max(0, i - 1)]
                dx = unit(np.cross(tangent, axis))
                half = dx * (0.043 - i * 0.009)
                points.extend([a - half, a + half])
                j = 2 * i
                if i:
                    faces.extend([(j - 2, j - 1, j), (j, j - 1, j + 1)])
                if i == 1:
                    mesh.spray(a, a + dx * 0.38, 0.23, axis, True)
            mesh.add(points, [axis] * 8, [WHITE] * 8, [[88, 71, 42]] * 8, [230] * 8, faces)
        return
    if lod == 1:
        paths = [[root[i] for i in (0, 2, 4, 6, 8)], [side[i] for i in (0, 2, 4, 6)]]
    paths = [np.array(path) for path in paths]
    start = len(mesh.faces)
    for i, path in enumerate(paths):
        mesh.branch(path, 0.06 if i == 0 else 0.035, 0.011)
    groups = (budget - len(mesh.faces) + start) // 4
    if lod == 1:
        for i in range(groups):
            line = paths[i % 2]
            j = 1 + i // 2 % (len(line) - 2)
            base, end = line[j], line[j + 1]
            face = OUT if i % 2 == 0 else np.array([1.0, 0, 0])
            wing = unit(np.cross(end - base, face)) * (-1 if i % 4 < 2 else 1)
            bud = 0.56 * base + 0.44 * end
            mesh.spray(bud, bud + 0.36 * wing + 0.14 * face, 0.21, face, i % 3 != 2)
        return
    if lod == 0:
        for k, (line, index) in enumerate(
            ((0, 3), (0, 4), (0, 5), (0, 6), (0, 7), (1, 3), (1, 4), (1, 5), (2, 1), (3, 1), (3, 2))
        ):
            mesh.tuft(
                paths[line][index], OUT if line != 1 else np.array([1.0, 0, 0]), 0.26 if k % 3 != 2 else 0.218
            )
            groups -= 3
    mesh.train(paths[1:2], groups // 4, outward=np.array([1.0, 0.0, 0.0]), scale=1.38 + lod * 0.87)
    mesh.train(paths[:1] + paths[2:], groups - groups // 4, scale=1.36 + lod * 0.84)


def high_house(path, out, lod):
    src = read(path)
    restore(src, False)
    _, p, n, _uv, _c, _ao, f = src
    mesh = Mesh(421)
    q = p[f]
    lo, hi = q[:, :, 1].min(1), q[:, :, 1].max(1)
    depth = abs(q[:, :, [0, 2]])
    # Inner faces of the inter-storey ring sit inside the plaster solid.
    inner = (abs(depth.mean(1) - 2.13) < 0.001).any(1) & (lo > 3.21) & (hi < 3.35)
    keep = ~inner
    if lod < 2:
        coarse = read(path.with_name(f"cube2c.lod{lod + 1}.glb"))
        restore(coarse, False)
        h = coarse[1][coarse[-1], 1]
        replace = h.min(1) > 6.59
        keep &= lo < 6.59
        if lod == 0:
            slat = ((depth.min(1) > 2.189) & (depth.max(1) < 2.213) & (depth.max(1) > 2.211)).any(1)
            keep &= ~slat & (hi > 0.31)
            replace |= h.max(1) < 0.31
        mesh.keep(coarse, replace)
    else:
        # Merge the flush inner and upper courses of the parapet. The
        # underlying wall already carries the limewash of the eave strip.
        keep &= ~((lo > 5.97) & (lo < 5.99))
        keep &= ~((lo > 6.59) & (hi < 6.81) & (hi > 6.79))
        upper = (lo > 6.79) & (hi < 6.94) & (n[f, 1].mean(1) < 0.5) & (depth.max((1, 2)) < 2.0)
        idx = np.unique(f[upper])
        p[idx[p[idx, 1] < 6.82], 1] = 6.6
    mesh.keep(src, keep)
    first = len(mesh.positions)
    upper_growth(mesh, len(f) - len(mesh.faces), lod)
    limit_reach(mesh, first)
    mesh.save(src, out / path.name)


def fence_rose(path, out, lod):
    src = read(path)
    mesh = Mesh(286)
    a = np.array(
        [
            [-0.06, 0, 0.012],
            [0.069, 0.44, 0.045],
            [-0.06, 0.89, -0.01],
            [0.09, 1.24, 0.045],
            [-0.13, 1.75, 0.02],
            [-0.53, 2.06, 0.037],
            [-0.97, 2.63, 0.08],
            [-1.39, 2.68, 0.055],
            [-1.79, 2.32, 0.038],
            [-1.97, 1.91, 0.062],
        ]
    )
    b = np.array(
        [
            a[3],
            [0.37, 1.73, 0.01],
            [0.66, 2.21, -0.06],
            [1.04, 2.31, 0.06],
            [1.67, 2.7, 0.012],
            [1.97, 2.53, 0.017],
        ]
    )
    c = np.array([a[5], [-0.21, 2.94, 0.003], [0.31, 3.16, -0.046], [0.72, 3.11, -0.024], [0.96, 2.75, 0.02]])
    paths = [
        a,
        b,
        c,
        np.array([a[4], [-0.93, 1.95, 0.03], [-1.44, 1.89, 0.01], [-1.59, 1.64, 0.08]]),
        np.array([b[4], [1.37, 2.25, 0.05], [1.55, 1.89, 0.03], [1.41, 1.61, 0.05]]),
        np.array([c[1], [-0.62, 3.06, 0.01], [-0.97, 3.25, 0.01], [-1.39, 3.17, 0.02]]),
        np.array([b[2], [0.15, 2.6, -0.03], [-0.15, 2.51, 0.02]]),
    ]
    if lod == 2:
        paths = [a[[0, 3, 5, 6, 9]], b[[0, 2, 4, 5]], c[[0, 1, 2, 4]]]
    elif lod == 1:
        paths = paths[:5]
    for i, line in enumerate(paths):
        mesh.branch(
            line,
            [0.124, 0.073, 0.056, 0.041, 0.028, 0.027, 0.033][i],
            0.014,
            sides=5 if i == 0 and lod == 0 else 3,
        )
    # At the back of a sloped garden the foot disappears behind the bank.
    # Wrap the shoot over its beam so the upper mass is visibly supported.
    mesh.branch([c[2], [-0.014, 3.32, 0.154], [-0.21, 3.42, -0.073], [-0.47, 3.45, -0.177]], 0.054, 0.027)
    count = [227, 71, 36][lod]
    if not lod:
        mesh.branch([[-0.098, 0, -0.054], [-0.08, 0.67, -0.044], [0.14, 1.02, 0.01], a[3]], 0.071, 0.021)
    if not lod:
        for line in paths:
            for node in line[-2:]:
                mesh.tuft(node, -OUT, 0.255)
                count -= 3
    mesh.train(
        [paths[0][1 if lod else 3 :]] + paths[1:],
        count,
        outward=-OUT,
        scale=[1.41, 1.78, 2.17][lod],
        flower_rate=0.64,
    )
    # Interior retaining walls face local +Z on both garden orientations.
    # Stay within the existing 51 cm garden strip.
    p = np.array(mesh.positions)
    p[:, 2] = np.tanh(p[:, 2] * 4.3 + np.minimum(1, p[:, 1]) * 1.05) * 0.25
    p[:, 0] = np.clip(p[:, 0], -2.18, 2.22)
    p[:, 1] = np.minimum(p[:, 1], 3.52)
    mesh.positions = p
    mesh.save(src, out / path.name)


def planter(path, out, lod, bloom):
    src = read(path)
    _, p, _n, uv, _c, _ao, f = src
    mesh = Mesh(108 if bloom else 570)
    center = uv[f].mean(1)
    leaf = (center[:, 0] < 256) & (center[:, 1] > 1024)
    petal = (
        (center[:, 0] > 1650)
        & (center[:, 0] < 1860)
        & (center[:, 1] > 730)
        & (center[:, 1] < 895)
        & (p[f, 1].max(1) > 0.631)
    )
    mesh.keep(src, ~(leaf | petal))
    first = len(mesh.positions)
    base = 0.61 if bloom else 0.52
    if lod == 2 and not bloom:
        for k in range(5):
            a = k * 2.4
            mesh.spray(
                np.array([0, base, 0]),
                np.array([0.32 * np.cos(a), base + 0.29, 0.32 * np.sin(a)]),
                0.15,
                SKY,
                False,
            )
    else:
        ends = []
        points = 5 if bloom else (7 if not lod else 5)
        for k in range(points):
            angle = k * 2.4
            dx = np.array([np.cos(angle), 0, np.sin(angle)])
            home = dx * 0.050 + SKY * base
            outer = dx * (0.17 if k else 0.044) + SKY * (
                base + (0.23 if bloom else 0.17) + (0.085 if k == 0 else 0.04 * np.cos(angle))
            )
            ends.append((home, outer))
            mesh.branch([home, outer], 0.014, 0.006, leaf=True)
        count = (len(f) - len(mesh.faces)) // 4
        flower_count = points * (3 if lod == 2 else 4) if bloom else 0
        for k in range(count - flower_count):
            a = k * 2.4
            home, end = ends[k % points]
            foot = home + (end - home) * mesh.rng.uniform(0.07, 0.65 if bloom else 0.97)
            tip = foot + np.array([np.cos(a) * 0.176, mesh.rng.uniform(0.07, 0.20), np.sin(a) * 0.164])
            mesh.spray(foot, tip, 0.087, unit(SKY + mesh.rng.uniform(-0.63, 0.63, 3)), False, 1.14)
        for k in range(flower_count):
            end = ends[k % points][1]
            a = k * 2.4
            tip = end + np.array([0.092 * np.cos(a), 0.069 + 0.024 * np.sin(3 * a), 0.092 * np.sin(a)])
            mesh.spike(end, tip, 0.062, unit(SKY + 0.63 * OUT))
            mesh.colors[-4:] = np.asarray(mesh.colors[-4:]) * [1.0, 0.66, 0.35]
    q = np.array(mesh.positions)
    q[first:] = q[first:].clip(p.min(0), p.max(0))
    mesh.positions = q
    mesh.save(src, out / path.name)


def citrus(path, out, lod):
    # The fruit and canopy used to share the same green chart. Keep the
    # orchard's dark split trunk and put small ochre fruit under the leaves.
    src = read(path)
    mesh = Mesh(912)
    lower = np.array(
        [
            [0, 0, 0],
            [0.085, 0.62, 0.02],
            [-0.05, 1.42, 0.0],
            [0.12, 1.99, -0.08],
            [0.06, 2.58, 0.07],
            [0.27, 3.09, -0.05],
        ]
    )
    paths = [
        lower,
        np.array([lower[2], [-0.49, 1.86, -0.13], [-0.89, 2.34, 0.07], [-1.02, 2.59, -0.12]]),
        np.array([lower[2], [0.44, 1.81, -0.03], [0.9, 2.3, 0.21], [0.98, 2.77, 0.15]]),
        np.array([lower[3], [-0.15, 2.28, 0.43], [-0.31, 2.59, 0.6]]),
        np.array([lower[3], [0.13, 2.29, -0.42], [0.32, 2.69, -0.66]]),
    ]
    if lod:
        paths = [lower[[0, 2, 4, 5]]] + [line[[0, -1]] for line in paths[1:]]
    for i, line in enumerate(paths):
        mesh.branch(line, 0.206 if not i else 0.085, 0.037, sides=6 if not i and not lod else 3)
    last = len(mesh.positions)
    rng = mesh.rng
    count = (len(src[-1]) - len(mesh.faces) - (40 if not lod else 0)) // 4
    if not lod:
        for path_group in paths:
            for k in range(3):
                angle = k * 2.1
                mesh.tuft(path_group[-1], unit(np.array([np.cos(angle), 0.82, np.sin(angle)])), 0.468, False)
                count -= 3
    for i in range(count):
        tree = paths[i % 5]
        a = i * 2.4
        end = tree[-1]
        reach = np.array([0.615 * np.cos(a), rng.uniform(0.27, 0.76), 0.55 * np.sin(a)])
        at = end + (tree[-2] - end) * rng.uniform(0.0, 0.44 if not lod else 0.15)
        if i % 3 == 0:
            reach[1] = rng.uniform(-0.54, 0.10)
        mesh.spray(
            at,
            end + reach,
            0.23 if not lod else 0.45,
            unit(SKY + rng.uniform(-0.85, 0.85, 3)),
            False,
            rng.uniform(0.91, 1.08),
        )
    if not lod:
        for i in range(10):
            end = paths[i % 5][-1]
            a = i * 2.4
            start = end + np.array([0.22 * np.cos(a), -0.056, 0.21 * np.sin(a)])
            # Keep the fruit closed and plump against the thinner blades.
            ring = a + np.arange(3) * 2 * np.pi / 3
            normals = np.column_stack((np.cos(ring), [-0.35] * 3, np.sin(ring)))
            mesh.add(
                [start, *(start - SKY * 0.092 + normals * 0.076)],
                [SKY, *(unit(n) for n in normals)],
                [WHITE] * 4,
                [[148, 128, 24], [222, 175, 43], [251, 213, 56], [239, 188, 38]],
                [204, 235, 244, 225],
                [(0, 2, 1), (0, 3, 2), (0, 1, 3), (1, 2, 3)],
            )
    p = np.array(mesh.positions)
    p[last:] = p[last:].clip([-1.52, 1.78, -1.11], [1.52, 3.77, 1.11])
    mesh.positions = p
    mesh.save(src, out / path.name)


def ground_shrub(path, out):
    """Seat the woody cuttings on the placement plane. The source kit
    normalized to a bounding box that included clear margins on leaf cards.
    Keep the foliage, textures, UVs and placement pivot intact.
    """
    buf = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", buf, 12)[0]
    doc = json.loads(buf[20 : 20 + size])
    base = 28 + size
    prim = doc["meshes"][0]["primitives"][0]
    index = prim["attributes"]["POSITION"]
    p = accessor(doc, buf, base, index)
    y = p[:, 1]
    if ".impostor." in path.name:
        # The lowest opaque pixels of both baked views occur seven rows
        # above the edge of the 256-row atlas. Keep the two cards rigid.
        y -= y.min() + np.ptp(y) * 7 / 256 + 0.006
    else:
        foot = float(y.min())
        if not 0.11 < foot < 0.17:
            raise ValueError(f"{path} requires the original brush export")
        # Extend just the basal stems. The last 4 cm meet the soil on
        # flat paving, while the crown and its cutout cards remain fixed.
        t = np.clip((y - foot - 0.04) / 0.21, 0, 1)
        y -= (foot + 0.04) * (1 - t * t * (3 - 2 * t))
    a = doc["accessors"][index]
    a["min"], a["max"] = p.min(0).tolist(), p.max(0).tolist()
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    body = buf[20 + size :]
    prefix = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(header) + len(body), len(header), b"JSON")
    (out / path.name).write_bytes(prefix + header + body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--bare",
        action="store_true",
        help="Diagnostic terrace with the wall and pergola planting hidden. Keep the pass-2 atlas for this control.",
    )
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Generate into a separate staging directory")
    out = args.output / "props/islands"
    out.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(("", ".lod1", ".lod2")):
        chart = terrace(args.input / ("props/islands/cube1p" + s + ".glb"), out, i, args.bare)
        for name, gen in (
            ("lemon", citrus),
            ("cube2c", high_house),
            ("bougain", fence_rose),
            ("basil", planter),
            ("geranium", planter),
        ):
            path = args.input / ("props/islands/" + name + s + ".glb")
            if gen is planter:
                gen(path, out, i, name == "geranium")
            else:
                gen(path, out, i)
        if chart is not None:
            atlas(args.output / "textures", ground=False, receiver=chart)
    for shrub in ("bush", "rbush", "shrub"):
        variants = ["", ".lod1", ".lod2"]
        if shrub != "bush":
            variants.append(".impostor")
        for variant in variants:
            ground_shrub(args.input / "props/islands" / f"{shrub}{variant}.glb", out)
