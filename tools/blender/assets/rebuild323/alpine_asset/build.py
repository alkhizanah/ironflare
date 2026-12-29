"""Alpine exterior props. Blender Asset Studio source candidates, metres, +Z up.
Run paint.py with system Python before this background script. See run.sh.
The working brief and measured caps are under rebuild323/{brief.txt,spec.json}.
The four elevation views in references/001-aframe.png define the visible construction.
The porch depth, below-grade plinth and flue station follow the installed Alpine kit.
"""

import os, math, sys, json, random
from pathlib import Path
from mathutils import Vector as V
from math import sin, cos, tau, pi
import bpy

STAGE = Path("/home/siduck/ssd/ironflare/rebuild323")
DEST = STAGE / "asset"
TEX = Path(os.environ["TMPDIR"]) / "alpine_asset"
SPEC = json.loads((STAGE / "spec.json").read_text())
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def mat(name):
    if name in mats:
        return mats[name]
    tex = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = (
        0.26
        if tex in ("glass", "drape")
        else 0.52
        if tex in ("iron", "tin", "black", "slope1", "slope2")
        else 0.80
    )
    if name in ["tin", "black", "iron", "brass", "light"]:
        b.inputs["Metallic"].default_value = 0.35
    if name.startswith("slope") or name == "fold":
        b.inputs["Specular IOR Level"].default_value = 0.19
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-690, 280)
    im = bpy.data.images.load(str(TEX / (tex + ".jpg")), check_existing=True)
    if not im.packed_file:
        im.pack()
    t.image = im
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    mesh.materials.append(m)
    mats[name] = len(mats)
    return mats[name]


def face(p, m, normal=None, uv=None, ax=None, scale=2.5, smooth=False):
    pts = list(map(V, p))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if n.length < 0.1:
        raise ValueError((m, pts))
    if uv == None:
        u = V(ax) if ax != None else (Y if abs(n.x) > 0.7 else X)
        if abs(n.dot(u.normalized())) > 0.95:
            u = Y if abs(n.y) < 0.6 else Z
        u = (u - n * u.dot(n)).normalized()
        v = n.cross(u)
        if v.z < -0.5:
            v.negate()
        uv = [(a.dot(u) / scale, a.dot(v) / scale) for a in pts]
    if normal != None and n.dot(V(normal)) < 0:
        pts.reverse()
        uv = list(reversed(uv))
    inds = []
    for a in pts:
        key = tuple(a)
        if key not in lookup:
            lookup[key] = len(verts)
            verts.append(key)
        inds.append(lookup[key])
    faces.append(inds)
    attrs.append((mat(m), smooth))
    uvs.extend(uv)


def loft(rings, colors, caps=(None, None), axis=None, smooth=False, scale=2.5):
    rings = [list(map(V, r)) for r in rings]
    if isinstance(colors, str):
        colors = [colors] * (len(rings) - 1)
    for layer, (r, s) in enumerate(zip(rings, rings[1:])):
        for j in range(len(r)):
            k = (j + 1) % len(r)
            face((r[j], r[k], s[k], s[j]), colors[layer], ax=axis, scale=scale, smooth=smooth)
    for i, m in enumerate(caps):
        if m:
            face(rings[-1] if i else rings[0][::-1], m)


def beam(a, b, w, d, m, up=Z, skip="", scale=2.5):
    a, b = V(a), V(b)
    u = (b - a).normalized()
    if abs(u.dot(up)) > 0.99:
        up = Y
    v = up.cross(u).normalized() * w / 2
    t = u.cross(v).normalized() * d / 2
    r = [-v - t, v - t, v + t, -v + t]
    for j in range(4):
        if str(j) in skip:
            continue
        k = (j + 1) % 4
        face([a + r[j], a + r[k], b + r[k], b + r[j]], m, ax=u, scale=scale)
    if "a" not in skip:
        face([a + i for i in reversed(r)], m)
    if "b" not in skip:
        face([b + i for i in r], m)


def box(x, y, z, w, d, h, m, ax=None, skip="", scale=2.5):
    if ax == None:
        ax = [X, Y, Z][[w, d, h].index(max(w, d, h))]
    if ax == Z:
        beam((x, y, z - h / 2), (x, y, z + h / 2), w, d, m, Y, skip, scale)
    elif ax == Y:
        beam((x, y - d / 2, z), (x, y + d / 2, z), w, h, m, Z, skip, scale)
    else:
        beam((x - w / 2, y, z), (x + w / 2, y, z), d, h, m, Z, skip, scale)


def tube(a, b, r, m, n=8, end=None, caps=(True, True), smooth=True):
    a, b = V(a), V(b)
    u = (b - a).normalized()
    v = (Y if abs(u.z) > 0.94 else Z).cross(u).normalized()
    t = u.cross(v)
    ring = [v * cos(tau * i / n) + t * sin(tau * i / n) for i in range(n)]
    loft(
        [[a + r * k for k in ring], [b + (end if end != None else r) * k for k in ring]],
        m,
        [m if f == True else f for f in caps],
        u,
        smooth,
    )


def drift(x, y, z, w, d, h, n=9):
    r = [
        V((cos(i * tau / n) * w * 0.5, sin(i * tau / n) * d * 0.5, 0)) * rng.uniform(0.85, 1.06)
        for i in range(n)
    ]
    a = V((x, y, z))
    s = [a + v * 0.69 + Z * h * rng.uniform(0.61, 0.96) for v in r]
    loft([[a + v - Z * h * 0.06 for v in r], s], "snow", smooth=True)
    for i in range(n):
        face((s[i - 1], s[i], a + Z * h), "snow", smooth=True)


def panel(x, y, z, w, h, m, side=-1):
    face(
        [(x - w / 2, y, z), (x + w / 2, y, z), (x + w / 2, y, z + h), (x - w / 2, y, z + h)],
        m,
        side * Y,
        [(0, 0), (1, 0), (1, 1), (0, 1)],
    )


def window(x, y, z, w, h, side=-1, trim="oak"):
    panel(x, y + side * 0.03, z, w, h, "drape", side)
    for s in [-1, 1]:
        box(x + s * w / 2, y + side * 0.048, z + h / 2, 0.106, 0.15, h + 0.08, trim, skip="ab")
    box(x, y + side * 0.06, z + h, w + 0.23, 0.15, 0.13, trim, skip="0")
    box(x, y + side * 0.096, z, w + 0.3, 0.26, 0.13, trim, skip="0")
    box(x, y + side * 0.087, z + h / 2, 0.045, 0.049, h, "oak", skip="ab")
    box(x, y + side * 0.09, z + h * 0.56, w, 0.056, 0.05, "oak", skip="ab")
    drift(x, y + side * 0.15, z + 0.063, w + 0.15, 0.24, 0.095, n=7)


def door(x, y, z, w, h):
    box(x, y - 0.04, z + h / 2, w, 0.10, h, "door", Z, skip="ab", scale=1.77)
    for s in [-1, 1]:
        box(x + s * (w / 2 + 0.06), y - 0.095, z + h / 2, 0.145, 0.24, h, "oak", skip="ab")
    for f in [0.20, 0.72]:
        box(x, y - 0.114, z + h * f, w * 0.90, 0.063, 0.096, "black", skip="ab0")
        if tier:
            box(x - w * 0.33, y - 0.15, z + h * f, w * 0.29, 0.032, 0.066, "iron", skip="3")
    box(x, y - 0.1, z + h + 0.06, w + 0.45, 0.29, 0.16, "oak", skip="0")
    box(x + w * 0.34, y - 0.16, z + 0.99, 0.09, 0.065, 0.22, "black")
    box(x + w * 0.288, y - 0.21, z + 1.03, 0.18, 0.05, 0.045, "brass")


def rake(s, y, w, outer, inner, m):
    # End the fascia exactly on the centre plane. Both members share the mitre.
    rise = 6.28 / 2.51

    def point(t):
        return V((0, y, 6.4 - t * math.hypot(1, rise)))

    def foot(t):
        return V((s * point(t).z / rise, y, 0))

    u = (point(outer) - foot(outer)).normalized()
    for k in (-1, 1):
        v = Y * w * k * 0.5
        face([foot(outer) + v, point(outer) + v, point(inner) + v, foot(inner) + v], m, Y * k, ax=u)
    for t, k in ((outer, 1), (inner, -1)):
        v = Y * w * 0.5
        face([foot(t) + v, point(t) + v, point(t) - v, foot(t) - v], m, X * s * k, ax=u)


def aframe():
    # Surveyed porch, peak, sill line and flue stations in the Alpine kit.
    box(0, 0.913, -0.326, 4.48, 7.438, 1.348, "slate", X, scale=1.68, skip="0")
    box(0, -3.894, -0.33, 4.94, 2.212, 1.34, "slate", X, scale=1.68, skip="0")
    box(2.685, -4.84, -0.452, 0.59, 1.28006, 1.096, "slate", X, scale=1.85, skip="0")
    if tier:
        # Eased, separately seated tongue-and-groove porch boards with dark reveals.
        box(0, -3.77, 0.38, 4.96, 2.49, 0.09, "char", Y, skip="0")
        for j in range(22):
            x = (j - 10.5) * 0.225
            box(
                x,
                -3.777,
                0.424,
                0.217,
                2.489,
                0.052,
                "oak" if j % 7 else "deck",
                Y,
                skip="0b" if tier == 2 else "013b",
                scale=2.8,
            )
    else:
        box(0, -3.77, 0.393, 4.97, 2.49, 0.114, "deck", Y, scale=1.62, skip="0")
    box(2.694, -4.15, 0.245, 0.56, 1.53, 0.51, "fir", Z, scale=1.68)
    drift(2.69, -4.23, 0.49, 0.59, 1.44, 0.18, 7)
    for s in [-1, 1]:
        drift(1.91 * s, -4.51, 0.444, 1.33, 0.95, 0.15, 8)
        xx = s * 2.51
        box(s * 2.33, 0.97, 0.089, 0.27, 8.1, 0.176, "heart", skip="0ab")
        a = V((xx, -3.13, 0.12))
        b = V((0, -3.13, 6.4))
        u = (b - a).normalized()
        v = V((0, 8.15, 0))
        normal = V((s * u.z, 0, -s * u.x))
        face(
            [a, a + v, b + v, b],
            "slope1" if s == 1 else "slope2",
            normal,
            [(0, 0), (1, 0), (1, 1), (0, 1)],
        )
        face(
            [a - normal * 0.13, a + v - normal * 0.13, b + v - Z * 0.35, b - Z * 0.35],
            "char",
            -normal,
            ax=u,
        )
        beam(a + normal * 0.012, a + v + normal * 0.012, 0.094, 0.102, "tin", normal)
        for j in range(1, 9):
            base = a + v * j / 9
            for k in [-1, 1]:
                edge = base + Y * k * 0.024
                tip = base + normal * 0.034
                face(
                    [edge, tip, tip + b - a, edge + b - a],
                    "fold" if k < 0 else "iron",
                    normal,
                    uv=[(0.14 * j, 0), (0.14 * j + 0.013, 0), (0.14 * j + 0.013, 1), (0.14 * j, 1)],
                )
        for dy in [0, 8.15]:
            base = a + Y * dy
            rake(s, base.y, 0.25, -0.018, 0.222, "oak")
            rake(s, base.y, 0.16, 0.222, 0.296, "heart")
            if tier:
                rake(s, base.y, 0.275, 0.147, 0.168, "heart")
            if tier == 2:
                rake(s, base.y, 0.271, 0.013, 0.047, "oak")
            # Hand-set snow line on top of each bargeboard. Break width along the run.
            sign = 1 if dy else -1
            ridge = []
            count = [3, 7, 12][tier]
            for j in range(count + 1):
                frac = j / count
                root = base + (b - a) * frac
                height = 0.046 + 0.038 * abs(sin(frac * 23 + dy + s))
                if j == count:
                    height = 0.047
                ridge.append(
                    [
                        root + normal * 0.011 + Y * sign * 0.135,
                        root + normal * height + Y * sign * 0.093,
                        root + normal * 0.013 - Y * 0.091 * sign,
                    ]
                )
            for left, right in zip(ridge, ridge[1:]):
                for j in (0, 1):
                    face(
                        [left[j], left[j + 1], right[j + 1], right[j]],
                        "snow",
                        normal + Y * sign * (0.3 if not j else -0.3),
                        smooth=True,
                    )
        # A narrow, asymmetric cornice. The baked powder on each roof fills the lee of the fold.
        n = (15, 23, 29)[tier]
        rows = []
        for i in range(n + 1):
            p = b - Y * 0.146 + (v + Y * 0.292) * i / n
            c = p + Z * (0.118 + 0.033 * sin(i * 1.4) + 0.018 * sin(i * 3.56))
            edge = p + normal * 0.014 - u * rng.uniform(0.13, 0.26)
            rows.append((c, p + normal * rng.uniform(0.085, 0.107) - u * 0.041, edge))
        for left, right in zip(rows, rows[1:]):
            for j in (0, 1):
                face(
                    [left[j], right[j], right[j + 1], left[j + 1]],
                    "snow",
                    normal + Z * 0.5,
                    smooth=True,
                )
        for row, direction in [(rows[0], -Y), (rows[-1], Y)]:
            face([*row, V((0, row[0].y, 6.35))], "snow", direction)
        # Compressed toe with an irregular skirt, bedded against the eave.
        toe = []
        steps = [7, 10, 13][tier]
        for j in range(steps + 1):
            y = -3.272 + j * 8.443 / steps
            # Accumulation deepens at the end returns and thins near the runoff.
            z = 0.238 + 0.056 * sin(1.89 * y + s) + 0.046 * sin(4.34 * y + 2 * s)
            if j in (0, steps):
                z = 0.165 if j == 0 else 0.252
            toe.append(
                [
                    V((s * 2.36, y, z * 0.91)),
                    V((s * (2.565 + 0.016 * sin(j * 2.62)), y, z)),
                    V((s * (2.62 + 0.08265 * abs(cos(j * pi * 0.5))), y, -0.007)),
                ]
            )
        for section, outward in ((toe[0], -Y), (toe[-1], Y)):
            face([*section, V((s * 2.36, section[0].y, -0.007))], "snow", outward)
        for left, right in zip(toe, toe[1:]):
            for j in (0, 1):
                face(
                    [left[j], left[j + 1], right[j + 1], right[j]], "snow", Z + X * s * 0.5, smooth=True
                )
    for y, o in [(-2.56, -1), (4.62, 1)]:
        face(
            [(-2.35, y, 0.00), (2.35, y, 0.00), (0, y, 6.22)],
            "fir" if o > 0 else "glass",
            Y * o,
            uv=None if o > 0 else [(0, 0), (1, 0), (0.5, 1)],
            ax=Z,
            scale=2.55,
        )
        for s in [-1, 1]:
            rake(s, y + o * 0.08, 0.16, 0.145, 0.265, "heart")
        if o < 0:
            for sx in [-1, 1]:
                box(sx * 1.26, y - 0.10, 1.60, 0.088, 0.15, 2.39, "oak", skip="ab")
                box(sx * 0.59, y - 0.102, 3.68, 0.079, 0.14, 1.13, "oak", skip="ab")
            box(0, y - 0.108, 3.046, 2.43, 0.19, 0.20, "oak")
            box(0, y - 0.1, 4.48, 0.096, 0.18, 2.73, "oak", skip="ab")
            box(0, y - 0.111, 4.25, 1.36, 0.19, 0.078, "oak", skip="ab")
            door(0, y - 0.025, 0.45, 1.11, 2.36)
        else:
            window(0, y, 2.06, 1.23, 1.07, 1)
    drift(0.16, 4.83, -0.002, 4.61, 1.24, 0.30, 9)
    if tier:
        # Sash reveals and exterior threshold, iron brace heads and a chimney damper.
        box(0, -2.794, 0.47, 1.49, 0.315, 0.05, "heart", skip="0")
        for sx in (-1, 1):
            box(sx * 0.526, -2.733, 1.64, 0.039, 0.064, 2.33, "heart", skip="ab")
            for h in (0.932, 2.159):
                x = 0.421 * sx
                tube((x, -2.734, h), (x, -2.77, h), 0.027, "tin", 6, caps=(False, True), smooth=False)
        tube((0.82, 3.05, 4.8), (0.82, 3.05, 4.89), 0.161, "black", 10, caps=(False, True))
    if tier == 2:
        # Individually stepped rear sheathing, slightly raised to catch light at the vertical seams.
        for j in range(-10, 11):
            x = (j + 0.5) * 0.2125
            z = 6.14 - abs(x) * 2.59
            if z < 0.48:
                continue
            box(x, 4.619, z * 0.5, 0.203, 0.027, z, "fir", Z, skip="ab0", scale=2.55)
        for sx in (-1, 1):
            box(0.527 * sx, 4.724, 2.61, 0.043, 0.048, 1.085, "heart", skip="ab")
            box(0.515 * sx, 4.739, 1.941, 0.088, 0.201, 0.169, "heart", skip="ab")
            for h in (1.00, 2.38, 3.44):
                x = sx * (2.43 - 0.398 * h)
                tube((x, -3.23, h), (x, -3.28, h), 0.038, "black", 5, caps=(False, True))
        box(0, 4.78, 3.17, 1.54, 0.23, 0.044, "heart", skip="0")
        box(0, -2.81, 2.94, 1.59, 0.085, 0.045, "heart", skip="0")
        tube((0.82, 3.05, 6.4), (0.82, 3.05, 6.46), 0.133, "iron", 10, caps=(False, True))
    tube((0.82, 3.05, 3.83), (0.82, 3.05, 7.59), 0.125, "black", 10, caps=(False, False))
    tube((0.82, 3.05, 3.72), (0.82, 3.05, 4.83), 0.265, "iron", 8, 0.149, (False, True))
    tube((0.82, 3.05, 7.58), (0.82, 3.05, 7.70), 0.222, "iron", 8, 0.069)
    tube((0.82, 3.05, 7.32), (0.82, 3.05, 7.38), 0.139, "tin", 8, caps=(False, False))


def save(key):
    global mesh, verts, faces, mats, attrs, uvs, lookup, rng, tier
    tier = ["001", "001-medium", "001-high"].index(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    spec = dict(SPEC["001"], cap=[887, 1387, 1850][tier])
    name = spec["asset"].split("/")[-1]
    mesh = bpy.data.meshes.new(name)
    verts = []
    faces = []
    attrs = []
    mats = {}
    uvs = []
    lookup = {}
    rng = random.Random(812)
    globals()[name]()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a = V(map(min, zip(*verts)))
    b = V(map(max, zip(*verts)))
    print(key, name, "tris", sum(len(f) - 2 for f in faces), "cap", spec["cap"], "raw bounds", a, b)

    def fit(v):
        # Preserve terrain datum while conforming all three spans to the original bounding box.
        x, y, z = v
        x = lo.x + (x - a.x) * (hi.x - lo.x) / (b.x - a.x)
        if y > 3.05:
            # Limit corrections to the rear snow apron and preserve the flue station.
            y = 3.05 + (y - 3.05) * (hi.y - 3.05) / (b.y - 3.05)
        return x, y, z * (lo.z / a.z if z < 0 else hi.z / b.z)

    mesh.from_pydata([fit(v) for v in verts], [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for f, (m, s) in zip(mesh.polygons, attrs):
        f.material_index = m
        f.use_smooth = s
    mesh.update()
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= spec["cap"]
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(DEST / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(DEST / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


if __name__ == "__main__":
    for k in sys.argv[sys.argv.index("--") + 1 :]:
        save(k)
