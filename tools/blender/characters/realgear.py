import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import realkit as rk

PARTS = []


class Part:
    def __init__(self, name, low, highs, weight):
        self.name = name
        self.low = low
        self.highs = [h for h in highs if h is not None]
        self.weight = weight
        low["part"] = name

        for h in self.highs:
            h["part"] = name


def to(ob, collection):
    rk.coll(collection).objects.link(ob)

    for c in list(ob.users_collection):
        if c.name != collection:
            c.objects.unlink(ob)

    return ob


def role(ob, r):
    ob["role"] = r

    return ob


def add(name, low, highs, weight):
    to(low, "LOW")

    for h in highs:
        if h is not None:
            to(h, "HIGH")

    PARTS.append(Part(name, low, highs, weight))

    return low


def finish_low(ob, angle=48):
    for p in ob.data.polygons:
        p.use_smooth = True

    ob.data.set_sharp_from_angle(angle=math.radians(angle))

    return ob


def bevel(ob, width, segs, angle=35):
    if width <= 0:
        return ob

    m = ob.modifiers.new("bev", "BEVEL")
    m.width = width
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    m.profile = 0.5
    m.use_clamp_overlap = True
    rk.apply_mods(ob)

    return ob


def subsurf(ob, levels):
    if levels <= 0:
        return ob

    m = ob.modifiers.new("ss", "SUBSURF")
    m.levels = levels
    m.render_levels = levels
    rk.apply_mods(ob)

    return ob


class Wrap:
    du = 0.5

    def __init__(self, tree, centre, axis, e1, e2, smooth_r=None):
        self.tree = tree
        self.c = Vector(centre)
        self.axis = Vector(axis).normalized()
        self.e1 = Vector(e1).normalized()
        self.e2 = Vector(e2).normalized()
        self.cache = {}

    def radius(self, a, v):
        key = (round(a, 4), round(v, 4))

        if key in self.cache:
            return self.cache[key]

        o = self.c + self.axis * v
        d = self.e1 * math.cos(a) + self.e2 * math.sin(a)
        hit = self.tree.ray_cast(o, d, 0.6)
        r = (hit[0] - o).length if hit[0] is not None else 0.15
        self.cache[key] = r

        return r

    def M(self, u, v, d):
        a = math.radians(u)
        o = self.c + self.axis * v
        dirv = self.e1 * math.cos(a) + self.e2 * math.sin(a)

        return o + dirv * (self.radius(a, v) + d)


class Bent:
    du = 0.004

    def __init__(self, y_surface, z0, R, side=-1, tilt=0.0, x0=0.0):
        self.ys = y_surface
        self.z0 = z0
        self.R = R
        self.side = side
        self.tilt = tilt
        self.x0 = x0

    def M(self, u, v, d):
        a = u / self.R
        r = self.R + d
        x = self.x0 + r * math.sin(a) * (-self.side)
        y = self.ys - self.side * self.R + self.side * r * math.cos(a)
        y += self.side * (-self.tilt) * v

        return Vector((x, y, self.z0 + v))


def frame(S, u, v, d, du=None, dv=0.005):
    du = du or getattr(S, "du", 0.5)
    p = S.M(u, v, d)
    tu = (S.M(u + du, v, d) - S.M(u - du, v, d)).normalized()
    tv = (S.M(u, v + dv, d) - S.M(u, v - dv, d)).normalized()
    n = (S.M(u, v, d + 0.01) - p).normalized()
    tv = (tv - n * tv.dot(n)).normalized()
    tu = tv.cross(n).normalized()
    m = Matrix.Identity(4)
    m.col[0][:3] = tu
    m.col[1][:3] = -n
    m.col[2][:3] = tv
    m.col[3][:3] = p

    return m


def panel(name, S, u0, u1, v0, v1, nu, nv, t, cut=0.0, bulge=0.0, closed=False, gap=0.0, taper=None):
    verts, faces = [], []
    cols = nu if closed else nu + 1
    uc = (u0 + u1) / 2

    def uv(i, j):
        u = u0 + (u1 - u0) * i / nu
        v = v0 + (v1 - v0) * j / nv

        if cut > 0 and v > v1 - cut:
            k = (v - (v1 - cut)) / cut
            u = uc + (u - uc) * (1 - 0.32 * k * abs(u - uc) / max(abs(u1 - uc), 1e-6))

        if taper:
            u = uc + (u - uc) * taper(v)

        return u, v

    def bump(i, j):
        fu = 2 * i / nu - 1
        fv = 2 * j / nv - 1

        return bulge * (1 - fu * fu) * (1 - fv * fv)

    for layer in (0, 1):
        for j in range(nv + 1):
            for i in range(cols):
                u, v = uv(i, j)
                verts.append(tuple(S.M(u, v, gap + (t + bump(i, j) if layer else 0))))

    n = cols * (nv + 1)

    def idx(i, j, layer):
        return layer * n + j * cols + (i % cols)

    for j in range(nv):
        for i in range(nu):
            faces.append((idx(i, j, 1), idx(i + 1, j, 1), idx(i + 1, j + 1, 1), idx(i, j + 1, 1)))
            faces.append((idx(i, j + 1, 0), idx(i + 1, j + 1, 0), idx(i + 1, j, 0), idx(i, j, 0)))

    for i in range(nu):
        faces.append((idx(i, 0, 0), idx(i + 1, 0, 0), idx(i + 1, 0, 1), idx(i, 0, 1)))
        faces.append((idx(i, nv, 1), idx(i + 1, nv, 1), idx(i + 1, nv, 0), idx(i, nv, 0)))

    if not closed:
        for j in range(nv):
            faces.append((idx(0, j + 1, 0), idx(0, j + 1, 1), idx(0, j, 1), idx(0, j, 0)))
            faces.append((idx(nu, j, 0), idx(nu, j, 1), idx(nu, j + 1, 1), idx(nu, j + 1, 0)))

    ob = rk.obj(name, verts, faces)
    rk.fix_normals(ob)

    return ob


def placed_box(name, M, size, local=(0, 0, 0), bev=0.006, segs=1, rot=None):
    ob = rk.rbox(name, size, (0, 0, 0), bev, segs, rot=rot)
    ob.data.transform(M @ Matrix.Translation(Vector(local)))

    return ob


def stitches(name, M, w, h, y, inset=0.005, dash=0.004, gapl=0.0028, edges="lrtb"):
    verts, faces = [], []
    s = 0.0007

    def seg(a, b):
        d = (b - a)
        L = d.length
        n = max(1, int(L / (dash + gapl)))
        dn = d.normalized()
        side = Vector((0, 1, 0)).cross(dn).normalized() * s

        for k in range(n):
            p0 = a + dn * (k * (dash + gapl))
            p1 = p0 + dn * dash
            base = len(verts)
            verts.extend([p0 - side, p1 - side, p1 + side, p0 + side])
            faces.append((base, base + 1, base + 2, base + 3))

    hw, hh = w / 2 - inset, h / 2 - inset
    c = {"l": ((-hw, -hh), (-hw, hh)), "r": ((hw, -hh), (hw, hh)), "t": ((-hw, hh), (hw, hh)), "b": ((-hw, -hh), (hw, -hh))}

    for e in edges:
        (x0, z0), (x1, z1) = c[e]
        seg(Vector((x0, y, z0)), Vector((x1, y, z1)))

    if not verts:
        return None

    ob = rk.obj(name, verts, faces)
    ob.data.transform(M)
    rk.fix_normals(ob)

    return ob


def molle_rows(name, S, u0, u1, v0, v1, d, rows, du_seg, w_seg):
    obs = []
    v = v0

    for r in range(rows):
        vc = v + 0.0125

        if vc + 0.0125 > v1:
            break

        uu = u0 + du_seg / 2

        while uu < u1:
            m = frame(S, uu, vc, d)
            obs.append(placed_box(f"{name}_{r}", m, (w_seg, 0.0028, 0.025), (0, -0.0014, 0), 0.0006, 1))
            uu += du_seg

        v += 0.0381

    if not obs:
        return None

    return rk.join(name, obs)


class Ellip:
    du = 0.5

    def __init__(self, c, rx, ry, rz, R=None, flare=0.0):
        self.c = Vector(c)
        self.rx, self.ry, self.rz = rx, ry, rz
        self.R = R if R is not None else Matrix.Identity(3)
        self.flare = flare

    def local(self, u, v, d):
        a = math.radians(u)
        s = math.sqrt(max(1 - (v / self.rz) ** 2, 1e-4))

        if v < 0 and self.flare:
            s *= 1 + self.flare * (-v / self.rz) ** 2

        p = Vector((self.rx * s * math.sin(a), -self.ry * s * math.cos(a), v))
        n = Vector((p.x / self.rx ** 2, p.y / self.ry ** 2, p.z / self.rz ** 2)).normalized()

        return p + n * d

    def M(self, u, v, d):
        return self.c + self.R @ self.local(u, v, d)


def strap(name, pts, w, t, up=None):
    verts, faces = [], []
    pts = [Vector(p) for p in pts]
    n = len(pts)

    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        d = (b - a).normalized()
        u = Vector(up) if up is not None else Vector((0, 0, 1))
        side = d.cross(u)

        if side.length < 1e-4:
            side = d.cross(Vector((0, 1, 0)))

        side.normalize()
        nrm = side.cross(d).normalized()

        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(p + side * sx * w / 2 + nrm * sy * t / 2)

    for i in range(n - 1):
        for k in range(4):
            a, b = i * 4 + k, i * 4 + (k + 1) % 4
            faces.append((a, b, b + 4, a + 4))

    faces.append((3, 2, 1, 0))
    faces.append(((n - 1) * 4, (n - 1) * 4 + 1, (n - 1) * 4 + 2, (n - 1) * 4 + 3))
    ob = rk.obj(name, verts, faces)
    rk.fix_normals(ob)

    return ob


def cyl(name, p0, p1, r, sides=12, r1=None):
    p0, p1 = Vector(p0), Vector(p1)
    x, y, z = rk.frame(p1 - p0)
    rings = []

    for p, rr in ((p0, r), (p1, r if r1 is None else r1)):
        rings.append([tuple(p + x * math.cos(2 * math.pi * i / sides) * rr + y * math.sin(2 * math.pi * i / sides) * rr) for i in range(sides)])

    return rk.loft(name, rings)


def sweep_ring(name, S, v0, v1, d, t, n=24):
    return panel(name, S, -180, 180, v0, v1, n, 1, t, closed=True, gap=d)
