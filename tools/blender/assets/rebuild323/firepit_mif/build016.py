"""MifBlender hearth, its twelve rim stones and the untouched IFM1 fire."""

import itertools
import json
import sys
from math import cos, sin, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector as V
from mathutils.geometry import intersect_ray_tri

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_clean_mesh, op_mesh_quality

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/firepit_mif_016")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["016"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Winter hearth | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.77 if name != "Soot" else 0.69
    bs.inputs["Specular IOR Level"].default_value = 0.204
    image = tree.nodes.new("ShaderNodeTexImage")
    image.location = (-385, 250)
    ext = ".png" if name == "Flame" else ".jpg"
    image.image = bpy.data.images.load(str(TMP / (name + ext)))
    image.image.pack()
    tree.links.new(image.outputs[0], bs.inputs["Base Color"])
    if name == "Flame":
        m.surface_render_method = "BLENDED"
        tree.links.new(image.outputs[1], bs.inputs["Alpha"])
        tree.links.new(image.outputs[0], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 1.4
    if name in ("Pine", "Ash"):
        # A faint emissive component retains the fine live splits in deep shade.
        tree.links.new(image.outputs[0], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.35 if name == "Ash" else 0.13
    return m.name


def idx(p):
    key = tuple(p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m, uv=None, smooth=False):
    if uv is None:
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        a = (Z if abs(n.z) < 0.84 else Y).cross(n).normalized()
        b = n.cross(a)
        uv = [(0.5 + p.dot(a) * 2.31, 0.5 + p.dot(b) * 2.31) for p in points]
    faces.append([idx(p) for p in points])
    mats.append(names.setdefault(m, len(names)))
    uvs.append(uv)
    shading.append(smooth)


def xy(a):
    return X * cos(a) + Y * sin(a)


def join(a, b, emit):
    for i in range(len(a)):
        emit([a[i - 1], a[i], b[i]])
        emit([a[i - 1], b[i], b[i - 1]])


def ring():
    # Individual fracture directions, spacing, depths and camber. Stone
    # eleven carries the broad feldspar seam; number four is a pointed block.
    gaps = [
        0.583,
        0.43,
        0.519,
        0.571,
        0.473,
        0.5,
        0.528,
        0.6,
        0.442,
        0.49,
        0.501,
        0.646,
    ]
    thickness = [
        0.161,
        0.215,
        0.168,
        0.189,
        0.251,
        0.157,
        0.20,
        0.187,
        0.166,
        0.221,
        0.158,
        0.215,
    ]
    mid = [
        0.839,
        0.835,
        0.857,
        0.823,
        0.835,
        0.842,
        0.815,
        0.841,
        0.83,
        0.832,
        0.826,
        0.844,
    ]
    depth = [
        0.128,
        0.122,
        0.107,
        0.129,
        0.11,
        0.121,
        0.138,
        0.106,
        0.119,
        0.125,
        0.112,
        0.134,
    ]
    camber = [
        0.11,
        -0.086,
        0.073,
        -0.112,
        -0.18,
        0.05,
        -0.1,
        0.087,
        0.026,
        0.073,
        -0.09,
        -0.122,
    ]
    start = -1.625
    for i, span in enumerate(gaps):
        width = tau * span / sum(gaps)
        angle = start + width / 2
        start += width
        h = thickness[i]
        along = xy(angle + tau / 4)
        inward = -xy(angle)
        center = xy(angle) * mid[i]
        half = 0.433 * width
        peak = 0.544 if i == 4 else 0.816
        plan = [
            (-0.91, -0.61),
            (-0.51, -1.0),
            (0.69, -0.952),
            (0.986, -0.44),
            (0.953, 0.658),
            (0.08, 1),
            (-0.913, 0.622),
        ]
        rows = []
        for j, (u, v) in enumerate(plan):
            r = Random(20093 + i * 81 + j)
            u += r.uniform(-0.064, 0.068)
            v += r.uniform(-0.096, 0.097)
            offset = along * (u * half * (1 - 0.118 * v)) + inward * (v * depth[i])
            rift = along * (
                r.uniform(-0.024, 0.024) + camber[i] * 0.092
            ) + inward * r.uniform(-0.012, 0.012)
            top = h * (1 + camber[i] * u + 0.053 * v + r.uniform(-0.051, 0.051))
            origin = center + offset
            # Four breaks define the foot, side plane, shoulder and table.
            rows.append(
                [
                    center + offset * r.uniform(0.73, 0.929),
                    origin + Z * r.uniform(0.022, 0.051),
                    center
                    + offset * r.uniform(0.87, 1.022)
                    + rift
                    + Z * top * r.uniform(0.57, 0.834),
                    center + offset * r.uniform(0.68, 0.88) * peak + rift + Z * top,
                ]
            )
        shape = []
        extra = [1, 4, 2, 6][: tier * 2]
        for j, a in enumerate(rows):
            shape.append(a)
            if j in extra:
                r = Random(9300 + i * 21 + j)
                b = rows[(j + 1) % len(rows)]
                cut = r.choice((1, 2, 3))
                t = r.uniform(0.344, 0.667)
                notch = (center - a[0]).normalized()
                shape.append(
                    [
                        p.lerp(q, t)
                        + notch * (r.uniform(0.012, 0.033) if k == cut else -0.005)
                        + Z * (r.uniform(-0.009, 0.008) if k else 0)
                        for k, (p, q) in enumerate(zip(a, b))
                    ]
                )
        rock = []

        def lay(
            face,
            station=i,
            triangles=rock,
            height=h,
            origin=center,
            axis=along,
            rise=inward,
            w=half,
            d=depth[i],
        ):
            triangles.append(face)
            normal = (face[1] - face[0]).cross(face[2] - face[0]).normalized()
            if normal.dot(rise) > 0.65 and normal.z < 0.5:
                poly(face, "Soot")
                return
            uv = []
            for p in face:
                q = p - origin
                s = q.dot(axis) / w
                t = q.dot(rise) / d
                # Continuous oblique projection over the crown and outer wall.
                # End planes use a separate transverse projection.
                if abs(normal.dot(axis)) > 0.78 and station != 11:
                    s = t * 0.74
                u = 0.5 + 0.344 * s + 0.033 * t
                v = 0.252 + 0.438 * p.z / height + 0.145 * t
                uv.append(((station % 4 + u) / 4, (station // 4 + v) / 3))
            # Keep a consistent mineral size where an oblique surface runs
            # almost parallel to the projection or wraps around an end.
            uu, vv, ww = map(V, uv)
            projected = abs(
                (vv.x - uu.x) * (ww.y - uu.y) - (ww.x - uu.x) * (vv.y - uu.y)
            )
            actual = (face[1] - face[0]).cross(face[2] - face[0]).length
            if (projected < actual * 0.136 or abs(normal.dot(axis)) > 0.78) and not (
                station == 11 and normal.dot(rise) < -0.3
            ):
                right = (Z if abs(normal.z) < 0.84 else rise).cross(normal).normalized()
                up = normal.cross(right)
                uv = [
                    (
                        (station % 4 + 0.5 + (p - origin).dot(right) * 1.33) / 4,
                        (
                            station // 4
                            + 0.47
                            + (p - origin - Z * height * 0.52).dot(up) * 1.362
                        )
                        / 3,
                    )
                    for p in face
                ]
            poly(face, "Granite", uv)

        levels = list(zip(*shape))
        for a, b in itertools.pairwise(levels):
            join(a, b, lay)
        crown = (
            center
            + along * half * (0.14 if i == 4 else -0.089)
            + Z * h * (1.14 if i == 4 else 1.033)
        )
        for j, p in enumerate(levels[-1]):
            lay([levels[-1][j - 1], p, crown])
        if i in (2, 6, 11):
            # Wind deposit cut to the actual upward-facing fracture plane.
            def footprint(
                u, v, c=center, a=along, b=inward, w=half, d=depth[i], triangles=rock
            ):
                at = c + a * (u * w) + b * (v * d)
                hits = [intersect_ray_tri(*tri, -Z, at + Z) for tri in triangles]
                return max(
                    (q for q in hits if q is not None), key=lambda q: q.z, default=at
                )

            rng = Random(i + 20)
            n = (6, 9, 11)[tier]
            bottom = []
            top = []
            for j in range(n):
                a = tau * j / n
                u = -0.26 + cos(a) * rng.uniform(0.32, 0.52)
                v = -0.503 + sin(a) * rng.uniform(0.258, 0.399)
                bottom.append(footprint(u, v) - Z * 0.002)
                top.append(
                    footprint(u * 0.83 - 0.036, v * 0.68 - 0.15)
                    + Z * rng.uniform(0.011, 0.021)
                )
            join(bottom, top, drift)
            cap = footprint(-0.267, -0.531) + Z * 0.03
            for j, p in enumerate(top):
                drift([top[j - 1], p, cap])
    # Several residual pockets collect in low outward clefts. Leave
    # long runs of the rim completely bare.
    for i, a in enumerate([-2.276, -0.548, 0.45, 1.053, 2.681, -2.94][: 4 + tier]):
        rng = Random(4700 + i)
        n = (5, 6, 8)[tier]
        p = xy(a) * 0.929
        pts = []
        for j in range(n):
            b = tau * j / n
            pts.append(
                p
                + xy(a) * (0.076 * cos(b))
                + xy(a + tau / 4) * (0.126 * sin(b)) * rng.uniform(0.76, 1.09)
            )
        cap = p - xy(a) * 0.017 + Z * rng.uniform(0.048, 0.081)
        if tier:
            crest = [q.lerp(cap, rng.uniform(0.37, 0.68)) + Z * 0.017 for q in pts]
            join(pts, crest, drift)
            pts = crest
        for j, q in enumerate(pts):
            drift([pts[j - 1], q, cap])


def drift(points):
    poly(points, "Crust", smooth=True)


def bed():
    n = (22, 27, 36)[tier]
    rng = Random(401)
    rim = [
        xy(tau * j / n) * rng.uniform(0.781, 0.818) + Z * rng.uniform(0.001, 0.015)
        for j in range(n)
    ]
    hearth = [
        xy(tau * j / n) * rng.uniform(0.228, 0.364) + Z * rng.uniform(0.079, 0.107)
        for j in range(n)
    ]

    def ash(points):
        poly(
            points,
            "Ash",
            [(0.5 + p.x * 0.59, 0.5 + p.y * 0.59) for p in points],
            smooth=True,
        )

    join(rim, hearth, ash)
    for j, q in enumerate(hearth):
        ash([hearth[j - 1], q, Z * 0.236])
    # Scattered charcoal chunks partly buried in the powdery ash bed.
    for i in range(11):
        r = Random(5111 + i)
        a = tau * i / 11 + 0.197 + r.uniform(-0.073, 0.073)
        d = 0.541 if i % 2 else 0.414
        p = xy(a) * d
        w = r.uniform(0.087, 0.136)
        h = r.uniform(0.118, 0.204)
        # Four low blackened cobbles carry the splayed feet of the
        # split wood. Keep the exposed sawn ends just beyond contact.
        contact = {
            1: (0.246, 0.335, 0.103),
            5: (-0.387, 0.142, 0.102),
            7: (-0.223, -0.397, 0.136),
            10: (0.399, -0.193, 0.114),
        }
        if i in contact:
            px, py, h = contact[i]
            p = V((px, py, 0))
            w = 0.106
        n = (5, 6, 8)[tier]
        ring = [
            xy(a + j * tau / n + r.uniform(-0.13, 0.13)) * w * r.uniform(0.81, 1.1)
            for j in range(n)
        ]
        low = [p + q + Z * 0.035 for q in ring]
        high = [
            p + q * r.uniform(0.57, 0.84) + Z * r.uniform(0.64, 0.95) * h for q in ring
        ]

        def black(face):
            poly(face, "Soot")

        if tier:
            mid = [p + q * 1.04 + Z * r.uniform(0.42, 0.553) * h for q in ring]
            join(low, mid, black)
            low = mid
        join(low, high, black)
        for j, q in enumerate(high):
            black([high[j - 1], q, p + Z * h])


def fuel():
    logs = [
        ((-0.456, 0.167, 0.125), (0.028, -0.039, 0.231), 0.063),
        ((0.472, -0.226, 0.129), (-0.064, 0.033, 0.325), 0.069),
        ((0.295, 0.398, 0.119), (-0.066, 0.011, 0.377), 0.061),
        ((-0.259, -0.466, 0.151), (0.044, 0.023, 0.432), 0.072),
    ]
    for i, (a, b, radius) in enumerate(logs):
        p, q = V(a), V(b)
        d = (q - p).normalized()
        b = d.cross(Z).normalized()
        a = b.cross(d)
        n = (6, 8, 10)[tier]
        rng = Random(8821 + i)
        rings = []
        for j, t in enumerate(
            [(0, 0.54, 1), (0, 0.246, 0.58, 1), (0, 0.132, 0.423, 0.765, 1)][tier]
        ):
            ring = []
            for k in range(n):
                angle = tau * k / n - 0.14
                # Axe-split flat, intact bark on the underside and a
                # broken inner end eaten away by heat.
                v = a * min(0.642, cos(angle)) + b * sin(angle)
                thick = radius * (1 - 0.164 * t**3) * rng.uniform(0.938, 1.062)
                cut = (
                    rng.uniform(-0.026, 0.026) if t == 1 else rng.uniform(-0.005, 0.005)
                )
                ring.append(p.lerp(q, t) + v * thick + d * cut)
            if rings:
                prev, s = rings[-1]
                for k in range(n):
                    l = (k + 1) % n
                    u = (k / n + i * 0.024) % 1
                    uv = [
                        (u, s * 0.977 + 0.01),
                        (u + 1 / n, s * 0.977 + 0.01),
                        (u + 1 / n, t * 0.977 + 0.01),
                        (u, t * 0.977 + 0.01),
                    ]
                    poly([prev[k], prev[l], ring[l], ring[k]], "Pine", uv)
            rings.append((ring, t))
        end = rings[0][0][::-1]
        poly(
            end,
            "Heartwood",
            [
                (
                    0.5 + (v - p).dot(a) * 0.45 / radius,
                    0.5 + (v - p).dot(b) * 0.45 / radius,
                )
                for v in end
            ],
        )
        poly(rings[-1][0], "Soot")


def fire():
    for i, face in enumerate(flame()):
        uv = [
            ((i % 10 + u) / 10, (i // 10 + v) / 9)
            for u, v in [(0.0625, 0.0625), (0.9375, 0.0625), (0.0625, 0.9375)]
        ]
        poly([p for p, _ in face], "Flame", uv, True)


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["016", "016-medium", "016-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [ring, bed, fuel, fire]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    # Only the outer stones and their weather deposits may be fitted
    # to the horizontal capture envelope. Preserve all flame coordinates.
    points = [list(p) for p in verts]
    for k in (0, 1):
        for s in (-1, 1):
            factor = 0.96509 / max(s * p[k] for p in points)
            for p in points:
                if s * p[k] > 0 and p[0] ** 2 + p[1] ** 2 > 0.627**2:
                    p[k] *= factor
    response = op_create_mesh(
        {
            "name": "Alpine | Hearth 016",
            "vertices": points,
            "faces": faces,
            "uvs": {"Fracture planes": uvs},
            "materials": [material(n) for n in names],
            "materialIndices": mats,
            "smooth": False,
        }
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh({"object": ob.name, "triangulate": "ngons"})
    me.update()
    me.calc_loop_triangles()
    assert (
        len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    )
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality({"object": ob.name, "gameReady": {"triangleBudget": cap}})
    print(
        "MIF CHECK",
        result["gameReady"]["verdict"],
        [q["check"] for q in result["gameReady"]["reasons"]],
        flush=True,
    )
    assert result["gameReady"]["pass"], result["gameReady"]["reasons"]
    (TMP / (key + "-quality.json")).write_text(
        json.dumps(result, indent=1, default=str)
    )
    print("READBACK", ob.name, count, result.get("concerns"), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (key + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_yup=True,
        export_animations=False,
    )


for key in sys.argv[sys.argv.index("--") + 1 :]:
    build(key)
