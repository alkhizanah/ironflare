"""Staged Alpine wayfinder in metres. Forward is negative Y."""

import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-wayfinder042-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]

sys.path.insert(0, str(Path(__file__).parent))
sys.dont_write_bytecode = True
from layout import BACK, BOARDS, FRONT  # noqa: E402


def peg(x, y, z, r, n, side):
    def loop(d, rad):
        return [(x + rad * cos(tau * i / n), y + side * d, z + rad * sin(tau * i / n)) for i in range(n)]

    lower = loop(-0.001, r)
    upper = loop(0.009, r * 0.86)
    for i in range(n):
        face(
            [lower[i - 1], lower[i], upper[i], upper[i - 1]],
            "iron",
            V(upper[i]) - V((x, y + side * 0.009, z)),
        )
    face(
        upper,
        "head",
        side * Y,
        [(0.5 + 0.495 * cos(i * tau / n), 0.5 + 0.495 * sin(i * tau / n)) for i in range(n)],
    )


def yquad(x, y, z, w, h, m, n):
    face(
        [
            (x - w * 0.5, y, z - h * 0.5),
            (x + w * 0.5, y, z - h * 0.5),
            (x + w * 0.5, y, z + h * 0.5),
            (x - w * 0.5, y, z + h * 0.5),
        ],
        m,
        n,
        FULL,
    )


def bracket(z):
    # The transverse rear steel plate seats on the forward face of the post.
    # The 85 mm ears extend past both post corners. Two front washers per level.
    box(0, -0.079, z, 0.35, 0.028, 0.092, "iron", X, skip="13")
    for s in [-1, 1]:
        yquad(s * 0.128, -0.065, z, 0.094, 0.092, "keeper", Y)
        box(s * 0.109, -0.152, z, 0.068, 0.016, 0.071, "iron", Z, skip="02")
        yquad(s * 0.109, -0.16, z, 0.068, 0.071, "plate", -Y)
        if tier:
            peg(s * 0.109, -0.16, z, 0.014, 6, -1)
            if tier == 2:
                peg(s * 0.128, -0.065, z, 0.016, 6, 1)


def crust(a, b, z, seed):
    count = [4, 5, 6][tier]
    last = None
    for i in range(count + 1):
        t = i / count
        x = a + (b - a) * t
        f = sin(seed * 6.71 + i * 3.33)
        thickness = 0.033 + 0.009 * f + 0.006 * sin(i * 7.43 + seed)
        if i in (0, count):
            thickness *= 0.51
        elif i == (1 + seed) % (count - 1) + 1:
            thickness *= 0.24
        row = [
            (x, FRONT - 0.004 + f * 0.003, z - 0.002),
            (x, -0.118 + 0.005 * cos(seed + i), z + thickness),
            (x, BACK + 0.003 + 0.002 * f, z - 0.003),
        ]
        if tier:
            row.insert(1, (x, FRONT - 0.002 + 0.002 * f, z + 0.61 * thickness))
        if tier == 2:
            row.insert(-1, (x, BACK + 0.001 + 0.002 * f, z + 0.69 * thickness))
        if last:
            for k in range(len(row) - 1):
                face([last[k], row[k], row[k + 1], last[k + 1]], "snow", smooth=True, scale=0.86)
        if i in (0, count):
            face(row, "snow", X if i else -X)
        last = row


def boards():
    for j, (a, b, z, side, _) in enumerate(BOARDS):
        left = 0.071 if side < 0 else 0
        right = 0.071 - left
        contour = [(a, -0.108), (b, -0.108)]
        if right:
            contour.append((b, 0.055))
        contour.extend([(b - right, 0.108), (a + left, 0.108)])
        if left:
            contour.append((a, 0.055))

        def row(v):
            return (2 - j + 0.018 + v * 0.964) / 3

        for y, n, m in [(FRONT, -Y, "face"), (BACK, Y, "back")]:
            face(
                [(x, y, z + h) for x, h in contour],
                m,
                n,
                [(0.004 + 0.992 * (x - a) / (b - a), row((h + 0.108) / 0.216)) for x, h in contour],
            )
        for i, (x, h) in enumerate(contour):
            u, k = contour[i - 1]
            pts = [(u, FRONT, z + k), (x, FRONT, z + h), (x, BACK, z + h), (u, BACK, z + k)]
            normal = V((h - k, 0, u - x))
            if abs(h - k) > 0.0001:
                face(
                    pts,
                    "cut",
                    normal,
                    [
                        (0.012, row((k + 0.108) / 0.216)),
                        (0.012, row((h + 0.108) / 0.216)),
                        (0.988, row((h + 0.108) / 0.216)),
                        (0.988, row((k + 0.108) / 0.216)),
                    ],
                )
            else:
                face(pts, "back", normal, ax=X, scale=1.26)
        bracket(z)
        crust(a + left + 0.006, b - right - 0.006, z + 0.108, j)


def shaft():
    # A slight arris runs the full height of the square, oiled post.
    xy = [
        (-0.077, -0.071),
        (0.077, -0.071),
        (0.09, -0.058),
        (0.09, 0.077),
        (0.077, 0.09),
        (-0.077, 0.09),
        (-0.09, 0.077),
        (-0.09, -0.058),
    ]
    for i, (x, y) in enumerate(xy):
        u, v = xy[(i + 1) % 8]
        idx = i // 2

        def tex(a, b):
            return (0.003 + 0.994 * a, (3 - idx + 0.009 + b * 0.982) * 0.25)

        width = 0.998 if i % 2 == 0 else 0.11
        face(
            [(x, y, 0.403), (u, v, 0.403), (u, v, 2.555), (x, y, 2.555)],
            "pole",
            uv=[tex(0, 0), tex(0, width), tex(1, width), tex(1, 0)],
        )
    face([(x, y, 2.555) for x, y in xy], "cut", Z)
    # Galvanized sleeve, with a countersunk fastener on each face.
    ring = [(-0.111, -0.092), (0.111, -0.092), (0.111, 0.115), (-0.111, 0.115)]
    for i, (x, y) in enumerate(ring):
        u, v = ring[(i + 1) % 4]
        face([(x, y, 0.156), (u, v, 0.156), (u, v, 0.415), (x, y, 0.415)], "socket", uv=FULL)
    face([(x, y, 0.415) for x, y in ring], "iron", Z)
    peg(0, -0.092, 0.287, 0.019, 6 if tier else 4, -1)


def powder(cap=False):
    n = ([7, 8, 9] if cap else [12, 14, 15])[tier]
    outer = []
    inner = []
    shoulder = []
    for i in range(n):
        t = tau * i / n
        c, s = cos(t), sin(t)
        if cap:
            x = 0.105 * abs(c) ** 0.62 * (1 if c > 0 else -1)
            y = 0.093 * abs(s) ** 0.62 * (1 if s > 0 else -1)
            outer.append((x, y + 0.009, 2.547 + 0.006 * sin(t * 4)))
            inner.append((x * 0.80, y * 0.77 + 0.009, 2.618 + 0.016 * sin(t * 3.72)))
            top = (0.001, 0.008, 2.6543)
        else:
            r = 0.955 + 0.046 * cos(5 * t + 1.71) + 0.063 * sin(3 * t)
            x = 0.535 * r * c
            y = 0.449 * r * s
            outer.append((x, y, 0.0))
            shoulder.append((x * 0.782, y * 0.795, 0.077 + 0.022 * sin(t * 5) + 0.011 * sin(t * 14.55)))
            inner.append(
                (
                    x * (0.514 + 0.116 * sin(t * 4)),
                    y * (0.534 + 0.085 * cos(t * 5)),
                    0.167 + 0.029 * cos(t * 3) + 0.013 * cos(t * 9),
                )
            )
            top = (0.022, 0.009, 0.251)
    if not cap:
        # Fit only the drifting snow, keeping the hardware at an identical depth.
        front = -0.46060 / min(p[1] for p in outer)
        rear = 0.45768 / max(p[1] for p in outer)
        for rim in (outer, inner, shoulder):
            rim[:] = [(x, y * (front if y < 0 else rear), z) for x, y, z in rim]
    if not cap and tier:
        kit.loft([outer, shoulder, inner], "snow", smooth=True, scale=0.81)
    else:
        kit.loft([outer, inner], "snow", smooth=True, scale=0.81)
    for i in range(n):
        face([inner[i - 1], inner[i], top], "snow", smooth=True, scale=0.81)


def wayfinder():
    shaft()
    powder()
    powder(True)
    boards()


def save(key):
    global tier
    tier = ["042", "042-medium", "042-high"].index(key)
    spec = kit.SPEC["042"]
    cap = [300, 486, 648][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("wayfinder")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    wayfinder()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z,
        )

    mesh = kit.mesh
    mesh.from_pydata([fit(v) for v in kit.verts], [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine")
    uv.data.foreach_set("uv", [v for p in kit.uvs for v in p])
    for p, (m, s) in zip(mesh.polygons, kit.attrs):
        p.material_index = m
        p.use_smooth = s
    mesh.update()

    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("wayfinder", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kit.DEST / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(kit.DEST / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


if __name__ == "__main__":
    for name in sys.argv[sys.argv.index("--") + 1 :]:
        save(name)
