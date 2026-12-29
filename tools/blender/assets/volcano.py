import math
import os
import random
import sys

sys.path.insert(0, os.environ.get("KIT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit")))

import bmesh
import bpy
import dfkit as k
from mathutils import Vector, noise

OUT = os.environ.get("OUT") or os.path.join(os.environ["TMPDIR"], "dfkit")
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
LAYER = {"concrete": 5, "metal": 15, "corrugated": 19, "rock": 24, "cinder": 25, "stucco": 30, "plaster": 1, "trim": 1}
TILE = {"concrete": 3.0, "metal": 2.2, "corrugated": 2.0, "rock": 3.4, "cinder": 2.6, "stucco": 2.4, "plaster": 2.6, "trim": 2.6}


class Shape:
    def __init__(self, name):
        self.name = name
        self.faces = []

    def weather(self, p, color, mat):
        if mat not in ("concrete", "metal", "corrugated"):
            return color

        # Salt leaching follows drainage down individual cladding panels.
        # Bake it in the exported corner colours, including the coarse meshes.
        x, y, z = p
        streak = noise.noise(Vector((x * 1.85, y * 0.12, z * 1.85)))
        blot = noise.noise(Vector((x * 0.42, y * 0.52 + 1.2, z * 0.42)))
        if self.name.startswith("dome"):
            # The aluminium panels are washed clean except below the track
            # drains and at the plinth seam where water collects.
            track = max(0, 1 - abs(abs(x) - 1.32) * 2.1) if z > 0 else 0
            run = max(0, streak) * max(track, max(0, 1 - y / 1.48))
            return tuple(c * (0.985 + 0.04 * blot - run * a) for c, a in zip(color, (0.22, 0.37, 0.48)))
        toe = max(0, min(1, (1.3 - y) * 0.68 + streak * 0.7))
        oxide = max(0, min(1, 1.35 * streak + 0.55 * blot - 0.18 + toe * 0.55))
        mineral = (0.66, 0.47, 0.32) if mat != "concrete" else (0.74, 0.70, 0.58)
        light = (0.94 + 0.17 * blot + 0.08 * streak) * (1 - 0.22 * toe)
        return tuple(c * light * (1 + oxide * (m - 1)) for c, m in zip(color, mineral))

    def face(self, points, color, mat, smooth=False, uv=None):
        self.faces.append((points, color if isinstance(color[0], (tuple, list)) else [color] * len(points), mat, smooth, uv))

    def joints(self, grade):
        # Keep the silhouette and the two shared corners of each cleft. A
        # tapered ledge folds into a dark undercut on long exposed faces.
        tris = sum(len(face[0]) - 2 for face in self.faces)
        walls = []
        for i, (points, colours, _, _, _) in enumerate(self.faces):
            if len(points) != 4 or points[0][1] != points[1][1]:
                continue
            a, b, c, d = map(Vector, points)
            span = (a - b).length
            height = min(c.y, d.y) - a.y
            if span > 0.15 and height > span * 1.2 and max(c.y, d.y) > 0:
                walls.append((min(height, 12) * span, i))

        # One crease replaces a quad with eight triangles.
        budget = max(0, grade - tris) // 6
        for _, i in sorted(walls, reverse=True)[:budget]:
            points, colours, _, _, _ = self.faces[i]
            a, b, c, d = map(Vector, points)
            span = (a - b).length
            t = min(0.87, max(0.38, 1.0 - span * (1.5 + (i * 0.37) % 2.9) / (d.y - a.y)))
            e, f = a.lerp(d, t), b.lerp(c, t - 0.023)
            mid = e.lerp(f, 0.35 + (i * 0.11) % 0.33)
            inside = (c - b).cross(b - a).normalized() * span * 0.20
            ridge = mid + Vector((0, span * 0.24, 0))
            ledge = mid + inside
            dark = tuple(v * 0.27 for v in colours[2])
            light = mix(colours[2], TOP, 0.11)
            ca, cb, cc, cd = colours
            self.faces[i] = ([a, b, f, e], [ca, cb, mix(cc, dark, 0.48), mix(cd, dark, 0.28)], "rock", False, None)
            self.face([e, f, ledge], [cd, cc, dark], "rock")
            self.face([e, ledge, ridge], [cd, dark, light], "rock")
            self.face([ledge, f, ridge], [dark, cc, light], "rock")
            self.face([e, ridge, d], [cd, light, cd], "rock")
            self.face([ridge, f, c], [light, cc, cc], "rock")
            self.face([d, ridge, c], [cd, light, cc], "rock")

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

    def tube(self, path, radius, sides, color, mat, bands=None, axis=None, directions=None, upright=False):
        rows = []
        walk = 0.0

        for i, p in enumerate(path):
            p = Vector(p)
            back = Vector(path[max(i - 1, 0)])
            ahead = Vector(path[min(i + 1, len(path) - 1)])
            along = Vector(directions[i]) if directions else (ahead - back).normalized()
            side = along.cross(Vector((0, 1, 0)))
            side = Vector(axis) if axis else side.normalized()
            up = side.cross(along).normalized()
            walk += (p - back).length
            wide = radius * (bands[i] if bands else 1)
            row = []

            for s in range(sides + 1):
                a = 2 * math.pi * s / sides + (math.pi / 2 if upright else 0)
                out = side * math.cos(a) + up * math.sin(a)
                shade = 0.70 + 0.30 * max(0.0, 0.5 + 0.5 * out.y)
                joint = bands and bands[i] > 1.01
                metal = mix(color, rgb(82, 79, 72), 0.65) if joint else color
                row.append((p + out * wide, tuple(c * shade for c in metal), (a * radius, walk)))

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
                c = self.weather(p, c, mat)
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
        noise.seed_set(1907)
        stem = name if i == 0 else f"{name}.lod{i}"
        shape = make(Shape(stem))
        # Low and the two near grades all share the same shaft ends.
        # Spend their remaining budget first on the broadest exposed breaks.
        budget = {"columns_a": 602, "columns_b": 646, "steps": 516, "stack_a": 988, "stack_b": 998}
        base = name.removesuffix(".pc")
        if base in budget and (not i or name.endswith(".pc")):
            scale = 4 - i if name.endswith(".pc") else 2
            shape.joints(budget[base] * scale // 2)
        ob = shape.build()
        lo = [min(v.co[a] for v in ob.data.vertices) for a in range(3)]
        hi = [max(v.co[a] for v in ob.data.vertices) for a in range(3)]
        print(f"STATS {stem} tris {k.stats(ob)['tris']} min {lo[0]:.3f} {lo[2]:.3f} {-hi[1]:.3f} max {hi[0]:.3f} {hi[2]:.3f} {-lo[1]:.3f}")
        k.export(ob, os.path.join(OUT, stem + ".glb"))

        if os.environ.get("SHEET") and i == 0:
            k.preview([ob], os.path.join(OUT, stem + "_sheet.png"), res=560)

    if errors:
        with open(os.path.join(OUT, name + ".lods"), "w") as f:
            f.write(" ".join(f"{e:.5f}" for e in errors) + "\n")


DARK = rgb(46, 49, 53)
WARM = rgb(79, 68, 60)
TOP = rgb(114, 111, 102)
MOSS = rgb(102, 105, 59)
WET = rgb(30, 37, 45)


def hexes(shape, r, inside, height, foot, seed, wet=None, moss=0.0, tilt=0.16, level=None, detail=0):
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
        pull = Vector((noise.noise(key), 0, noise.noise(key.zyx))) * r * 0.32

        return x + pull.x, z + pull.z

    beyond = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]

    scar = random.Random(seed + 1709)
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
            cap = mix(MOSS, cap, 0.68)

        if wet is not None and h < wet + 1.5:
            cap = mix(WET, cap, 0.35)

        # Chip only free corners. Keep every shared edge between adjoining
        # columns intact, and use the same footprint for all three grades.
        crown = list(ring)
        if detail:
            # Leave most arrises square. A local chip cuts a single corner
            # or one adjacent pair, preserving the flat fractured top.
            start = scar.randrange(6)
            for i in (start, (start + 1) % 6)[:detail]:
                px, py, pz = ring[i]
                other_heights = []
                for e in (i - 1, i):
                    dq, ds = beyond[e]
                    adj = cells.get((q + dq, s + ds))
                    if adj:
                        ax, az, ah, _, slope = adj
                        other_heights.append(ah + (px - ax) * slope[0] + (pz - az) * slope[1])
                free = py - max(other_heights, default=foot)
                cut = scar.uniform(0.13, 0.37)
                if free < 0.16 * r:
                    continue
                ring[i] = (px, py - min(0.6 * free, r * cut * 1.45), pz)
                crown[i] = (px + (x - px) * cut, py, pz + (z - pz) * cut)

            for i in range(6):
                j = (i + 1) % 6
                rim = [ring[j], ring[i]]
                if crown[i] != ring[i]:
                    rim.append(crown[i])
                if crown[j] != ring[j]:
                    rim.append(crown[j])
                if len(rim) > 2:
                    shape.face(rim, [body, body] + [mix(cap, TOP, 0.48)] * (len(rim) - 2), "rock")

        colours = []
        for px, py, pz in reversed(crown):
            speck = noise.noise(Vector((px * 1.22, py * 0.66, pz * 1.22)))
            bloom = max(0, min(1, (speck - 0.14) * 2.6)) if moss and (wet is None or py > wet) else 0
            colours.append(mix(tuple(c * (0.93 + speck * 0.47) for c in cap), MOSS, bloom * 0.36))
        shape.face(crown[::-1], colours, "rock")

        for i, (dq, ds) in enumerate(beyond):
            other = cells.get((q + dq, s + ds))

            a, b = ring[i], ring[(i + 1) % 6]
            base = foot

            if other is not None:
                ox, oz, oh, _, olean = other
                near = [oh + (p[0] - ox) * olean[0] + (p[2] - oz) * olean[1] for p in (a, b)]

                if near[0] >= a[1] - 0.016 and near[1] >= b[1] - 0.016:
                    continue

                base = min(near[0], near[1], a[1], b[1]) - 0.05

            grain = noise.noise(Vector((a[0], b[2], seed)))
            face_ink = tuple(c * (0.96 + 0.37 * grain) for c in body)
            low = tuple(c * (0.37 if other else 0.56) for c in face_ink)
            high = mix(face_ink, cap, 0.14 if h > 1 else 0.04)

            if wet is not None:
                # Runup follows each prism, with a blue fill on the damp
                # flanks and a drier shoulder above the splash zone.
                runup = wet + 1.55 * grain + 1.35 * math.sin(x * 1.24 + z * 0.83)
                damp = mix(WET, face_ink, 0.28 + 0.24 * tone)
                tint = lambda y: mix(damp, high, max(0.0, min(1.0, (y - runup + 2.6) / 4.2)))
                if base + 0.45 < runup < min(a[1], b[1]) - 0.55:
                    shape.face([(b[0], base, b[2]), (a[0], base, a[2]), (a[0], runup, a[2]), (b[0], runup, b[2])],
                               [tint(base)] * 2 + [tint(runup)] * 2, "rock")
                    base = runup
                shape.face([(b[0], base, b[2]), (a[0], base, a[2]), a, b], [tint(base)] * 2 + [tint(a[1]), tint(b[1])], "rock")
            else:
                shape.face([(b[0], base, b[2]), (a[0], base, a[2]), a, b], [low, low, high, face_ink], "rock")

    return shape


SHELF = -6.6


def cliff(r, seed, reach=5.2, detail=0):
    def make(shape):
        def height(x, z, rnd):
            # Setbacks in battle_volcano_plants.zig seat the inland rows
            # at 11.4 m. Keep that datum through the crest or the sloping
            # terrain buries the field before its outer ledges are visible.
            grain = noise.noise(Vector((x * 0.42, z * 0.44, seed)))
            top = 11.60 + 0.30 * round(3.35 * grain)
            if seed == 11:
                top += 0.20 if x > -1 else -0.14
                top -= max(0, z) * (2.25 - 1.2 * grain)
                top -= 0.76 * max(0, round(-x * 0.94 + z * 0.86 - 1.9))
                if abs(x + 1.35 + 0.18 * z) < 0.56:
                    top -= 2.6 + 0.7 * grain
            else:
                top -= max(0, z) * (3.55 - 2.3 * grain)
            return top

        def inside(x, z):
            flare = 1.4 if r > 1.0 else 0.9
            edge = abs(x) + max(0, z + flare) * (0.57 if x > 0 else 0.82)
            # Discard buried cells along the inland side of the joint.
            if seed == 11 and z < -5.5 and abs(x) > 1.05:
                return False
            return edge < reach and SHELF < z < 1.9 and abs(x) - 0.80 * (z + 3.85) < reach

        return hexes(shape, r, inside, height, -12, seed, moss=0.16, level=-1.9, detail=detail)

    return make


def steps(r, seed, detail=0):
    def make(shape):
        def height(x, z, rnd):
            away = math.hypot(x * 0.86, z * 1.1) + noise.noise(Vector((x * 0.5, z * 0.5, seed))) * 1.1

            return 0.36 * round(max(-0.9, 3.08 * (1 - away / 3.9)) / 0.36) + rnd.uniform(-0.075, 0.075)

        return hexes(shape, r, lambda x, z: math.hypot(x * 0.86, z * 1.1) < 3.7, height, -6, seed, moss=0.08, tilt=0.055, detail=detail)

    return make


def stack(r, seed, peaks, wide, detail=0):
    def make(shape):
        def height(x, z, rnd):
            best = -9.0

            for px, pz, tall, reach in peaks:
                d = math.hypot(x - px, z - pz) / reach
                ledge = noise.noise(Vector((x * 0.16, z * 0.16, seed)))
                h = tall * (1 - max(0.0, d + ledge * 0.35 - 0.16) ** 1.5) if d < 1.5 else -9
                best = max(best, h)

            # A low skirt of eroded stumps around the exposed crest.
            radius = math.hypot(x + 0.7, z - 0.5)
            apron = (wide - radius) * 0.83 + 2.7 * noise.noise(Vector((x * 0.37, z * 0.41, seed)))
            if seed == 23 and -3.6 < x < -1.75 and abs(z) < 4:
                best *= 0.64
            return max(best, apron) + rnd.uniform(-0.055, 0.05) * max(best, 6)

        return hexes(shape, r, lambda x, z: math.hypot(x, z) < wide, height, -23, seed, wet=2.4, moss=0.3, tilt=0.42, detail=detail)

    return make


def plate(shape, x, z, turn, long, wide, tall, sides, seed):
    # The flow buckles the core while the chilled skin shears into tilted
    # rafts. The narrow lip overhangs a recessed, non-emissive underside.
    c, d = math.cos(turn), math.sin(turn)
    rnd = random.Random(seed * 731)
    dx, dz = rnd.uniform(-0.25, 0.25), rnd.uniform(-0.32, 0.32)
    rim, foot, edge = [], [], []
    shades = []
    for i in range(sides):
        a = (i + rnd.uniform(-0.24, 0.24)) * 2 * math.pi / sides
        r = rnd.uniform(0.77, 1.18)
        u, v = r * math.cos(a), r * math.sin(a)
        lift = tall * 0.82 + u * dx + v * dz + rnd.uniform(-0.12, 0.08)
        px, pz = u * long * c - v * wide * d, u * long * d + v * wide * c
        rim.append((x + px, lift, z + pz))
        edge.append((x + 0.94 * px, lift - rnd.uniform(0.075, 0.16), z + 0.94 * pz))
        toe = 1.09 + 0.20 * math.sin(a * 2 + seed)
        foot.append((x + toe * px, -0.6, z + toe * pz))
        shades.append(mix(rgb(38, 39, 44), rgb(95, 84, 76), rnd.uniform(0.1, 0.93)))
    core = (x + dx * long, tall + rnd.uniform(-0.14, 0.2), z + dz * wide)
    dark, ash = rgb(19, 20, 24), rgb(94, 88, 84)
    for i in range(sides):
        j = (i + 1) % sides
        lower = edge if sides > 6 else rim
        shape.face([foot[j], foot[i], lower[i], lower[j]], [dark, dark, shades[i], dark], "rock")
        if lower is edge:
            shape.face([edge[j], edge[i], rim[i], rim[j]], [dark, dark, ash, shades[j]], "rock")
        shape.face([rim[j], rim[i], core], [shades[j], shades[i], mix(ash, shades[i], 0.55)], "rock")


def crust(full, seed):
    def make(shape):
        rnd = random.Random(seed)
        shape.soft = False

        for i in range(11):
            x, z = rnd.uniform(-3.1, 3.1), rnd.uniform(-2.1, 2.1)
            deep = max(0.0, 1 - (x / 4.2) ** 2 - (z / 3.0) ** 2)
            long, wide = rnd.uniform(1.5, 2.3), rnd.uniform(1.1, 1.6)
            tall, lean = 0.45 + 1.15 * deep * rnd.uniform(0.7, 1.0), rnd.uniform(-0.55, 0.55)

            # The second flow has a detached leading raft. It must remain
            # in the distance silhouette even when the middle slivers fade.
            keep = (0, 2, 3, 4, 6, 8) if seed == 9 else (0, 2, 4, 5, 6, 10)
            if full or i in keep:
                if seed == 9:
                    long, wide, lean = long * 1.18, wide * 0.65, lean * 0.38 + 0.21
                scale = 1 if full else 1.22
                plate(shape, x, z, lean, long * scale, wide * scale, tall, 10 if full else 6, seed + i)

        return shape

    return make


SHELL = rgb(222, 224, 220)
SEAM = rgb(168, 174, 176)
STEEL = rgb(112, 118, 122)
IRON = rgb(66, 70, 74)
VOID = rgb(24, 26, 30)


def dome(sides, rings, full):
    def make(shape):
        radius, slit = 7.4, 1.08
        shape.lathe((0, 0), [(7.75, 0), (7.75, 1.0), (7.29, 1.33)], sides, [SEAM, SHELL, SEAM], "metal")
        # Build meridians about the telescope's trunnion. Both halves end
        # at a constant-X jamb, leaving a real aperture through the shell.
        count = rings * 2
        span = math.acos(slit / radius)

        def arc(j, x, lift=0):
            a = j * math.pi / count
            r = math.sqrt(max(0, radius * radius - x * x)) + lift
            return (x, 1.25 + math.sin(a) * r, math.cos(a) * r)

        for j in range(count):
            for side in (-1, 1):
                xs = [side * radius * math.cos(span * i / rings) for i in range(rings + 1)]
                for i, (a, b) in enumerate(zip(xs, xs[1:])):
                    quad = [arc(j, a), arc(j, b), arc(j + 1, b), arc(j + 1, a)]
                    if i == 0:
                        quad.pop()
                    panel = tuple(c * (1.0 - 0.027 * (j % 2) - 0.012 * (i % 2)) for c in SHELL)
                    shape.face(quad if side < 0 else quad[::-1], panel, "metal", True)

            # A slider covers the lower part of the slit. The recessed
            # liner is behind the barrel throughout its visible travel.
            open_slot = 0.14 <= (j + 0.5) / count < 0.45
            inset = -1.03 if open_slot else 0.0
            panel = [arc(j, -slit, inset), arc(j, slit, inset), arc(j + 1, slit, inset), arc(j + 1, -slit, inset)]
            shape.face(panel, VOID if open_slot else (SEAM if j < 2 else SHELL), "metal", True)
            if j >= count * 0.625:
                continue
            for side in (-1, 1):
                x, outer = side * slit, side * (slit + 0.18)
                track = [arc(j, x, 0.19), arc(j, outer, 0.19), arc(j + 1, outer, 0.19), arc(j + 1, x, 0.19)]
                inner = [arc(j, x, inset), arc(j, x, 0.19), arc(j + 1, x, 0.19), arc(j + 1, x, inset)]
                lip = [arc(j, outer, -0.07), arc(j, outer, 0.19), arc(j + 1, outer, 0.19), arc(j + 1, outer, -0.07)]
                shape.face(track if side > 0 else track[::-1], SEAM, "metal", True)
                shape.face(inner if side > 0 else inner[::-1], IRON, "metal")
                shape.face(lip if side < 0 else lip[::-1], STEEL, "metal")
                if full and j in (1, 5, 9):
                    _, y, z = arc(j, outer, 0.1)
                    x = outer + side * 0.045
                    shape.box((x - 0.12, y - 0.10, z - 0.12), (x + 0.12, y + 0.10, z + 0.12), STEEL, "metal", "dn")

        for j, sign in ((round(count * 0.14), 1), (round(count * 0.45), -1)):
            panel = [arc(j, -slit), arc(j, slit), arc(j, slit, -1.03), arc(j, -slit, -1.03)]
            shape.face(panel if sign > 0 else panel[::-1], STEEL, "metal")

        aim = Vector((0, math.sin(math.radians(48)), math.cos(math.radians(48))))
        origin = Vector((0, 1.25, 0))
        path = [origin + aim * d for d in ((6.0, 7.4, 7.4, 7.96, 7.96, 7.71) if full else (6.0, 7.96))]
        n = 12 if full else 8
        shape.tube(path, 0.72, n, SEAM, "metal", [0.89, 0.89, 1.0, 1.0, 0.86, 0.86] if full else None, directions=[aim] * len(path))
        tip = origin + aim * (7.71 if full else 7.96)
        side = Vector((-1, 0, 0))
        up = side.cross(aim)
        rim = [tip + (side * math.cos(a) + up * math.sin(a)) * (0.72 * (0.86 if full else 1)) for a in [2 * math.pi * i / n for i in range(n)]]
        shape.face(rim[::-1], rgb(30, 43, 57), "metal")

        return shape

    return make


CLAD = rgb(196, 200, 202)
BAND = rgb(134, 140, 144)


def saddle(shape, x, z, high, wide=1.15):
    shape.box((x - 0.55, -2.2, z - wide - 0.2), (x + 0.55, 0.22, z + wide + 0.2), rgb(134, 132, 126), "concrete", "d")
    for o in (-0.6, 0.6):
        shape.box((x - 0.13, 0.22, z + o - 0.17), (x + 0.13, high - 0.57, z + o + 0.17), STEEL, "metal", "du")
    shape.box((x - 0.19, high - 0.65, z - wide), (x + 0.19, high - 0.36, z + wide), STEEL, "metal")


def clad(points, every):
    path, bands = [], []

    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / every))

        for i in range(n):
            p = a + (b - a) * (i / n)

            if every < 50 and i > 0:
                expansion = i * 2 == n
                ahead = (b - a).normalized() * (0.28 if expansion else 0.076)
                if expansion:
                    p += (b - a).normalized() * 1.16
                scale = 1.19 if expansion else 1.065
                path += [p - ahead, p - ahead, p + ahead, p + ahead]
                bands += [1, scale, scale, 1]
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
            shape.tube(path, 0.43, sides, CLAD, "metal", bands, upright=True)

        for x in feet:
            saddle(shape, x, 0, high)
            if sides > 7:
                for side in (-1, 1):
                    shape.tube([(x, 0.23, side * 0.23), (x, high - 0.6, side * 0.94)], 0.077, 4, IRON, "metal")

        return shape

    return make


def rounded(points, radius, n):
    # Exact quarter circles. Explicit tangents keep the tube cross section
    # normal to the straight at the springline, even on the distant mesh.
    out = [points[0]]
    directions = [(Vector(points[1]) - Vector(points[0])).normalized()]
    for a, b, c in zip(points, points[1:], points[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        d, e = (b - a).normalized(), (c - b).normalized()
        centre = b + (e - d) * radius
        for i in range(n + 1):
            t = math.pi * i / (2 * n)
            out.append(centre + (d * math.sin(t) - e * math.cos(t)) * radius)
            directions.append(d * math.cos(t) + e * math.sin(t))
    out.append(points[-1])
    directions.append((Vector(points[-1]) - Vector(points[-2])).normalized())
    return out, directions


def gate(sides, n):
    points, tangents = rounded([(-8.4, 1.5, 0), (-5.4, 1.5, 0), (-5.4, 6.2, 0), (5.4, 6.2, 0), (5.4, 1.5, 0), (9, 1.5, 0)], 0.95, n)
    # The two branches meet above head height at the outlet of the
    # separator, leaving the aisle alongside the gate unobstructed.
    inlet = [(-9.60, 3.40, 0), (-9.19, 3.23, 0), (-9.02, 2.82, 0), (-9.02, 2.10, 0)]
    directions = [(1, 0, 0), (math.sqrt(0.5), -math.sqrt(0.5), 0), (0, -1, 0), (0, -1, 0)]
    if sides <= 8:
        inlet, directions = [inlet[0]], [directions[0]]
    points, tangents = inlet + points, directions + tangents

    def make(shape):
        shape.box((-10.96, 3.05, -1.04), (-9.43, 3.79, 1.04), BAND, "metal")
        for o in (-0.6, 0.6):
            shape.tube([(p[0], p[1], o) for p in points], 0.43, sides, CLAD, "metal", None, (0, 0, 1), tangents, upright=True)

            for x in (-5.4, 5.4):
                for y in (2.7, 4.9):
                    if sides > 8:
                        shape.lathe((x, o), [(0.391, y), (0.55, y), (0.55, y + 0.18), (0.391, y + 0.18)], 8, [STEEL, IRON, BAND, STEEL], "metal")

        for x in (-7.7, 7.7):
            if sides > 8:
                saddle(shape, x, 0, 1.5)
            else:
                shape.box((x - 0.49, -2.2, -1.27), (x + 0.49, 1.14, 1.27), rgb(134, 132, 126), "concrete", "d")

        if sides > 8:
            for x in (-5.4, 5.4):
                shape.box((x - 0.1, 0.6, -0.09), (x + 0.1, 4.9, 0.09), IRON, "metal", "du")
                for y in (2.7, 4.9):
                    shape.box((x - 0.08, y, -1.08), (x + 0.08, y + 0.15, 1.08), STEEL, "metal", "ew")

        for x in (-5.4, 5.4):
            shape.box((x - 0.5, -2.2, -1.34), (x + 0.5, 0.6, 1.1), rgb(134, 132, 126), "concrete", "d")

        return shape

    return make


def elbow(sides, n):
    def make(shape):
        angles = [math.pi / 2 * i / n for i in range(n + 1)]
        tangents = [(math.cos(t), 0, math.sin(t)) for t in angles]
        for o in (-0.6, 0.6):
            r = 3.0 + o
            path = [(-3.0 + math.sin(t) * r, 1.5, 3.0 - math.cos(t) * r) for t in angles]
            shape.tube(path, 0.43, sides, CLAD, "metal", directions=tangents, upright=True)
            if sides > 7:
                # Band and support share the very same centreline.
                band = [(-3.0 + math.sin(t) * r, 1.5, 3.0 - math.cos(t) * r) for t in (0.75, 0.82)]
                shape.tube(band, 0.458, sides, BAND, "metal", upright=True)

        shape.box((-1.45, -2.2, 0.31), (-0.31, 0.29, 1.45), rgb(134, 132, 126), "concrete", "d")
        if sides > 7:
            for o in (-0.32, 0.32):
                x, z = -0.879 + o, 0.879 - o
                shape.box((x - 0.12, 0.29, z - 0.12), (x + 0.12, 0.97, z + 0.12), IRON, "metal", "du")
            shape.tube([(-1.59, 0.993, 1.59), (-0.17, 0.993, 0.17)], 0.178, 4, STEEL, "metal")
        else:
            shape.box((-1.43, 0.29, 0.33), (-0.33, 1.14, 1.43), STEEL, "metal", "d")

        return shape

    return make


def vessel(shape, x, z, r, tall, sides, base=1.1):
    # Ellipsoidal end caps roll into a smaller welded neck. Keep the
    # nozzle tip heights fixed, borrowing the rise from the straight wall.
    toe = base + 0.20
    shoulder = base + tall - 0.38
    ring = base + tall * 0.33
    curve = [(r * 0.27, 0.45), (r * 0.76, 0.68), (r * 0.95, 0.97), (r, toe),
             (r, ring), (r * 1.035, ring + 0.035), (r * 1.035, ring + 0.18), (r, ring + 0.21),
             (r, shoulder), (r * 0.92, shoulder + r * 0.33), (r * 0.68, shoulder + r * 0.56),
             (0.32, base + tall + r * 0.49)]
    if sides <= 10:
        curve = [curve[0], curve[3], curve[8], curve[10], curve[11]]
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
        tie, tangents = rounded([(-2.5, 8.77, 0), (-2.5, 10.2, 0), (2.0, 10.2, 0), (2.0, 6.87, 0)], 0.7, 4 if full else 1)
        shape.tube(tie, 0.33, sides // 2 + 1, CLAD, "metal", None, (0, 0, 1), tangents)
        shape.tube([(2.9, 3.4, 0), (4.6, 3.4, 0)], 0.26, sides // 2 + 1, CLAD, "metal")

        if full:
            for x, y in ((-2.5, 9.08), (2.0, 7.14)):
                shape.lathe((x, 0), [(0.31, y), (0.47, y), (0.47, y + 0.16), (0.31, y + 0.16)],
                            9, [STEEL, BAND, STEEL, IRON], "metal")
            # Anchor the catwalk to the cylindrical shell with cantilever struts.
            for z in (-0.68, 0.68):
                shape.tube([(-4.51, 7.28, z), (-3.68, 6.22, z)], 0.065, 4, STEEL, "metal")
            for h in range(13):
                y = 1.2 + h * 0.55
                shape.box((-4.4, y, -0.3), (-4.33, y + 0.05, 0.3), IRON, "metal", "ns")

            for z in (-0.32, 0.32):
                shape.box((-4.42, 0.3, z - 0.035), (-4.3, 8.9, z + 0.035), IRON, "metal", "d")

            shape.box((-4.6, 7.3, -1.2), (-3.6, 7.4, 1.2), STEEL, "corrugated")

            for z in (-1.18, 1.18):
                shape.box((-4.6, 8.3, z - 0.03), (-3.6, 8.36, z + 0.03), rgb(206, 158, 56), "metal")
                shape.box((-4.6, 7.4, z - 0.03), (-4.53, 8.36, z + 0.03), rgb(206, 158, 56), "metal", "d")

            shape.lathe((2.0, 0), [(1.21, 4.0), (1.36, 4.0), (1.36, 4.16), (1.21, 4.16)], sides, STEEL, "metal")

        return shape

    return make


def silencer(sides, full):
    def make(shape):
        shape.box((-3.2, -2.2, -1.9), (3.2, 0.35, 1.9), rgb(126, 122, 114), "concrete", "d")

        for x in (-1.55, 1.55):
            wall = [(1.45, 0.35), (1.45, 5.49), (1.49, 5.74), (1.39, 5.90),
                    (1.19, 5.90), (1.10, 5.76), (1.10, 5.29), (1.10, 2.07)]
            tones = [rgb(101, 99, 93), rgb(158, 156, 150), BAND, SHELL, SEAM, STEEL, rgb(52, 50, 47), VOID]
            if not full:
                wall = [wall[i] for i in (0, 1, 3, 4, 7)]
                tones = [tones[i] for i in (0, 1, 3, 4, 7)]
            shape.lathe((x, 0), wall, sides, tones, "concrete")
            shape.lathe((x, 0), [(1.10, 2.07), (0, 2.07)], sides, VOID, "metal")

            if full:
                for i in range(4):
                    a = (i + 0.5) * math.pi / 2
                    u, v = math.cos(a), math.sin(a)
                    shape.tube([(x + 1.4 * u, 0.36, 1.4 * v), (x + u * 1.45, 1.68, v * 1.45)], 0.073, 4, IRON, "metal")
                for y in (1.6, 3.4):
                    shape.lathe((x, 0), [(1.45, y), (1.52, y), (1.52, y + 0.16), (1.45, y + 0.16)], sides, STEEL, "metal")

        # The only installed silencer is yawed 270 degrees. The paired
        # straight begins 5.4 m from its origin on negative local Z.
        for x in (-0.6, 0.6):
            shape.tube([(x, 1.5, -0.47), (x, 1.5, -5.4)], 0.43, 9 if full else 7, CLAD, "metal", upright=True)

        return shape

    return make


def cooling(sides, full):
    def make(shape):
        wide, deep, tall = 15.0, 5.0, 7.4
        slats = rgb(96, 128, 134)
        frame = rgb(148, 156, 158)

        pan = rgb(138, 136, 130)
        shape.box((-wide - 0.4, -2.4, -deep - 0.4), (wide + 0.4, 1.2, deep + 0.4), pan, "concrete", "dns")
        # The return from the pair of ninety-degree elbows ends at local
        # x=16, z=-2. Mate both sockets to the true run axes at y=1.5.
        for offset in (-0.6, 0.6):
            z = -2 + offset
            shape.tube([(14.93, 1.5, z), (16.0, 1.5, z)], 0.43, 9 if full else 7, CLAD, "metal", upright=True)
        for sign in (-1, 1):
            z = sign * 5.4
            xs = [-15.4, -10.48, -10.1, -9.76, -0.36, 0.0, 0.31, 9.73, 10.05, 10.4, 15.4] if full else [-15.4, 15.4]
            for i, (a, b) in enumerate(zip(xs, xs[1:])):
                quad = [(a, -2.4, z), (b, -2.4, z), (b, 1.2, z), (a, 1.2, z)]
                shades = [rgb(89, 86, 82), rgb(89, 86, 82)] + [rgb(104, 69, 43) if j in (2, 5, 8) else pan for j in (i + 1, i)]
                shape.face(quad if sign > 0 else quad[::-1], shades if sign > 0 else shades[::-1], "concrete")
        for z, sign in ((deep, 1), (-deep, -1)):
            if full:
                # A recessed dark plenum is visible through the open blades.
                recess = z - sign * 0.34
                quad = [(-wide, 1.2, recess), (wide, 1.2, recess), (wide, 4.6, recess), (-wide, 4.6, recess)]
                shape.face(quad if sign > 0 else quad[::-1], VOID, "corrugated")
            n = 5 if full else 1

            for i in range(n):
                y0 = 1.2 + 3.4 * i / n
                y1 = 1.2 + 3.4 * (i + 1) / n - (0.14 if full else 0)
                lean = 0.48 if full else 0
                quad = [(-wide, y0, z + sign * lean), (wide, y0, z + sign * lean), (wide, y1, z), (-wide, y1, z)]
                shades = [mix(slats, frame, 0.30)] * 2 + [tuple(c * 0.41 for c in slats)] * 2
                shape.face(quad if sign > 0 else quad[::-1], shades if sign > 0 else shades[::-1], "corrugated")
                if full:
                    lip = [quad[0], (-wide, y0 + 0.04, z - sign * 0.10), (wide, y0 + 0.04, z - sign * 0.10), quad[1]]
                    shape.face(lip if sign > 0 else lip[::-1], IRON, "metal")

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
                    root = [(x + c * 0.4 - s * 0.22, tall + 1.98, s * 0.4 + c * 0.22), (x + c * 0.4 + s * 0.22, tall + 2.29, s * 0.4 - c * 0.22)]
                    tip = [(x + c * 2.95 + s * 0.42, tall + 2.29, s * 2.95 - c * 0.42), (x + c * 2.95 - s * 0.42, tall + 1.91, s * 2.95 + c * 0.42)]
                    shape.face([root[0], tip[1], tip[0], root[1]], rgb(150, 156, 158), "metal")

                shape.lathe((x, 0), [(0.5, tall + 1.6), (0.5, tall + 2.33), (0, tall + 2.4)], 8, STEEL, "metal")

        if full:
            for side in (-1, 1):
                x = (wide + 0.37) * side
                for z in (-0.33, 0.33):
                    shape.box((x - 0.04, 1.2, z - 0.045), (x + 0.04, tall + 1.24, z + 0.045), STEEL, "metal", "d")
                for i in range(14):
                    y = 1.48 + i * 0.50
                    shape.tube([(x, y, -0.33), (x, y, 0.33)], 0.034, 3, IRON, "metal")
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
        # The installed lines stop at x=-2. Roll their receiver into the
        # left outlet below the handwheel, inside the original plinth.
        n = 6 if full else 4
        shape.tube([(-1.74, 1.50, -1.04), (-1.74, 1.50, 1.04)], 0.53, n, BAND, "metal")
        for sign in (-1, 1):
            ring = [(-1.74 - 0.53 * math.cos(i * math.tau / n), 1.50 + 0.53 * math.sin(i * math.tau / n), sign * 1.04) for i in range(n)]
            shape.face(ring if sign < 0 else ring[::-1], IRON, "metal")
        paint = rgb(167, 73, 42)
        body = [(0.78, 0.29), (0.78, 0.53), (0.36, 0.58), (0.36, 1.29), (0.56, 1.32),
                (0.56, 1.54), (0.40, 1.57), (0.42, 2.14), (0.58, 2.18), (0.58, 2.40),
                (0.31, 2.44), (0.19, 2.85), (0, 2.85)]
        if full:
            shape.lathe((0, 0), body, sides, [IRON, STEEL, IRON, paint, paint, paint, paint, paint, paint, paint, paint, STEEL, IRON], "metal")
        else:
            shape.lathe((0, 0), [body[0], body[2], body[11], body[12]], sides, [STEEL, paint, paint, IRON], "metal")
        shape.tube([(-1.43, 1.9, 0), (1.43, 1.9, 0)], 0.225, sides, paint, "metal")

        if full:
            for sign in (-1, 1):
                # A raised circular sealing face and a dark bored centre.
                path = [(sign * x, 1.9, 0) for x in (1.31, 1.31, 1.51, 1.51, 1.46)]
                shape.tube(path, 0.419, 8, STEEL, "metal", [0.46, 1, 1, 0.40, 0.40], directions=[(sign, 0, 0)] * 5)
                rim = [(sign * 1.46, 1.9 + math.sin(i * math.pi / 4) * 0.1676, sign * math.cos(i * math.pi / 4) * 0.1676) for i in range(8)]
                shape.face(rim[::-1], VOID, "metal")
            for i in range(3):
                angle = i * math.pi / 3
                x, z = math.cos(angle) * 0.44, math.sin(angle) * 0.44
                shape.tube([(-x, 3.58, -z), (x, 3.58, z)], 0.032, 3, STEEL, "metal")
            shape.lathe((0, 0), [(0.075, 2.83), (0.075, 3.62)], 4, SEAM, "metal")
            shape.lathe((0, 0), [(0.4, 3.52), (0.5, 3.56), (0.5, 3.62), (0.4, 3.62), (0.4, 3.52)], 8, rgb(60, 104, 128), "metal")

        return shape

    return make


ROPE = [(-88, 36.0), (-46, 31.9), (0, 0.0), (54, -20.5), (112, -33.8)]
RUSTED = rgb(126, 74, 46)
SULPHUR = rgb(196, 158, 52)


def cableway(full):
    def make(shape):
        legs = 1.5
        head = 12.6

        steps = 8 if full else 4

        def sample(a, b, t):
            z0, y0 = a
            z1, y1 = b
            return (y0 + (y1 - y0) * t + head + 0.8 - 12.8 * t * (1 - t), z0 + (z1 - z0) * t)

        def seat(n, offset):
            # Interpolate the actual first/last exported chord of this
            # span. This keeps each roller tangent to its own cable.
            z, y = ROPE[n]
            h = y + head + 0.8
            if offset > 0 and n + 1 < len(ROPE):
                a, b = sample(ROPE[n], ROPE[n + 1], 1 / steps)
            elif offset < 0 and n > 0:
                a, b = sample(ROPE[n - 1], ROPE[n], 1 - 1 / steps)
            else:
                return h - 0.28
            slope = (a - h) / (b - z)
            return h + offset * slope - 0.275 * math.hypot(1, slope)

        for n, (z, y) in enumerate(ROPE):
            for sx in (-1, 1):
                for sz in (-1, 1):
                    shape.tube([(sx * legs, y - 3, z + sz * legs), (sx * 0.32, y + head, z + sz * 0.32)], 0.165 if full else 0.19, 4, RUSTED, "metal")

            for a, b in ((0.16, 0.38), (0.38, 0.58), (0.58, 0.76), (0.76, 0.9)) if full else ((0.2, 0.75),):
                ra, rb = legs + (0.32 - legs) * (a * head + 3) / (head + 3), legs + (0.32 - legs) * (b * head + 3) / (head + 3)
                ya, yb = y + a * head, y + b * head

                for side in (-1, 1):
                    shape.tube([(-ra, ya, z + side * ra), (rb, yb, z + side * rb)], 0.084 if full else 0.107, 3, RUSTED, "metal")
                    shape.tube([(side * ra, ya, z + ra), (side * rb, yb, z - rb)], 0.084 if full else 0.107, 3, RUSTED, "metal")

            shape.box((-2.7, y + head - 0.13, z - 0.39), (2.7, y + head + (0.31 if full else 0.75), z + 0.39), STEEL, "metal")

            if full:
                shape.box((-1.9, y - 1.4, z - 1.9), (1.9, y + 0.18, z + 1.9), rgb(120, 114, 104), "concrete", "d")

                for o in (-2.2, 2.2):
                    for w in (-0.36, 0.36):
                        cy = seat(n, w)
                        shape.box((o - 0.073, min(y + head + 0.16, cy - 0.06), z + w - 0.11),
                                  (o + 0.073, max(y + head + 0.25, cy + 0.04), z + w + 0.11), BAND, "metal", "du")
                        ring = [(o, cy + math.sin(math.pi * 2 * i / 7) * 0.3, z + w + math.cos(math.pi * 2 * i / 7) * 0.3) for i in range(7)]
                        shape.face([(q[0] + 0.09, q[1], q[2]) for q in reversed(ring)], IRON, "metal")
                        shape.face([(q[0] - 0.09, q[1], q[2]) for q in ring], IRON, "metal")

        for a, b in zip(ROPE, ROPE[1:]):
            for o in (-2.2, 2.2):
                path = [(o, *sample(a, b, i / steps)) for i in range(steps + 1)]
                shape.tube(path, 0.085 if full else 0.10, 4 if full else 3, IRON, "metal", axis=(1, 0, 0))
                at = (0.34 if o < 0 else 0.68) * steps
                i = int(at)
                _, y, z = Vector(path[i]).lerp(Vector(path[i + 1]), at - i)
                y -= 0.1
                if not full:
                    shape.tube([(o, y + 0.13, z), (o, y - 1.91, z)], 0.092, 3, IRON, "metal", axis=(1, 0, 0))
                if full:
                    shape.box((o - 0.05, y - 1.5, z - 0.05), (o + 0.05, y + 0.12, z + 0.05), IRON, "metal")
                    shape.box((o - 0.62, y - 1.56, z - 0.06), (o + 0.62, y - 1.46, z + 0.06), IRON, "metal")

                    for side in (-0.6, 0.6):
                        shape.tube([(o + side, y - 1.48, z), (o, y - 0.62, z)], 0.04, 4, STEEL, "metal")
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
save("steps", [steps(0.62, 5), steps(1.12, 5)], [0.14])
save("stack_a", [stack(1.5, 7, [(-0.8, 0.4, 34, 8.4), (4.6, -2.2, 17, 5.4), (-5.6, 3.6, 9, 4.6)], 11.5), stack(2.7, 7, [(-0.8, 0.4, 33, 8.4), (4.6, -2.2, 16, 5.4)], 10.5)], [0.42])
save("stack_b", [stack(1.4, 23, [(1.0, 0.0, 23, 6.8), (-5.2, 1.4, 29, 5.6), (5.8, 3.0, 10, 4.4)], 11.0), stack(2.6, 23, [(1.0, 0.0, 22, 6.8), (-5.2, 1.4, 27, 5.6)], 10.5)], [0.42])
save("crust_a", [crust(True, 2), crust(False, 2)], [0.09])
save("crust_b", [crust(True, 9), crust(False, 9)], [0.09])
save("dome", [dome(36, 8, True), dome(18, 5, False)], [0.10])
save("pipe_run", [pipes(9, 3.0, [(-6, 1.5, 0), (6, 1.5, 0)], (-4.6, 0, 4.6)), pipes(7, 99, [(-6, 1.5, 0), (6, 1.5, 0)], (-4.6, 4.6))], [0.07])
save("pipe_gate", [gate(9, 3), gate(7, 2)], [0.08])
save("pipe_turn", [elbow(9, 5), elbow(7, 3)], [0.08])
save("separators", [separators(14, True), separators(9, False)], [0.10])
save("silencer", [silencer(12, True), silencer(9, False)], [0.10])
save("cooling", [cooling(13, True), cooling(11, False)], [0.13])
save("well", [well(8, True), well(5, False)], [0.06])
save("cableway", [cableway(True), cableway(False)], [0.12])

PEAKS_A = [(-0.8, 0.4, 34, 8.4), (4.6, -2.2, 17, 5.4), (-5.6, 3.6, 9, 4.6)]
PEAKS_B = [(1.0, 0.0, 23, 6.8), (-5.2, 1.4, 29, 5.6), (5.8, 3.0, 10, 4.4)]

# Reuse the low mesh's cells instead of changing the prism lattice at LOD
# switches. Extra facets are allocated to fracture lines and exposed rims.
for name, make, errors in [
    ("columns_a", lambda n: cliff(CLIFF_STEP, 3, detail=n), [0.03, 0.10]),
    ("columns_b", lambda n: cliff(0.66, 11, detail=n), [0.03, 0.10]),
    ("steps", lambda n: steps(0.62, 5, detail=n), [0.03, 0.09]),
    ("stack_a", lambda n: stack(1.5, 7, PEAKS_A, 11.5, detail=n), [0.05, 0.24]),
    ("stack_b", lambda n: stack(1.4, 23, PEAKS_B, 11.0, detail=n), [0.05, 0.24]),
]:
    save(name + ".pc", [make(2), make(1), make(0)], errors)
