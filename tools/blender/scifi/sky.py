import math
import random

import bpy
import sf
from mathutils import Vector

R = 430.0
SUN = Vector((0.48, 0.77, 0.42)).normalized()
MOON = Vector((0.72, -0.55, 0.3)).normalized()
PLANET = Vector((-0.45, -0.75, 0.42)).normalized()


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))

    return t * t * (3 - 2 * t)


def noise(p, seed):
    x, y, z = p
    s = 0.0
    amp = 1.0
    tot = 0.0

    for o in range(4):
        f = 2 ** o
        s += amp * (math.sin(x * 2.1 * f + seed) * math.sin(y * 2.7 * f + seed * 1.3) * math.sin(z * 1.9 * f + seed * 0.7) * 0.5 + 0.5)
        tot += amp
        amp *= 0.55

    return s / tot


def sky_color(d):
    el = d.z
    horizon = (0.86, 0.46, 0.3)
    low = (0.62, 0.3, 0.38)
    mid = (0.34, 0.17, 0.38)
    top = (0.09, 0.07, 0.2)
    c = lerp(horizon, low, smooth(-0.02, 0.18, el))
    c = lerp(c, mid, smooth(0.15, 0.45, el))
    c = lerp(c, top, smooth(0.4, 0.95, el))
    neb = noise((d.x * 2.0, d.y * 2.0, d.z * 2.0), 3.1)
    band = math.exp(-((d.x * 0.7 - d.y * 0.5 + d.z * 0.6 - 0.25) ** 2) / 0.07)
    c = lerp(c, (0.62, 0.22, 0.5), band * smooth(0.45, 0.8, neb) * 0.55)
    c = lerp(c, (0.18, 0.4, 0.52), band * smooth(0.62, 0.85, noise((d.x * 3.0, d.y * 3.0, d.z * 3.0), 7.7)) * 0.45)
    glow = max(0.0, d.dot(SUN)) ** 6
    c = lerp(c, (1.0, 0.72, 0.42), glow * 0.55)
    halo = max(0.0, d.dot(MOON)) ** 18
    c = lerp(c, (0.6, 0.85, 0.95), halo * 0.35)

    if el < 0:
        c = lerp(c, (0.36, 0.2, 0.2), smooth(0.0, -0.12, el))

    return c


class Mesh:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.cols = []

    def quad(self, pts, cols, toward=None):
        if toward is not None:
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            cen = sum(pts, Vector()) / len(pts)

            if n.dot(toward - cen) < 0:
                pts = list(reversed(pts))
                cols = list(reversed(cols))

        base = len(self.verts)
        self.verts.extend(pts)
        self.faces.append(tuple(range(base, base + len(pts))))
        self.cols.append(cols)

    def build(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        me.update()
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")

        for poly, cs in zip(me.polygons, self.cols):
            for li, c in zip(poly.loop_indices, cs):
                col.data[li].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)

        me.color_attributes.active_color = col
        mat = bpy.data.materials.new("kit")
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        uv = me.uv_layers.new(name="UV")

        for d in uv.data:
            d.uv = (0.0, 0.0)

        me.normals_split_custom_set([(0.0, 0.0, 1.0)] * len(me.loops))
        ob["group"] = "road"

        return ob


def dome(m):
    seg = 56
    rings = [math.radians(a) for a in (-14, -4, 0, 3, 7, 12, 18, 25, 33, 42, 52, 63, 76, 90)]

    def dirp(az, el):
        return Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))

    for j in range(len(rings) - 1):
        for i in range(seg):
            a0 = 2 * math.pi * i / seg
            a1 = 2 * math.pi * (i + 1) / seg
            ds = [dirp(a0, rings[j]), dirp(a0, rings[j + 1]), dirp(a1, rings[j + 1]), dirp(a1, rings[j])]
            m.quad([d * R for d in ds], [sky_color(d) for d in ds], Vector())


def billboard(m, d, size, cols, dist=R * 0.96, n=10, rings=None):
    c = d * dist
    t = d.cross(Vector((0, 0, 1)))

    if t.length < 1e-3:
        t = Vector((1, 0, 0))

    t.normalize()
    b = t.cross(d).normalized()

    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        p0 = c + (t * math.cos(a0) + b * math.sin(a0)) * size
        p1 = c + (t * math.cos(a1) + b * math.sin(a1)) * size
        m.quad([c, p1, p0], [cols[0], cols[1], cols[1]], Vector())


def planet(m):
    c = PLANET * (R * 0.7)
    rad = 40.0
    light = (SUN - PLANET * 0.6).normalized()
    t = PLANET.cross(Vector((0, 0, 1))).normalized()
    b = t.cross(PLANET).normalized()
    lat_n, lon_n = 14, 28

    def pt(la, lo):
        v = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)))

        return v

    def col(v):
        band = 0.5 + 0.5 * math.sin(v.z * 9.0 + math.sin(v.x * 3.0) * 0.8)
        base = lerp((0.86, 0.52, 0.34), (0.66, 0.36, 0.32), band)
        base = lerp(base, (0.94, 0.78, 0.6), smooth(0.75, 0.95, 0.5 + 0.5 * math.sin(v.z * 23.0)) * 0.4)
        lit = max(0.0, v.dot(light))
        k = 0.16 + 0.95 * lit ** 0.8
        rim = (1 - abs(v.dot(-PLANET))) ** 3 * 0.25

        return tuple(base[i] * k + rim * (0.7, 0.5, 0.8)[i] for i in range(3))

    for j in range(lat_n):
        for i in range(lon_n):
            la0 = -math.pi / 2 + math.pi * j / lat_n
            la1 = -math.pi / 2 + math.pi * (j + 1) / lat_n
            lo0 = 2 * math.pi * i / lon_n
            lo1 = 2 * math.pi * (i + 1) / lon_n
            vs = [pt(la0, lo0), pt(la1, lo0), pt(la1, lo1), pt(la0, lo1)]
            m.quad([c + v * rad for v in vs], [col(v) for v in vs], c + sum(vs, Vector()) / 4 * rad * 2)

    tilt = Vector((0.25, -0.2, 1.0)).normalized()
    u = tilt.cross(Vector((1, 0, 0))).normalized()
    w = tilt.cross(u).normalized()
    bands = [(1.25, 1.45, (0.82, 0.66, 0.52)), (1.48, 1.72, (0.7, 0.5, 0.46)), (1.76, 1.95, (0.88, 0.74, 0.6)), (1.98, 2.08, (0.6, 0.44, 0.48))]
    seg = 48

    for r0, r1, cc in bands:
        for i in range(seg):
            a0 = 2 * math.pi * i / seg
            a1 = 2 * math.pi * (i + 1) / seg
            pts = []
            cs = []

            for a, r in ((a0, r0), (a1, r0), (a1, r1), (a0, r1)):
                v = (u * math.cos(a) + w * math.sin(a)) * r * rad
                behind = v.dot(-PLANET) < 0 and (v - PLANET * v.dot(PLANET)).length < rad
                shade = 0.35 if behind else 1.0
                lit = 0.55 + 0.45 * max(0.0, v.normalized().dot(light))
                pts.append(c + v)
                cs.append(tuple(cc[k] * shade * lit for k in range(3)))

            m.quad(pts, cs)
            m.quad(list(reversed(pts)), list(reversed(cs)))


def stars(m):
    r = random.Random(5)
    n = 0

    while n < 260:
        d = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.25, 1))).normalized()

        if d.z < 0.3 or d.dot(SUN) > 0.8 or d.dot(PLANET) > 0.9:
            continue

        s = r.uniform(0.6, 1.4) * (1.7 if r.random() < 0.08 else 1.0)
        sky = sky_color(d)
        tint = r.choice(((1.0, 0.97, 0.92), (0.88, 0.95, 1.0), (1.0, 0.9, 0.86)))
        fade = smooth(0.3, 0.6, d.z)
        cc = tuple(sky[i] + (tint[i] - sky[i]) * fade * r.uniform(0.7, 1.0) for i in range(3))
        billboard(m, d, s, (cc, cc), R * 0.97, 4)
        n += 1


def skydome():
    sf.setup(90)
    m = Mesh()
    dome(m)
    stars(m)
    planet(m)
    billboard(m, SUN, 15, ((1.0, 0.96, 0.84), (1.0, 0.76, 0.46)), R * 0.95, 16)
    billboard(m, SUN, 32, ((1.0, 0.7, 0.42), (0.9, 0.45, 0.3)), R * 0.955, 16)
    billboard(m, MOON, 6, ((0.92, 1.0, 1.0), (0.6, 0.88, 0.98)), R * 0.95, 12)
    billboard(m, MOON, 13, ((0.55, 0.8, 0.92), (0.4, 0.42, 0.62)), R * 0.955, 12)

    return m.build("skydome")


ALL = {"skydome": skydome}
