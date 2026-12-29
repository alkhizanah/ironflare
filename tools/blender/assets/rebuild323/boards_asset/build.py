"""Asset Studio candidate #006. Rack in metres. -Y is the front.

The steel frame takes the game's anchor positions. Each board is a ruled
deck with sidecut, longitudinal camber, a turned nose and two strapped bindings.
"""

import os
import random
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face
kit.TEX = Path(os.environ["TMPDIR"]) / "if-boards006-asset"
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]
DECKS = [(-0.5, "glacier"), (0.02, "vermilion"), (0.52, "cobalt")]


def strip(a, b):
    return [(a, 0), (b, 0), (b, 1), (a, 1)]


def rail(axis, center, length, w, h, cap="ab", frost=False, chamfer=False):
    """Extrude a weathered square steel tube. Ends use a separate socket texture."""
    u = axis
    v = (Z if u != Z else Y).cross(u)
    t = u.cross(v)
    half = V(center) - u * (length * 0.5)
    a, b = w * 0.5, h * 0.5
    coords = [(-a, -b), (a, -b), (a, b), (-a, b)]
    if chamfer:
        r = min(w, h) * 0.115
        coords = [
            (-a + r, -b),
            (a - r, -b),
            (a, -b + r),
            (a, b - r),
            (a - r, b),
            (-a + r, b),
            (-a, b - r),
            (-a, -b + r),
        ]
    ring = [half + v * i + t * j for i, j in coords]
    end = [p + u * length for p in ring]
    for j in range(len(coords)):
        k = (j + 1) % len(coords)
        offset = wear.uniform(0, 0.94)
        top = frost and coords[j][1] == coords[k][1] == b
        if u == Z and w == 0.033 and j == 2:
            face([ring[j], ring[k], end[k], end[j]], "spine", uv=[(0, 0), (0, 1), (1, 1), (1, 0)])
            continue
        face(
            [ring[j], ring[k], end[k], end[j]],
            "powder" if top else "oxide",
            uv=[(offset, 0), (offset, 1), (offset + length / 1.05, 1), (offset + length / 1.05, 0)],
        )
    for e, p, n in [("a", ring, -u), ("b", end, u)]:
        if e in cap:
            face(p, "boss", n, [((i / a + 1) / 2, (j / b + 1) / 2) for i, j in coords])


def snow(x0, x1, y, z, d, h, count, rounded=True):
    # Rolled deposit on a straight support. Ends recede inward.
    old = None
    for i in range(count + 1):
        f = i / count
        a = x0 + (x1 - x0) * f
        r = wind.uniform(0.76, 1.0) if 0 < i < count else 0.42
        y1 = y + d * wind.uniform(0.42, 0.52)
        y0 = y - d * wind.uniform(0.43, 0.54)
        coords = [
            (y0, z - 0.004),
            (y0 + d * 0.068, z + h * r * 0.69),
            (y, z + h * r),
            (y1 - d * 0.091, z + h * r * 0.72),
            (y1, z - 0.004),
        ]
        if not rounded:
            if d < 0.05:
                coords[2] = (y + wind.uniform(-0.013, 0.011), z + h * r * wind.uniform(0.48, 1.13))
            coords = [coords[0], coords[2], coords[-1]]
        row = [V((a + (0.08 if i == 0 else -0.08 if i == count else 0) * (j - z), v, j)) for v, j in coords]
        if old:
            for k in range(len(row) - 1):
                face([old[k], row[k], row[k + 1], old[k + 1]], "powder", smooth=True, scale=0.39)
        if i in (0, count):
            face(row, "powder", -X if i == 0 else X)
        old = row


def stand():
    for x in [-0.92, 0.92]:
        rail(Y, (x, -0.01499, 0.055), 0.93, 0.123, 0.11, chamfer=tier > 0)
        rail(Z, (x, 0.16, 1.102), 2.006, 0.106, 0.126, "", chamfer=tier > 0)
        if tier == 2:
            snow(x - 0.058, x + 0.058, -0.209, 0.109, 0.505, 0.025, 3, False)
            snow(x - 0.058, x + 0.058, 0.323, 0.109, 0.194, 0.02, 2, False)
    for z in [0.575, 0.875, 1.175, 1.475, 1.775]:
        depth = 0.102 if z == 1.475 else 0.082
        rail(X, (0, 0.157 - depth * 0.5, z), 1.791, depth, 0.042, "")
    for x in [-0.6, -0.3, 0, 0.3, 0.6]:
        rail(Z, (x, 0.177, 1.304), 1.61, 0.033, 0.044, "a")
    rail(X, (0, 0.16, 2.18), 1.97994, 0.216, 0.16, chamfer=tier > 0)
    snow(-0.968, 0.969, 0.16, 2.256, 0.218, 0.146, [7, 9, 15][tier])
    # A mounting spine welded across the back of all six overhanging pegs.
    rail(X, (0, 0.109, 2.065), 1.538, 0.094, 0.076)
    for i in range(6):
        x = -0.72 + i * 0.288
        rail(Y, (x, -0.049, 2.047), 0.268, 0.068, 0.066, "a", True, tier == 2)

        snow(x - 0.034, x + 0.034, -0.094, 2.079, 0.182, 0.029, 2, False)
    rail(X, (0, -0.295, 0.145), 1.91, 0.209, 0.074)
    for x, _ in DECKS:
        # Folded lip, heel stop and two raised ears cradling a single tail.
        rail(X, (x, -0.361, 0.222), 0.319, 0.037, 0.087)
        rail(X, (x, -0.24, 0.215), 0.316, 0.027, 0.074)
        for s in (-1, 1):
            rail(Y, (x + s * 0.153, -0.299, 0.217), 0.095, 0.021, 0.078, "")

        snow(x - 0.146, x + 0.136, -0.356, 0.264, 0.044, 0.028, 4, False)


def heel_shield(p, ang, rows, thick, mat, tex="rubber"):
    """Thick, flared heel shield rising above the binding. Local Y is up."""
    prev = None
    for j, (height, w, center, d) in enumerate(rows):
        row = [p(center + sx * w, height, d + t) for sx, t in [(-1, 0), (1, 0), (1, -thick), (-1, -thick)]]
        if prev:
            for k in range(4):
                neighbor = (k + 1) % 4
                uv = None
                if k == 0:
                    uv = [
                        (0, (j - 1) / (len(rows) - 1)),
                        (1, (j - 1) / (len(rows) - 1)),
                        (1, j / (len(rows) - 1)),
                        (0, j / (len(rows) - 1)),
                    ]
                face(
                    [prev[k], prev[neighbor], row[neighbor], row[k]],
                    mat if k == 0 else tex,
                    uv=uv,
                    smooth=k % 2 == 0,
                )
        prev = row
    face(row, "alloy", ang)


def binding(x, h, angle):
    # Rolled deck plane and a canted boot axis. Local +N faces away from paint.
    up = V((0, 0.231, 1)).normalized()
    n = X.cross(up)
    a = X * cos(angle) + up * sin(angle)
    b = up * cos(angle) - X * sin(angle)
    o = V((x, -0.256 + 0.231 * (h - 0.2) - 0.013, h))

    def p(i, j, k):
        return o + a * i + b * j + n * k

    shape = [
        (-0.129, -0.043),
        (-0.105, -0.072),
        (0.093, -0.072),
        (0.132, -0.041),
        (0.132, 0.047),
        (0.097, 0.075),
        (-0.1, 0.075),
        (-0.129, 0.042),
    ]
    base = [p(i, j, -0.006) for i, j in shape]
    top = [p(i, j, 0.037) for i, j in shape]
    for i in range(len(shape)):
        j = (i + 1) % len(shape)
        face([base[i], base[j], top[j], top[i]], "rubber")
    face(top, "cuff", n, [(0.5 + i / 0.27, 0.5 + j / 0.156) for i, j in shape])
    rows = [(0.012, 0.093, 0.017, 0.032), (0.157, 0.081, 0.025, 0.079), (0.214, 0.048, 0.043, 0.113)]
    if tier:
        rows.insert(1, (0.085, 0.086, 0.017, 0.054))
        rows.insert(-1, (0.198, 0.069, 0.038, 0.095))
    heel_shield(p, b, rows, 0.019, "shield")

    def strap(count, width, origin, rise, material, radius, thickness):
        prev = None
        for i in range(count + 1):
            f = i / count
            arc = pi * (1 - f)
            co, si = cos(arc), sin(arc)
            j = origin + 0.019 * si
            row = [
                p((radius - k) * co, j + width * t, 0.024 + (rise - k) * si)
                for k, t in [(0, -0.5), (0, 0.5), (thickness, 0.5), (thickness, -0.5)]
            ]
            if prev:
                for neighbor in range(4):
                    z = (neighbor + 1) % 4
                    face(
                        [prev[neighbor], row[neighbor], row[z], prev[z]],
                        material if neighbor == 0 else "hide" if neighbor == 2 else "rubber",
                        uv=strip((i - 1) / count, f),
                        smooth=neighbor % 2 == 0,
                    )
            prev = row

    strap([5, 7, 9][tier], 0.083, -0.01, 0.159, "ratchet", 0.117, 0.013)
    if tier:
        strap([0, 4, 5][tier], 0.031, -0.059, 0.105, "hide", 0.103, 0.009)
    if tier == 2:
        # Locked ratchet lever turned across the leather. Recessed axle.
        c = p(0.043, 0.01, 0.178)
        u = (a * 0.84 - n * 0.54).normalized()
        k = u.cross(b)
        kit.beam(c - u * 0.027, c + u * 0.026, 0.039, 0.014, "alloy", up=k)
        kit.tube(c - u * 0.017 - b * 0.024, c - u * 0.017 + b * 0.024, 0.009, "alloy", n=4)


def blade(index, x, m):
    # Position, half width and Y camber. All levels retain the separate bent nose.
    cuts = [
        (0.18, 0.069, -0.306),
        (0.225, 0.125, -0.281),
        (0.339, 0.161, -0.224),
        (0.999, 0.136, -0.0714),
        (1.50, 0.159, 0.0443),
        (1.606, 0.164, 0.061),
        (1.687, 0.155, 0.048),
        (1.765, 0.129, 0.002),
        (1.819, 0.078, -0.068),
        (1.837, 0.033, -0.105),
    ]
    if tier:
        cuts += [
            (0.197, 0.105, -0.296),
            (0.265, 0.148, -0.256),
            (0.621, 0.148, -0.15875),
            (1.308, 0.146, -0.00005),
            (1.733, 0.145, 0.026),
            (1.798, 0.106, -0.034),
        ]
    if tier == 2:
        cuts += [
            (0.302, 0.157, -0.236),
            (0.80, 0.139, -0.1174),
            (1.15, 0.139, -0.03655),
            (1.557, 0.162, 0.055),
            (1.645, 0.161, 0.058),
            (1.787, 0.115, -0.019),
            (1.83, 0.057, -0.089),
        ]
    cuts.sort()
    v = 0.0
    old = None
    for i, (z, w, y) in enumerate(cuts):
        curl = max(0, (z - 1.606) / 0.231)
        z += (-0.015, -0.004, 0.014)[index] * curl
        y += (-0.011, 0.006, 0.015)[index] * curl
        # Rotate the thin terminal section with the rolled nose.
        tilt = 0.231 if z < 1.55 else 0.12 - 1.19 * curl
        normal = V((0, -cos(tilt), sin(tilt)))
        row = [
            V((x + s * w, y, z)) + normal * t
            for s, t in [(-1, 0.013), (1, 0.013), (1, -0.013), (-1, -0.013)]
        ]
        f = max(0.001, min(0.999, (z - 0.18) / (1.657 + (-0.015, -0.004, 0.014)[index])))
        if old:
            for j in range(4):
                k = (j + 1) % 4
                if j % 2 == 0:
                    u = 0.0015 if j == 0 else 0.5015
                    uv = [(u, v), (u + 0.497, v), (u + 0.497, f), (u, f)]
                else:
                    uv = [(v * 3, 0), (v * 3, 1), (f * 3, 1), (f * 3, 0)]
                face([old[j], old[k], row[k], row[j]], "laminate" if j % 2 else m, uv=uv, smooth=False)
        if i in (0, len(cuts) - 1):
            face(row, "laminate", -Z if i == 0 else Z - Y, QUAD)
        old = row
        v = f
    binding(x, 0.627, (-0.14, -0.18, -0.11)[index])
    binding(x, 1.292, (-0.205, -0.15, -0.19)[index])


def rack():
    global wear, wind
    wear = random.Random(6006)
    wind = random.Random(116)
    stand()
    print("stand", sum(len(f) - 2 for f in kit.faces))
    for i, (x, m) in enumerate(DECKS):
        blade(i, x, m)
    for m in kit.mesh.materials:
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if m.name in ("oxide", "boss", "alloy"):
            bsdf.inputs["Metallic"].default_value = 0.49 if m.name != "alloy" else 0.79
            bsdf.inputs["Roughness"].default_value = 0.52 if m.name != "alloy" else 0.34
        elif m.name in ["glacier", "vermilion", "cobalt", "laminate"]:
            bsdf.inputs["Roughness"].default_value = 0.38
        elif m.name in ["ratchet", "hide", "cuff"]:
            bsdf.inputs["Roughness"].default_value = 0.54


def save(key):
    global tier
    tier = ["006", "006-medium", "006-high"].index(key)
    spec = kit.SPEC["006"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Alpine snowboard rack")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    rack()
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
    ob = bpy.data.objects.new("Snowboard rack", mesh)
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
