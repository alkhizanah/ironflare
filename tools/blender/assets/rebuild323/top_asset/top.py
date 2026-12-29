"""Build the alpine top in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "top_asset"
spec = json.loads((root / "spec.json").read_text())["039"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {
    "Green": 0.87,
    "Floor": 0.85,
    "Cable": 0.55,
    "Greensteel": 0.54,
    "Blue": 0.47,
    "Trim": 0.73,
    "Gable": 0.84,
    "Ramp": 0.72,
    "Yellow": 0.64,
    "Snow": 0.86,
    "Zinc": 0.39,
    "Iron": 0.61,
    "Glass": 0.26,
    "Concrete": 0.90,
}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.15 if name == "Glass" else 0.28
    b.inputs["Metallic"].default_value = (
        0.45 if name in ("Zinc", "Iron", "Cable", "Greensteel", "Blue") else 0
    )
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def surface(pts, m, uv, normal=None, smooth=False, group=None):
    pts = list(map(V, pts))
    uv = list(uv)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    assert n.length > 1e-9
    if normal is not None and n.dot(normal) < 0:
        pts.reverse()
        uv.reverse()
    f = []
    for p in pts:
        key = (tuple(p), group)
        if key not in index:
            index[key] = len(vertices)
            vertices.append(tuple(p))
        f.append(index[key])
    faces.append(f)
    uvs.extend(uv)
    info.append((slots[m], smooth))


def quad(u, v, r, s):
    return [(u, v), (r, v), (r, s), (u, s)]


def panel(p, ax, side, out, m, uv=None):
    surface(
        [p - ax - side, p + ax - side, p + ax + side, p - ax + side], m, uv or quad(0, 0, 1, 1), out
    )


def beam(p, a, b, c, m="Trim", caps=True, skip_back=False):
    """A half-extent along the grain, across the face, and through its depth."""
    u = 0.012 + (0.38 * abs(p.x) + 0.21 * abs(p.y) + 0.34 * p.z) % 0.27
    v = 0.04 + (0.37 * abs(p.y) + 0.24 * p.z + 0.39 * p.x) % 0.58
    span = min(0.925 - u, a.length * 0.61 + 0.067)
    wide = min(0.97 - v, b.length * 1.55 + 0.06)
    uv = quad(u, v, u + span, v + wide)
    for side in [-1, 1]:
        if not (skip_back and side == -1):
            panel(p + c * side, a, b, c * side, m, uv)
        panel(p + b * side, a, c, b * side, m, uv)
        if caps:
            panel(p + a * side, b, c, a * side, m, quad(0.24, 0.37, 0.45, 0.65))


signs = (-1, 1)


def rod(a, b, w, d, m="Iron", out=X, caps=False):
    p, q = V(a), V(b)
    u = (q - p).normalized()
    v = u.cross(out).normalized()
    beam((p + q) / 2, (q - p) / 2, v * w / 2, v.cross(u) * d / 2, m, caps)


def bolt(p, out, r=0.044):
    a = Y if abs(out.x) > 0.7 else X
    b = out.cross(a)
    if tier < 2 or r <= 0.028:
        panel(p + out * 0.009, a * r, b * r, out, "Zinc", quad(0.21, 0.28, 0.42, 0.73))
    else:
        beam(p + out * 0.017, a * r, b * r, out * 0.024, "Zinc", True, True)


def bearing(p, r, h, m, n, smooth=False):
    # Open central collar with a solid cap, always let into the part below it.
    ring = [p + (cos(i * 2 * pi / n) * X + sin(i * 2 * pi / n) * Y) * r for i in range(n)]
    for i, a in enumerate(ring):
        b = ring[(i + 1) % n]
        surface([a, b, b + Z * h, a + Z * h], m, quad(i / n, 0, (i + 1) / n, 1), a + b - 2 * p, smooth)
    surface(
        [q + Z * h for q in ring],
        m,
        [(0.5 + (q.x - p.x) * 0.48 / r, 0.5 + (q.y - p.y) * 0.48 / r) for q in ring],
        Z,
    )


def wheel():
    n = [24, 28, 36][tier]
    hub = Z * 9.6 - Y * 3.24
    # Lower pedestal, socket, machined hub and a short shaft into the bearing.
    base = hub - Z * 5.64
    beam(base + Z * 0.083, X * 0.673, Y * 0.634, Z * 0.105, "Zinc", True, True)
    beam(base + Z * 0.247, X * 0.487, Y * 0.478, Z * 0.139, "Iron", True, True)
    for sx in signs:
        for sy in signs:
            p = base + X * sx * 0.548 + Y * sy * 0.532 + Z * 0.184
            beam(p + Z * 0.062, X * 0.055, Y * 0.055, Z * 0.067, "Zinc", True, True)
    beam(hub - Z * 2.801, Z * 2.497, X * 0.317, Y * 0.312, "Iron", False)
    # Pressed vertical flanges stand proud of the faces on the main column.
    for side in signs:
        beam(
            hub - Z * 2.83 + X * side * 0.298 - Y * 0.316,
            Z * 2.417,
            X * 0.024,
            -Y * 0.021,
            "Zinc",
            False,
            True,
        )
    for z, r, h, m in (
        (-0.45, 0.414, 0.192, "Zinc"),
        (-0.283, 0.497, 0.565, "Iron"),
        (0.279, 0.592, 0.117, "Zinc"),
        (0.385, 0.29, 0.431, "Iron"),
    ):
        bearing(hub + Z * z, r, h, m, [9, 12, 16][tier], True)
    for i in range(8):
        a = i * pi / 4
        t = X * cos(a) + Y * sin(a)
        beam(hub + t * 1.28, t * 0.857, Z * 0.094, Z.cross(t) * 0.106, "Greensteel", False)
        if tier:
            beam(hub + t * 1.28 - Z * 0.091, t * 0.856, Z * 0.023, Z.cross(t) * 0.136, "Blue", False)
            if tier == 2:
                beam(hub + t * 1.932, t * 0.128, Z * 0.117, Z.cross(t) * 0.183, "Iron", False)
    # Wheel flanges straddle the haul rope. A recessed dark central wear strip remains
    # between both painted shoulders, even at the lowest tessellation.
    profile = [
        (2.062, -0.154, "Blue"),
        (2.343, -0.174, "Blue"),
        (2.343, -0.049, "Zinc"),
        (2.257, -0.042, "Iron"),
        (2.257, 0.042, "Zinc"),
        (2.343, 0.049, "Blue"),
        (2.343, 0.174, "Blue"),
        (2.062, 0.154, "Iron"),
    ]
    for i in range(n):
        a, b = [X * cos(k * 2 * pi / n) + Y * sin(k * 2 * pi / n) for k in (i, i + 1)]
        for j, (r, z, m) in enumerate(profile):
            r2, z2, _ = profile[(j + 1) % len(profile)]
            pts = (
                hub + a * r + Z * z,
                hub + b * r + Z * z,
                hub + b * r2 + Z * z2,
                hub + a * r2 + Z * z2,
            )
            surface(
                pts, m, quad(i % 4 / 4, 0, (i % 4 + 1) / 4, 1), (a + b) * (z2 - z) + Z * (r - r2) * 2
            )
        if tier:
            t = (a + b).normalized()
            q = hub + (a + b) * 1.173 + Z * 0.113
            bolt(q, t, 0.022)
    # At zero station yaw the last span ends on +Y in Blender. Compensate the
    # tilted line up to the rear guides, preserving the dimensions in alpinelift.zig.
    sweep = [
        (
            hub + 2.285 * (X * cos(i * pi / (n // 2)) - Y * sin(i * pi / (n // 2))),
            X * cos(i * pi / (n // 2)) - Y * sin(i * pi / (n // 2)),
        )
        for i in range(n // 2 + 1)
    ]
    # Leave each tangent on the level until clear of the upper wheel lip.
    sweep.insert(0, (V((2.285, -2.464, 9.6)), X))
    sweep.append((V((-2.285, -2.464, 9.6)), -X))
    sweep.insert(0, (V((2.366, 6.01004, 10.81)), X))
    sweep.append((V((-2.366, 6.01004, 10.81)), -X))
    assert abs(2.366 - 1.82 * 1.3) < 1e-5
    for i, ((p, a), (q, b)) in enumerate(zip(sweep, sweep[1:])):
        u = 0
        for j in range(4):
            c, d = j * pi / 2, (j + 1) * pi / 2
            ap, aq = a * cos(c) + Z * sin(c), b * cos(c) + Z * sin(c)
            bp, bq = a * cos(d) + Z * sin(d), b * cos(d) + Z * sin(d)
            surface(
                [p + ap * 0.041, q + aq * 0.041, q + bq * 0.041, p + bp * 0.041],
                "Cable",
                quad(u, 0, (p - q).length, 1),
                ap + bp,
                True,
            )
    # A transverse rolled beam with two short returns seated against the jambs.
    beam(hub + Z * 0.661, X * 3.32, Z * 0.217, Y * 0.169, "Iron")
    for z in (0.436, 0.881):
        beam(hub + Z * z, X * 3.328, Z * 0.034, Y * 0.225, "Zinc", False)
    beam(hub + Z * 0.648, X * 0.392, Z * 0.263, Y * 0.282, "Iron")
    for a in signs:
        for b in signs:
            bolt(hub + Z * (0.652 + a * 0.173) + X * b * 0.284 - Y * 0.286, -Y, 0.043)
    for s in signs:
        side = hub + X * 3.139 * s + Z * 0.661
        beam(side + Y * 0.453, Y * 0.596, Z * 0.242, X * 0.214, "Iron")
        beam(side - Y * 0.19, Z * 0.272, X * 0.208, -Y * 0.052, "Iron", True, True)
        for j in signs:
            for k in signs:
                bolt(side - Y * 0.25 + Z * 0.174 * j + X * 0.126 * k, -Y, 0.039)
        rod(side + Y * 0.018 - Z * 0.21, side + Y * 0.785 - Z * 0.97, 0.134, 0.159, "Iron")
        if tier:
            beam(side + Y * 0.752 - Z * 0.861, Z * 0.282, X * 0.183, Y * 0.064, "Zinc")
        # Rear wall apertures are centred at the interpolated cable location.
        eye = X * s * 2.354 + Y * 4.647 + Z * 10.615
        for up in signs:
            beam(eye + Z * up * 0.126, X * 0.187, Z * 0.056, Y * 0.115, "Iron", False)
        if tier:
            for j in signs:
                beam(eye + X * j * 0.135, Z * 0.187, X * 0.051, Y * 0.119, "Zinc", False)
    for side in signs:
        # Guide wheel bracket and small projecting mount meet the wall.
        eye = X * side * 2.354 + Y * 4.733 + Z * 10.615
        beam(eye - X * side * 0.146, Z * 0.191, Y * 0.131, X * 0.032, "Greensteel", False)
        beam(eye + X * side * 0.146, Z * 0.191, Y * 0.131, X * 0.032, "Greensteel", False)
        for up in signs:
            bolt(eye + Z * up * 0.131 + Y * 0.038, Y, 0.036)
    # The two cabinets sit on the deck, well behind the wheel.
    for x, y, w, h in [(-0.36, 2.25, 0.758, 1.4), (0.922, 2.19, 0.416, 1.947)]:
        p = X * x + Y * y + Z * (3.96 + h / 2)
        beam(p, Z * h / 2, X * w, Y * 0.408, "Greensteel")
        beam(p - Y * 0.416, Z * (h / 2 - 0.081), X * (w - 0.067), -Y * 0.033, "Zinc", True, True)
        if tier == 0:
            for j in range(4):
                panel(p - Y * 0.454 + Z * (h * 0.22 - 0.069 * j), X * w * 0.53, Z * 0.022, -Y, "Iron")
        if tier:
            for j in range(5):
                beam(
                    p - Y * 0.461 + Z * (h * 0.244 - 0.061 * j),
                    X * w * 0.505,
                    Z * 0.017,
                    -Y * 0.026,
                    "Zinc",
                    False,
                    True,
                )
            beam(p - Y * 0.491 + X * (w - 0.143), Z * 0.097, X * 0.026, -Y * 0.046, "Zinc", False, True)


def footing():
    for s in signs:
        points = []
        for sign in signs:
            p = X * s * 3.75 + Y * (1 + sign * 4)
            # Extended buried pads follow the supplied terrain skirt bounds.
            outer = 4.73024 if s < 0 else 4.68005
            inner = 3.27
            beam(
                X * s * (inner + outer) / 2 + Y * p.y - Z * 0.51006,
                X * (outer - inner) / 2,
                Y * 0.48,
                Z * 0.49006,
                "Concrete",
            )
            beam(p + Z * 0.201, X * 0.589, Y * 0.589, Z * 0.257, "Concrete")
            beam(p + Z * 0.521, X * 0.366, Y * 0.366, Z * 0.079, "Iron", True, True)
            if tier:
                for i in signs:
                    for j in signs:
                        q = p + X * 0.254 * i + Y * 0.254 * j + Z * 0.651
                        beam(q, X * 0.046, Y * 0.046, Z * 0.066, "Zinc", True, True)
            foot = p + Z * 0.554
            head = X * s * 3 + Y * (1 + sign * 3.1) + Z * 3.655
            rod(foot, head, 0.403, 0.399)
            if tier == 0:
                for sx in signs:
                    for sy in signs:
                        a = p + X * sx * 0.253 + Y * sy * 0.251 + Z * 0.648
                        beam(a, Z * 0.052, X * 0.039, Y * 0.039, "Zinc", False)
            joint = foot.lerp(head, 0.493)
            points.append(joint)
            brace = X * s * 3.031 + Y + Z * 3.575
            rod(joint, brace, 0.154, 0.159, "Greensteel")
            shoe = joint + X * s * 0.193 - Y * sign * 0.108
            beam(shoe, Y * 0.305, Z * 0.209, X * s * 0.047, "Greensteel", True, True)
            for a, b in ((0.182, 0.107), (-0.173, 0.102), (0.123, -0.093), (-0.182, -0.093)):
                bolt(shoe + X * s * 0.055 + Y * a + Z * b, X * s, 0.036)
            if tier:
                beam(head - Z * 0.17, Y * 0.375, X * 0.304, Z * 0.088, "Iron")
            # Settled snow lies around the plinth, clear of the base plate.
            n = [8, 9, 12][tier]
            rim = [
                p
                + X * 0.577 * cos(i * pi * 2 / n)
                + Y * 0.577 * sin(i * pi * 2 / n)
                + Z * (0.445 + 0.010 * cos(i * 1.35))
                for i in range(n)
            ]
            for a, b in zip(rim, rim[1:] + rim[:1]):
                cap = p + Z * 0.592
                surface(
                    [a, b, cap],
                    "Snow",
                    [(0.5 + v.x * 0.105, 0.5 + v.y * 0.077) for v in (a, b, cap)],
                    Z,
                    True,
                )
        rod(*points, 0.174, 0.16, "Greensteel")
        if tier:
            beam(X * s * 3.033 + Y + Z * 3.519, Y * 0.48, Z * 0.143, X * s * 0.135, "Iron")


def platform():
    beam(Y * 0.47 + Z * 3.731, Y * 4.87, X * 4.14, Z * 0.215, "Greensteel")
    panel(Y * 0.47 + Z * 3.96, X * 4.112, Y * 4.857, Z, "Floor")
    for x in (-3.6, -1.2, 1.2, 3.6):
        beam(X * x + Y * 0.45 + Z * 3.427, Y * 4.758, X * 0.113, Z * 0.128, "Iron")
    for s in signs:
        for y in (-4.319, -2.431):
            beam(
                X * s * 4.046 + Y * y + Z * 4.484, Z * 0.569, X * 0.051, Y * 0.051, "Greensteel", False
            )
        beam(
            X * s * 2.595 - Y * 4.319 + Z * 4.484, Z * 0.567, X * 0.054, Y * 0.054, "Greensteel", False
        )
        beam(X * s * 3.316 - Y * 4.319 + Z * 5.01, X * 0.79, Z * 0.061, Y * 0.053, "Greensteel")
        beam(X * s * 4.046 - Y * 3.377 + Z * 5.01, Y * 0.965, X * 0.051, Z * 0.063, "Greensteel")
        beam(
            X * s * 3.316 - Y * 4.319 + Z * 5.081, X * 0.792, Y * 0.061, Z * 0.026, "Snow", False, True
        )
        beam(
            X * s * 4.046 - Y * 3.377 + Z * 5.081, Y * 0.825, X * 0.065, Z * 0.026, "Snow", False, True
        )
        if tier:
            for x in (2.596, 4.046):
                beam(X * s * x - Y * 4.323 + Z * 3.955, X * 0.126, Y * 0.071, Z * 0.129, "Iron")
                bolt(X * s * x - Y * 4.401 + Z * 3.955, -Y, 0.051)
        beam(
            X * s * 3.799 + Y * 1.081 + Z * 3.978, Y * 3.613, X * 0.252, Z * 0.047, "Snow", False, True
        )
        beam(
            X * s * 3.334 - Y * 3.657 + Z * 3.981, Y * 0.716, X * 0.774, Z * 0.034, "Snow", False, True
        )
        for i in range(6 if tier else 4):
            y = -4.101 + i * (9.121 / (5 if tier else 3))
            bolt(X * s * 4.145 + Y * y + Z * 3.738, X * s, 0.055)
        for x in (2.743, 3.895):
            bolt(X * s * x - Y * 4.403 + Z * 3.721, -Y, 0.052)
    beam(Y * 4.997 + Z * 4.013, X * 4.11, Y * 0.342, Z * 0.073, "Snow", True, True)
    p = V((0, -6.006, 3.322))
    q = V((0, -4.345, 3.973))
    slope = (q - p).normalized()
    normal = X.cross(slope)
    beam((p + q) / 2 - normal * 0.089, X * 2.434, (q - p) / 2, normal * 0.089, "Iron")
    panel((p + q) / 2 + normal * 0.009, X * 2.39, (q - p) / 2, normal, "Ramp")
    beam(V((0, -6.012, 3.242)), X * 2.484, Z * 0.112, Y * 0.05794, "Yellow")
    beam(q - Z * 0.068, X * 2.495, Z * 0.072, Y * 0.096, "Zinc")
    for s in signs:
        side = X * s * 2.421
        rod(p + side - Z * 0.104, q + side - Z * 0.102, 0.21, 0.103, "Zinc", caps=True)
        beam(q + side - Z * 0.157, Z * 0.19, Y * 0.168, X * s * 0.064, "Iron")
        rod(q + side + Y * 0.068 - Z * 0.425, p + side + Y * 0.582 + Z * 0.058, 0.116, 0.117)
        for x in (0.45, 1.14, 1.91, 2.289):
            bolt(X * x * s - Y * 6.06094 + Z * 3.242, -Y, 0.028)
        if tier:
            for i in range(5):
                beam(
                    q + X * s * (0.263 + i * 0.484) - Z * 0.061, X * 0.137, Y * 0.108, Z * 0.084, "Iron"
                )
        if tier == 2:
            for i in range(8):
                bolt(p.lerp(q, (i + 0.5) / 8) + side + normal * 0.012, normal, 0.024)
                beam(
                    q + X * s * (0.173 + i * 0.299) + Y * 0.33 - Z * 0.016,
                    Y * 0.211,
                    X * 0.084,
                    Z * 0.025,
                    "Zinc",
                    False,
                    True,
                )


def window(p, axis, out):
    panel(p + out * 0.023, axis * 0.687, Z * 0.578, out, "Glass")
    for s in signs:
        beam(
            p + axis * s * 0.681 + out * 0.06, Z * 0.595, axis * 0.072, out * 0.093, "Trim", False, True
        )
        beam(p + Z * s * 0.591 + out * 0.091, axis * 0.764, Z * 0.073, out * 0.129, "Trim", True, True)
        beam(
            p + Z * (s * 0.591 + 0.081) + out * 0.153,
            axis * 0.728,
            out * 0.075,
            Z * 0.022,
            "Snow",
            False,
            True,
        )
    for a, b in ((axis * 0.663, Z), (Z * 0.573, axis)):
        beam(p + out * 0.061, a, b * 0.031, out * 0.046, "Trim", False, True)
    if tier:
        for s in signs:
            beam(
                p + axis * s * 0.594 + out * 0.065,
                Z * 0.511,
                axis * 0.019,
                out * 0.052,
                "Trim",
                False,
                True,
            )
            beam(
                p + Z * s * 0.492 + out * 0.074,
                axis * 0.577,
                Z * 0.018,
                out * 0.053,
                "Trim",
                False,
                True,
            )
    if tier == 2:
        for a in signs:
            for b in signs:
                bolt(p + axis * a * 0.692 + Z * b * 0.584 + out * 0.223, out, 0.023)


def shed():
    def boards(axis, out, origin, lo, hi, bottom, top):
        mid = origin + axis * (lo + hi) / 2 + Z * (bottom + top) / 2
        uv = quad((lo + 3.5) / 7, (bottom - 3.96) / 7.073, (hi + 3.5) / 7, (top - 3.96) / 7.073)
        panel(mid, axis * (hi - lo) / 2, Z * (top - bottom) / 2, out, "Green", uv)

    # Wall boards cut back around the five windows. Each elevation shares a continuous chart.
    for s in signs:
        axis, out = Y, s * X
        origin = out * 3.367 + Y * 1.1
        for l, h, z, t in (
            (-3.5, 3.5, 3.96, 5.45),
            (-3.5, 3.5, 6.55, 11.02),
            (-3.5, -1.743, 5.45, 6.55),
            (-0.457, 3.5, 5.45, 6.55),
        ):
            boards(axis, out, origin, l, h, z, t)
        window(out * 3.367 + Z * 6, axis, out)
        for y in (-2.391, 1.1, 4.587):
            beam(X * s * 3.399 + Y * y + Z * 7.5, Z * 3.54, Y * 0.163, out * 0.173, "Trim", False)
        beam(out * 3.429 + Y * 1.1 + Z * 7.93, Y * 3.52, Z * 0.121, out * 0.11, "Trim", False)
        # Interior rail and lintel catch skylight from the open front.
        if tier:
            beam(out * 3.28 + Y * 1.12 + Z * 7.93, Y * 3.452, Z * 0.111, out * 0.091, "Trim", False)
            for j in range(4):
                beam(
                    out * 3.367 + Y * (-1.691 + j * 1.78) + Z * 9.394,
                    Z * 1.414,
                    Y * 0.021,
                    out * 0.032,
                    "Green",
                    False,
                    True,
                )
        if tier == 2:
            for j in (-1, 1):
                for i in range(7):
                    y = 1.1 + 1.72 * j + 0.428 * (i - 3)
                    if abs(y) < 0.788:
                        continue
                    beam(
                        out * 3.367 + Y * y + Z * 5.812,
                        Z * 1.792,
                        Y * 0.017,
                        out * 0.016,
                        "Green",
                        False,
                        True,
                    )
    origin = Y * 4.619
    for l, h, z, t in (
        (-3.36, 3.36, 3.96, 5.45),
        (-3.36, 3.36, 6.55, 10.505),
        (-3.36, -2.215, 5.45, 6.55),
        (-0.891, -0.645, 5.45, 6.55),
        (0.645, 0.891, 5.45, 6.55),
        (2.215, 3.36, 5.45, 6.55),
        (-3.36, -2.467, 10.505, 10.775),
        (-2.241, 2.241, 10.505, 10.775),
        (2.467, 3.36, 10.505, 10.775),
        (-3.36, 3.36, 10.775, 11.012),
    ):
        boards(X, Y, origin, l, h, z, t)
    for x in (-1.55, 0, 1.55):
        window(origin + X * x + Z * 6, X, Y)
    beam(Y * 4.513 + Z * 7.928, X * 3.356, Z * 0.099, Y * 0.071, "Trim", False)
    for s in signs:
        y = -2.419 if s < 0 else 4.614
        beam(Y * y + Z * 10.945, X * 3.478, Z * 0.149, Y * 0.161, "Trim")
        surface(
            [V((-3.434, y, 11.101)), V((3.434, y, 11.101)), V((0, y, 12.664))],
            "Gable",
            [(0, 0), (1, 0), (0.5, 1)],
            Y * s,
        )
        if tier:
            for j in range(-5, 6):
                h = 0.718 - abs(j) * 0.114
                beam(
                    X * j * 0.549 + Y * y + Z * (11.071 + h),
                    Z * h,
                    X * 0.022,
                    Y * s * 0.029,
                    "Trim",
                    False,
                    True,
                )
        if tier == 2:
            for j in signs:
                rod((j * 3.289, y, 10.743), (j * 2.414, y, 10.017), 0.138, 0.151, "Trim", Y)


def cover():
    # Nearly 23.8 degree roof slope, razor of old zinc above a dark eave.
    for s in signs:
        rise = V((s, 0, -0.44))
        norm = V((s * 0.44, 0, 1)).normalized()
        p = Y * 1.173 + Z * 12.651 + rise * 1.997
        beam(p, rise * 1.997, Y * 4.033, norm * 0.099, "Trim")
        beam(p + rise * 1.961 - Z * 0.107, Y * 4.063, Z * 0.114, X * s * 0.099, "Trim")
        for sy in signs:
            beam(p + Y * sy * 4.049 - Z * 0.082, rise * 2.015, norm * 0.114, Y * sy * 0.086, "Trim")
            if tier:
                beam(
                    p + Y * sy * 4.117 + norm * 0.031,
                    rise * 2.014,
                    norm * 0.031,
                    Y * sy * 0.046,
                    "Zinc",
                    True,
                    True,
                )
        if tier:
            for i in range(7):
                beam(
                    p + Y * (i * 1.214 - 3.655) - Z * 0.203,
                    rise * 1.955,
                    norm * 0.115,
                    Y * 0.092,
                    "Trim",
                )
        n = [8, 11, 15][tier]
        k = [3, 4, 6][tier]
        rows = []
        for i in range(n + 1):
            row = []
            y = -2.902 + 8.147 * i / n
            rng = Random(98 + i + s * 9)
            for j in range(k + 1):
                f = j / k
                x = f * (3.989 + rng.uniform(-0.064, 0.039))
                z = 13.076 - 0.437 * x + rng.uniform(-0.036, 0.067)
                if not j:
                    x = 0
                    z = 13.118 + 0.026 * sin(y * 3.1)
                    if i == n // 2:
                        z = 13.17238
                if j == k:
                    z -= 0.092
                row.append(V((x * s, y, z)))
            rows.append(row)

        def powder(pts, out):
            surface(
                pts,
                "Snow",
                [(0.5 + 0.108 * q.x, 0.345 + 0.094 * q.y + 0.038 * (q.z - 11)) for q in pts],
                out,
                True,
            )

        for i, row in enumerate(rows):
            if i:
                old = rows[i - 1]
                for j in range(k):
                    powder([old[j], old[j + 1], row[j + 1], row[j]], norm)
                a, b = old[-1], row[-1]
                powder([a, b, V((s * 4.00, b.y, 10.973)), V((s * 4.00, a.y, 10.973))], X * s)
            if i in (0, n):
                for a, b in zip(row, row[1:]):
                    powder(
                        [
                            a,
                            b,
                            V((b.x, b.y, 12.685 - 0.44 * abs(b.x))),
                            V((a.x, a.y, 12.685 - 0.44 * abs(a.x))),
                        ],
                        Y * (1 if i else -1),
                    )
        for i in range([7, 9, 12][tier]):
            rng = Random(37 + i + 49 * s)
            a = V(
                (
                    s * 3.976,
                    -2.61 + i * (7.584 / ([6, 8, 11][tier])) + rng.uniform(-0.111, 0.119),
                    10.844,
                )
            )
            pts = [
                a + X * 0.052 * cos(j * 2 * pi / 3) + Y * 0.071 * sin(j * 2 * pi / 3) for j in range(3)
            ]
            tip = a - Z * rng.uniform(0.239, 0.579)
            for x, y in zip(pts, pts[1:] + pts[:1]):
                surface(
                    [x, y, tip], "Snow", [(0.22, 0.11), (0.31, 0.11), (0.28, 0.37)], x + y - 2 * a, True
                )


def top():
    for part in (footing, platform, shed, wheel, cover):
        before = sum(len(f) - 2 for f in faces)
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces) - before, flush=True)
    print(
        "bounds",
        [(min(v[i] for v in vertices), max(v[i] for v in vertices)) for i in range(3)],
        flush=True,
    )


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["039", "039-medium", "039-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Alpine top")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    top()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine top")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = 2556 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Alpine top", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for name in sys.argv[sys.argv.index("--") + 1 :]:
    main(name)
