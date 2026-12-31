"""Build the shared car and motorcycle launcher kit in the given output directory."""

import io
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

steel, black, brass, rim, soot, optic, rail, fin = range(8)
palette = ["#565863", "#292b32", "#c28a43", "#a8a9ac", "#0b0d12", "#36579a", "#41424a", "#888c96"]


def atlas():
    im = Image.new("RGB", (512, 256), "#a7acb3")
    pen = ImageDraw.Draw(im)
    for x, w, color in [
        (0, 24, "#595961"),
        (24, 2, "#dadada"),
        (28, 3, "#514e4b"),
        (54, 2, "#717782"),
        (120, 4, "#e8b130"),
        (162, 4, "#414449"),
        (168, 15, "#565556"),
        (184, 2, "#d1c8b8"),
        (203, 2, "#707580"),
        (317, 2, "#62646b"),
        (322, 16, "#404146"),
        (340, 3, "#f1ce85"),
        (377, 11, "#efaf2e"),
        (399, 2, "#818489"),
        (476, 36, "#686e75"),
    ]:
        pen.rectangle((x, 0, x + w - 1, 127), fill=color)
    for y in range(8, 128, 14):
        for x in (34, 172, 328, 404):
            pen.rectangle((x, y, x + 2, y + 1), fill="#343536")
            pen.point((x, y + 2), fill="#eeeeec")
    for y in (20, 72):
        pen.text((209, y), "IF  09   /   A2", fill="#353a40")
        for j in (0, 3, 6, 10, 13, 16, 18, 22, 27, 30):
            pen.line((277 + j, y + 3, 277 + j, y + 10), fill="#3c3c40")
        pen.polygon([(349, y + 10), (355, y), (361, y + 10)], fill="#754f2b")
    for i, color in enumerate(palette):
        x = i * 64
        pen.rectangle((x, 128, x + 63, 255), fill=color)
        if i == optic:
            # Sweep case wrap. Bike UVs remain untouched.
            for y, color in [(128, "#252a34"), (148, "#9c9da2"), (151, "#323946"),
                             (167, "#151c26"), (176, "#343d4e"), (189, "#171f2a"),
                             (192, "#dd8428"), (196, "#2c323b"), (201, "#ced3d7"),
                             (216, "#555865"), (220, "#171920")]:
                pen.rectangle((320, y, 383, 255), fill=color)
        elif i != soot:
            pen.rectangle((x + 6, 134, x + 57, 249), outline="#282a30", width=2)
            pen.line((x + 7, 137, x + 56, 137), fill="#aba8a0")
            for a in (x + 12, x + 51):
                for b in (144, 238):
                    pen.ellipse((a - 3, b - 3, a + 3, b + 3), fill="#191c21")
                    pen.ellipse((a - 2, b - 2, a + 1, b + 1), fill="#a9a69c")
    rng = np.random.default_rng(22)
    pix = np.asarray(im).astype(np.float32)
    pix += rng.normal(0, 3.5, (256, 512, 1))
    pix += rng.normal(0, 1.8, (256, 1, 1))
    buf = io.BytesIO()
    Image.fromarray(np.clip(pix, 0, 255).astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


def unit(v):
    return v / np.linalg.norm(v)


def write(path, doc, binary):
    doc["buffers"] = [{"byteLength": len(binary)}]
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    binary += bytes(-len(binary) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(binary), len(meta), b"JSON")
        + meta
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


class Mesh:
    def __init__(self):
        self.vertices, self.faces = [], []

    def face(self, pts, color, normals=None, uv=None):
        if normals is None:
            normal = unit(np.cross(pts[1] - pts[0], pts[2] - pts[0]))
            normals = [normal] * len(pts)
        if uv is None:
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)][: len(pts)]
        start = len(self.vertices)
        for pt, n, (u, v) in zip(pts, normals, uv, strict=True):
            px = (8 + 496 * u, 5 + 117 * v) if color is None else (64 * color + 5 + 54 * u, 133 + 117 * v)
            self.vertices.append((*pt, *n, px[0] / 512, px[1] / 256))
        for i in range(2, len(pts)):
            self.faces.append((start, start + i - 1, start + i))

    def beam(self, a, b, width, depth, color, sides=4, cap=False):
        a, b = np.array(a), np.array(b)
        axis = unit(b - a)
        ref = (0, 0, 1) if abs(axis[2]) < 0.95 else (0, 1, 0)
        x = unit(np.cross(axis, ref))
        y = np.cross(axis, x)
        scale = 0.5 / math.cos(math.pi / sides)
        points = [
            scale * (x * width * math.cos(t) + y * depth * math.sin(t))
            for t in [(i + 0.5) * math.tau / sides for i in range(sides)]
        ]
        for i, p in enumerate(points):
            q = points[(i + 1) % sides]
            self.face([a + p, a + q, b + q, b + p], color)
        if cap:
            for center, sign in ((a, -1), (b, 1)):
                ring = [center + p for p in points[::sign]]
                self.face(
                    ring,
                    color,
                    uv=[
                        (0.5 + 0.42 * math.cos(i * math.tau / sides), 0.5 + 0.42 * math.sin(i * math.tau / sides))
                        for i in range(sides)
                    ],
                )

    def profile(self, x, y, rings, sides):
        for j, ((z, radius, _), (end, r, color)) in enumerate(zip(rings, rings[1:])):
            dr = radius - r
            for i in range(sides):
                pts, ns, uv = [], [], []
                for corner, (k, d, rad) in enumerate(
                    ((i, z, radius), (i + 1, z, radius), (i + 1, end, r), (i, end, r))
                ):
                    if (not radius and corner == 1) or (not r and corner == 3):
                        continue
                    t = k * math.tau / sides
                    a, b = math.cos(t), math.sin(t)
                    pts.append(np.array((x + rad * a, y + rad * b, d)))
                    ns.append(unit(np.array((a * (end - z), b * (end - z), dr))))
                    if color is None:
                        uv.append(((d + 0.57) / 1.23, k / sides))
                    else:
                        uv.append((0.28 + 0.44 * (d == end), 0.35 + 0.3 * k / sides))
                self.face(pts, color, ns, uv)

    def export(self, path, skin=None):
        verts, idx = np.unique(np.array(self.vertices, dtype="<f4"), axis=0, return_inverse=True)
        idx = idx.ravel()[np.array(self.faces)].astype("<u2").ravel()
        arrays = [verts[:, :3], verts[:, 3:6], verts[:, 6:], idx]
        buf = bytearray()
        views, accessors = [], []
        for a, kind in zip(arrays, ["VEC3", "VEC3", "VEC2", "SCALAR"]):
            accessors.append(
                dict(bufferView=len(views), componentType=5123 if kind == "SCALAR" else 5126, count=len(a), type=kind)
            )
            views.append(dict(buffer=0, byteOffset=len(buf), byteLength=a.nbytes))
            buf.extend(a.tobytes())
            buf.extend(bytes(-len(buf) % 4))
        accessors[0].update(min=arrays[0].min(axis=0).tolist(), max=arrays[0].max(axis=0).tolist())
        pbr = dict(roughnessFactor=0.39 if path.stem == "pair" else 0.48, metallicFactor=0.49)
        doc = dict(
            asset={"version": "2.0"},
            scene=0,
            scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0, name=path.stem)],
            meshes=[
                dict(primitives=[dict(material=0, indices=3, attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2))])
            ],
            materials=[dict(pbrMetallicRoughness=pbr)],
            accessors=accessors,
            bufferViews=views,
        )
        if skin:
            doc.update(images=[dict(bufferView=len(views), mimeType="image/png")], textures=[dict(source=0)])
            pbr.update(baseColorTexture=dict(index=0))
            views.append(dict(buffer=0, byteOffset=len(buf), byteLength=len(skin)))
            buf.extend(skin)
        write(path, doc, buf)


def rocket(m, x, y, low=False):
    if low:
        m.profile(x, y, [(-0.56, 0, soot), (-0.56, 0.079, soot), (0.4, 0.079, None), (0.66, 0, None)], 6)
        return
    m.profile(
        x,
        y,
        [
            (-0.503, 0, soot),
            (-0.503, 0.049, soot),
            (-0.57, 0.063, black),
            (-0.57, 0.076, rim),
            (-0.525, 0.08, steel),
            (0.41, 0.08, None),
            (0.535, 0.067, None),
            (0.612, 0.04, None),
            (0.66, 0, rim),
        ],
        12,
    )
    for i in range(4):
        a = math.pi * (0.25 + 0.5 * i)
        dx, dy = math.cos(a), math.sin(a)
        pts = [
            np.array([x + dx * r, y + dy * r, d])
            for r, d in ((0.075, -0.29), (0.149, -0.43), (0.149, -0.596), (0.075, -0.53))
        ]
        m.face(pts, fin)
        m.face(pts[::-1], fin)


def base(m, mount, low):
    m.beam((0, -0.025, 0), (0, 0.045, 0), 0.39, 0.39, steel, 10, True)
    for s in (-1, 1):
        m.beam((0.288 * s, -0.066, -0.23), (0.288 * s, -0.066, 0.23), 0.078, 0.054, black, cap=True)
        for z in (-0.168, 0.168):
            m.beam((0, -0.004, z), (0.296 * s, -0.067, z), 0.052, 0.064, steel)
        mount.beam((s * 0.115, 0.04, 0), (s * 0.115, 0.24, 0), 0.042, 0.114, rail, cap=True)
        mount.beam((s * 0.141, 0.056, -0.122), (s * 0.167, 0.204, -0.023), 0.032, 0.032, brass, 5)
        if not low:
            mount.beam((s * 0.141, 0.056, 0.122), (s * 0.167, 0.204, 0.023), 0.032, 0.032, brass, 5)
            for z in (-0.17, 0.17):
                m.beam((s * 0.287, -0.05, z), (s * 0.287, -0.025, z), 0.03, 0.03, rim, 5, True)
    mount.beam((0, 0.037, 0), (0, 0.082, 0), 0.315, 0.315, black, 8, True)


# Local +Z points down the rail. These pivots match src/client/sweep.zig.
def attach(dst, src, at=(0, 0, 0), angle=0):
    c, s = math.cos(angle), math.sin(angle)
    rotate = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    start = len(dst.vertices)
    for v in src.vertices:
        dst.vertices.append((*(rotate @ v[:3] + at), *(rotate @ v[3:6]), *v[6:]))
    dst.faces.extend(tuple(start + i for i in f) for f in src.faces)


def sweep(directory):
    head, loaded, far, roll, pair, dart = [Mesh() for _ in range(6)]
    # A wide case and dark recessed nozzle. The circumferential bands
    # and the silver tip are painted into the existing launcher atlas.
    dart.profile(0, 0, [(-0.273, 0, soot), (-0.32, 0.069, soot), (-0.32, 0.09, rim),
                        (0.38, 0.09, None), (0.535, 0.067, None), (0.635, 0, None)], 16)
    for i, (*vertex, u, v) in enumerate(dart.vertices):
        if v < 0.5:
            dart.vertices[i] = (*vertex, (326 + 52 * v * 2) / 512, (135 + (vertex[2] + 0.32) * 92) / 256)
    for side in (-1, 1):
        y = side * 0.091
        roll.beam((-0.146, y, 0), (0.146, y, 0), 0.037, 0.151, rim, cap=True)
        attach(pair, dart, (side * 0.099, 0, 0))
    roll.beam((0, -0.09, 0), (0, 0.09, 0), 0.03, 0.107, black)
    attach(pair, roll)
    for m in (head, far):
        m.beam((0, 0, -0.197), (0, 0, 0.196), 0.174, 0.136, black, 6, True)
    for sign in (-1, 1):
        a = 0.19 * sign
        head.beam((0, 0.033, 0), (sign * 0.827, 0.19, 0), 0.052, 0.067, black, cap=True)
        for arm, z in ((0.194, 0.067), (0.598, -0.067)):
            center = (0.055 * sign + arm * sign * math.cos(a), 0.042 + arm * math.sin(0.19), z)
            attach(loaded, pair, center, a)
            for dx in (-0.099, 0.099):
                far.profile(center[0] + dx * math.cos(a), center[1] + dx * math.sin(a),
                            [(z - 0.32, 0, soot), (z - 0.32, 0.09, soot),
                             (z + 0.4, 0.09, None), (z + 0.635, 0, None)], 6)
    attach(loaded, head)
    for name, m in [('sweep_loaded', loaded), ('sweep_roll', roll), ('sweep_pair', pair), ('sweep_round', dart)]:
        m.export(directory / (name + '.glb'))
    return head, loaded, far


def saddle(arm, rack, low):
    arm.beam((-0.382, -0.018, 0), (0.382, -0.018, 0), 0.056, 0.076, black, 6, True)
    for s in (-1, 1):
        x = s * 0.48
        arm.beam((s * 0.115, -0.138, 0), (s * 0.332, -0.024, 0), 0.035, 0.05, steel)
        arm.beam((s * 0.12, -0.04, -0.144), (s * 0.12, -0.04, 0.148), 0.051, 0.08, rail, cap=True)
        rack.beam((x, -0.066, -0.338), (x, -0.066, 0.312), 0.085, 0.023, black, cap=True)
        rack.beam((s * 0.35, -0.025, 0), (x, -0.066, 0), 0.084, 0.037, steel)
        if low:
            rocket(rack, x, 0.025, True)
            continue
        arm.beam((s * 0.27, -0.045, 0), (s * 0.365, -0.045, 0), 0.083, 0.083, brass, 8, True)
        for z in (-0.172, 0.178):
            rack.beam((s * 0.347, -0.022, 0), (x, -0.061, z), 0.032, 0.032, rail)
            rack.beam((s * 0.382, -0.065, z), (s * 0.538, -0.065, z), 0.051, 0.035, steel, cap=True)
            rack.beam((s * 0.382, -0.07, z), (s * 0.382, 0.038, z), 0.029, 0.036, black, cap=True)
            rack.beam((s * 0.382, 0.025, z), (s * 0.414, 0.025, z), 0.04, 0.04, brass, 6)


def build(directory):
    directory.mkdir(parents=True, exist_ok=True)
    arm, rack, tube = Mesh(), Mesh(), Mesh()
    saddle(arm, rack, False)
    saddle(tube, tube, True)
    seat, yoke, pair, foot = [Mesh() for _ in range(4)]
    base(seat, yoke, False)
    base(foot, foot, True)
    head, loaded, far = sweep(directory)
    single = Mesh()
    rocket(single, 0, 0)
    single.export(directory / "round.glb")
    for x in (-0.48, 0.48):
        rocket(pair, x, 0)
    count = sum(len(m.faces) for m in (seat, yoke, loaded))
    print("near", count, "far", len(foot.faces) + len(far.faces))
    assert count <= 1444 and len(foot.faces) + len(far.faces) <= 519
    print("bike", len(arm.faces) + len(rack.faces) + len(pair.faces), "far", len(tube.faces))
    assert len(arm.faces) + len(rack.faces) + len(pair.faces) <= 820 and len(tube.faces) <= 219
    for key, obj in (("arm", arm), ("single", rack), ("tube", tube)):
        obj.export(directory / (key + ".glb"))
    for key, obj in zip(("seat", "yoke", "head", "pair", "foot", "tubes"), (seat, yoke, head, pair, foot, far)):
        print(key, len(obj.faces))
        obj.export(directory / (key + ".glb"), atlas() if obj is head else None)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
