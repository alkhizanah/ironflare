"""Reference-led log barn 003. Z-up, metres, entry facing -Y.

The common Alpine Asset Studio mesh tools provide welded vertices, normal checks,
texture packing and UV projection. Dimensions below are exterior kit anchors.
"""

import os
import random
import sys
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, box, tube, drift = kit.face, kit.beam, kit.box, kit.tube, kit.drift
kit.TEX = Path(os.environ["TMPDIR"]) / "if-barn003-asset"
W, D = 2.625, 3.765
DOOR = -0.76
FLOOR = 0.932
PITCH = 0.537


def timbers(origin, axis, out, start, end, radius, cut=(False, False), n=None):
    """Matched pole texture bands with grain along the axis and individual checked ends."""
    n = n or [8, 10, 14][tier]
    rot = grain.uniform(-0.11, 0.11)
    u0, v0 = grain.random(), grain.random()
    r0, r1 = radius * grain.uniform(0.98, 1.026), radius * grain.uniform(0.98, 1.036)
    profile = [(cos(tau * i / n + rot), sin(tau * i / n + rot)) for i in range(n)]
    offsets = [out * x + Z * z for x, z in profile]
    a = [origin + axis * start + d * r0 for d in offsets]
    b = [origin + axis * end + d * r1 for d in offsets]
    for i in range(n):
        j = (i + 1) % n
        # Faces buried against the closed backing and notch are hidden in the lower tiers.
        if tier < 2 and out.dot(offsets[i] + offsets[j]) < -1.50 and radius > 0.18:
            continue
        u1 = u0 + (end - start) / 4.78
        vl = v0 + i / n * radius * 1.73
        vh = v0 + (i + 1) / n * radius * 1.73
        face(
            [a[i], a[j], b[j], b[i]],
            "log",
            offsets[i] + offsets[j],
            [(u0, vl), (u0, vh), (u1, vh), (u1, vl)],
            smooth=True,
        )
    for q, ring in enumerate([a, b]):
        if cut[q]:
            continue
        theta = grain.uniform(-pi, pi)
        uv = [
            (
                0.5 + 0.476 * (x * cos(theta) - y * sin(theta)),
                0.5 + 0.476 * (x * sin(theta) + y * cos(theta)),
            )
            for x, y in profile
        ]
        face(ring, "ends", axis * (q * 2 - 1), uv)


def joinery(out, axis, dist, width):
    """Alternate the saddle notch elevations. Trim the actual poles at openings."""
    front = out == -Y
    gable = axis == X
    c = out * dist
    rows = 12 if gable else 8
    for i in range(rows):
        z = FLOOR + 0.167 + 0.355 * i + (0.0 if gable else -0.135)
        extent = width + grain.uniform(0.374, 0.431)
        if gable and i >= 7:
            extent = min(extent, (5.086 - z) / PITCH + 0.086)
            if extent < 0.035:
                continue
        a = c + Z * z
        if (front and i < 6) or (not front and i in range(2, 6)):
            x = DOOR if front else 0
            half = 0.83 if front else 0.68
            timbers(a, axis, out, -extent, x - half, 0.203, (False, True))
            timbers(a, axis, out, x + half, extent, 0.203, (True, False))
        else:
            timbers(a, axis, out, -extent, extent, 0.203)
    # Recessed backing catches dark seams at the log saddles.
    q = c - out * 0.103
    top = 3.633 if gable else 3.645
    profile = [q - axis * width + Z * 0.894, q + axis * width + Z * 0.894, q + axis * width + Z * top]
    if gable:
        profile.append(q + Z * 5.071)
    profile.append(q - axis * width + Z * top)
    face(profile, "heart", out, ax=axis)
    if front:
        entry()
    else:
        sash(axis, out, dist)


def sash(axis, out, dist):
    """Deep sill, separately crossed glazing bars and reflected evergreen skyline."""
    bottom = 1.558
    top = 2.905
    h = top - bottom
    center = out * (dist + 0.005) + Z * bottom
    face(
        [
            center - axis * 0.718,
            center + axis * 0.718,
            center + axis * 0.718 + Z * h,
            center - axis * 0.718 + Z * h,
        ],
        "glass",
        out,
        [(0, 0), (1, 0), (1, 1), (0, 1)],
    )

    def across(z, offset, w, d, h, m, skip=""):
        p = out * (dist + offset) + Z * z
        beam(p - axis * w * 0.5, p + axis * w * 0.5, d, h, m, skip=skip)

    for s in [-1, 1]:
        p = axis * 0.694 * s + out * (dist + 0.105)
        beam(p + Z * bottom, p + Z * top, 0.149, 0.308, "oak", up=out, skip="ab")
        if tier:
            v = axis * 0.586 * s + out * (dist + 0.047)
            beam(v + Z * bottom, v + Z * top, 0.068, 0.083, "heart", up=out, skip="ab")
    across(bottom, 0.13, 1.76, 0.474, 0.127, "oak")
    across(top, 0.108, 1.708, 0.372, 0.148, "oak")
    across((bottom + top) * 0.5, 0.063, 1.303, 0.099, 0.054, "oak", "ab")
    p = out * (dist + 0.066)
    beam(p + Z * (bottom + 0.04), p + Z * (top - 0.04), 0.054, 0.095, "oak", up=out, skip="ab")
    p = out * (dist + 0.295) + Z * (bottom + 0.084)
    beam(p - axis * 0.719, p + axis * 0.719, 0.159, 0.057, "snow", skip="0")
    if tier:
        across(top + 0.088, 0.195, 1.593, 0.224, 0.043, "snow", "0")
        for s in [-1, 1]:
            p = axis * 0.554 * s + out * (dist + 0.178)
            beam(p + Z * (bottom - 0.184), p + Z * bottom, 0.106, 0.183, "heart", up=out, skip="b")


def entry():
    y = -D - 0.044
    x = DOOR
    z0 = 0.93
    z1 = 3.082
    count = 6
    for j in range(count):
        w = 1.622 / count
        box(x + (j - 2.5) * w, y, (z0 + z1) / 2, w - 0.007, 0.119, z1 - z0, "door", Z, skip="ab3")
    for sign in [-1, 1]:
        box(x + sign * 0.843, -D - 0.134, (z0 + z1) / 2, 0.177, 0.34, z1 - z0, "oak", skip="ab")
    box(x, -D - 0.159, z1 + 0.06, 2.128, 0.39, 0.179, "oak")
    box(x, -D - 0.251, z1 + 0.169, 2.03, 0.145, 0.047, "snow", skip="0")
    for z in [1.36, 2.611]:
        box(x - 0.349, y - 0.09, z, 0.952, 0.067, 0.117, "iron", skip="1")
        tube((x - 0.749, y - 0.121, z - 0.106), (x - 0.749, y - 0.121, z + 0.106), 0.042, "iron", 6)
        for t in [-0.64, -0.332, 0.053] if tier else [-0.628, 0.05]:
            tube((x + t, y - 0.12, z), (x + t, y - 0.15, z), 0.026, "pin", 5, caps=(False, True))
    box(x + 0.603, y - 0.094, 2.019, 0.125, 0.07, 0.291, "iron")
    box(x + 0.651, y - 0.15, 2.056, 0.351, 0.058, 0.046, "pin", skip="1")
    if tier:
        for j in range(7):
            a = j * tau / 7
            b = (j + 1) * tau / 7

            def point(t):
                return V((x + 0.603 + 0.069 * cos(t), y - 0.184, 1.901 + 0.097 * sin(t)))

            tube(point(a), point(b), 0.015, "iron", 5, caps=(False, False))
        box(x - 0.018, -D - 0.232, 0.961, 1.695, 0.44, 0.083, "oak", skip="0")
    for j in range(3):
        # The three granite slabs meet the threshold and overlap under their nosings.
        z = 0.312 * j
        front = -5.163 + j * 0.401
        box(
            x,
            (front - D + 0.104) * 0.5,
            z + 0.15,
            2.119 - j * 0.051,
            -D + 0.104 - front,
            0.323,
            "granite",
            skip="01",
        )
        box(x, front + 0.203, z + 0.318, 2.073 - j * 0.049, 0.399, 0.021, "snow", skip="0")


def plinth():
    # Wall below the terrain is intentional; preserve the original anchor datum.
    box(0, 0, -0.017, 5.926, 8.321, 1.966, "rubble", X, scale=2.45, skip="0")
    for x, y, w, d, h in [
        (-2.119, -4.183, 1.76, 0.761, 0.176),
        (1.535, -4.15, 3.24, 0.749, 0.232),
        (2.795, 2.16, 1.14, 4.14, 0.23),
        (-2.784, -1.09, 1.231, 5.81, 0.23),
        (-2.372, 3.951, 1.921, 1.39, 0.202),
        (0.876, 4.062, 4.352, 0.976, 0.198),
    ]:
        drift(x, y, 0, w, d, h, n=[6, 9, 11][tier])
    if tier:
        for s in [-1, 1]:
            drift(2.99 * s, -3.139 * s, 0, 1.004, 2.336, 0.167, n=8)
            drift(0.77 * s, 4.175 * s, 0, 1.643, 1.04, 0.172, n=7)


def slope(x):
    return 5.235 - PITCH * abs(x)


def roof():
    for sign in [-1, 1]:
        v = X * sign
        outer = 3.92
        for y in [-5.027, 5.027]:
            beam((0, y, 5.11), (sign * 3.91, y, slope(3.91) - 0.126), 0.194, 0.242, "oak")
            beam((0, y, 5.206), (sign * 3.939, y, slope(3.939) - 0.027), 0.247, 0.069, "heart")
        # Deck with projecting rafter tails, including the exposed soffit.
        A = V((0, -5.064, slope(0)))
        B = V((sign * outer, -5.064, slope(outer)))
        L = Y * 10.128
        face([A, B, B + L, A + L], "heart", Z)
        face([A - Z * 0.111, B - Z * 0.111, B + L - Z * 0.111, A + L - Z * 0.111], "log", -Z)
        box(sign * 3.898, 0, slope(outer) - 0.056, 0.108, 10.216, 0.169, "heart")
        count = 9 + tier * 2
        for j in range(count):
            y = -4.576 + j * 9.152 / (count - 1)
            beam(
                (sign * 2.504, y, slope(2.504) - 0.213),
                (sign * 3.856, y, slope(3.856) - 0.213),
                0.176,
                0.204,
                "log",
                skip="2a",
            )
        # Snow profile. Vary eave thickness independently from the ridge line.
        n = [13, 24, 34][tier]
        old = None
        for i in range(n + 1):
            y = -5.136 + 10.272 * i / n
            height = 0.151 + 0.053 * sin(y * 2.497 + sign) + wind.uniform(-0.047, 0.047)
            e = 3.948 + wind.uniform(-0.017, 0.04)
            points = [
                (0, 5.389),
                (3.64, slope(3.64) + height),
                (e - 0.076, slope(outer) + height),
                (e, slope(outer) + height * 0.59),
                (e - 0.009, slope(outer) + 0.055 - height * 0.50 + wind.uniform(-0.026, 0.018)),
            ]
            row = [v * w + Y * y + Z * z for w, z in points]
            if old:
                for j in range(len(row) - 1):
                    face(
                        [old[j], old[j + 1], row[j + 1], row[j]],
                        "snow",
                        Z if j < 3 else v,
                        scale=3.71,
                        smooth=True,
                    )
            if i in [0, n]:
                face(row + [Y * y + Z * 5.212], "snow", -Y if i == 0 else Y)
            old = row
        for eave in [-4.95, -2.384, 0.619, 3.741]:
            for k in range(2 + tier):
                p = v * 3.925 + Y * (eave + 0.088 * k) + Z * (slope(outer) + 0.059)
                ice(p, wind.uniform(0.181, 0.533), 0.029 + 0.011 * (k == 1))
    timbers(Z * 5.04, Y, X, -5.159, 5.159, 0.113, n=7)
    timbers(Z * 5.29, Y, X, -5.22, 5.28, 0.151, n=10)
    tube((0, -5.182, 5.42), (0, 5.233, 5.42), 0.149, "snow", n=9)


def ice(a, h, r):
    bottom = a - Z * h
    sides = 4 + tier
    for i in range(sides):

        def at(j):
            return a + X * r * cos(j * tau / sides) + Y * r * sin(j * tau / sides)

        face([at(i + 1), at(i), bottom], "ice", smooth=True)


def barn():
    plinth()
    for normal, axis, d, w in [(-Y, X, D, W), (Y, X, D, W), (-X, Y, W, D), (X, Y, W, D)]:
        joinery(normal, axis, d, w)
    roof()


def save(key):
    global tier, grain, wind
    tier = ["003", "003-medium", "003-high"].index(key)
    spec = kit.SPEC["003"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Alpine barn")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    grain = random.Random(88)
    wind = random.Random(164)
    barn()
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
    ob = bpy.data.objects.new("Log barn", mesh)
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
