"""Build the three packed 023 mast tiers via MifBlender. Run paint023.py first."""

from math import cos, sin, tau
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/mast_mif_023")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["023"]


def material(name):
    m = bpy.data.materials.new("Weather Station | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {"Metal": 0.48, "Paint": 0.56}.get(name, 0.76)
    bs.inputs["Metallic"].default_value = 0.46 if name == "Metal" else 0.055
    bs.inputs["Specular IOR Level"].default_value = 0.23
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-425, 227)
    tex.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    tex.image.pack()
    tree.links.new(tex.outputs[0], bs.inputs["Base Color"])
    return m.name


def idx(p):
    key = tuple(round(x, 6) for x in p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m, uv, smooth=False):
    faces.append([idx(p) for p in points])
    uvs.append(uv)
    mats.append(names.setdefault(m, len(names)))
    shading.append(smooth)


X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
IRON, ZINC, TIE, WIRE, BRACE, ANCHOR, CUP, BLACK, SKY, BACK, CAB, ORANGE, STAKE, FIR, SNOW, IVORY = range(
    16
)


def panel(q, slot, uv=None, smooth=False):
    if uv is None:
        uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    coords = [
        ((slot % 4 + 0.012 + 0.976 * u) / 4, ((slot % 8) // 4 + 0.006 + 0.988 * v) / 2) for u, v in uv
    ]
    poly(q, "Paint" if slot >= 8 else "Metal", coords, smooth)


def swept(a, b, ns, profile, material, phase=0, u=None, scale=(1, 1), caps=(None, None), soft=True):
    axis = (b - a).normalized()
    if u is None:
        u = X if abs(axis.x) < 0.88 else Y
    v = axis.cross(u).normalized()
    u = v.cross(axis).normalized()
    cs = [(cos(tau * i / ns + phase), sin(tau * i / ns + phase)) for i in range(ns)]
    radial = [scale[0] * x * u + scale[1] * y * v for x, y in cs]
    rings = [[a.lerp(b, t) + r * w for w in radial] for t, r in profile]
    for k, (first, second) in enumerate(zip(rings, rings[1:])):
        m = material[k] if isinstance(material, list) else material
        for i in range(ns):
            j = (i + 1) % ns
            slot = m[i] if isinstance(m, tuple) else m
            if slot == FIR:
                uv = [(0, 0), (0, 1), (1, 1), (1, 0)]
            elif slot in (IVORY, STAKE):
                u0, u1 = i / ns, (i + 1) / ns
                if slot == STAKE:
                    # One turn around the post. Match horizontal and vertical
                    # texels per metre so mip filtering preserves both bands.
                    span = tau * profile[k][1] * 256 / ((b - a).length * 224)
                    u0, u1 = (0.5 + (value - 0.5) * span for value in (u0, u1))
                v0, v1 = profile[k][0], profile[k + 1][0]
                uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            else:
                uv = None
            panel([first[i], first[j], second[j], second[i]], slot, uv, soft)
    for k, tip in enumerate((rings[0], rings[-1])):
        m = material[-1 if k else 0] if isinstance(material, list) else material
        slot = caps[k] if caps[k] is not None else m[0] if isinstance(m, tuple) else m
        uv = [(0.5 + 0.48 * x, 0.5 + 0.48 * y) for x, y in cs]
        if slot == STAKE:
            # The cut end lies entirely inside the upper green paint.
            uv = [(0.5 + 0.036 * x, 0.925 + 0.032 * y) for x, y in cs]
        panel(tip if k else tip[::-1], slot, uv if k else uv[::-1])


def tube(a, b, r, m, n=3, soft=True):
    swept(a, b, n, [(0, r), (1, r)], m, 0.413, soft=soft)


def box(x, y, z, w, d, h, m, cap=None, bev=0):
    p = [(0, 1), (1, 1)] if not bev else [(0, 1 - bev), (0.13, 1), (0.91, 1), (1, 1 - bev)]
    swept(
        V((x, y, z - h / 2)),
        V((x, y, z + h / 2)),
        4,
        p,
        m,
        -tau * 3 / 8,
        X,
        (w * 0.70710678, d * 0.70710678),
        (None, cap),
        False,
    )


def choose(lo, mid, hi):
    return (lo, mid, hi)[tier]


def unit(i):
    t = i * tau / 3
    return V((sin(t), -cos(t), 0))


def leg(i, z):
    return unit(i) * (0.27 - z * 0.024) + z * Z


def lattice():
    for i in range(3):
        a, b = leg(i, 0.154), leg(i, 4.181)
        tube(a, b, 0.037, IRON, choose(5, 6, 8))
        p = leg(i, 0.287)
        box(p.x, p.y, p.z, 0.134, 0.134, 0.09, IRON)
        if tier:
            box(p.x, p.y, 0.248, 0.186, 0.179, 0.042, ZINC)
        for j in range(6):
            z = 0.40 + j * 0.62
            tube(leg(i, z), leg(i + 1, z), 0.027, TIE, choose(3, 3, 4), False)
            if j < 5:
                # The original triangular lattice alternates direction at the horizontal rails.
                first, second = (i, i + 1) if j % 2 == 0 else (i + 1, i)
                tube(leg(first, z), leg(second, z + 0.62), 0.0195, BRACE, 3, False)


def eye(c, across, d):
    # Turn the rear eyes partway toward the track, keeping the pins normal to the stay.
    if across.x > 0:
        across = across.lerp(X, 0.48)
        across = (across - d * across.dot(d)).normalized()
    side = across.cross(d)
    ns = 5 if tier else 4
    loops = []
    for i in range(ns):
        t = i * tau / ns
        outward = cos(t) * across + sin(t) * d
        loops.append(
            [
                c + 0.058 * outward + 0.019 * (cos(j * tau / 3) * outward + sin(j * tau / 3) * side)
                for j in range(3)
            ]
        )
    for i in range(ns):
        for j in range(3):
            a, b = loops[i], loops[(i + 1) % ns]
            k = (j + 1) % 3
            panel([a[j], b[j], b[k], a[k]], CUP, smooth=True)


def rigging():
    for i in range(3):
        p = unit(i) * 0.99
        b = leg(i, 3.7)
        box(p.x, p.y, 0.104, 0.225, 0.225, 0.208, ANCHOR, SNOW)
        a = p + 0.187 * Z
        # Crimped eye, white sleeve, then zinc tensioner on the uninterrupted cable.
        d = (b - a).normalized()
        eye(a + d * 0.084, unit(i).cross(Z), d)
        tube(a + 0.125 * d, b, 0.0158, WIRE, choose(3, 3, 5))
        tube(b - Z * 0.049, b + Z * 0.043, 0.055, ZINC, choose(3, 5, 6))
        # Leave the eye open below the sleeve. The coarsest tier saves
        # the triangles for the loop by reducing the metal collar profiles.
        if tier:
            rings = [(0, 0.024), (0.036, 0.032), (0.074, 0.035), (0.31, 0.035),
                     (0.36, 0.022), (0.922, 0.033), (1, 0.018)]
            slots = [IRON, IRON, IVORY, ZINC, BLACK, IRON]
        else:
            rings = [(0, 0.032), (0.31, 0.035), (0.922, 0.033), (1, 0.018)]
            slots = [IVORY, ZINC, IRON]
        swept(a + d * 0.125, a + d * 0.535, choose(3, 3, 5), rings, slots, phase=0.15, soft=False)
        if tier:
            box(p.x, p.y, 0.209, 0.215, 0.216, 0.037, SNOW)
            # Open guide rails flank the dark central clevis.
            for sign in (-1, 1):
                offset = unit(i).cross(Z) * sign * 0.021
                tube(a + d * 0.243 + offset, a + d * 0.504 + offset, 0.013, ZINC, 3)
        if tier == 2:
            c = b + unit(i) * 0.04
            tube(c - Z * 0.029, c + Z * 0.029, 0.044, IRON, 5)


def instruments():
    box(-0.125, -0.2, 1.15, 0.35, 0.20, 0.5, (CAB, ZINC, ZINC, ZINC))
    for z in (1.182, 1.254, 1.326):
        a, b = V((-0.267, -0.313, z)), V((0.018, -0.313, z))
        swept(a, b, 3, [(0, 0.028), (1, 0.028)], (ZINC, IRON, BLACK), phase=0.234, u=Y, soft=False)
    if tier:
        box(-0.125, -0.2, 1.406, 0.377, 0.222, 0.027, ZINC)
        for z in (1.01, 1.278):
            box(-0.301, -0.286, z, 0.028, 0.057, 0.061, IRON)
    box(0.44, -0.29, 1.8, 0.44, 0.06, 0.6, (SKY, BACK, BACK, BACK))
    for z in (1.695, 1.906):
        tube(leg(0, z), V((0.46, -0.25, z)), 0.031, ZINC, choose(3, 4, 4), False)
    if tier == 2:
        for x in (0.257, 0.622):
            for z in (1.542, 2.058):
                tube(V((x, -0.311, z)), V((x, -0.329, z)), 0.017, ZINC, 5)
        box(-0.123, -0.199, 0.897, 0.343, 0.203, 0.036, IRON)


def head():
    tube(Z * 4.123, Z * 4.842, 0.039, IRON, choose(5, 6, 8))
    # Three distinct rain sheds with undercut gaps and a tapered crown.
    for k in range(3):
        z = 4.127 + 0.121 * k
        r = 0.283 - 0.004 * k
        p = [(0, r * 0.986), (0.55, r), (1, r * 0.795)]
        if tier:
            p = [(0, r * 0.908), (0.15, r), (0.57, r), (1, r * 0.77)]
        swept(Z * z, Z * (z + 0.086), choose(8, 9, 12), p, IVORY, caps=(IRON, IVORY))
    hub = Z * 4.815
    if tier:
        tube(Z * 4.763, Z * 4.874, 0.063, IRON, choose(5, 6, 8))
        tube(Z * 4.539, Z * 4.622, 0.058, ZINC, choose(4, 5, 6))
    for i in range(3):
        angle = 0.321 + tau * i / 3
        u = X * cos(angle) + Y * sin(angle)
        v = Z.cross(u)
        center = hub + u * 0.307
        tube(hub, center, 0.0162, IRON, choose(3, 4, 4))
        curve = [(0, 0.031), (0.39, 0.068), (0.94, 0.081)]
        if tier:
            curve = [(0, 0.023), (0.22, 0.058), (0.56, 0.079), (1, 0.083)]
        swept(center - v * 0.078, center + v * 0.050, choose(6, 6, 8), curve, CUP, caps=(CUP, BLACK))
    u = (X - 0.44 * Y).normalized()
    v = Z.cross(u)
    pin = Z * 4.596
    tube(pin - u * 0.048, pin + u * 0.399, 0.0185, IRON, choose(3, 4, 4))
    q = [
        pin + u * t + Z * z for t, z in ((0.211, -0.04), (0.427, -0.101), (0.427, 0.106), (0.211, 0.035))
    ]
    f = [p - v * 0.012 for p in q]
    back = [p + v * 0.012 for p in q]
    panel(f, ORANGE)
    panel(back[::-1], ORANGE)
    for k in range(4):
        j = (k + 1) % 4
        panel([f[k], back[k], back[j], f[j]], ORANGE)


def footing():
    box(0, 0, 0.111, 0.846, 0.845, 0.222, FIR, SNOW)
    box(0, 0, 0.226, 0.834, 0.826, 0.054, SNOW, bev=0.065 if tier else 0)
    x, y = -0.68, -0.55
    tube(V((x, y, 0.027)), V((x, y, 1.30)), 0.042, STAKE, choose(5, 6, 8))
    rng = Random(1827)
    n = choose(7, 9, 12)

    def ring(f, z):
        out = []
        for i in range(n):
            t = tau * i / n
            r = f * rng.uniform(0.87, 1.08)
            p = V(
                (
                    x + 0.636 * r * cos(t),
                    y + 0.58 * r * sin(t),
                    z + rng.uniform(-0.022, 0.025) if z else 0,
                )
            )
            if z:
                # The wind has scoured the bank on its west shoulder. Keep
                # the toe in place and reveal the rear anchor past the stake.
                if p.x < x:
                    p.x = x + (p.x - x) * 0.53
                    p.z *= 1 - min(0.58, (x - p.x) * 3.8)
            else:
                p.x = max(-1.31108, p.x)
                p.y = max(-1.12124, p.y)
            out.append(p)
        return out

    base = ring(1, 0)
    min(base, key=lambda p: p.x).x = -1.31108
    min(base, key=lambda p: p.y).y = -1.12124
    top = ring(0.536, 0.172)
    layers = [base, top]
    if tier:
        layers.insert(1, ring(0.831, 0.085))
    peak = V((x + 0.037, y + 0.027, 0.223))

    def crust(q):
        panel(q, SNOW, [(0.5 + (p.x - x) * 0.67, 0.5 + (p.y - y) * 0.69) for p in q], True)

    crust(base[::-1])
    for i in range(n):
        j = (i + 1) % n
        for a, b in zip(layers, layers[1:]):
            crust([a[i], a[j], b[j], b[i]])
        crust([top[i], top[j], peak])


def mast():
    for fn in (lattice, rigging, instruments, head, footing):
        fn()


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["023", "023-medium", "023-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    mast()
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    lo = V(map(min, zip(*verts)))
    hi = V(map(max, zip(*verts)))
    points = [
        [
            float(SPEC["lo"][k] + (p[k] - lo[k]) * (SPEC["hi"][k] - SPEC["lo"][k]) / (hi[k] - lo[k]))
            for k in range(3)
        ]
        for p in verts
    ]
    response = op_create_mesh(
        dict(
            name="Alpine | Weather Station mast",
            vertices=points,
            faces=faces,
            uvs={"Weather Station": uvs},
            materials=[material(n) for n in names],
            materialIndices=mats,
            smooth=False,
        )
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh(dict(object=ob.name, triangulate="ngons"))
    me.update()
    me.calc_loop_triangles()
    assert len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality(dict(object=ob.name, gameReady=True))
    (TMP / (key + "-quality.json")).write_text(json.dumps(result, indent=1, default=str))
    for check in (
        "degenerateFaces",
        "looseVerts",
        "looseEdges",
        "boundaryEdges",
        "nonManifoldEdges",
        "doubledFaces",
        "windingFlippedEdges",
        "insideOutParts",
        "zeroLengthEdges",
    ):
        assert not result["checks"][check]["count"], check
    assert not result["checks"]["tangents"]["nearZeroVertexInstances"]
    assert not result["checks"]["uv"]["nearZeroUvAreaFaces"]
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
