import os
import random
import sys
from math import cos, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face
kit.TEX = Path(os.environ["TMPDIR"]) / "probe_asset_028"
FULL = [(0.003, 0.003), (0.997, 0.003), (0.997, 0.997), (0.003, 0.997)]


def steps(lo, mid, hi):
    return (lo, mid, hi)[tier]


def rod(a, b, r, m, n, cap=True):
    u = (b - a).normalized()
    d = u.cross(Y if abs(u.y) < 0.9 else X).normalized()
    v = u.cross(d)
    offsets = [r * (cos(tau * i / n) * d + sin(tau * i / n) * v) for i in range(n)]
    for i, p in enumerate(offsets):
        q = offsets[(i + 1) % n]
        uv = [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)]
        face([a + p, a + q, b + q, b + p], m, uv=uv, smooth=True)
    if cap:
        for c, normal in [(a, -u), (b, u)]:
            face(
                [c + p for p in offsets],
                m,
                normal,
                [(0.5 + 0.45 * p.dot(d) / r, 0.5 + 0.45 * p.dot(v) / r) for p in offsets],
            )


def pole():
    o = V((-0.063, 0.02, 0))
    rod(o - 0.091 * Z, o + 1.54 * Z, 0.0168, "tin", steps(6, 8, 10))
    for z, m in ((0.62, "red"), (0.92, "black"), (1.22, "red"), (1.521, "black")):
        rod(o + Z * (z - 0.02), o + Z * (z + 0.02), 0.024, m, steps(5, 7, 8))
    n, k = steps(11, 14, 15), steps(4, 5, 5)
    rings = []
    for i in range(n):
        d = X * cos(tau * i / n) + Z * sin(tau * i / n)
        c = o + 1.58 * Z + 0.047 * d
        rings.append([c + 0.0177 * (cos(tau * j / k) * d + sin(tau * j / k) * Y) for j in range(k)])
    for i, ring in enumerate(rings):
        nxt = rings[(i + 1) % n]
        for j, p in enumerate(ring):
            l = (j + 1) % k
            face([p, ring[l], nxt[l], nxt[j]], "black", uv=FULL, smooth=True)


def shovel():
    # T and U are the width and height axes of the tilted blade.
    t = radians(13.6)
    U = Z * cos(t) + X * sin(t)
    T = X * cos(t) - Z * sin(t)
    c = V((0.284, -0.187, 0.507))

    def pos(x, z, y=0):
        return c + x * T + z * U + y * Y

    blade = [
        (-0.142, -0.288),
        (0.139, -0.288),
        (0.151, -0.061),
        (0.102, 0),
        (-0.104, 0),
        (-0.151, -0.060),
    ]
    f = [pos(x, z, -0.016) for x, z in blade]
    b = [pos(x, z, 0.014) for x, z in blade]
    for points, normal in [(f, -Y), (b, Y)]:
        face(points, "iron", normal, [(0.5 + x / 0.305, 1 + z / 0.291) for x, z in blade])
    for i in range(len(f)):
        j = (i + 1) % len(f)
        face([f[i], b[i], b[j], f[j]], "black", uv=FULL)
    rod(
        pos(0, -0.136, -0.011),
        pos(0, 0.032 if tier == 2 else 0.045, -0.011),
        0.031,
        "black",
        steps(5, 7, 8),
    )
    rod(pos(0, 0.02, -0.011), pos(0, 0.449, -0.011), 0.0235, "handle", steps(6, 8, 10))
    for sign in (-1, 1):
        rod(pos(0, 0.432, -0.011), pos(sign * 0.095, 0.590, -0.011), 0.022, "grip", steps(5, 6, 8))
        rod(
            pos(sign * 0.091, -0.035, -0.01),
            pos(sign * 0.091, -0.035, -0.028),
            0.0146,
            "tin",
            steps(4, 6, 6),
        )
        if tier:
            rod(pos(sign * 0.059, -0.071, -0.015), pos(sign * 0.059, -0.247, -0.015), 0.0077, "iron", 4)
    rod(pos(-0.11, 0.593, -0.011), pos(0.11, 0.593, -0.011), 0.024, "grip", steps(6, 7, 9))
    if tier == 2:
        rod(pos(0, 0.027, -0.011), pos(0, 0.055, -0.011), 0.032, "tin", 8)
        for h in (0.356, 0.395):
            rod(pos(0, h, -0.011), pos(0, h + 0.014, -0.011), 0.025, "grip", 6)


def bank():
    rng = random.Random(2804)
    # Each section follows the floor of the scoop, cut face, lip and remaining bank.
    # The cut recedes deepest under the scoop and leaves a tall broken left shoulder.
    stations = [
        (-0.662, 0.04, -0.31),
        (-0.518, 0.55, -0.329),
        (-0.394, 0.79, -0.337),
        (-0.242, 0.926, -0.286),
        (-0.123, 0.98, -0.146),
        (0.034, 1, -0.187),
        (0.147, 0.922, -0.302),
        (0.28, 0.832, -0.305),
        (0.405, 0.68, -0.261),
        (0.521, 0.45, -0.195),
        (0.585, 0.04, -0.16),
    ]
    if tier:
        for i in reversed(steps((), (3, 5, 6), (2, 3, 4, 5, 6, 7))):
            stations.insert(i + 1, tuple((a + b) / 2 for a, b in zip(stations[i], stations[i + 1])))
    grid = []
    for i, (x, r, lip) in enumerate(stations):
        front = 0.035 - 0.609 * r
        back = 0.035 + 0.594 * r
        edge = max(front + 0.214 * r, (0.042 + lip) * min(1, r * 1.85))
        base = front + 0.10 * r
        profile = [
            (front, -0.024),
            (base, 0.059 * r),
            (edge - 0.061 * r, 0.123 * r),
            (edge, 0.328 * r),
            (edge + 0.033 * r, 0.411 * r),
            (0.035 + 0.070 * r, 0.443 * r),
            (0.38 * r + 0.04, 0.317 * r),
            (back, -0.02),
        ]
        if tier == 2:
            profile.insert(3, (edge - 0.019 * r, 0.217 * r))
        line = []
        for j, (y, z) in enumerate(profile):
            x1 = x + rng.uniform(-0.016, 0.016) if i not in (0, len(stations) - 1) else x
            line.append(
                V(
                    (
                        x1,
                        y + rng.uniform(-0.023, 0.023) * r,
                        z + rng.uniform(-0.029, 0.026) * r if z > 0 else z,
                    )
                )
            )
        grid.append(line)
    for i, (l, r) in enumerate(zip(grid, grid[1:])):
        for j in range(len(l) - 1):
            q = [l[j], r[j], r[j + 1], l[j + 1]]
            coords = [((p.x + 0.669) / 1.33, h / (len(l) - 1)) for p, h in zip(q, [j, j, j + 1, j + 1])]
            face(q, "bank", uv=coords, smooth=True)
    for end, normal in [(grid[0], -X), (grid[-1], X)]:
        for p, q in zip(end[1:], end[2:]):
            face([end[0], p, q], "snow", normal, scale=0.24)


def debris(x, y, w, h, seed):
    rng = random.Random(seed)
    n = steps(4, 5, 5)

    def contour(z, r):
        pts = []
        for j in range(n):
            t = tau * j / n + seed * 0.25 + rng.uniform(-0.15, 0.15)
            pts.append(
                V(
                    (
                        x + w * r * cos(t),
                        y + w * r * sin(t) * 0.819,
                        z + rng.uniform(-0.018, 0.013) if z else -0.013,
                    )
                )
            )
        return pts

    a, b = contour(0, 1), contour(0.73 * h, 0.806)
    c = V((x + w * 0.22, y - w * 0.091, h))
    for i in range(n):
        j = (i + 1) % n
        for q in ([a[i], a[j], b[j], b[i]], [b[i], b[j], c]):
            face(q, "snow", scale=0.242, smooth=True)


def probe():
    pole()
    shovel()
    bank()
    for i, t in enumerate(
        [
            (0.656, -0.155, 0.121, 0.125),
            (0.419, -0.419, 0.126, 0.163),
            (0.264, -0.544, 0.093, 0.103),
            (0.546, -0.344, 0.067, 0.073),
        ]
    ):
        debris(*t, 11 + i)
    for i in range(steps(0, 2, 4)):
        a = 2.72 + i * 0.29
        debris(0.457 + 0.221 * cos(a), -0.308 + 0.335 * sin(a), 0.041, 0.047, 34 + i)


def save(key):
    global tier
    tier = ["028", "028-medium", "028-high"].index(key)
    spec = kit.SPEC["028"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Probe")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    probe()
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
    ob = bpy.data.objects.new("Probe", mesh)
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
