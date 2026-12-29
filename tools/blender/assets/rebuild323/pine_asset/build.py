"""Winter pine. Explicit mature limbs, separated whorls and pendant spruce sprays."""

import json
import os
import random
import sys
from collections import Counter
from itertools import pairwise
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

ROOT = Path.home() / "ssd/ironflare/rebuild323"
OUT = ROOT / "asset"
TMP = Path(os.environ["TMPDIR"]) / "if-pine027-asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["027"]
Z = V((0, 0, 1))
X = V((1, 0, 0))
# Stem leans toward the right in front elevation. Preserve its planted pivot.
bole = [
    (0, 0, 0, 0.247),
    (-0.012, 0.005, 0.17, 0.215),
    (-0.016, -0.011, 0.54, 0.178),
    (-0.032, -0.010, 1.13, 0.155),
    (-0.032, 0.01, 1.86, 0.151),
    (-0.062, 0.027, 2.48, 0.142),
    (-0.049, 0.035, 3.23, 0.133),
    (-0.028, 0.008, 4.28, 0.121),
    (-0.014, -0.042, 5.09, 0.111),
    (0.027, -0.034, 5.84, 0.092),
    (0.071, -0.015, 6.54, 0.078),
    (0.11, 0.013, 7.28, 0.062),
    (0.162, 0.051, 7.98, 0.043),
    (0.181, 0.065, 8.47, 0.031),
    (0.226, 0.056, 8.82, 0.023),
    (0.222, 0.047, 9.096, 0.011),
]
# Collar height, reach of main twig (x,y,z), snow load. Side forks carry
# the spread beyond these endpoints. Vary both bay height and azimuth.
arms = [
    (1.31, -0.25, -2.19, 0.616, 1),
    (1.61, -2.34, -0.13, 0.697, 2),
    (1.39, 1.03, 1.94, 0.59, 1),
    (1.49, 1.63, -1.17, 0.63, 0),
    (1.66, -1.57, 1.44, 0.99, 0),
    (2.09, 2.56, 0.24, 1.34, 2),
    (2.41, -2.42, 0.86, 1.12, 2),
    (2.25, 0.55, -2.69, 1.63, 2),
    (2.33, -0.30, 3.02, 1.43, 2),
    (2.43, -1.33, -1.42, 1.68, 1),
    (2.62, 1.43, 1.83, 1.99, 0),
    (3.09, 2.075, -1.62, 2.51, 1),
    (3.22, -1.93, 0.99, 2.35, 0),
    (3.31, -0.66, -2.21, 2.44, 2),
    (3.38, -2.009, -0.63, 2.61, 2),
    (3.54, 1.14, 2.13, 2.70, 2),
    (3.93, 1.83, 0.20, 3.25, 1),
    (4.10, 0.62, -2.08, 3.61, 2),
    (4.14, -1.36, 1.92, 3.46, 1),
    (4.38, -1.96, -0.14, 3.94, 2),
    (4.42, 0.37, 1.98, 3.95, 0),
    (4.79, 1.26, -1.12, 4.42, 0),
    (4.97, -0.60, -1.39, 4.50, 2),
    (5.13, 1.51, 1.09, 4.61, 1),
    (5.23, -1.61, 0.64, 4.61, 2),
    (5.33, 0.39, 1.73, 4.87, 2),
    (5.77, -1.24, -0.58, 5.32, 1),
    (5.85, 0.13, -1.36, 5.42, 2),
    (5.93, 1.52, 0.01, 5.31, 2),
    (6.05, -0.76, 1.25, 5.76, 1),
    (6.23, 0.75, 1.23, 5.90, 1),
    (6.49, 0.95, -0.65, 6.14, 2),
    (6.58, -1.19, 0.14, 6.40, 2),
    (6.61, -0.38, -1.08, 6.27, 0),
    (6.83, 0.59, 0.93, 6.58, 1),
    (7.02, -0.59, 0.78, 6.94, 1),
    (7.12, 0.36, -0.81, 6.96, 2),
    (7.19, -0.89, -0.16, 7.05, 1),
    (7.32, 1.02, 0.22, 7.07, 1),
    (7.56, -0.62, 0.41, 7.46, 0),
    (7.68, 0.21, -0.73, 7.62, 0),
    (7.87, 0.83, -0.04, 7.82, 0),
    (7.92, -0.32, -0.15, 8.07, 0),
    (8.11, 0.28, 0.47, 8.19, 0),
    (8.31, -0.22, 0.16, 8.50, 0),
    (8.47, 0.48, -0.19, 8.57, 0),
    (8.60, 0.02, -0.17, 8.75, 0),
    (8.65, 0.43, 0.16, 8.80, 0),
    (8.75, -0.06, 0.03, 8.99, 0),
    (1.24, 1.83, 0.68, 0.58, 2),
    (1.95, -1.09, -1.80, 0.95, 2),
    (7.76, -0.43, -0.37, 7.81, 0),
    (8.16, 0.73, 0.17, 8.23, 0),
]


def collar(z):
    for a, b in pairwise(bole):
        if a[2] <= z <= b[2]:
            f = (z - a[2]) / (b[2] - a[2])
            return V(a[:3]).lerp(V(b[:3]), f), a[3] + f * (b[3] - a[3])
    raise ValueError(z)


def face(label, idx, uv):
    faces.append(idx)
    uvs.extend((x / 2048, 1 - y / 2048) for x, y in uv)
    counts[label] += len(idx) - 2


def tube(path, radii, n, main=False):
    axis = X if main else Z
    for j, (p, r) in enumerate(zip(path, radii)):
        d = (path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]).normalized()
        side = d.cross(axis).normalized()
        axis = side.cross(d).normalized()
        first = len(verts)
        for k in range(n):
            a = k * tau / n
            scale = 1
            if main:
                scale += 0.046 * sin(3 * a + p.z * 1.7) + 0.027 * cos(6 * a - 3 * p.z)
                scale += max(0, 1 - p.z / 0.51) * (0.16 * cos(5 * a + 0.03) + 0.06 * sin(2 * a + 0.026))
            v = p + (axis * cos(a) + side * sin(a)) * r * scale
            if main and j == 0:
                v.z = 0
            verts.append(v)
        if j == 0:
            continue
        if main:
            y0 = 2025 - path[j - 1].z * 217
            y1 = 2025 - p.z * 217
        else:
            y0 = 1515 - 1184 * (j - 1) / (len(path) - 1)
            y1 = 1515 - 1184 * j / (len(path) - 1)
        for k in range(n):
            a = first + k
            b = first + (k + 1) % n
            x = 6 if main else 401
            width = 386 if main else 104
            lft = x + width * k / n
            rgt = x + width * (k + 1) / n
            face(
                "stem" if main else "timber",
                (a - n, b - n, b, a),
                ((lft, y0), (rgt, y0), (rgt, y1), (lft, y1)),
            )
    if main:
        face(
            "stem",
            tuple(first + j for j in range(n)),
            [(148 + 52 * cos(j * tau / n), 108 - 52 * sin(j * tau / n)) for j in range(n)],
        )


def along(path, t):
    s = t * (len(path) - 1)
    j = min(int(s), len(path) - 2)
    return path[j].lerp(path[j + 1], s - j)


def spray(start, vector, width, roll, slot, cuts, bend):
    # Each spray is the end fork of an individual twig. Tapered masks keep
    # the narrow stalk attached and avoid blanket cards across a whole limb.
    d = vector.normalized()
    lateral = Z.cross(d).normalized()
    n = d.cross(lateral)
    left = lateral * cos(roll) + n * sin(roll)
    up = d.cross(left)
    attachments.append((len(verts), start.copy()))
    x = 768 + 512 * (slot % 3)
    y = 512 * (slot // 3)
    prev = None
    for j in range(cuts + 1):
        t = j / cuts
        s = 1 if cuts == 1 else 0.49 if j == 0 else 0.77 if j == cuts else 1
        mid = start + vector * t + up * (sin(pi * t) * bend * vector.length)
        axis = (left * cos(t * 0.19) + up * sin(t * 0.19)) * width * 0.5 * s
        k = len(verts)
        verts.extend((mid - axis, mid + axis))
        row = [(x - 251 * s, y + 505 - 500 * t), (x + 251 * s, y + 505 - 500 * t)]
        if prev is not None:
            face("sprays", (k - 2, k - 1, k + 1, k), (prev[0], prev[1], row[1], row[0]))
        prev = row


def arm(i, params):
    rng = random.Random(70219 + i * 301)
    u = rng.uniform
    z, x, y, h, load = params
    root, r = collar(z)
    vector = V((x, y, h)) - root
    L = vector.length
    forward = V((vector.x, vector.y, 0)).normalized()
    side = Z.cross(forward)
    youth = min(1, max(0, (z - 6.2) / 2.35))
    sag = u(0.083, 0.155) * (1 - 0.83 * youth)
    bow = u(-0.085, 0.085)
    profile = []
    for j in range(7):
        t = j / 6
        hump = 4 * t * (1 - t)
        profile.append(
            root
            + t * vector
            + L * hump * (Z * (sag + 0.022 * sin(t * 6 + i)) + side * (bow + 0.014 * sin(t * 11)))
        )
    if L > 1.08:
        ids = [0, 2, 4, 6] if not tier else [0, 1, 2, 4, 5, 6] if tier == 1 else list(range(7))
    else:
        ids = ([0, 6] if L < 0.56 else [0, 3, 6]) if not tier else [0, 3, 6] if L < 0.81 else [0, 2, 4, 6]
    path = [profile[j] for j in ids]
    base = min(0.55 * r, 0.022 + 0.018 * L)
    tube(path, [base * (1 - j / 6) ** 1.26 + 0.005 for j in ids], 3 + int(i < 7) + int(tier == 2 and i < 22))
    # Spray origins are sampled directly on the modeled wood.
    count = max(3, round(3.7 + L * 5.3 - youth * 2))
    for j in range(count):
        side_sign = (-1) ** (i + j)
        t = (0.119 if z > 6.36 else 0.151) + (0.79 * (j + u(-0.22, 0.22)) / count)
        p = along(path, t)
        droop = j % 3 == 1 or j % 7 == 3
        spread = u(0.41, 1.09) * (0.68 if j % 4 == 0 else 1)
        lift = u(-1.5, -0.81) if droop else u(-0.76, -0.26)
        lift += youth * (0.934 if z > 7.9 else 0.73)
        size = min(1.071, 0.202 + L * 0.37) * u(0.77, 1.18) * (1.08 - 0.37 * t) * (1 + 0.10 * youth)
        # More depth within each fork. Extend the undergrowth without
        # stretching the long lateral whips beyond the crown envelope.
        if 6.26 < z < 8.39:
            size *= 1.038 if z > 7.33 else 1.111
        elif z < 3.91:
            size *= 1.108 if droop else 1.042
        direction = (forward * u(0.49, 0.99) + side * (side_sign * spread) + Z * lift).normalized()
        w = size * u(0.662, 1.014) * (1 + 0.219 * youth)
        if z < 3.91:
            w *= 1.063
        if droop and z < 1.68:
            size = min(size, (p.z - 0.168) / max(0.1, -direction.z))
        roll = side_sign * u(-0.16, 0.96) if droop else -side_sign * u(0.08, 0.53)
        group = 0 if youth > 0.80 else (rng.choice([0, 1, 1]) if droop else 1)
        if not droop and load and 0.19 < t < 0.86 and rng.random() < 0.84:
            group = load + 1 if L > 1.92 else 3
        slot = group * 3 + rng.randrange(3)
        cuts = (
            1
            + int(not droop and ((j % 4 == 0 and L > 1.13) or group > 1))
            + int(tier > 0 and j % 3 != 0 and (L > 0.97 or j % 2))
            + int(tier > 1 and j % 2 == 1)
        )
        crown_lift = 0.071 if group >= 2 else 0
        spray(p, direction * size, w, roll, slot, cuts, u(0.032, 0.138) + crown_lift)
    # Terminal fork follows the drooping arc. Dense sprays at diverging
    # angles leave the woody lower half of a loaded branch visible.
    for j in range(2 if L > 0.82 else 1):
        t = 0.77 if j == 0 else 0.84
        p = along(path, t)
        reach = min(0.85, 0.33 * L + 0.16)
        v = (path[-1] - p).normalized()
        v = (v + side * (0.27 * (-1) ** j) + Z * (0.15 if not j else -0.20)).normalized()
        spray(
            p,
            v * reach,
            (0.914 if L > 0.75 else 1.01) * reach,
            (-0.61 if j else 0.43),
            rng.randrange(3) + (6 if load and j == 0 else 0),
            1 + tier + int(L > 1.15),
            0.063,
        )
    # Perspective along the branch reveals the pendant tips beneath the snow.
    # Root these short, steeply raked shoots in the heartwood of the elbow.
    if z < 4.2 or 6.2 < z < 7.78:
        for j in range(3 if z < 3.31 else 2):
            side_sign = (-1) ** (i + j)
            p = along(path, (0.37, 0.658, 0.772)[j] if z < 4.2 else (0.18, 0.54)[j])
            down = 0.89 + 0.22 * sin(i * 13 + j)
            d = (forward * 0.78 + side * side_sign * 0.45 - Z * down).normalized()
            length = min(1.04, 0.15 + L * 0.406) * (1.07 - 0.135 * j)
            length = min(length, (p.z - 0.091) / (-d.z + 0.134))
            spray(
                p,
                d * length,
                length * 0.694,
                side_sign * 1.046,
                3 + (i + j) % 3,
                1 + int(tier == 2 or (tier == 1 and j == 1)),
                0.097,
            )
    if load and L > 0.75:
        p = along(path, 0.213)
        v = along(path, 0.68) - p + side * (0.067 * sin(i)) + Z * 0.068
        spray(p, v, min(0.96, L * 0.574), 0.091 * cos(i), 9 + i % 3, 2 + tier, 0.132)
    if i in (0, 1, 3, 5, 6, 7, 11, 13, 14, 16, 19, 23, 24, 28, 32, 36, 37):
        # A raised, independently curved spray crests the distal branch.
        p = along(path, 0.588)
        v = along(path, 0.924) - p + Z * 0.04
        spray(p, v, min(0.66, L * 0.45), -0.184 * sin(i), 9 + (i + 1) % 3, 1 + tier, 0.128)
    # Multiple twig tips on the visible underside of a large drooping arm.
    if i < 25 and i % 3 != 1:
        t = 0.28 if i % 2 else 0.49
        p = along(path, t)
        q = p + L * (forward * 0.25 + side * ((-1) ** i * 0.168) - Z * 0.145)
        tube((p, q), (0.027, 0.006), 3)
        for j in range(4):
            v = (forward * 0.66 + side * ((-1) ** j * 0.52) + Z * u(-1, -0.51)).normalized() * L * 0.206
            spray(
                p.lerp(q, 0.39 + 0.19 * j),
                v,
                0.828 * v.length,
                u(-1.1, 0.96),
                rng.randrange(6),
                1 + tier,
                0.057,
            )


def material():
    m = bpy.data.materials.new("Picea | bark, whips and settled snow")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.82
    bs.inputs["Specular IOR Level"].default_value = 0.12
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-610, 310)
    tex.image = bpy.data.images.load(str(TMP / "Picea.png"))
    tex.image.pack()
    nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.location = (-280, -140)
    cut.inputs[1].default_value = 0.39
    nt.links.new(tex.outputs["Alpha"], cut.inputs[0])
    nt.links.new(cut.outputs[0], bs.inputs["Alpha"])
    return m


def save(key):
    tube([V(p[:3]) for p in bole], [p[3] for p in bole], (9, 12, 15)[tier], True)
    for i, params in enumerate(arms):
        arm(i, params)
    # A hanging fan may reach grade at its longest free ends. Ease those
    # ends up, leaving both the root flare and its planted pivot intact.
    for v in verts:
        if v.z < 0.14 and v.x**2 + v.y**2 > 0.32:
            v.z = 0.14 / (1 + (0.14 - v.z) / 0.14)
    assert min(v.z for v in verts) > -0.003
    count = sum(counts.values())
    print(key, "TRIS", count, dict(counts), flush=True)
    assert count <= SPEC["cap"] * (1 + tier * 0.5)
    a = V(map(min, zip(*verts)))
    b = V(map(max, zip(*verts)))
    lo, hi = map(V, (SPEC["lo"], SPEC["hi"]))
    print("RAW BOUNDS", a, b, flush=True)

    def fit(p):
        # Preserve stem pivot whilst fitting outlying tips to the game box.
        xy = [p[k] * ((hi[k] / b[k]) if p[k] > 0 else (lo[k] / a[k])) for k in (0, 1)]
        return (*xy, (p.z - a.z) / (b.z - a.z) * hi.z)

    me = bpy.data.meshes.new("Winter Picea")
    fitted = [V(fit(p)) for p in verts]
    # The two halves of the game envelope differ in width and depth. When
    # a broad pair of corners straddles an axis, their fitted midpoint can
    # move outside the thin supporting twig. Center the entire root edge
    # on its original attachment point, retaining both UVs and the roll.
    for k, origin in attachments:
        delta = V(fit(origin)) - (fitted[k] + fitted[k + 1]) * 0.5
        fitted[k] += delta
        fitted[k + 1] += delta
    me.from_pydata(fitted, [], faces)
    assert not me.validate(verbose=True)
    me.materials.append(material())
    uv = me.uv_layers.new(name="Bole and snow forks")
    uv.data.foreach_set("uv", [t for q in uvs for t in q])
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    me.calc_loop_triangles()
    assert len(me.loop_triangles) == count
    ob = bpy.data.objects.new("Alpine pine", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (key + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        use_selection=True,
        export_yup=True,
        export_animations=False,
    )


for key in sys.argv[sys.argv.index("--") + 1 :]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    verts = []
    attachments = []
    faces = []
    uvs = []
    counts = Counter()
    tier = ["027", "027-medium", "027-high"].index(key)
    save(key)
