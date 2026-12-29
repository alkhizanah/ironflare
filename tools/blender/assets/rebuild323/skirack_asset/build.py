"""Staged Alpine skirack in metres. Forward is negative Y."""

import os
import random
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-skirack033-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]


def plank(a, b, w, h, m, nick, cap=None, grain=None):
    a, b = V(a), V(b)
    d = (b - a).normalized()
    post = m.startswith("post")
    axis = X if post else Z.cross(d).normalized()
    up = d.cross(axis)
    x, y = w * 0.5, h * 0.5
    k = nick
    points = (
        [
            (-x + k, -y),
            (x - k, -y),
            (x, -y + k),
            (x, y - k),
            (x - k, y),
            (-x + k, y),
            (-x, y - k),
            (-x, -y + k),
        ]
        if k
        else [(-x, -y), (x, -y), (x, y), (-x, y)]
    )
    if m == "finger" and tier == 0:
        points = [(-x, -y), (x, -y), (x, y - k), (x - k, y), (-x + k, y), (-x, y - k)]

    def ring(pos, scale):
        r = [pos + scale * (axis * u + up * v) for u, v in points]
        if post:
            for q in r:
                q.z = pos.z
        return r

    inset = 0.013 if m == "ridge" else 0.005
    rings = [ring(a, 1), ring(b, 1)]
    dist = [0.0, 1.0]
    if cap and (m == "ridge" or tier == 2 and m == "finger"):
        rings = [
            ring(a, 0.80 if m == "ridge" else 0.9),
            ring(a + d * inset, 1),
            ring(b - d * inset, 1),
            ring(b, 0.8 if m == "ridge" else 0.9),
        ]
        f = inset / (b - a).length
        dist = [0.0, f, 1 - f, 1.0]
    for j in range(len(rings) - 1):
        s, t = rings[j : j + 2]
        for i in range(len(points)):
            u, v = dist[j : j + 2]
            tex = m
            uv = [(u, 0.003), (u, 0.997), (v, 0.997), (v, 0.003)]
            if i % 2 == 0 and k and (len(points) > 6 or i in (3, 5)):
                tex = grain or m
                uv = [(u, 0.014), (u, 0.095), (v, 0.095), (v, 0.014)]
            if m == "ridge" and i not in (3, 7):
                tex = "rail"
            if m == "ridge" and i == 7:
                uv = [(U, 1 - VV) for U, VV in uv]
            if post and i != 1 and i != 5:
                uv = [(U, 0.012 + VV * 0.311) for U, VV in uv]
            if m == "finger" and (a.x > 0 or a.x < -0.46):
                uv = [(1 - u1, v1) for u1, v1 in uv]
            if post and a.x > 0:
                uv = [(u1, 1 - v1) for u1, v1 in uv]
            if m == "rail" and abs(a.x - b.x) < 0.01:
                uv = [(0.29 + u1 * 0.41, v1) for u1, v1 in uv]
            face([s[i - 1], s[i], t[i], t[i - 1]], tex, uv=uv)
    if cap:
        for pts, n in [(rings[0], -d), (rings[-1], d)]:
            shift = kit.rng.uniform(-0.09, 0.09)
            face(pts, cap, n, [(0.5 + 0.39 * u / x + shift, 0.5 + 0.391 * v / y) for u, v in points])


def crest(x0, x1, y, z, w, h, n, sections):
    # Individual sags in the cap, wind scouring on the flanks.
    rng = kit.rng
    last = None
    for i in range(n + 1):
        t = i / n
        x = x0 + t * (x1 - x0)
        r = (0.32 if i in (0, n) else 1) * rng.uniform(0.83, 1.04)
        q = h * (0.18 if i in (0, n) else rng.uniform(0.63, 1))
        if i == n // 2:
            q = h
        delta = w * rng.uniform(-0.11, 0.11)
        row = [
            V(
                (
                    x,
                    y + delta + w * r * cos(j * pi / sections),
                    z - 0.004 + q * sin(j * pi / sections) ** 0.54,
                )
            )
            for j in range(sections + 1)
        ]
        if i:
            for j in range(sections):
                face(
                    [last[j], row[j], row[j + 1], last[j + 1]],
                    "snow",
                    V((0, cos((j + 0.5) * pi / sections), sin((j + 0.5) * pi / sections))),
                    scale=0.439,
                    smooth=True,
                )
        else:
            face(row, "snow", -X, scale=0.43)
        if i == n:
            face(row, "snow", X, scale=0.43)
        last = row


def snow_foot(x, s):
    # A thin stamped ring, across the full width of the squared timber.
    # Start inside the wood and bury the outer edge below studio grade.
    n = 6 + 2 * tier
    c = V((x, s * 0.458, 0))
    inner = []
    outer = []
    for j in range(n):
        a = 2 * pi * j / n
        inner.append(c + V((0.044 * cos(a), 0.039 * sin(a), 0.028 + 0.006 * sin(3 * a + s))))
        outer.append(c + V((0.146 * cos(a), 0.11282 * sin(a), -0.014 + 0.003 * cos(2 * a + x))))
    for j in range(n):
        face([outer[j - 1], outer[j], inner[j], inner[j - 1]], "snow", Z, scale=0.37, smooth=True)


def skirack():
    for side in (-1, 1):
        for s in (-1, 1):
            x = side * 0.84
            plank(
                (x, s * 0.475, -0.04308),
                (x, s * 0.095, 1.388),
                0.12,
                0.115,
                "post1" if side > 0 else "post2",
                0.009,
            )
            snow_foot(x, s)
            # Short rectangular plate follows the sloping post at the tie.
            loc = V((side * 0.902, s * 0.323, 0.532))
            cross = Y * 0.044
            rise = Z * 0.047 - Y * s * 0.014
            front = [loc + cross * a + rise * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            face(front, "iron", X * side, FULL)
            for i in range(4):
                a, b = front[i - 1 : i + 1] if i else (front[-1], front[0])
                face(
                    [a, b, b - X * side * 0.006, a - X * side * 0.006],
                    "zinc",
                    (a + b) * 0.5 - loc,
                    scale=0.18,
                )
            if tier:
                tube(
                    loc - X * side * 0.01,
                    loc + X * side * 0.011,
                    0.013,
                    "zinc",
                    4 + tier,
                    caps=(False, True),
                )
                point = V((x, s * 0.377, 0.529))
                tube(
                    point - Y * s * 0.014,
                    point + Y * s * 0.012,
                    0.012,
                    "zinc",
                    4 + tier,
                    caps=(False, True),
                )
        plank(
            (side * 0.84, -0.318, 0.532),
            (side * 0.84, 0.318, 0.532),
            0.088,
            0.092,
            "rail",
            0.006 if tier else 0,
        )
        plank(
            (-0.816, side * 0.335, 0.532),
            (0.816, side * 0.335, 0.532),
            0.094,
            0.098,
            "rail",
            0.009 if tier else 0,
        )
        crest(-0.789, 0.786, side * 0.335, 0.581, 0.043, 0.023, 5 + tier, 2)
    plank((-0.99, 0, 1.376), (0.99, 0, 1.376), 0.228, 0.164, "ridge", 0.019, "cut")
    for i in range(8):
        x = -0.66 + 0.19 * i
        plank((x, -0.32, 1.353), (x, 0.32, 1.353), 0.081, 0.088, "finger", 0.0075, "end")
    foot_start = len(kit.verts)
    kit.drift(0.773, -0.382, -0.002, 0.477, 0.291, 0.153, 7 + tier)
    # Only the freer wind-packed shoulder determines the asymmetric
    # positive-X bound. The mortise centers stay aligned in all tiers.
    r = max(point[0] for point in kit.verts[foot_start:]) - 0.773
    for j in range(foot_start, len(kit.verts)):
        a, b, h = kit.verts[j]
        if a > 0.773:
            kit.verts[j] = (0.773 + (a - 0.773) * 0.25241 / r, b, h)

    crest(-0.962, 0.964, 0, 1.456, 0.112, 0.05715, 10 + 2 * tier, 4 if tier == 1 else 3 if tier == 2 else 4)


def save(key):
    global tier
    tier = ["033", "033-medium", "033-high"].index(key)
    spec = kit.SPEC["033"]
    cap = [578, 867, 1156][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("skirack")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    skirack()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z if z >= 0 else z * lo.z / a.z,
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
    ob = bpy.data.objects.new("skirack", mesh)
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
