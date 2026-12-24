import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fr_strata
from fr_glb import write_glb

BASIS = "PERLIN_ORIGINAL"
GROUND = -1.2


def n3(x, y, z, seed):
    return noise.noise(Vector((x + seed * 17.13, y - seed * 9.71, z + seed * 3.37)), noise_basis=BASIS)


def fbm3(x, y, z, seed, octaves=4):
    total = 0.0
    amp = 1.0
    freq = 1.0

    for o in range(octaves):
        total += amp * n3(x * freq, y * freq, z * freq, seed + o * 5)
        amp *= 0.5
        freq *= 2.03

    return total * 0.55


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)

    return t * t * (3 - 2 * t)


def hashf(*k):
    h = 2166136261

    for v in k:
        for b in struct.pack("<d", float(v)):
            h = ((h ^ b) * 16777619) & 0xFFFFFFFF

    return (h & 0xFFFFFF) / float(0xFFFFFF)


def plan(a, b, power, spacing, seed):
    dense = 4000
    pts = []

    for i in range(dense):
        t = 2 * math.pi * i / dense
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / power), c)
        y = b * math.copysign(abs(s) ** (2 / power), s)
        k = 1 + 0.1 * n3(x * 0.1, y * 0.1, 0, seed) + 0.04 * n3(x * 0.35, y * 0.35, 0, seed + 1)
        pts.append((x * k, y * k))

    pts = np.array(pts)
    seg = np.linalg.norm(np.roll(pts, -1, 0) - pts, axis=1)
    arc = np.concatenate([[0], np.cumsum(seg)])
    total = arc[-1]
    count = max(12, int(round(total / spacing)))
    out = []

    for k in range(count):
        target = total * k / count
        j = int(np.searchsorted(arc, target, side="right") - 1)
        f = (target - arc[j]) / max(seg[j], 1e-9)
        p = pts[j] + (pts[(j + 1) % dense] - pts[j]) * f
        out.append((float(p[0]), float(p[1])))

    return out


class Cliff:
    def __init__(self, seed, width, height, depth, tiers, offset, joints, power=4.5, spacing=0.42, lip=0.22, erosion=0.75):
        self.seed = seed
        self.a = width / 2
        self.b = depth / 2
        self.height = height
        self.tiers = tiers
        self.offset = offset
        self.power = power
        self.spacing = spacing
        self.lip = lip
        self.erosion = erosion
        self.medial = max(self.a - self.b * 0.92, 0.0)
        self.joints = []
        x = -self.a + joints[0] * hashf(seed, 1)

        while x < self.a:
            self.joints.append(x)
            x += joints[0] + (joints[1] - joints[0]) * hashf(seed, x)

        self.blocks = [0.9 * (hashf(seed, k, 3) - 0.5) for k in range(len(self.joints) + 1)]
        tops = []

        for lo, hi, kind in fr_strata.beds():
            for shift in range(-2, 3):
                z = hi + shift * fr_strata.PERIOD_V - offset

                if height * 0.55 < z < height - 0.4 and fr_strata.KINDS[kind]["hard"]:
                    tops.append(z)

        self.cuts = [tops[int(hashf(seed, k, 11) * len(tops))] if tops and hashf(seed, k, 12) < 0.4 else None for k in range(len(self.joints) + 1)]
        self.cross = [(-self.b * 0.35 + self.b * 0.7 * hashf(seed, k, 9)) for k in range(2)]

    def bed(self, z):
        return fr_strata.bed_at(z + self.offset)

    def rows(self):
        zs = set()
        z = GROUND

        while z < self.height:
            zs.add(round(z, 3))
            z += 0.24

        for lo, hi, kind in fr_strata.beds():
            for shift in range(-2, 3):
                base = lo + shift * fr_strata.PERIOD_V - self.offset

                for dz in (-0.05, 0.04, 0.14):
                    if GROUND < base + dz < self.height:
                        zs.add(round(base + dz, 3))

        for top, _ in self.tiers:
            for dz in (-0.18, -0.06, 0.05, 0.16):
                zs.add(round(top + dz, 3))

        for dz in (0.5, 0.25, 0.1, 0.0):
            zs.add(round(self.height - dz, 3))

        out = []

        for z in sorted(zs):
            if z > self.height:
                continue

            if out and z - out[-1] < 0.035:
                continue

            out.append(z)

        return out

    def anchor(self, x, y):
        return Vector((min(max(x, -self.medial), self.medial), 0.0))

    def blend(self, x, part):
        values = [part(k) for k in range(len(self.joints) + 1)]
        out = values[0]

        for i, j in enumerate(self.joints):
            out += (values[i + 1] - values[i]) * smooth(j - 0.5, j + 0.5, x)

        return out

    def segment(self, x):
        k = 0

        for j in self.joints:
            if x > j:
                k += 1

        return k

    def inset(self, x, y, z):
        seed = self.seed
        def part(k):
            value = self.blocks[k] * (0.7 + 0.6 * n3(0.0, 0.0, z * 0.15, seed + k))

            for i, (top, setback) in enumerate(self.tiers):
                share = 0.0 if hashf(seed, k, i, 42) < 0.3 else 0.3 + 1.6 * hashf(seed, k, i, 41)
                value += setback * share * smooth(top - 0.03, top + 0.1, z)

            if self.cuts[k] is not None:
                value += 4.0 * smooth(self.cuts[k] - 0.03, self.cuts[k] + 0.12, z)

            return value

        d = self.blend(x, part)

        for top, setback in self.tiers:
            d += 0.35 * n3(x * 0.08, y * 0.08, top, seed + 40) * smooth(top - 0.03, top + 0.1, z)

        k, lo, hi, kind = self.bed(z)
        below = z + self.offset - lo
        above = hi - (z + self.offset)

        if fr_strata.KINDS[kind]["hard"]:
            gate = smooth(0.05, 0.45, n3(x * 0.11, y * 0.11, k * 3.7, seed + 50))
            under = self.lip * (0.05 + 1.3 * gate)
            d += under * (1 - smooth(0.0, 0.12, below))
            d += 0.06 * gate * (1 - smooth(0.0, 0.1, above)) ** 2
        else:
            t = below / max(hi - lo, 1e-3)
            gate = smooth(-0.2, 0.35, n3(x * 0.1, y * 0.1, k * 1.7, seed + 60))
            d += (0.05 + 0.4 * gate) * (0.6 + 0.4 * math.sin(math.pi * t))

        d += 0.16 * n3(x * 0.14, y * 0.14, k * 0.7, seed + 70)
        wx = x + 0.6 * n3(x * 0.3, y * 0.3, z * 0.3, seed + 71)
        wy = y + 0.6 * n3(x * 0.3, y * 0.3, z * 0.3, seed + 72)
        d += 0.13 * (noise.cell(Vector((wx * 0.42 + k * 7.3, wy * 0.42 - k * 3.1, k * 1.7 + seed))) - 0.5) * 2
        d += self.erosion * fbm3(x * 0.07, y * 0.07, z * 0.06, seed + 80, 3)
        alcove = n3(x * 0.09, y * 0.09, z * 0.08, seed + 85)
        d += self.erosion * 3.0 * max(alcove, 0.0) ** 1.3 - self.erosion * 0.8 * max(-alcove, 0.0)
        d += 0.1 * abs(n3(x * 1.3, y * 1.3, z * 0.12, seed + 87))
        d += 0.08 * fbm3(x * 0.5, y * 0.5, z * 0.5, seed + 90, 2)

        for j in self.joints:
            w = abs(x - j)

            if w < 1.4:
                depth = 0.45 + 0.65 * hashf(seed, j, 5)
                start = self.height * hashf(seed, j, 6) * 0.5 - 0.5
                width = 0.22 + 0.14 * smooth(start, self.height, z)
                d += depth * math.exp(-(w / width) ** 2) * smooth(start - 0.3, start + 0.3, z)

        for c in self.cross:
            w = abs(y - c)

            if w < 1.2 and abs(x) > self.medial * 0.6:
                d += 0.5 * math.exp(-(w / 0.3) ** 2)

        if z > self.height - 0.35:
            u = (z - (self.height - 0.35)) / 0.35
            d += 0.28 * u * u

        if z < 0.4:
            d -= 0.3 * (0.4 - z) * (0.6 + 0.4 * n3(x * 0.3, y * 0.3, 0, seed + 95))

        return d

    def build(self):
        ring = plan(self.a, self.b, self.power, self.spacing, self.seed)
        verts = []
        faces = []
        rows = self.rows()

        for z in rows:
            for x, y in ring:
                p = Vector((x, y))
                c = self.anchor(x, y)
                r = (p - c).length
                direction = (p - c) / max(r, 1e-6)
                d = min(max(self.inset(x, y, z), -0.9), r * 0.86)
                q = p - direction * d
                verts.append((q.x, q.y, z))

        n = len(ring)
        top = len(rows) - 1
        cap = [0.8, 0.58, 0.36, 0.16, 0.0]

        for f in cap:
            for i in range(n):
                vx, vy, vz = verts[top * n + i]
                c = self.anchor(vx, vy)
                p = c + (Vector((vx, vy)) - c) * f
                lump = 0.22 * fbm3(p.x * 0.15, p.y * 0.15, 0, self.seed + 30, 2) + 0.25 * (1 - f) * (0.5 + 0.5 * n3(p.x * 0.05, p.y * 0.05, 1, self.seed))
                verts.append((p.x, p.y, self.height + lump * (1 - f * 0.6)))

        count = len(rows) + len(cap)

        for r in range(count - 1):
            for i in range(n):
                a = r * n + i
                b = r * n + (i + 1) % n
                faces.append((a, b, b + n, a + n))

        return verts, faces


def rounded(seed, size, flatten, power=2.0, rough=0.28, subdiv=4, cuts=0):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = []
    planes = []

    for c in range(cuts):
        a = 2 * math.pi * hashf(seed, c, 1)
        e = (hashf(seed, c, 2) - 0.3) * 1.2
        nrm = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))).normalized()
        planes.append((nrm, 0.5 + 0.32 * hashf(seed, c, 3)))

    for v in bm.verts:
        p = v.co.normalized()
        q = Vector((math.copysign(abs(p.x) ** (2 / power), p.x), math.copysign(abs(p.y) ** (2 / power), p.y), math.copysign(abs(p.z) ** (2 / power), p.z)))
        r = 1 + rough * fbm3(p.x * 0.9, p.y * 0.9, p.z * 0.9, seed, 4) + 0.08 * n3(p.x * 2.5, p.y * 2.5, p.z * 2.5, seed + 3)
        q = q * r

        for nrm, off in planes:
            over = q.dot(nrm) - off

            if over > -0.025:
                soft = over + 0.025
                q -= nrm * (soft - 0.025 * (1 - math.exp(-soft / 0.025)))

        q *= 1 + 0.035 * (noise.cell(q * 1.7 + Vector((seed, 0, 0))) - 0.5) * 2 * (1 if cuts else 0)
        q += Vector((n3(q.x * 4, q.y * 4, q.z * 4, seed + 5), n3(q.x * 4, q.y * 4, q.z * 4, seed + 6), n3(q.x * 4, q.y * 4, q.z * 4, seed + 7))) * 0.03
        tilt = (hashf(seed, 21) - 0.5) * 0.5
        q = Vector((q.x, q.y * math.cos(tilt) - q.z * math.sin(tilt), q.y * math.sin(tilt) + q.z * math.cos(tilt)))
        q = Vector((q.x * size[0], q.y * size[1], q.z * size[2]))

        if q.z < 0:
            q.z *= flatten

        verts.append((q.x, q.y, q.z))

    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    low = min(v[2] for v in verts)

    return [(x, y, z - low - 0.12 * size[2]) for x, y, z in verts], faces


def to_object(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.002)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()

    return ob


def decimated(ob, target, crease_degrees=None):
    copy = ob.copy()
    copy.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    tris = len(copy.data.polygons)

    if target < tris:
        mod = copy.modifiers.new("dec", "DECIMATE")
        mod.ratio = target / tris
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = copy
        bpy.ops.object.modifier_apply(modifier=mod.name)

    me = copy.data
    if crease_degrees is not None:
        bm = bmesh.new()
        bm.from_mesh(me)
        threshold = math.radians(crease_degrees)
        sharp = [edge for edge in bm.edges if edge.is_manifold and edge.calc_face_angle() > threshold]
        bmesh.ops.split_edges(bm, edges=sharp)
        bm.to_mesh(me)
        bm.free()
    me.calc_loop_triangles()
    verts = [v.co.copy() for v in me.vertices]
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    bpy.data.objects.remove(copy, do_unlink=True)

    return verts, tris


def bvh_of(ob):
    me = ob.data
    me.calc_loop_triangles()

    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles])


def hemisphere(count):
    out = []

    for i in range(count):
        u = (i + 0.5) / count
        phi = i * 2.399963
        r = math.sqrt(u)
        out.append(Vector((r * math.cos(phi), r * math.sin(phi), math.sqrt(max(0.0, 1 - u)))))

    return out


DIRS = hemisphere(40)


def occlusion(bvh, p, n, reach):
    t = n.orthogonal().normalized()
    b = n.cross(t)
    hit = 0.0

    for d in DIRS:
        w = (t * d.x + b * d.y + n * d.z).normalized()
        origin = p + n * 0.03
        loc, _, _, dist = bvh.ray_cast(origin, w, reach)

        if loc is not None:
            hit += 1 - (dist / reach) * 0.5
        elif w.z < -0.02 and origin.z > 0:
            ground = origin.z / -w.z

            if ground < reach:
                hit += 0.7 * (1 - ground / reach)

    return hit / len(DIRS)


def shade(verts, tris, bvh, reach, seed, scale_v):
    normals = [Vector((0, 0, 0)) for _ in verts]

    for a, b, c in tris:
        fn = (verts[b] - verts[a]).cross(verts[c] - verts[a])

        for i in (a, b, c):
            normals[i] += fn

    normals = [n.normalized() if n.length > 1e-12 else Vector((0, 0, 1)) for n in normals]
    colours = []

    for p, n in zip(verts, normals):
        ao = occlusion(bvh, p, n, reach)
        light = 1.04 - 0.85 * ao
        light = max(0.3, min(1.0, light))
        tone = 1 + 0.07 * fbm3(p.x * 0.2, p.y * 0.2, p.z * 0.2, seed + 7, 2)
        dust = smooth(0.45, 0.85, n.z) * 0.55 + smooth(0.6, 0.0, p.z) * 0.45
        tone *= 1 - 0.12 * smooth(0.2, 0.7, n.z) * (0.5 + 0.5 * n3(p.x * 0.8, p.y * 0.8, p.z * 0.8, seed + 9))
        tone *= 1 - 0.14 * smooth(0.1, 0.6, n3(p.x * 0.6, p.y * 0.6, p.z * 0.6, seed + 13))
        r = light * tone * (0.97 + 0.03 * dust)
        g = light * tone * (0.95 + 0.07 * dust)
        bl = light * tone * (0.93 + 0.09 * dust)
        colours.append((min(r, 1.0), min(g, 1.0), min(bl, 1.0)))

    return normals, colours


def project(verts, tris, offset, scale_v, tile_size):
    positions, uvs, indices = [], [], []
    index = {}
    for tri in tris:
        a, b, c = (verts[i] for i in tri)
        normal = (b - a).cross(c - a)
        axes = [abs(n) for n in normal]
        plane = max(range(3), key=axes.__getitem__) if tile_size else (
            2 if normal.z > 0.72 * normal.length else 0 if axes[0] > axes[1] else 1
        )
        for i in tri:
            key = i, plane
            if key not in index:
                p = verts[i]
                x, y, z = p
                if tile_size:
                    u, v = ((y, z), (x, z), (x, y))[plane]
                    u, v = u / tile_size, -v / tile_size
                else:
                    u = (y if plane == 0 else x) / fr_strata.PERIOD_U
                    v = (fr_strata.TOP - (z * scale_v + offset)) / fr_strata.PERIOD_V
                    if plane == 2:
                        u += 0.4 * y / fr_strata.PERIOD_U
                        v += 0.0015 * y
                index[key] = len(positions)
                positions.append(p)
                uvs.append((u, v))
            indices.append(index[key])
    return positions, uvs, index, indices


def surface_error(source, verts, tris):
    bvh = BVHTree.FromPolygons(verts, tris)
    worst = 0.0
    me = source.data

    for v in list(me.vertices)[::3]:
        loc, _, _, dist = bvh.find_nearest(v.co)

        if loc is not None:
            worst = max(worst, dist)

    return worst


def emit(name, ob, targets, reach, seed, offset, scale_v, out, test, image, pigment,
         crease_degrees=None, tile_size=None, stone_tint=None):
    bvh = bvh_of(ob)
    errors = []
    report = [name]

    for level, target in enumerate(targets):
        verts, tris = decimated(ob, target, crease_degrees)
        normals, colours = shade(verts, tris, bvh, reach, seed, scale_v)
        pos, uvs, index, indices = project(verts, tris, offset, scale_v, tile_size)
        if name in fr_strata.ROCK_TILES and tile_size:
            points = np.array([(p.x, p.z, -p.y) for p in pos], np.float32)
            uvs = fr_strata.race_uv(name, points, np.asarray(uvs, np.float32) * tile_size)
        lookup = {v: k for k, v in index.items()}
        nrm = [normals[lookup[k][0]] for k in range(len(pos))]
        col = [colours[lookup[k][0]] for k in range(len(pos))]
        stem = name if level == 0 else f"{name}.lod{level}"
        if pigment:
            bands = [fr_strata.bed_at(p.z * scale_v + offset) for p in pos]
            for i, ((_, lo, hi, kind), p) in enumerate(zip(bands, pos)):
                tone = fr_strata.KINDS[kind]["colour"]
                h = p.z * scale_v + offset
                parting = smooth(0.0, 0.14, min(h - lo, hi - h))
                col[i] = tuple(min(1, (v * 0.78 + 0.22) * (c / 255 + 0.10) * (0.87 + 0.13 * parting)) for v, c in zip(col[i], tone))

        if stone_tint is not None:
            col = [tuple(v * t for v, t in zip(color, stone_tint(p))) for p, color in zip(pos, col)]

        write_glb(os.path.join(out, stem + ".glb"), pos, nrm, col, uvs, indices)

        if test and level == 0:
            write_glb(os.path.join(test, stem + ".glb"), pos, nrm, col, uvs, indices, image, "image/jpeg")

        if level:
            errors.append(surface_error(ob, verts, tris))

        report.append(f"L{level} {len(tris)}")

    if errors:
        with open(os.path.join(out, name + ".lods"), "w") as f:
            f.write(" ".join(f"{e:.4f}" for e in errors) + "\n")

    report.append("err " + " ".join(f"{e:.3f}" for e in errors))
    print("BUILT", " ".join(report))


def rubble(cliff, count, seed):
    verts = []
    faces = []

    for k in range(count):
        side = -1 if hashf(seed, k) < 0.75 else 1
        x = (hashf(seed, k, 1) * 2 - 1) * cliff.a * 0.85
        y = side * (cliff.b + 0.4 + 1.6 * hashf(seed, k, 2))
        s = 0.35 + 0.75 * hashf(seed, k, 3)
        vs, fs = rounded(seed * 31 + k, (s * 1.2, s, s * 0.7), 0.3, 2.6, 0.3, 1)
        base = len(verts)
        verts += [(vx + x, vy + y, vz - 0.05) for vx, vy, vz in vs]
        faces += [tuple(i + base for i in f) for f in fs]

    return verts, faces


LEDGES = {
    "ledge_0": dict(cliff=dict(seed=301, width=8.0, height=4.0, depth=6.0, tiers=[(2.4, 1.6)], offset=3.1, joints=(2.6, 4.5), power=3.0, spacing=0.3, lip=0.28, erosion=1.5), rubble=4, targets=(1500, 700)),
    "ledge_1": dict(cliff=dict(seed=302, width=18.0, height=14.0, depth=12.0, tiers=[(4.7, 1.3), (8.9, 1.1)], offset=0.6, joints=(3.0, 6.0), power=4.8, spacing=0.42, lip=0.26, erosion=1.5), rubble=6, targets=(4500, 1900)),
    "ledge_2": dict(cliff=dict(seed=303, width=30.0, height=10.0, depth=12.0, tiers=[(3.65, 2.0), (7.45, 1.6)], offset=-0.4, joints=(3.2, 7.0), power=6.0, spacing=0.45, lip=0.28, erosion=1.6), rubble=8, targets=(4800, 2000)),
}

BOULDERS = {
    "boulder_0": dict(seed=401, size=(1.05, 0.85, 0.72), flatten=0.35, power=2.6, rough=0.24, cuts=6, targets=(440, 220), offset=6.6, scale_v=1.6),
    "boulder_1": dict(seed=402, size=(1.5, 1.2, 1.0), flatten=0.3, power=3.0, rough=0.22, cuts=7, targets=(480, 240), offset=10.6, scale_v=1.4),
}


def main():
    out = os.environ["OUT"]
    test = os.environ.get("TEST")
    pigment = os.environ.get("BAKE_STRATA_RGB") == "1"
    only = set(filter(None, os.environ.get("ONLY", "").split(",")))
    image = open(os.environ["ROCK_JPG"], "rb").read() if test else None
    os.makedirs(out, exist_ok=True)

    if test:
        os.makedirs(test, exist_ok=True)

    for name, spec in LEDGES.items():
        if only and name not in only:
            continue

        cliff = Cliff(**spec["cliff"])
        verts, faces = cliff.build()
        rv, rf = rubble(cliff, spec["rubble"], spec["cliff"]["seed"])
        base = len(verts)
        verts += rv
        faces += [tuple(i + base for i in f) for f in rf]
        ob = to_object(name, verts, faces)
        print("DENSE", name, len(ob.data.polygons))
        emit(name, ob, spec["targets"], 4.0, cliff.seed, cliff.offset, 1.0, out, test, image, pigment)

    for name, spec in BOULDERS.items():
        if only and name not in only:
            continue

        verts, faces = rounded(spec["seed"], spec["size"], spec["flatten"], spec["power"], spec["rough"], 4, spec["cuts"])
        ob = to_object(name, verts, faces)
        emit(name, ob, spec["targets"], 1.0, spec["seed"], spec["offset"], spec["scale_v"], out, test, image, pigment)


if __name__ == "__main__":
    main()
