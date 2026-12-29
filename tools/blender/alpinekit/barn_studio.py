"""Build the Alpine barn into a private overlay and inspect the packed meshes.

blender -b -t 2 --factory-startup -P tools/blender/alpinekit/barn_studio.py -- OUT [--render]
The tiered renderer uses the same near mesh plus workdetail.zig's door hardware.
The old .pc meshes aren't selected. Keep the hardware planes and LOD errors.
"""

import argparse
import math
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ak
import eaves
import scan

SOURCE = eaves.P / "alpine"
ATLAS = eaves.P.parent / "textures/alpine.jpg"
NAMES = ["barn.glb", "barn.lod1.glb", "barn.lod2.glb"]
UP = Vector((0, 1, 0))
SIDES = (-1, 1)


def studio(path, target, rear=True, width=1400):
    """Render a re-read of the game's packed data with the kit atlas and v2 AO."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = width, round(width * 0.65)
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.world = bpy.data.worlds.new("Winter sky")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.59, 0.71, 0.94, 1)
    model = eaves.M(path)
    mesh = bpy.data.meshes.new("Barn")
    mesh.from_pydata(model.pt.tolist(), [], model.tri.tolist())
    mesh.update()
    mesh.normals_split_custom_set_from_vertices((model.nrm / 127).tolist())
    uv = mesh.uv_layers.new()
    coords = model.uv[model.tri.ravel()] / 65535
    coords[:, 1] = 1 - coords[:, 1]
    uv.data.foreach_set("uv", coords.astype("f").ravel())
    color = mesh.color_attributes.new(name="Oak and stone", type="FLOAT_COLOR", domain="POINT")
    tint = model.col[:, :3] / 255
    ao = model.ao[1:]
    dirt = (ao & 15) / 15 * 0.3 * (1 - 0.5 * tint.mean(1))
    scale = 0.28 + 0.72 * (ao >> 4) / 15
    val = tint * np.maximum(0.52, scale[:, None] * (1 - dirt[:, None] * [0.24, 0.23, 0.2]))
    color.data.foreach_set("color", np.c_[val**2.2, np.ones(len(val))].astype("f").ravel())
    barn = bpy.data.objects.new("Alpine barn", mesh)
    scene.collection.objects.link(barn)
    barn.rotation_euler[0] = math.pi / 2
    material = bpy.data.materials.new("Alpine painted timber and snow")
    material.use_nodes = True
    mesh.materials.append(material)
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(ATLAS))
    col = nodes.new("ShaderNodeVertexColor")
    col.layer_name = color.name
    mul = nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1
    link(tex.outputs[0], mul.inputs[1])
    link(col.outputs[0], mul.inputs[2])
    bsdf = nodes.get("Principled BSDF")
    link(mul.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    bpy.ops.mesh.primitive_plane_add(size=1200, location=(0, 0, -0.012))
    floor = bpy.data.materials.new("Studio floor")
    floor.diffuse_color = (0.46, 0.51, 0.58, 1)
    bpy.context.object.data.materials.append(floor)
    sign = 1 if rear else -1
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.data.energy, sun.data.angle = 2.7, 0.12
    sun.data.color = (1, 0.88, 0.74)
    sun.rotation_euler = Vector((0.24 * sign, -sign, -0.98)).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.object.camera_add(location=(sign * 21.4, sign * 20, 7.4 if rear else 4.35))
    scene.camera = cam = bpy.context.object
    cam.rotation_euler = (Vector((0, 0, 2.44)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 69
    cam.data.clip_end = 1800
    scene.render.filepath = str(target)
    if target.name == "after.png":
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(target.with_name("barn.blend")), compress=True)
    bpy.ops.render.render(write_still=True)


def tint(rgb, factor):
    return tuple(min(255, round(x * factor)) for x in rgb)


class Barn:
    """Author in metres in the Alpine kit's Y-up packed coordinate system."""

    def __init__(self, lod):
        self.lod = lod
        self.mesh = eaves.M(SOURCE / NAMES[lod])
        self.vertex = {}
        self.tri = []
        self.wall(0, 1)
        self.bounds = self.mesh.pt.min(0), self.mesh.pt.max(0)

    def wall(self, x, z):
        self.out = Vector((x, 0, z))
        self.right = Vector((z, 0, -x))

    def p(self, u, y, depth):
        return self.right * u + UP * y + self.out * depth

    def face(self, points, chart, color, toward, uv=None, normals=None):
        pts = list(map(Vector, points))
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
        if uv is None:
            # Run the grain along the longest edge and preserve texel density on trims.
            edges = [q - p for p, q in zip(pts, pts[1:] + pts[:1])]
            a = max(edges, key=lambda e: e.length).normalized()
            b = a.cross(n)
            tex = np.array([(p.dot(a), p.dot(b)) for p in pts])
            size = np.maximum(0.0001, np.ptp(tex, axis=0))
            uv = (tex - tex.min(0)) / size
            if chart == "panel" and abs(a.y) > 0.8:
                uv = uv[:, ::-1]
            if chart.startswith("board"):
                span = np.minimum(1, size / [7, 0.27])
                uv = 0.5 + (uv - 0.5) * span
        x, y, w, h = scan.RECT[chart]
        uv = ([x + 4, y + 4] + np.asarray(uv) * [w - 8, h - 8]) * (65535 / 1024)
        flip = n.dot(toward) < 0
        if flip:
            n.negate()
        ids = []
        for point, normal, tex in zip(pts, normals or [n] * len(pts), uv):
            v = (tuple(point), tuple(round(i * 127) for i in normal), tuple(color), tuple(np.rint(tex)))
            ids.append(self.vertex.setdefault(v, len(self.vertex)))
        if flip:
            ids.reverse()
        for i in range(1, len(ids) - 1):
            self.tri.append((ids[0], ids[i], ids[i + 1]))

    def beam(self, u0, u1, y0, y1, d0, d1, chart="board1", color=(216, 213, 210), *, slope=0, skip="b"):
        def point(i):
            u = u1 if i & 1 else u0
            return self.p(u, (y1 if i & 2 else y0) + u * slope, d1 if i & 4 else d0)

        for tag, ids, direction in (
            ("f", (4, 5, 7, 6), self.out),
            ("b", (0, 1, 3, 2), -self.out),
            ("t", (2, 3, 7, 6), UP),
            ("d", (0, 1, 5, 4), -UP),
            ("l", (0, 2, 6, 4), -self.right),
            ("r", (1, 3, 7, 5), self.right),
        ):
            if tag not in skip:
                self.face([point(i) for i in ids], chart, color, direction)

    def log(self, a, b, y, d, k, left, right):
        # Exposed half of a hewn log. The inside is buried in the chinking.
        lod = self.lod
        rnd = ak.hash01
        c = tint((224, 217, 213), 0.86 + 0.18 * rnd(k, 3))
        r = 0.217 + 0.009 * rnd(k)
        if lod == 2:
            self.face(
                [self.p(u, h, d + 0.18) for u, h in [(a, y - 0.2), (b, y - 0.2), (b, y + 0.2), (a, y + 0.2)]],
                "log",
                c,
                self.out,
            )
            return
        # Rear half is also modelled for the protruding ends. Smooth normals
        # on the belly meet a separate planar cut with concentric growth rings.
        steps = 8 if lod == 0 else 6
        angles = [(j + 0.5) * math.tau / steps for j in range(steps)]
        profile = [(math.sin(t), math.cos(t)) for t in angles]
        rings = [[self.p(u, y + v * r, d + w * r) for v, w in profile] for u in (a, b)]
        if not (left or right):
            # Scribe both ends to the underside of the deck. The higher rim
            # is shorter, just as the full-size tapered cuts would be.
            for ring in rings:
                for point in ring:
                    point.x = math.copysign((5.172 - point.y) / 0.546, point.x)
        u0 = rnd(k, 4) * 0.085
        u1 = u0 + min(0.91, (b - a) / 9)
        if k % 2:
            u0, u1 = u1, u0
        for j, (v, w) in enumerate(profile):
            i = j - 1
            v0, w0 = profile[i]
            direction = UP * (v0 + v) + self.out * (w0 + w)
            if (w0 + w) < -0.15 and (lod or not (left or right)):
                continue
            near = UP * v0 + self.out * w0
            far = UP * v + self.out * w
            # Map arc length instead of height, including nearly horizontal
            # facets. Put the UV seam on the hidden half of the log.
            start = (j + steps // 2) % steps
            t0, t1 = 1 - start / steps, 1 - (start + 1) / steps
            self.face(
                [rings[0][i], rings[1][i], rings[1][j], rings[0][j]],
                "log",
                c,
                direction,
                [(u0, t0), (u1, t0), (u1, t1), (u0, t1)],
                [near, near, far, far],
            )
        for s, ring, end in zip(SIDES, rings, (left, right)):
            if end:
                t = rnd(k, s) * math.tau
                uv = [(0.5 + 0.39 * math.cos(a + t), 0.5 + 0.44 * math.sin(a + t)) for a in angles]
                self.face(ring, "end", tint((121, 127, 146), 0.89 + 0.16 * rnd(k, s)), self.right * s, uv)

    def walls(self):
        for side, (x, z) in enumerate(((1, 0), (-1, 0), (0, -1), (0, 1))):
            self.wall(x, z)
            a, d = (3.56, 2.51) if x else (2.51, 3.56)
            base = 0.90 if x else 0.72
            # Reference shows one window centred under the long eave and one
            # in the rear gable. The unseen door must clear the runtime straps.
            door = z == 1
            u = -0.76 if door else 0
            half = 0.779 if door else 0.67
            self.beam(-a, a, 0.74, 3.61, d - 0.18, d + 0.012, "board3", (114, 111, 114), skip="bdtlr")
            for j in range(7 if x else 8):
                y = base + 0.195 + 0.384 * j
                k = 19 * side + j
                left = -a - 0.34 - 0.083 * ak.hash01(k, 1)
                right = a + 0.34 + 0.087 * ak.hash01(k, 2)
                cut = (door and y < 2.89) or (not door and 1.66 < y < 2.8)
                if cut and self.lod < 2:
                    self.log(left, u - half, y, d, k, True, False)
                    self.log(u + half, right, y, d, k + 101, False, True)
                else:
                    self.log(left, right, y, d, k, True, True)
            if z:
                self.face(
                    [self.p(-2.51, 3.54, d), self.p(2.51, 3.54, d), self.p(0, 5.17, d)],
                    "board3",
                    (104, 98, 95),
                    self.out,
                )
                for j in range(3):
                    y = 3.99 + 0.38 * j
                    a = max(0.11, (5.061 - y) / 0.55)
                    self.log(-a, a, y, d, 89 + j + side * 7, False, False)
            if door:
                self.door()
            else:
                self.window(d)

    def window(self, d):
        y0, y1 = 1.69, 2.812
        # Staggered corner courses place each opening half a log apart.
        if self.out.z:
            y0 -= 0.18
            y1 -= 0.18
        g = d + (0.212 if self.lod == 2 else 0.07)
        uv = [(0.014, 0.992), (0.986, 0.992), (0.986, 0.008), (0.014, 0.008)]
        self.face(
            [self.p(u, y, g) for u, y in [(-0.65, y0), (0.65, y0), (0.65, y1), (-0.65, y1)]],
            "glass",
            (142, 143, 146),
            self.out,
            uv,
        )
        trim = (222, 218, 212)
        skip = "btldr" if self.lod == 2 else "btd"
        for s in SIDES:
            self.beam(s * 0.66 - 0.078, s * 0.66 + 0.078, y0, y1, d + 0.025, d + 0.29, "board1", trim, skip=skip)
        for y in (y0, y1):
            self.beam(
                -0.814,
                0.814,
                y - 0.067,
                y + 0.071,
                d + 0.03,
                d + 0.346,
                "board0",
                trim,
                skip="bdlr" if self.lod else "b",
            )
        if self.lod == 0:
            self.beam(-0.027, 0.027, y0, y1, g, g + 0.044, "board0", skip="btd")
            self.beam(-0.61, 0.61, (y0 + y1) / 2 - 0.027, (y0 + y1) / 2 + 0.027, g, g + 0.04, "board0", skip="blr")
            self.beam(-0.72, 0.77, y0 + 0.06, y0 + 0.107, d + 0.165, d + 0.333, "snow", (210, 220, 231), skip="bd")

    def door(self):
        self.beam(-1.51, -0.01, 1.18, 2.84, 3.57, 3.806, "panel", (218, 204, 189), skip="bdtlr")
        for u in (-1.58, 0.06):
            self.beam(u - 0.076, u + 0.076, 1.17, 2.87, 3.56, 3.89, skip="bdt")
        self.beam(-1.73, 0.21, 2.84, 3.032, 3.55, 3.91, "board0")
        if self.lod < 2:
            for v in (0.16, 0.74):
                y = 1.18 + 1.66 * v
                self.beam(-1.46, -0.06, y, y + 0.13, 3.8, 3.844, "board2")
            self.beam(-0.412, -0.304, 1.91, 2.09, 3.8, 3.892, "plate", (82, 80, 79))
        for j in range(4 if self.lod < 2 else 2):
            h = (j + 1) * (1.18 / (4 if self.lod < 2 else 2))
            self.beam(
                -1.61,
                0.09,
                1.18 * j / (4 if self.lod < 2 else 2) - 0.012,
                h,
                3.7,
                4.84 - 0.86 * h,
                "masonry",
                (201, 197, 197),
                skip="bd",
            )

    def foundation(self):
        # The skirt descends below the snow line like the old terrain plinth.
        for side, (x, z) in enumerate(((1, 0), (-1, 0), (0, -1), (0, 1))):
            self.wall(x, z)
            half, d = (3.79, 2.735) if x else (2.735, 3.79)
            for i in range(2):
                a, b = (-half, 0) if i == 0 else (0, half)
                self.face(
                    [self.p(u, y, d) for u, y in [(a, -1), (b, -1), (b, 0.918), (a, 0.918)]],
                    "masonry",
                    (217, 212, 207),
                    self.out,
                    [(0.01, 0.97), (0.99, 0.97), (0.99, 0.24), (0.01, 0.24)],
                )
            self.beam(-half, half, 0.812, 0.939, d - 0.395, d + 0.03, "board3", skip="bdlr")
            n = 11 if self.lod == 0 else 5
            if self.lod == 2:
                for u in (-half, half):
                    self.beam(u - 0.18, u + 0.18, 0.9, 3.59, d - 0.28, d + 0.19, "board2", skip="bdt")
                continue
            # Powder on the projecting stone ledge, with pockets in the shade of
            # the bottom half-log. Stop the lip at the entrance threshold.
            last = None
            for i in range(6):
                u = half * (2 * i / 5 - 1)
                depth = 0.025 + 0.068 * ak.hash01(i, side)
                lip = [
                    self.p(u, 0.891 + depth, d - 0.131),
                    self.p(u, 0.895 + depth, d + 0.007 + depth * 0.39),
                    self.p(u, 0.876 - 0.55 * depth, d + 0.008 + depth * 0.35),
                ]
                if last and not (z == 1 and -1.65 < u < 0.66):
                    for j in range(2):
                        self.face(
                            [last[j], lip[j], lip[j + 1], last[j + 1]],
                            "snow",
                            (216, 223, 233),
                            UP if j == 0 else self.out,
                        )
                last = lip
            # Roll a drift down the masonry in three irregular rows. Each
            # station varies with wind exposure and with shelter by the steps.
            prev = None
            for i in range(n + 1):
                u = half * (2 * i / n - 1)
                h = 0.09 + 0.24 * ak.hash01(i, 121 + side) + 0.21 * math.cos(u * 0.86 + side) ** 4
                reach = 0.3 + 0.34 * ak.hash01(i + 7, side)
                if i in (0, n):
                    reach, h = 0.01, 0.15
                row = [
                    self.p(u, h, d - 0.014),
                    self.p(u, h * 0.73, d + reach * 0.47),
                    self.p(u, -0.043, d + reach),
                ]
                local = [UP, (UP + self.out * 0.6).normalized(), (UP + self.out * 0.27).normalized()]
                if prev:
                    for j in range(2):
                        self.face(
                            [prev[j], row[j], row[j + 1], prev[j + 1]],
                            "snow",
                            (225, 232, 241),
                            UP,
                            normals=[local[j], local[j], local[j + 1], local[j + 1]],
                        )
                prev = row

    def roof(self):
        ridge, pitch = 5.29, 0.546
        self.wall(0, 1)
        for sign in SIDES:
            x = 3.93 * sign
            a, b = sorted((0, x))
            self.beam(
                a,
                b,
                ridge - 0.151,
                ridge,
                -5.106,
                5.106,
                "panel",
                (171, 155, 146),
                slope=-pitch * sign,
                skip="l" if sign > 0 else "r",
            )
            # Each gable has a weathered rake and a narrow sunlit edge.
            for end in SIDES:
                q, r = sorted((5.06 * end, 5.204 * end))
                self.beam(
                    a,
                    b,
                    ridge - 0.19,
                    ridge + 0.051,
                    q,
                    r,
                    "board2",
                    (242, 235, 227),
                    slope=-pitch * sign,
                    skip="b" if end > 0 else "f",
                )
                if self.lod == 0:
                    q, r = sorted((5.2 * end, 5.22 * end))
                    self.beam(
                        a,
                        b,
                        ridge - 0.015,
                        ridge + 0.033,
                        q,
                        r,
                        "board0",
                        slope=-pitch * sign,
                        skip="bd" if end > 0 else "fd",
                    )
            # Rafter tails reach from the logs to the shadow line inside the fascia.
            if self.lod < 2:
                for z in np.linspace(-4.76, 4.76, 11 if self.lod == 0 else 7):
                    a, b = sorted((2.49 * sign, 3.97 * sign))
                    self.beam(
                        a,
                        b,
                        ridge - 0.324,
                        ridge - 0.13,
                        z - 0.084,
                        z + 0.084,
                        "board2",
                        (211, 201, 196),
                        slope=-pitch * sign,
                        skip="tl" if sign > 0 else "tr",
                    )
            self.wall(sign, 0)
            self.beam(-5.1, 5.1, 2.99, 3.15, 3.84, 3.947, "board1", skip="bt")
            self.wall(0, 1)
            self.snow(sign, ridge, pitch)
            if self.lod < 2:
                # Thin clusters at the spots where melt water leaves the fascia.
                for i, z in enumerate(
                    (-4.13, -4.04, -3.89, -2.61, -1.34, -1.22, -0.94, 0.35, 1.42, 1.54, 1.63, 1.86, 3.62, 4.37)
                ):
                    z *= sign
                    h = 0.18 + 0.324 * ak.hash01(i, sign)
                    r = 0.023 + 0.023 * ak.hash01(i, 2)
                    root = Vector((sign * 3.95, 3.147, z))
                    tip = root + Vector((0.017 * sign, -h, 0.01))
                    ring = [
                        root + Vector((r * math.sin(a), 0, r * math.cos(a)))
                        for a in (0, math.tau / 3, math.tau * 2 / 3)
                    ]
                    for j in range(3):
                        self.face(
                            [ring[j - 1], ring[j], tip],
                            "firn",
                            (186, 201, 220),
                            ring[j - 1] + ring[j] - 2 * root,
                            [(0, 0), (1, 0), (0.5, 1)],
                        )
        self.beam(
            -0.104,
            0.104,
            5.23,
            5.464,
            self.bounds[0][2],
            self.bounds[1][2],
            "board2",
            (188, 185, 179),
            skip="d",
        )

        # A purlin carries the apex above the tapered courses. Only the
        # narrow ridge-board ends project through the wind-packed cap.
        self.beam(-0.129, 0.129, 4.91, 5.16, -5.17, 5.17, "board1", skip="t")
        prev = None
        zs = (-5.199, -3.7, -0.38, 1.7, 5.179)
        for i, z in enumerate(zs):
            top = self.bounds[1][1] - (0.027 if i in (0, 4) else 0.011 if i == 1 else 0)
            width = 0.18 + 0.037 * math.sin(14.7 * i)
            row = [Vector((x, top - (0.119 if x else 0), z)) for x in (-width, 0, width)]
            if prev:
                for j in range(2):
                    self.face([prev[j], row[j], row[j + 1], prev[j + 1]], "snow", (221, 231, 239), UP)
            if i in (0, 4):
                self.face(row, "snow", (204, 216, 229), (0, 0, z))
            prev = row

    def snow(self, s, ridge, pitch):
        n = (15, 9, 4)[self.lod]
        prev = None
        for i in range(n + 1):
            z = -5.11 + 10.22 * i / n
            wind = 0.52 + 0.31 * math.sin(z * 1.6 + s) + 0.17 * math.cos(3.74 * z - s)
            variation = ak.hash01(s, i)
            end = i in (0, n)
            edge = 3.862 + wind * 0.147 + 0.061 * variation if not end else 3.858
            edge = min(4.0017, edge)
            if i == n // 2:
                edge = self.bounds[1][0]
            depth = (0.082 + 0.155 * wind + 0.097 * variation) * (0.56 if end else 1)
            rows = [
                (0, 0.204),
                (1.77, 0.185 + 0.049 * math.sin(z + s)),
                (edge - 0.275, depth + 0.016),
                (edge - 0.048, depth * 0.79),
                (edge, depth * 0.42),
                (edge - 0.013, -0.006 - 0.096 * variation**2),
            ]
            if self.lod:
                rows = [rows[j] for j in ((0, 2, 4, 5) if self.lod == 1 else (0, 4, 5))]
            row = [Vector((s * x, ridge - x * pitch + h, z)) for x, h in rows]
            if prev:
                for j in range(len(row) - 1):
                    uv = [
                        ((p.z + 5.11) / 10.22, abs(p.x) / 4.01) for p in (prev[j], row[j], row[j + 1], prev[j + 1])
                    ]
                    self.face(
                        [prev[j], row[j], row[j + 1], prev[j + 1]],
                        "snow",
                        (228, 235, 244),
                        (s if j + 2 == len(row) else 0, 1, 0),
                        uv,
                    )
            if end:
                for j in range(len(row) - 2):
                    p, q = row[j : j + 2]

                    def bottom(v):
                        return Vector((v.x, ridge - abs(v.x) * pitch - 0.011, v.z))

                    self.face([p, q, bottom(q), bottom(p)], "snow", (212, 222, 238), (0, 0, z))
            prev = row

    def save(self, path):
        m = self.mesh
        pts, normals, color, uv = map(np.array, zip(*self.vertex))
        lo, hi = self.bounds
        m.pt = np.clip(pts, lo, hi)
        m.tri = np.array(self.tri)
        m.nrm, m.uv = normals, uv
        m.col = np.c_[color, np.full(len(pts), 255)]
        m.ao = self.occlusion()
        m.doc["asset"]["generator"] = "Ironflare Alpine barn studio"
        m.save(path)
        check = eaves.M(path)
        a, b, c = check.pt[check.tri].transpose(1, 0, 2)
        area = np.cross(b - a, c - a)
        assert np.all(np.linalg.norm(area, axis=1) > 1e-7)
        assert np.all((area * check.nrm[check.tri].mean(1)).sum(1) > 0)
        packed_uv = check.uv[check.tri].astype(float)
        assert np.all(np.abs(np.linalg.det(packed_uv[:, 1:] - packed_uv[:, :1])) > 0.001)
        assert len(check.tri) <= (2432, 1466, 448)[self.lod]
        assert np.allclose(check.pt.min(0), lo, atol=check.k)
        assert np.allclose(check.pt.max(0), hi, atol=check.k)
        assert len(check.ao) == len(pts) + 1
        print(path.name, len(check.tri), len(pts), check.pt.min(0), check.pt.max(0), flush=True)

    def occlusion(self):
        m = self.mesh
        bvh = BVHTree.FromPolygons(m.pt.tolist(), self.tri, all_triangles=True)
        samples = []
        for i in range(32):
            r = math.sqrt((i + 0.5) / 32)
            samples.append((r * math.cos(i * 2.4), r * math.sin(i * 2.4), math.sqrt(1 - r * r)))
        values = [2]
        for p, normal in zip(m.pt, m.nrm):
            n = Vector(normal).normalized()
            u = n.orthogonal().normalized()
            v = u.cross(n)
            origin = Vector(p) + 0.028 * n
            hits = 0
            for x, y, z in samples:
                ray = u * x + v * y + n * z
                dist = bvh.ray_cast(origin, ray, 1.4)[3]
                if dist is not None:
                    hits += 1 - dist / 1.6
            vis = round(15 - 12 * hits / len(samples))
            dirt = round(15 * max(0, min(1, 1 - p[1] / 0.85)))
            values.append((vis << 4) | dirt)
        return np.array(values, dtype=np.uint8)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    folder = args.output / "props/alpine"
    assert folder.resolve() != SOURCE.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    for lod, filename in enumerate(NAMES):
        barn = Barn(lod)
        for part in (barn.walls, barn.foundation, barn.roof):
            part()
            print(part.__name__, len(barn.tri))
        barn.save(folder / filename)
    shutil.copyfile(SOURCE / "barn.lods", folder / "barn.lods")
    if args.draft:
        studio(folder / NAMES[0], args.output / "draft.png", width=1040)
    if args.render:
        for name, directory in [("before", SOURCE), ("after", folder)]:
            studio(directory / NAMES[0], args.output / (name + ".png"))
            studio(directory / NAMES[0], args.output / (name + "-front.png"), False)
        for lod in (1, 2):
            studio(folder / NAMES[lod], args.output / f"lod{lod}.png", width=760)


if __name__ == "__main__":
    main()
