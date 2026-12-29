"""Ironflare 004, lower chairlift return terminal. Z up. Run with run004.sh.

Batch 2 contract: single static mesh, open bay seen from each end, four glazed
side bays, six comparison cameras. Preserve the original 4.7 m pitch diameter
and the 4.84 m haul rope spacing. The supplied generated board guides finishes,
not machinery scale. Guide wheel yokes and interior roof trusses are inferred.
"""

from pathlib import Path
from math import cos, sin, pi, tau
from mathutils import Vector as V
import os, sys, random
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "alpine_asset"))
import build as kit
from build import X, Y, Z, box, beam, face, tube, loft, panel, drift

kit.TEX = Path(os.environ["TMPDIR"]) / "lift_asset"
W = 7.57259
P = V((0, -1.75, 1.94))
sides = (-1, 1)


def count():
    return sum(len(f) - 2 for f in kit.faces)


def ring(center, axis, n, profile, colors):
    # Profile follows a turn left to right around the section with outer skin rising.
    u = Y if axis == X else X
    v = axis.cross(u)

    def pt(i, j):
        r, z = profile[j]
        angle = tau * i / n
        return center + axis * z + (u * cos(angle) + v * sin(angle)) * r

    for j, m in enumerate(colors):
        k = (j + 1) % len(profile)
        for i in range(n):
            a, b = profile[j], profile[k]
            h = (abs(a[1] - b[1]) + abs(a[0] - b[0])) * 0.76
            t = tau * a[0] / n
            face(
                (pt(i, j), pt(i + 1, j), pt(i + 1, k), pt(i, k)),
                m,
                uv=[(i * t, 0), ((i + 1) * t, 0), ((i + 1) * t, h), (i * t, h)],
            )


def drive():
    # The channel at 2.35 m receives a 70 mm radius rope tangent at x=2.42.
    n = (24, 32, 40)[tier]
    profile = [
        (2.17, -0.158),
        (2.408, -0.158),
        (2.408, -0.09),
        (2.35, -0.075),
        (2.35, 0.075),
        (2.408, 0.09),
        (2.408, 0.158),
        (2.17, 0.158),
    ]
    ring(P, Z, n, profile, ["blue", "blue", "tin", "black", "tin", "blue", "blue", "steel"])
    for i in range(6):
        a = tau * (i + 0.5) / 6
        r = V((cos(a), sin(a), 0))
        beam(P + r * 0.27, P + r * 2.184, 0.197, 0.213, "blue", skip="ab")
        if tier:
            beam(
                P + r * 0.27 + Z * 0.113, P + r * 2.184 + Z * 0.113, 0.262, 0.032, "tin", skip="ab"
            )
            beam(
                P + r * 0.27 - Z * 0.113,
                P + r * 2.184 - Z * 0.113,
                0.262,
                0.032,
                "steel",
                skip="ab",
            )
    # Stonework gets a continuous horizontal unwrapped coursing texture.
    for i in range(12):

        def f(j, z, r):
            return (r * cos(tau * j / 12), -1.75 + r * sin(tau * j / 12), z)

        face(
            [f(i, 0.196, 0.76), f(i + 1, 0.196, 0.76), f(i + 1, 1.29, 0.54), f(i, 1.29, 0.54)],
            "slate",
            uv=[(i / 5, 0), ((i + 1) / 5, 0), ((i + 1) / 5, 0.67), (i / 5, 0.67)],
        )
    for a, b, r, m in [
        (1.285, 1.391, 0.559, "concrete"),
        (1.39, 1.485, 0.492, "steel"),
        (1.48, 1.77, 0.306, "black"),
        (1.68, 1.77, 0.411, "tin"),
        (1.76, 2.12, 0.357, "blue"),
        (2.11, 2.185, 0.402, "steel"),
        (2.18, 3.45, 0.179, "tin"),
    ]:
        tube((0, -1.75, a), (0, -1.75, b), r, m, 10 + tier * 2, caps=(False, True))
    # Cross-bearing beam mounted on inward-running purlins.
    box(0, -1.75, 3.392, 12.46, 0.29, 0.255, "steel", skip="ab")
    box(0, -1.75, 3.225, 0.86, 0.77, 0.098, "tin")
    for s in sides:
        tube((2.42 * s, -1.75, 1.94), (2.42 * s, 5.25, 1.94), 0.07, "steel", 6, caps=(False, True))
    if tier:
        for i in range(8):
            d = V((cos(i * pi / 4), sin(i * pi / 4), 0)) * 0.41
            tube(
                P + d - Z * 0.46, P + d - Z * 0.4, 0.037, "tin", 5, caps=(False, True), smooth=False
            )
    if tier == 2:
        for i in range(16):
            r = V((cos(tau * i / 16), sin(tau * i / 16), 0))
            tube(
                P + 2.399 * r - Z * 0.124,
                P + 2.431 * r - Z * 0.124,
                0.024,
                "tin",
                5,
                caps=(False, True),
                smooth=False,
            )
    # Motor switch cabinet behind the pedestal, set clear of moving rim.
    box(0, 0.05, 0.66, 1.303, 0.94, 0.916, "steel")
    box(0, 0.05, 1.123, 1.36, 0.99, 0.055, "tin")
    if tier:
        for i in range(5):
            box(0, 0.533, 0.66 + i * 0.066, 0.74, 0.044, 0.032, "black", skip="0")


def trestle():
    h = 5.25

    def leg(z):
        return 3.23 - (z - 0.34) * 0.204

    for s in sides:
        # Below-grade concrete footing fixes the exact rear and base bounds.
        box(s * 3.23, h, -0.31, 1.437, 1.59986, 1.3802, "concrete", skip="a", ax=Z)
        box(s * 3.23, h, 0.41, 0.69, 0.86, 0.104, "steel")
        beam(
            (s * leg(0.434), h, 0.434),
            (s * leg(8.77), h, 8.77),
            0.37,
            0.357,
            "steel",
            up=Y,
            skip="ab",
        )
        if tier:
            for sign in sides:
                sy = h + sign * 0.186
                beam(
                    (s * leg(0.434), sy, 0.434),
                    (s * leg(8.65), sy, 8.65),
                    0.415,
                    0.044,
                    "steel",
                    up=Y,
                    skip="ab",
                )
        beam((s * leg(2.434), h, 2.434), (0, h, 4.633), 0.204, 0.191, "steel", skip="ab")
    for z in [2.425, 4.721, 7.01]:
        box(0, h, z, leg(z) * 2, 0.284, 0.218, "steel", skip="ab")
        if tier:
            box(0, h, z + 0.107, leg(z) * 2, 0.34, 0.032, "tin", skip="ab")
    box(0, h, 8.761, 6.68, 0.57, 0.389, "steel")
    box(0, h, 8.973, 6.71, 0.645, 0.061, "tin")
    box(0, h, 8.532, 6.76, 0.652, 0.084, "steel")
    for s in sides:
        x = 2.42 * s
        # Two small guide sheaves. At 9.61 m centre + 498 mm radius the top is at 10.108.
        c = V((x, h, 9.61))
        radius = (12, 16, 20)[tier]
        ring(
            c,
            X,
            radius,
            [
                (0.498, -0.09),
                (0.498, -0.041),
                (0.438, -0.031),
                (0.438, 0.031),
                (0.498, 0.041),
                (0.498, 0.09),
                (0.378, 0.09),
                (0.378, -0.09),
            ],
            ["blue", "tin", "black", "tin", "blue", "blue", "blue", "blue"],
        )
        tube(c - X * 0.112, c + X * 0.112, 0.381, "steel", radius, caps=(True, True))
        tube(c - X * 0.283, c + X * 0.283, 0.109, "tin", 8)
        for f in sides:
            box(x + f * 0.16, h, 9.34, 0.083, 0.25, 0.699, "steel", skip="a")
            if tier:
                tube(
                    c + X * (f * 0.271),
                    c + X * (f * 0.313),
                    0.064,
                    "black",
                    6,
                    caps=(False, True),
                    smooth=False,
                )
        if tier:
            for z in [0.45, 2.425, 4.721, 7.01, 8.74]:
                for da in (-0.08, 0.08):
                    x = s * (leg(z) + da)
                    tube(
                        (x, h + 0.155, z),
                        (x, h + (0.271 if z < 8 else 0.387), z),
                        0.043,
                        "tin",
                        6,
                        caps=(False, True),
                        smooth=False,
                    )
        # Steel fishplates fasten the trestle beam and its brace intersections.
        for z in [2.425, 4.721, 7.01, 8.74]:
            cy = h + (0.198 if z < 8 else 0.308)
            box(s * leg(z), cy, z, 0.449, 0.056, 0.341, "steel")
            if tier == 0:
                tube(
                    (s * leg(z), cy + 0.02, z),
                    (s * leg(z), cy + 0.061, z),
                    0.047,
                    "tin",
                    5,
                    caps=(False, True),
                    smooth=False,
                )
        box(s * 3.11, h, 8.76, 0.25, 0.675, 0.477, "tin")
        drift(s * 3.16, 5.39, 0.38, 1.141, 0.933, 0.094, 7)


def signage(y, s):
    # Flush enamel panel, full timber stiles and top/bottom rails.
    box(0, y + s * 0.052, 4.075, 3.849, 0.134, 0.931, "heart")
    panel(0, y + s * 0.124, 3.667, 3.633, 0.817, "sign", s)
    for f in sides:
        box(1.859 * f, y + s * 0.139, 4.075, 0.099, 0.091, 0.858, "oak", skip="ab")
        box(0, y + s * 0.134, 4.075 + f * 0.45, 3.916, 0.104, 0.102, "oak")


def airframe():
    # Gabled front/rear ends, open from grade to the header.
    for s in sides:
        y = s * 3.72
        if tier == 2:
            # Individual shallow battens catch light on the sawtooth gable boards.
            for i in range(-22, 23):
                xx = i * 0.261
                ztop = 6.16 - abs(xx) * 0.447
                beam(
                    (xx, y + 0.128 * s, 3.4),
                    (xx, y + 0.128 * s, ztop),
                    0.034,
                    0.047,
                    "weather",
                    skip="ab0" if s > 0 else "ab2",
                )
        box(0, y, 3.264, 12.91, 0.388, 0.286, "heart")
        pts = [(-6.35, 3.381), (6.35, 3.381), (0, 6.201)]
        for k in sides:
            face([(x, y + k * 0.114, z) for x, z in pts], "weather", k * Y, ax=Z, scale=2.673)
        signage(y + 0.114 * s, s)
        for f in sides:
            beam((f * 6.11, y, 2.146), (f * 4.94, y, 3.208), 0.233, 0.247, "oak", skip="ab")
            beam((f * 6.19, y, 2.24), (f * 6.19, s * 2.57, 3.17), 0.238, 0.22, "heart", skip="ab")
        # The broad roof is fully closed, with a timber underside visible above the wheel.
        x = s * 7.47
        top = [(0, -4.38, 6.365), (x, -4.38, 2.916), (x, 4.38, 2.916), (0, 4.38, 6.365)]
        bottom = [V(pt) - Z * 0.184 for pt in top]
        face(top, "heart", Z, ax=Y)
        face(bottom, "fir", -Z, ax=Y)
        box(7.446 * s, 0, 2.819, 0.25318, 8.904, 0.219, "heart")
        box(7.478 * s, 0, 2.923, 0.164, 8.911, 0.052, "steel")
        for j in sides:
            beam((0, j * 4.391, 6.261), (s * 7.49, j * 4.391, 2.804), 0.195, 0.223, "oak")
            if tier:
                beam((0, j * 4.44, 6.39), (s * 7.47, j * 4.44, 2.941), 0.191, 0.075, "steel")
        # Snow blanket. Short rolled edges meet a continuous face, with independent lip profiles.
        ny = (8, 11, 15)[tier]
        rows = []
        jitter = random.Random(212 + s)
        for i in range(ny + 1):
            y = -4.428 + 8.856 * i / ny
            w = 7.471 + jitter.uniform(-0.05, 0.029)
            rows.append(
                [
                    V((0, y, 6.689)),
                    V((s * (w - 0.205), y, 3.298 + jitter.uniform(-0.05, 0.046))),
                    V((s * w, y, 3.151 + jitter.uniform(-0.038, 0.032))),
                    V((s * (w - 0.014), y, 2.89 + jitter.uniform(-0.04, 0.018))),
                ]
            )
        for a, b in zip(rows, rows[1:]):
            for j in range(3):
                face(
                    [a[j], a[j + 1], b[j + 1], b[j]],
                    "snow",
                    Z if j == 0 else s * X,
                    ax=Y,
                    scale=4.314,
                    smooth=j > 0,
                )
        for j, r in [(-1, rows[0]), (1, rows[-1])]:
            face([V((0, r[0].y, 6.335)), *r], "snow", j * Y, ax=X, scale=4.31)
        box(6.19 * s, 0, 3.19, 0.315, 8.613, 0.298, "heart")
        if tier:
            for i in range(-3, 4):
                y = i * 1.116
                beam((0, y, 6.122), (s * 7.413, y, 2.676), 0.129, 0.193, "oak", skip="a2")
    for end in sides:
        box(0, 4.404 * end, 6.245, 0.277, 0.24, 0.245, "heart")
    box(0, 0, 6.031, 0.284, 8.762, 0.309, "heart")


def exterior():
    box(0, 0, 0.072, 12.991, 8, 0.306, "tread", ax=Y, scale=1.9)
    for s in sides:
        x = s * 6.194
        box(x, 0, -0.27, 0.87, 8.18, 1.28, "concrete", ax=Y, skip="0")
        box(x, 0, 0.805, 0.251, 7.41, 0.961, "weather", ax=Y, skip="ab")
        box(x, 0, 1.27, 0.378, 7.41, 0.123, "oak", skip="ab")
        for y in (-3.72, 3.72):
            box(x, y, 1.707, 0.586, 0.574, 3.008, "oak", skip="ab")
            box(x, y, 0.494, 0.66, 0.642, 0.272, "steel", skip="a")
            if not tier:
                box(x, y, 2.94, 0.621, 0.63, 0.234, "steel")
                for z in (0.509, 2.94):
                    tube(
                        (x, y + sin(y * 0.4) * 0.30, z),
                        (x, y + sin(y * 0.4) * 0.349, z),
                        0.048,
                        "tin",
                        5,
                        caps=(False, True),
                        smooth=False,
                    )
            if tier:
                box(x, y, 0.629, 0.696, 0.67, 0.058, "tin")
                box(x, y, 2.94, 0.619, 0.63, 0.274, "steel")
                for z in (0.506, 2.91):
                    for side in sides:
                        tube(
                            (x + side * 0.163, y + sin(y * 0.4) * 0.3, z),
                            (x + side * 0.163, y + sin(y * 0.4) * 0.344, z),
                            0.046,
                            "tin",
                            6,
                            caps=(False, True),
                            smooth=False,
                        )
        for i in range(4):
            y = (i - 1.5) * 1.735
            # Recessed glass with uninterrupted highlight and continuous reflected skyline.
            a, b = y - 0.862, y + 0.862
            points = [(x, a, 1.309), (x, b, 1.309), (x, b, 3.069), (x, a, 3.069)]
            low = i * 0.25
            face(points, "glass", X * s, [(low, 0), (low + 0.25, 0), (low + 0.25, 1), (low, 1)])
            for z in [1.38, 2.987]:
                box(x, y, z, 0.287, 1.722, 0.136, "oak", skip="ab")
            box(x, y, 2.149, 0.13, 1.687, 0.067, "heart", skip="ab")
            box(x, y, 2.151, 0.143, 0.064, 1.529, "heart", skip="ab")
            if tier == 2:
                box(x + 0.061 * s, y, 1.372, 0.438, 1.681, 0.071, "oak")
                for f in sides:
                    box(x + 0.079 * s, y + 0.747 * f, 2.171, 0.095, 0.041, 1.462, "oak", skip="ab")
        for y in [-1.735, 0, 1.735]:
            box(x, y, 2.152, 0.293, 0.159, 1.784, "oak", skip="ab")
        # Matched approach ramps and double galvanised boarding rails.
        beam((3.43 * s, -6.24, 0.055), (3.43 * s, -3.996, 0.144), 1.12, 0.159, "tread", scale=1.16)
        for k in sides:
            x = s * 3.43 + k * 0.652
            for y in [-4.018, -2.948, -1.89]:
                box(x, y, 0.712, 0.066, 0.066, 1.013, "tin", skip="a")
            for z in [0.781, 1.222]:
                box(x, -2.953, z, 0.065, 2.197, 0.066, "tin")
            if tier == 2:
                for y in [-4.018, -2.948, -1.89]:
                    box(x, y, 0.249, 0.146, 0.137, 0.054, "steel")
        # Narrow nosing on each tread, and side stringers protect the ramp edges.
        for k in sides:
            beam(
                (s * 3.43 + k * 0.536, -6.24, 0.123),
                (s * 3.43 + k * 0.536, -3.995, 0.224),
                0.051,
                0.043,
                "tin",
                skip="b0",
            )
        box(s * 6.19, 0, 3.017, 0.429, 7.383, 0.167, "heart", skip="ab")
        if tier:
            for k in sides:
                box(
                    s * 3.43,
                    -5.096 + k * 0.451,
                    0.194 + k * 0.02,
                    1.018,
                    0.035,
                    0.018,
                    "tin",
                    skip="0",
                )
            box(s * 6.312, 0, 0.419, 0.156, 7.341, 0.116, "heart", skip="ab")
        if tier == 2:
            for y in [-3.72, 3.72]:
                for dx in sides:
                    for z in [0.497, 2.94]:
                        tube(
                            (s * 6.463, y + dx * 0.159, z),
                            (s * 6.565, y + dx * 0.159, z),
                            0.041,
                            "tin",
                            6,
                            caps=(False, True),
                            smooth=False,
                        )
    box(0, -3.997, 0.094, 11.697, 0.035, 0.217, "steel", skip="0")
    drift(6.446, 0.861, -0.004, 1.245, 5.54, 0.727, 11)
    drift(6.655, 2.436, -0.004, 0.89, 2.184, 0.621, 9)
    drift(-5.51, 3.968, -0.004, 1.612, 1.074, 0.32, 8)


def main(name):
    global tier
    tier = ["004", "004-medium", "004-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = kit.mesh = bpy.data.meshes.new("Alpine return station")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(306)
    for f in [drive, trestle, airframe, exterior]:
        n = count()
        f()
        print(f.__name__, count() - n, flush=True)
    spec = kit.SPEC["004"]
    print(
        name, count(), list(map(min, zip(*kit.verts))), list(map(max, zip(*kit.verts))), flush=True
    )
    cap = [3164, 4746, 6328][tier]
    assert count() <= cap, (count(), cap)
    # Keep the machinery untouched. Fit only the two front ramp toes to the original extent.
    low = min(pt[1] for pt in kit.verts)
    verts = [(x, y + spec["lo"][1] - low if y < -6 else y, z) for x, y, z in kit.verts]
    for op, key in [(min, "lo"), (max, "hi")]:
        assert max(abs(op(col) - ref) for col, ref in zip(zip(*verts), spec[key])) < 0.001
    mesh.from_pydata(verts, [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Station")
    uv.data.foreach_set("uv", [f for pair in kit.uvs for f in pair])
    for poly, (mi, smooth) in zip(mesh.polygons, kit.attrs):
        poly.material_index = mi
        poly.use_smooth = smooth
    for mat in mesh.materials:
        bs = mat.node_tree.nodes.get("Principled BSDF")
        if mat.name in ["tin", "blue", "steel", "black"]:
            bs.inputs["Metallic"].default_value = 0.54
            bs.inputs["Roughness"].default_value = 0.38 if mat.name == "tin" else 0.54
        if mat.name == "glass":
            bs.inputs["Roughness"].default_value = 0.205
    mesh.update()
    obj = bpy.data.objects.new("Lift base", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kit.DEST / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(kit.DEST / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for item in sys.argv[sys.argv.index("--") + 1 :]:
    main(item)
