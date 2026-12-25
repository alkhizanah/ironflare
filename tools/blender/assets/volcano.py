import math
import os
import random
import sys

sys.path.insert(0, os.environ.get("KIT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit")))

import bmesh
import bpy
import dfkit as k
from mathutils import Vector, noise

OUT = os.environ.get("OUT", "/tmp/dfkit")
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
LAYER = {"concrete": 5, "metal": 15, "corrugated": 19, "rock": 24, "cinder": 25, "stucco": 30, "plaster": 1, "trim": 1}
TILE = {"concrete": 3.0, "metal": 2.2, "corrugated": 2.0, "rock": 3.4, "cinder": 2.6, "stucco": 2.4, "plaster": 2.6, "trim": 2.6}


class Shape:
    def __init__(self, name):
        self.name = name
        self.faces = []

    def face(self, points, color, mat, smooth=False, uv=None):
        self.faces.append((points, color if isinstance(color[0], (tuple, list)) else [color] * len(points), mat, smooth, uv))

    def box(self, lo, hi, color, mat, skip=""):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        low = tuple(c * 0.72 for c in color)
        sides = {
            "s": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "n": [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
            "e": [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)],
            "w": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
        }

        for key, points in sides.items():
            if key not in skip:
                self.face(points, [low, low, color, color], mat)

        if "u" not in skip:
            self.face([(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], color, mat)

        if "d" not in skip:
            self.face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], low, mat)

    def lathe(self, centre, profile, sides, colors, mat, smooth=True, gap=None, turn=0.0):
        cx, cz = centre
        around = [turn + 2 * math.pi * i / sides for i in range(sides + 1)]
        rim = max(r for r, _ in profile)
        walk = 0.0

        for j, ((r0, y0), (r1, y1)) in enumerate(zip(profile, profile[1:])):
            step = math.hypot(r1 - r0, y1 - y0)
            c0 = colors[j] if isinstance(colors, list) else colors
            c1 = colors[j + 1] if isinstance(colors, list) else colors

            for i in range(sides):
                a, b = around[i], around[i + 1]

                if gap and gap((a + b) / 2, (y0 + y1) / 2):
                    continue

                points = [(cx + math.cos(b) * r0, y0, cz + math.sin(b) * r0), (cx + math.cos(a) * r0, y0, cz + math.sin(a) * r0), (cx + math.cos(a) * r1, y1, cz + math.sin(a) * r1), (cx + math.cos(b) * r1, y1, cz + math.sin(b) * r1)]
                tones = [c0, c0, c1, c1]
                uv = [(b * rim, walk), (a * rim, walk), (a * rim, walk + step), (b * rim, walk + step)]

                if r0 < 0.001:
                    points, tones, uv = points[1:], tones[1:], uv[1:]
                elif r1 < 0.001:
                    points, tones, uv = points[:3], tones[:3], uv[:3]

                self.face(points, tones, mat, smooth, uv)

            walk += step

    def tube(self, path, radius, sides, color, mat, bands=None, axis=None):
        rows = []
        walk = 0.0

        for i, p in enumerate(path):
            p = Vector(p)
            back = Vector(path[max(i - 1, 0)])
            ahead = Vector(path[min(i + 1, len(path) - 1)])
            along = (ahead - back).normalized()
            side = along.cross(Vector((0, 1, 0)))
            side = Vector(axis) if axis else side.normalized()
            up = side.cross(along).normalized()
            walk += (p - back).length
            wide = radius * (bands[i] if bands else 1)
            row = []

            for s in range(sides + 1):
                a = 2 * math.pi * s / sides
                out = side * math.cos(a) + up * math.sin(a)
                shade = 0.70 + 0.30 * max(0.0, 0.5 + 0.5 * out.y)
                row.append((p + out * wide, tuple(c * shade for c in color), (a * radius, walk)))

            rows.append(row)

        for low, high in zip(rows, rows[1:]):
            for s in range(sides):
                corners = [low[s], high[s], high[s + 1], low[s + 1]]
                self.face([c[0] for c in corners], [c[1] for c in corners], mat, True, [c[2] for c in corners])

    def build(self):
        me = bpy.data.meshes.new(self.name)
        bm = bmesh.new()
        col = bm.loops.layers.float_color.new("Col")
        uvs = bm.loops.layers.uv.new("UVMap")
        seen = {}

        for points, colors, mat, smooth, uv in self.faces:
            points = [Vector(p) for p in points]
            normal = (points[1] - points[0]).cross(points[2] - points[0])

            if normal.length < 1e-6:
                continue

            verts = []

            for p in points:
                key = (round(p.x, 3), round(p.y, 3), round(p.z, 3))

                if key not in seen:
                    seen[key] = bm.verts.new((p.x, -p.z, p.y))

                verts.append(seen[key])

            if len(set(verts)) < 3:
                continue

            try:
                face = bm.faces.new(verts)
            except ValueError:
                continue

            face.smooth = smooth
            axis = max(range(3), key=lambda i: abs(normal[i]))
            code = (LAYER[mat] * 2) / 64.0

            for loop, p, c, i in zip(face.loops, points, colors, range(len(points))):
                loop[col] = (min(c[0], 1), min(c[1], 1), min(c[2], 1), code)
                u, v = uv[i] if uv else ((p.x, p.z) if axis == 1 else (p.z, p.y) if axis == 0 else (p.x, p.y))
                loop[uvs].uv = (u / TILE[mat] / 64, v / TILE[mat] / 64)

        bm.to_mesh(me)
        bm.free()
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
        me.set_sharp_from_angle(angle=math.radians(180 if getattr(self, "soft", False) else 40))
        me.validate()
        mat = bpy.data.materials.new("kit")
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1)
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
        me.materials.append(mat)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)

        return ob


def rgb(r, g, b):
    return (r / 255, g / 255, b / 255)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def save(name, levels, errors):
    if ONLY and name not in ONLY:
        return

    for i, make in enumerate(levels):
        k.reset()
        stem = name if i == 0 else f"{name}.lod{i}"
        ob = make(Shape(stem)).build()
        lo = [min(v.co[a] for v in ob.data.vertices) for a in range(3)]
        hi = [max(v.co[a] for v in ob.data.vertices) for a in range(3)]
        print(f"STATS {stem} tris {k.stats(ob)['tris']} min {lo[0]:.3f} {lo[2]:.3f} {-hi[1]:.3f} max {hi[0]:.3f} {hi[2]:.3f} {-lo[1]:.3f}")
        k.export(ob, os.path.join(OUT, stem + ".glb"))

        if os.environ.get("SHEET") and i == 0:
            k.preview([ob], os.path.join(OUT, stem + "_sheet.png"), res=560)

    if errors:
        with open(os.path.join(OUT, name + ".lods"), "w") as f:
            f.write(" ".join(f"{e:.5f}" for e in errors) + "\n")


DARK = rgb(37, 41, 53)
WARM = rgb(50, 50, 56)
TOP = rgb(72, 75, 82)
MOSS = rgb(74, 82, 46)
WET = rgb(17, 19, 26)


def hexes(shape, r, inside, height, foot, seed, wet=None, moss=0.0, tilt=0.16, level=None):
    rnd = random.Random(seed)
    cells = {}

    for q in range(-14, 15):
        for s in range(-14, 15):
            x = r * math.sqrt(3) * (q + s / 2)
            z = r * 1.5 * s

            if inside(x, z):
                h = height(x, z, rnd)

                if h > foot + 0.2:
                    lean = (rnd.uniform(-tilt, tilt), rnd.uniform(-tilt, tilt))
                    cells[(q, s)] = (x, z, h, rnd.random(), (0, 0) if level is not None and z < level else lean)

    def corner(x, z):
        key = Vector((round(x, 2) * 1.7 + seed, round(z, 2) * 1.7, 3))
        pull = noise.noise_vector(key) * r * 0.22

        return x + pull.x, z + pull.z

    beyond = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]

    for (q, s), (x, z, h, tone, lean) in cells.items():
        ring = []

        for i in range(6):
            a = math.radians(60 * i - 30)
            px, pz = corner(x + math.cos(a) * r, z + math.sin(a) * r)
            top = h + (px - x) * lean[0] + (pz - z) * lean[1]
            ring.append((px, top, pz))

        body = mix(DARK, WARM, tone * 0.8)
        body = tuple(c * (0.78 + 0.36 * tone) for c in body)
        cap = mix(TOP, body, 0.25 + 0.4 * tone)

        if moss and tone < moss:
            cap = mix(MOSS, cap, 0.25)

        if wet is not None and h < wet + 1.5:
            cap = mix(WET, cap, 0.35)

        self_top = [ring[i] for i in (5, 4, 3, 2, 1, 0)]
        shape.face(self_top, [tuple(c * (0.9 + 0.2 * rnd.random()) for c in cap) for _ in range(6)], "rock")

        for i, (dq, ds) in enumerate(beyond):
            other = cells.get((q + dq, s + ds))

            a, b = ring[i], ring[(i + 1) % 6]
            base = foot

            if other is not None:
                ox, oz, oh, _, olean = other
                near = [oh + (p[0] - ox) * olean[0] + (p[2] - oz) * olean[1] for p in (a, b)]

                if near[0] >= a[1] - 0.01 and near[1] >= b[1] - 0.01:
                    continue

                base = min(near[0], near[1], a[1], b[1]) - 0.05

            low = tuple(c * (0.46 if other else 0.62) for c in body)

            if wet is not None:
                damp = tuple(c * 0.9 for c in WET)
                marks = [base] + [y for y in (wet - 1.4, wet + 3.4) if base + 0.3 < y < min(a[1], b[1]) - 0.3]
                tint = lambda y: mix(mix(damp, body, 0.12), body, max(0.0, min(1.0, (y - wet + 1.4) / 4.8)))

                for lo, hi in zip(marks, marks[1:]):
                    shape.face([(b[0], lo, b[2]), (a[0], lo, a[2]), (a[0], hi, a[2]), (b[0], hi, b[2])], [tint(lo)] * 2 + [tint(hi)] * 2, "rock")

                shape.face([(b[0], marks[-1], b[2]), (a[0], marks[-1], a[2]), a, b], [tint(marks[-1])] * 2 + [tint(a[1]), tint(b[1])], "rock")
            else:
                shape.face([(b[0], base, b[2]), (a[0], base, a[2]), a, b], [low, low, body, body], "rock")

    return shape


def prisms(shape, r, inside, height, foot, seed, wet=None, moss=0.0, tilt=0.1, gap=1.15, grooves=True, joints_from=None):
    rnd = random.Random(seed)
    cells = {}
    n = 40

    for q in range(-n, n + 1):
        for s in range(-n, n + 1):
            x = r * math.sqrt(3) * (q + s / 2)
            z = r * 1.5 * s

            if inside(x, z):
                h = height(x, z, rnd)

                if h > foot + 0.2:
                    cells[(q, s)] = (x, z, h, rnd.random(), (rnd.uniform(-tilt, tilt), rnd.uniform(-tilt, tilt)))

    def corner(x, z):
        key = Vector((round(x, 2) * 1.7 + seed, round(z, 2) * 1.7, 3))
        pull = noise.noise_vector(key) * r * 0.36

        return x + pull.x, z + pull.z

    beyond = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
    damp = tuple(c * 0.9 for c in WET)

    for (q, s), (x, z, h, tone, lean) in cells.items():
        own = random.Random(q * 971 + s * 37 + seed)
        ring = []

        for i in range(6):
            a = math.radians(60 * i - 30)
            px, pz = corner(x + math.cos(a) * r, z + math.sin(a) * r)
            top = h + (px - x) * lean[0] + (pz - z) * lean[1] - (own.uniform(0.1, 0.5) * r if own.random() < 0.16 else 0)
            ring.append((px, top, pz))

        body = mix(DARK, WARM, tone * 0.8)
        body = tuple(c * (0.80 + 0.34 * tone) for c in body)
        cap = mix(TOP, body, 0.25 + 0.4 * tone)

        if moss and tone < moss:
            cap = mix(MOSS, cap, 0.25)

        if wet is not None and h < wet + 1.5:
            cap = mix(WET, cap, 0.35)

        tint = (lambda y: mix(mix(damp, body, 0.12), body, max(0.0, min(1.0, (y - wet + 1.4) / 4.8)))) if wet is not None else (lambda y: body)
        mid = (x, h + 0.05 * r, z)
        lip = [(x + (p[0] - x) * 0.84, p[1] + 0.07 * r, z + (p[2] - z) * 0.84) for p in ring]
        edge = tuple(min(1, c * 1.22) for c in cap)

        for i in range(6):
            j = (i + 1) % 6
            shape.face([mid, lip[j], lip[i]], [tuple(c * 0.86 for c in cap), cap, cap], "rock")
            shape.face([lip[i], lip[j], ring[j], ring[i]], [edge, edge, cap, cap], "rock")

        joints = []
        y = (foot if joints_from is None else joints_from) + own.uniform(0.2, 1.0) * gap

        while y < h - 0.35 * gap:
            joints.append(y)
            y += own.uniform(0.7, 1.7) * gap

        shades = [own.uniform(0.86, 1.14) for _ in range(len(joints) + 1)]
        slips = [(own.uniform(-0.035, 0.035) * r, own.uniform(-0.035, 0.035) * r) for _ in range(len(joints) + 1)]

        for i, (dq, ds) in enumerate(beyond):
            other = cells.get((q + dq, s + ds))

            a, b = ring[i], ring[(i + 1) % 6]
            base = foot if other is None else other[2] - 0.5 * r - 0.3
            roof = min(a[1], b[1])

            if base >= roof - 0.03:
                continue

            wide = math.hypot(b[0] - a[0], b[2] - a[2]) or 1
            out = ((b[2] - a[2]) / wide, -(b[0] - a[0]) / wide)

            if out[0] * (a[0] - x) + out[1] * (a[2] - z) < 0:
                out = (-out[0], -out[1])

            def row(y, k, slip, shade):
                here = []

                for t, push in ((0, 0), (0.17, 1), (0.83, 1), (1, 0)):
                    give = push * k * 0.105 * r
                    here.append((a[0] + (b[0] - a[0]) * t + out[0] * give + slip[0] * push, y if y is not None else a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t + out[1] * give + slip[1] * push))

                deep = 0.5 if k < 0.5 else 1.0

                return here, [tuple(c * shade * deep * (0.62 if t in (0, 3) else 1) for c in tint(here[t][1])) for t in range(4)]

            marks = [y for y in joints if base + 0.12 < y < roof - 0.12] if grooves else []
            first = sum(1 for y in joints if y <= base + 0.12) if grooves else 0
            rows = [row(base, 1, slips[first] if grooves else (0, 0), shades[first] if grooves else 1)]
            crack = 0.045 * gap

            for n_, y in enumerate(marks):
                g = first + n_
                rows.append(row(y - crack, 1, slips[g], shades[g]))
                rows.append(row(y, 0.2, (0, 0), 0.62))
                rows.append(row(y + crack, 1, slips[g + 1], shades[g + 1]))

            last = first + len(marks)
            rows.append(row(None, 1, (0, 0), shades[last] if grooves else 1))

            for (p0, c0), (p1, c1) in zip(rows, rows[1:]):
                for t in range(3):
                    shape.face([p0[t + 1], p0[t], p1[t], p1[t + 1]], [c0[t + 1], c0[t], c1[t], c1[t + 1]], "rock")

    return shape


SHELF = -6.6


def cliff(r, seed, reach=5.2, fine=None):
    def make(shape):
        def height(x, z, rnd):
            back = (1.9 - z) / 3.8

            if z < -1.9 and fine is None:
                return 11.4 + 0.3 * round(1.6 * noise.noise(Vector((x * 0.3, z * 0.3, seed))))

            if z < -1.9:
                return 11.5 + 0.35 * noise.noise(Vector((x * 0.42, z * 0.3, seed))) + rnd.uniform(-0.2, 0.2)

            broken = noise.noise(Vector((x * 0.42, z * 0.3, seed)))

            return 4.4 + 7.2 * min(1, max(0, back * 1.9 + broken * 0.9)) + rnd.uniform(-0.7, 0.7)

        if fine is not None:
            return prisms(shape, r, lambda x, z: abs(x) < reach and SHELF < z < 1.9, height, -12, seed, moss=0.24, grooves=fine, joints_from=-7)

        return hexes(shape, r, lambda x, z: abs(x) < reach and SHELF < z < 1.9, height, -12, seed, moss=0.24, level=-1.9)

    return make


def steps(r, seed, fine=None):
    def make(shape):
        def height(x, z, rnd):
            away = math.hypot(x * 0.86, z * 1.1) + noise.noise(Vector((x * 0.5, z * 0.5, seed))) * 1.1

            return max(-0.9, 3.1 * (1 - away / 3.9)) + rnd.uniform(-0.3, 0.36)

        if fine is not None:
            return prisms(shape, r, lambda x, z: math.hypot(x * 0.86, z * 1.1) < 3.7, height, -6, seed, moss=0.12, gap=0.8, grooves=fine, joints_from=-1.6)

        return hexes(shape, r, lambda x, z: math.hypot(x * 0.86, z * 1.1) < 3.7, height, -6, seed, moss=0.12, tilt=0.1)

    return make


def stack(r, seed, peaks, wide, fine=None):
    def make(shape):
        def height(x, z, rnd):
            best = -9.0

            for px, pz, tall, reach in peaks:
                d = math.hypot(x - px, z - pz) / reach
                ledge = noise.noise(Vector((x * 0.16, z * 0.16, seed)))
                h = tall * (1 - max(0.0, d + ledge * 0.35 - 0.16) ** 1.5) if d < 1.5 else -9
                best = max(best, h)

            return best + rnd.uniform(-0.055, 0.05) * max(best, 6)

        if fine is not None:
            return prisms(shape, r, lambda x, z: math.hypot(x, z) < wide, height, -23, seed, wet=2.4, moss=0.3, tilt=0.3, gap=1.7, grooves=fine, joints_from=-6)

        return hexes(shape, r, lambda x, z: math.hypot(x, z) < wide, height, -23, seed, wet=2.4, moss=0.3, tilt=0.42)

    return make


def pillow(shape, x, z, turn, long, wide, tall, sides, rings, seed):
    c, d = math.cos(turn), math.sin(turn)

    def spot(j, i):
        u = j / rings
        a = 2 * math.pi * (i % sides) / sides
        rise = math.sin(u * math.pi / 2)
        out = max(0.0, math.cos(u * math.pi / 2)) ** 0.62
        px, pz = math.cos(a) * out * long, math.sin(a) * out * wide
        bump = 1 + 0.13 * noise.noise(Vector((px * 0.9 + seed, pz * 0.9, seed * 1.7)))
        px, pz = px * bump, pz * bump
        n = 0.5 + 0.5 * noise.noise(Vector((px * 0.8, pz * 0.8, seed + 4)))
        rope = 0.5 + 0.5 * math.sin((px + 0.5 * pz * pz / wide) * 5.2 / (long / 2.4) + seed)
        base = mix(rgb(32, 34, 41), rgb(52, 48, 50), n)
        lit = (0.62 + 0.5 * rope) * (0.48 + 0.62 * min(1.0, u * 1.8))

        return (x + px * c - pz * d, -0.6 + (tall + 0.6) * rise * (1 + 0.08 * (rope - 0.5)), z + px * d + pz * c), tuple(v * lit for v in base)

    for j in range(rings):
        for i in range(sides):
            quad = [spot(j, i + 1), spot(j, i), spot(j + 1, i), spot(j + 1, i + 1)]
            quad = quad[:3] if j == rings - 1 else quad
            shape.face([q[0] for q in quad], [q[1] for q in quad], "rock", True)


def crust(full, seed):
    def make(shape):
        rnd = random.Random(seed)
        shape.soft = True

        for i in range(11):
            x, z = rnd.uniform(-3.1, 3.1), rnd.uniform(-2.1, 2.1)
            deep = max(0.0, 1 - (x / 4.2) ** 2 - (z / 3.0) ** 2)
            long, wide = rnd.uniform(1.5, 2.3), rnd.uniform(1.1, 1.6)
            tall, lean = 0.45 + 1.15 * deep * rnd.uniform(0.7, 1.0), rnd.uniform(-0.55, 0.55)

            if full or i % 2 == 0:
                pillow(shape, x, z, lean, long * (1 if full else 1.25), wide * (1 if full else 1.25), tall, 10 if full else 6, 3 if full else 2, seed + i)

        return shape

    return make


SHELL = rgb(222, 224, 220)
SEAM = rgb(168, 174, 176)
STEEL = rgb(112, 118, 122)
IRON = rgb(66, 70, 74)
VOID = rgb(24, 26, 30)


def dome(sides, rings, full):
    def make(shape):
        R = 7.4
        slit = 1.35

        shape.lathe((0, 0), [(7.75, 0), (7.75, 1.0), (7.5, 1.25)], sides, [SEAM, SHELL, SHELL], "metal")

        rows = [(R * math.cos(t * math.pi / 2), 1.25 + R * math.sin(t * math.pi / 2)) for t in [j / rings for j in range(rings + 1)]]
        rows[-1] = (0.0, 1.25 + R)

        for j, ((r0, y0), (r1, y1)) in enumerate(zip(rows, rows[1:])):
            for i in range(sides):
                a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
                quad = [(math.cos(b) * r0, y0, math.sin(b) * r0), (math.cos(a) * r0, y0, math.sin(a) * r0), (math.cos(a) * r1, y1, math.sin(a) * r1), (math.cos(b) * r1, y1, math.sin(b) * r1)]
                quad = quad[:3] if j == rings - 1 else quad
                panel = 1.0 - 0.045 * (i // 2 % 2) - 0.06 * (1 - j / rings)
                shape.face(quad, tuple(c * panel for c in SHELL), "metal", True)

        steps_n = 14 if full else 7

        def arc(t, out, x):
            a = math.radians(9) + t * math.radians(102)
            d = math.sqrt((R + out) ** 2 - (slit * slit if abs(x) > slit else 0))

            return (x, 1.25 + math.sin(a) * d, math.cos(a) * d)

        for s in range(steps_n):
            t0, t1 = s / steps_n, (s + 1) / steps_n
            shape.face([arc(t0, 0.05, -slit), arc(t0, 0.05, slit), arc(t1, 0.05, slit), arc(t1, 0.05, -slit)], mix(VOID, IRON, 0.25 * abs(t0 - 0.4)), "metal", True)

            for side in (-1, 1):
                x0, x1 = side * slit, side * (slit + 0.42)
                lo, hi = min(x0, x1), max(x0, x1)
                shape.face([arc(t0, 0.62, lo), arc(t0, 0.62, hi), arc(t1, 0.62, hi), arc(t1, 0.62, lo)], SEAM, "metal", True)
                inner = [arc(t0, 0.0, x0), arc(t0, 0.62, x0), arc(t1, 0.62, x0), arc(t1, 0.0, x0)]
                outer = [arc(t0, -0.12, x1), arc(t0, 0.62, x1), arc(t1, 0.62, x1), arc(t1, -0.12, x1)]
                shape.face(inner if side < 0 else inner[::-1], IRON, "metal")
                shape.face(outer[::-1] if side < 0 else outer, STEEL, "metal")

        for t, sign in ((0.0, 1), (1.0, -1)):
            quad = [arc(t, -0.12, -slit - 0.42), arc(t, -0.12, slit + 0.42), arc(t, 0.62, slit + 0.42), arc(t, 0.62, -slit - 0.42)]
            shape.face(quad if sign > 0 else quad[::-1], SEAM, "metal")

        aim = Vector((0, math.sin(math.radians(48)), math.cos(math.radians(48))))
        start = Vector((0, 1.25, 0)) + aim * 5.6
        path = [tuple(start + aim * d) for d in ((0, 1.9, 1.9, 3.0) if full else (0, 3.0))]
        shape.tube(path, 0.78, 14 if full else 8, rgb(196, 200, 204), "metal", [0.9, 0.9, 1.0, 1.0] if full else None)
        tip = start + aim * 2.94
        side = Vector((1, 0, 0))
        up = side.cross(aim)
        rim = [tuple(tip + (side * math.cos(a) + up * math.sin(a)) * 0.74) for a in [2 * math.pi * i / 10 for i in range(10)]]
        shape.face(rim[::-1], VOID, "metal")

        return shape

    return make


CLAD = rgb(196, 200, 202)
BAND = rgb(134, 140, 144)


def saddle(shape, x, z, high, wide=1.15):
    shape.box((x - 0.55, -2.2, z - wide - 0.2), (x + 0.55, 0.22, z + wide + 0.2), rgb(134, 132, 126), "concrete", "d")
    shape.box((x - 0.12, 0.22, z - wide), (x + 0.12, high - 0.46, z - wide + 0.24), STEEL, "metal", "du")
    shape.box((x - 0.12, 0.22, z + wide - 0.24), (x + 0.12, high - 0.46, z + wide), STEEL, "metal", "du")
    shape.box((x - 0.16, high - 0.68, z - wide - 0.1), (x + 0.16, high - 0.44, z + wide + 0.1), STEEL, "metal")


def clad(points, every):
    path, bands = [], []

    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / every))

        for i in range(n):
            p = a + (b - a) * (i / n)

            if every < 50 and i > 0:
                ahead = (b - a).normalized() * 0.09
                path += [p - ahead, p - ahead, p + ahead, p + ahead]
                bands += [1, 1.09, 1.09, 1]
            else:
                path.append(p)
                bands.append(1)

    path.append(Vector(points[-1]))
    bands.append(1)

    return [tuple(p) for p in path], bands


def pipes(sides, every, points, feet, high=1.5):
    def make(shape):
        for o in (-0.6, 0.6):
            path, bands = clad([(p[0], p[1], p[2] + o) for p in points], every)
            shape.tube(path, 0.43, sides, CLAD, "metal", bands)

        for x in feet:
            saddle(shape, x, 0, high)

        return shape

    return make


def rounded(points, radius, n):
    out = [points[0]]

    for a, b, c in zip(points, points[1:], points[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        p = b + (a - b).normalized() * radius
        q = b + (c - b).normalized() * radius

        for i in range(n + 1):
            t = i / n
            out.append(tuple(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t))

    out.append(points[-1])

    return out


def gate(sides, n):
    points = rounded([(-9, 1.5, 0), (-5.4, 1.5, 0), (-5.4, 6.2, 0), (5.4, 6.2, 0), (5.4, 1.5, 0), (9, 1.5, 0)], 0.95, n)

    def make(shape):
        for o in (-0.6, 0.6):
            shape.tube([(p[0], p[1], o) for p in points], 0.43, sides, CLAD, "metal", None, (0, 0, 1))

            for x in (-5.4, 5.4):
                for y in (2.7, 4.9):
                    if sides > 8:
                        shape.lathe((x, o), [(0.44, y), (0.52, y), (0.52, y + 0.18), (0.44, y + 0.18)], sides, BAND, "metal")

        for x in (-7.7, 7.7):
            saddle(shape, x, 0, 1.5)

        for x in (-5.4, 5.4):
            shape.box((x - 0.5, -2.2, -1.1), (x + 0.5, 0.6, 1.1), rgb(134, 132, 126), "concrete", "d")

        return shape

    return make


def elbow(sides, n):
    def make(shape):
        for o in (-0.6, 0.6):
            r = 3.0 + o
            path = [(-3.0, 1.5, o)] + [(-3.0 + 0 + math.sin(t) * r, 1.5, 3.0 - math.cos(t) * r) for t in [math.pi / 2 * i / n for i in range(1, n + 1)]]
            path[0] = (-3.0, 1.5, 3.0 - r)
            shape.tube(path, 0.43, sides, CLAD, "metal")

        shape.box((-1.6, -2.2, 0.0), (0.2, 0.7, 1.8), rgb(134, 132, 126), "concrete", "d")
        shape.box((-1.4, 0.7, 0.2), (0.0, 1.06, 1.6), STEEL, "metal", "d")

        return shape

    return make


def vessel(shape, x, z, r, tall, sides, base=1.1):
    curve = [(r * 0.55, base - 0.45), (r * 0.9, base - 0.2), (r, base), (r, base + tall * 0.33), (r * 1.03, base + tall * 0.33), (r * 1.03, base + tall * 0.33 + 0.2), (r, base + tall * 0.33 + 0.2), (r, base + tall), (r * 0.9, base + tall + r * 0.28), (r * 0.55, base + tall + r * 0.48), (0, base + tall + r * 0.56)]
    curve = curve if sides > 10 else [curve[0], curve[2], curve[7], curve[9], curve[10]]
    shape.lathe((x, z), curve, sides, [mix(BAND, CLAD, min(1, i / 3)) for i in range(len(curve))], "metal")

    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        px, pz = x + math.cos(a) * r * 0.86, z + math.sin(a) * r * 0.86
        shape.box((px - 0.11, -0.2, pz - 0.11), (px + 0.11, base + 0.3, pz + 0.11), STEEL, "metal", "du")


def separators(sides, full):
    def make(shape):
        shape.box((-4.6, -2.2, -2.4), (4.6, 0.3, 2.4), rgb(136, 134, 128), "concrete", "d")
        vessel(shape, -2.5, 0, 1.55, 7.2, sides)
        vessel(shape, 2.0, 0, 1.25, 5.4, sides)
        tie = rounded([(-2.5, 8.9, 0), (-2.5, 10.2, 0), (2.0, 10.2, 0), (2.0, 6.9, 0)], 0.7, 4 if full else 1)
        shape.tube(tie, 0.3, sides // 2 + 1, CLAD, "metal", None, (0, 0, 1))
        shape.tube([(2.9, 3.4, 0), (4.6, 3.4, 0)], 0.26, sides // 2 + 1, CLAD, "metal")

        if full:
            for h in range(13):
                y = 1.2 + h * 0.55
                shape.box((-4.4, y, -0.3), (-4.33, y + 0.05, 0.3), IRON, "metal")

            for z in (-0.32, 0.32):
                shape.box((-4.42, 0.3, z - 0.035), (-4.3, 8.9, z + 0.035), IRON, "metal", "d")

            shape.box((-4.6, 7.3, -1.2), (-3.6, 7.4, 1.2), STEEL, "corrugated")

            for z in (-1.18, 1.18):
                shape.box((-4.6, 8.3, z - 0.03), (-3.6, 8.36, z + 0.03), rgb(206, 158, 56), "metal")
                shape.box((-4.6, 7.4, z - 0.03), (-4.53, 8.36, z + 0.03), rgb(206, 158, 56), "metal", "d")

            shape.lathe((2.0, 0), [(1.3, 4.0), (1.42, 4.0), (1.42, 4.16), (1.3, 4.16)], sides, STEEL, "metal")

        return shape

    return make


def silencer(sides, full):
    def make(shape):
        shape.box((-3.2, -2.2, -1.9), (3.2, 0.35, 1.9), rgb(126, 122, 114), "concrete", "d")

        for x in (-1.55, 1.55):
            wall = [(1.45, 0.35), (1.45, 5.6), (1.36, 5.9), (1.14, 5.9), (1.14, 4.6)]
            tones = [rgb(118, 112, 104), rgb(158, 156, 150), rgb(188, 186, 180), rgb(150, 148, 144), VOID]
            shape.lathe((x, 0), wall, sides, tones, "concrete")
            shape.lathe((x, 0), [(1.14, 4.6), (0, 4.6)], sides, VOID, "metal")

            if full:
                for y in (1.6, 3.4):
                    shape.lathe((x, 0), [(1.45, y), (1.52, y), (1.52, y + 0.16), (1.45, y + 0.16)], sides, STEEL, "metal")

        shape.tube([(0, 1.6, -1.2), (0, 1.6, -3.4)], 0.34, sides // 2 + 1, CLAD, "metal")

        return shape

    return make


def cooling(sides, full):
    def make(shape):
        wide, deep, tall = 15.0, 5.0, 7.4
        slats = rgb(96, 128, 134)
        frame = rgb(148, 156, 158)

        shape.box((-wide - 0.4, -2.4, -deep - 0.4), (wide + 0.4, 1.2, deep + 0.4), rgb(138, 136, 130), "concrete", "d")

        for z, sign in ((deep, 1), (-deep, -1)):
            n = 5 if full else 1

            for i in range(n):
                y0 = 1.2 + 3.4 * i / n
                y1 = 1.2 + 3.4 * (i + 1) / n
                lean = 0.42 if full else 0
                quad = [(-wide, y0, z + sign * lean), (wide, y0, z + sign * lean), (wide, y1, z), (-wide, y1, z)]
                shape.face(quad if sign > 0 else quad[::-1], [mix(slats, frame, 0.2)] * 2 + [tuple(c * 0.5 for c in slats)] * 2, "corrugated")

            quad = [(-wide, 4.6, z), (wide, 4.6, z), (wide, tall, z), (-wide, tall, z)]
            shape.face(quad if sign > 0 else quad[::-1], [slats] * 2 + [mix(slats, frame, 0.35)] * 2, "corrugated")

            if full:
                for x in (-15, -5, 5, 15):
                    shape.box((x - 0.22, 1.2, min(z, z + sign * 0.5)), (x + 0.22, tall + 0.2, max(z, z + sign * 0.5)), frame, "metal", "d")

                shape.box((-wide - 0.22, 4.45, min(z, z + sign * 0.52)), (wide + 0.22, 4.75, max(z, z + sign * 0.52)), frame, "metal")

        for x, sign in ((wide, 1), (-wide, -1)):
            quad = [(x, 1.2, deep), (x, 1.2, -deep), (x, tall, -deep), (x, tall, deep)]
            shape.face(quad if sign > 0 else quad[::-1], [tuple(c * 0.8 for c in slats)] * 2 + [slats] * 2, "corrugated")

        shape.box((-wide - 0.3, tall, -deep - 0.6), (wide + 0.3, tall + 0.3, deep + 0.6), frame, "metal")

        for x in (-10, 0, 10):
            shroud = [(3.7, tall + 0.3), (3.3, tall + 1.0), (3.2, tall + 1.7), (3.5, tall + 2.7), (3.36, tall + 2.7), (3.06, tall + 1.6)]
            tones = [tuple(c * 0.8 for c in frame), frame, frame, mix(frame, SHELL, 0.5), frame, VOID]
            shape.lathe((x, 0), shroud, sides, tones, "metal")
            shape.lathe((x, 0), [(3.06, tall + 1.6), (0, tall + 1.6)], sides, VOID, "metal")

            if full:
                for b in range(6):
                    a = b * math.pi / 3 + x
                    c, s = math.cos(a), math.sin(a)
                    root = [(x + c * 0.4 - s * 0.22, tall + 1.78, s * 0.4 + c * 0.22), (x + c * 0.4 + s * 0.22, tall + 1.92, s * 0.4 - c * 0.22)]
                    tip = [(x + c * 2.95 + s * 0.42, tall + 1.92, s * 2.95 - c * 0.42), (x + c * 2.95 - s * 0.42, tall + 1.74, s * 2.95 + c * 0.42)]
                    shape.face([root[0], tip[1], tip[0], root[1]], rgb(150, 156, 158), "metal")

                shape.lathe((x, 0), [(0.5, tall + 1.6), (0.5, tall + 2.05), (0, tall + 2.2)], 8, STEEL, "metal")

        if full:
            rail = rgb(206, 158, 56)

            for z in (-deep - 0.5, deep + 0.5):
                shape.box((-wide, tall + 1.2, z - 0.035), (wide, tall + 1.27, z + 0.035), rail, "metal")

                for i in range(13):
                    x = -wide + i * 2.5
                    shape.box((x - 0.035, tall + 0.3, z - 0.035), (x + 0.035, tall + 1.2, z + 0.035), rail, "metal", "du")

        return shape

    return make


def well(sides, full):
    def make(shape):
        shape.box((-2.2, -1.8, -2.2), (2.2, 0.3, 2.2), rgb(132, 128, 120), "concrete", "d")
        body = [(0.7, 0.3), (0.7, 0.6), (0.34, 0.62), (0.34, 1.3), (0.62, 1.32), (0.62, 1.56), (0.34, 1.58), (0.4, 2.2), (0.62, 2.22), (0.62, 2.46), (0.3, 2.48), (0.3, 3.1), (0, 3.2)]
        shape.lathe((0, 0), body if full else [body[0], body[3], body[11], body[12]], sides, rgb(188, 84, 44), "metal")
        shape.tube([(-1.5, 1.9, 0), (1.5, 1.9, 0)], 0.24, sides, rgb(188, 84, 44), "metal")

        if full:
            for x in (-1.5, 1.5):
                shape.tube([(x - 0.09, 1.9, 0), (x - 0.09, 1.9, 0), (x + 0.09, 1.9, 0), (x + 0.09, 1.9, 0)], 0.42, sides, STEEL, "metal", [0.1, 1, 1, 0.1])

            shape.lathe((0, 0), [(0.05, 3.1), (0.05, 3.6)], 6, STEEL, "metal")
            shape.lathe((0, 0), [(0.4, 3.52), (0.5, 3.56), (0.5, 3.62), (0.4, 3.62), (0.4, 3.52)], 12, rgb(60, 104, 128), "metal")

        return shape

    return make


ROPE = [(-88, 36.0), (-46, 31.9), (0, 0.0), (54, -20.5), (112, -33.8)]
RUSTED = rgb(126, 74, 46)
SULPHUR = rgb(196, 158, 52)


def cableway(full):
    def make(shape):
        legs = 1.5
        head = 12.6

        for z, y in ROPE:
            for sx in (-1, 1):
                for sz in (-1, 1):
                    shape.tube([(sx * legs, y - 3, z + sz * legs), (sx * 0.32, y + head, z + sz * 0.32)], 0.13 if full else 0.16, 4, RUSTED, "metal")

            for a, b in ((0.16, 0.38), (0.38, 0.58), (0.58, 0.76), (0.76, 0.9)) if full else ((0.2, 0.75),):
                ra, rb = legs + (0.32 - legs) * (a * head + 3) / (head + 3), legs + (0.32 - legs) * (b * head + 3) / (head + 3)
                ya, yb = y + a * head, y + b * head

                for side in (-1, 1):
                    shape.tube([(-ra, ya, z + side * ra), (rb, yb, z + side * rb)], 0.06, 3, RUSTED, "metal")
                    shape.tube([(side * ra, ya, z + ra), (side * rb, yb, z - rb)], 0.06, 3, RUSTED, "metal")

            shape.box((-2.7, y + head, z - 0.2), (2.7, y + head + 0.32, z + 0.2), STEEL, "metal")

            if full:
                shape.box((-1.9, y - 1.4, z - 1.9), (1.9, y + 0.18, z + 1.9), rgb(120, 114, 104), "concrete", "d")

                for o in (-2.2, 2.2):
                    for w in (-0.42, 0.42):
                        ring = [(o, y + head + 0.5 + math.sin(math.pi * 2 * i / 8) * 0.3, z + w + math.cos(math.pi * 2 * i / 8) * 0.3) for i in range(8)]
                        shape.face([(q[0] + 0.09, q[1], q[2]) for q in reversed(ring)], IRON, "metal")
                        shape.face([(q[0] - 0.09, q[1], q[2]) for q in ring], IRON, "metal")

        for n, ((z0, y0), (z1, y1)) in enumerate(zip(ROPE, ROPE[1:])):
            steps = 12 if full else 6

            def rope(t):
                return (y0 + (y1 - y0) * t + head + 0.8 - 3.2 * 4 * t * (1 - t), z0 + (z1 - z0) * t)

            for o in (-2.2, 2.2):
                shape.tube([(o, *rope(i / steps)) for i in range(steps + 1)], 0.055 if full else 0.085, 4 if full else 3, IRON, "metal")
                y, z = rope(0.34 if o < 0 else 0.68)
                y -= 0.1

                if full:
                    shape.box((o - 0.05, y - 1.5, z - 0.05), (o + 0.05, y + 0.12, z + 0.05), IRON, "metal")
                    shape.box((o - 0.62, y - 1.56, z - 0.06), (o + 0.62, y - 1.46, z + 0.06), IRON, "metal")

                    for side in (-0.6, 0.6):
                        shape.box((o + side - 0.04, y - 2.3, z - 0.05), (o + side + 0.04, y - 1.5, z + 0.05), IRON, "metal")

                lip = [(o - 0.55, y - 1.9, z - 0.95), (o + 0.55, y - 1.9, z - 0.95), (o + 0.55, y - 1.9, z + 0.95), (o - 0.55, y - 1.9, z + 0.95)]
                foot = [(o - 0.34, y - 2.9, z - 0.55), (o + 0.34, y - 2.9, z - 0.55), (o + 0.34, y - 2.9, z + 0.55), (o - 0.34, y - 2.9, z + 0.55)]
                heap = [(q[0], q[1] - 0.12, q[2]) for q in lip]
                dull = tuple(c * 0.62 for c in RUSTED)

                for i in range(4):
                    j = (i + 1) % 4
                    shape.face([lip[i], lip[j], foot[j], foot[i]], [RUSTED, RUSTED, dull, dull], "corrugated")
                    shape.face([heap[j], heap[i], (o, y - 1.45, z)], [SULPHUR, SULPHUR, rgb(222, 190, 84)], "rock")

                shape.face([foot[0], foot[1], foot[2], foot[3]], dull, "corrugated")

        return shape

    return make


CLIFF_STEP = 0.72

save("columns_a", [cliff(CLIFF_STEP, 3), cliff(1.25, 3)], [0.16])
save("columns_b", [cliff(0.66, 11), cliff(1.2, 11)], [0.16])
save("steps", [steps(0.62, 5), steps(1.1, 5)], [0.14])
save("stack_a", [stack(1.5, 7, [(-0.8, 0.4, 34, 8.4), (4.6, -2.2, 17, 5.4), (-5.6, 3.6, 9, 4.6)], 11.5), stack(2.7, 7, [(-0.8, 0.4, 33, 8.4), (4.6, -2.2, 16, 5.4)], 10.5)], [0.42])
save("stack_b", [stack(1.4, 23, [(1.0, 0.0, 23, 6.8), (-5.2, 1.4, 29, 5.6), (5.8, 3.0, 10, 4.4)], 11.0), stack(2.6, 23, [(1.0, 0.0, 22, 6.8), (-5.2, 1.4, 27, 5.6)], 10.5)], [0.42])
save("crust_a", [crust(True, 2), crust(False, 2)], [0.09])
save("crust_b", [crust(True, 9), crust(False, 9)], [0.09])
save("dome", [dome(36, 9, True), dome(20, 5, False)], [0.10])
save("pipe_run", [pipes(10, 3.0, [(-6, 1.5, 0), (6, 1.5, 0)], (-4.6, 0, 4.6)), pipes(7, 99, [(-6, 1.5, 0), (6, 1.5, 0)], (-4.6, 4.6))], [0.07])
save("pipe_gate", [gate(10, 4), gate(7, 2)], [0.08])
save("pipe_turn", [elbow(10, 6), elbow(7, 3)], [0.08])
save("separators", [separators(18, True), separators(10, False)], [0.10])
save("silencer", [silencer(18, True), silencer(10, False)], [0.10])
save("cooling", [cooling(24, True), cooling(12, False)], [0.13])
save("well", [well(12, True), well(7, False)], [0.06])
save("cableway", [cableway(True), cableway(False)], [0.12])

PEAKS_A = [(-0.8, 0.4, 34, 8.4), (4.6, -2.2, 17, 5.4), (-5.6, 3.6, 9, 4.6)]
PEAKS_B = [(1.0, 0.0, 23, 6.8), (-5.2, 1.4, 29, 5.6), (5.8, 3.0, 10, 4.4)]

save("columns_a.pc", [cliff(0.44, 3, fine=True), cliff(0.44, 3, fine=False), cliff(CLIFF_STEP, 3)], [0.03, 0.10])
save("columns_b.pc", [cliff(0.41, 11, fine=True), cliff(0.41, 11, fine=False), cliff(0.66, 11)], [0.03, 0.10])
save("steps.pc", [steps(0.38, 5, fine=True), steps(0.38, 5, fine=False), steps(0.62, 5)], [0.03, 0.09])
save("stack_a.pc", [stack(0.82, 7, PEAKS_A, 11.5, fine=True), stack(0.82, 7, PEAKS_A, 11.5, fine=False), stack(1.5, 7, PEAKS_A, 11.5)], [0.05, 0.24])
save("stack_b.pc", [stack(0.78, 23, PEAKS_B, 11.0, fine=True), stack(0.78, 23, PEAKS_B, 11.0, fine=False), stack(1.4, 23, PEAKS_B, 11.0)], [0.05, 0.24])
