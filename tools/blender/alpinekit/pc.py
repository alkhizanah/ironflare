import ctypes
import json
import math
import os
import random
import struct
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ak
import gear
import houses
import kit
import nature
import roles
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

V = Vector
ROOT = os.path.join(HERE, "..", "..", "..")
SHIPPED = os.environ.get("SHIPPED") or os.path.join(ROOT, "src", "client", "assets", "props", "alpine")
OUT = os.environ.get("OUT") or SHIPPED
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
MODULES = (ak, kit, houses, gear, nature)

CELLS = {f"board{i}": (0, 768 + 32 * i, 1024, 32) for i in (0, 1, 2, 3, 6, 7)}
CELLS.update(
    log=(0, 896, 1024, 64), masonry=(0, 0, 256, 192), bark=(256, 0, 128, 192), end=(384, 0, 128, 112), cut=(384, 112, 128, 80),
    panel=(512, 0, 512, 192), rock=(0, 192, 512, 192), slates=(512, 192, 256, 192), tin=(768, 192, 256, 128),
    beam0=(768, 320, 256, 32), beam1=(768, 352, 256, 32), front=(0, 384, 256, 96), lime=(0, 480, 256, 96),
    snow=(256, 384, 384, 138), lip=(256, 528, 384, 48), block=(640, 384, 128, 96), ice=(640, 480, 128, 96), glass=(768, 384, 256, 192),
    paint=(0, 576, 256, 128), slat0=(0, 704, 256, 32), slat1=(0, 736, 256, 32), shutter=(256, 576, 128, 192),
    tank=(384, 576, 256, 128), canvas=(384, 704, 128, 64), bough=(512, 704, 128, 64), plate=(640, 576, 128, 192),
    rail=(768, 576, 256, 96), liftglass=(768, 672, 128, 96), firn=(896, 672, 128, 96),
)
SNOW = np.array([250.0, 249.0, 247.0])
WOOD = {"board0", "board1", "board2", "board3", "log", "panel", "slat0", "slat1", "cut", "end"}
FINE = {"step": 0.26}
NOW = [None]
COARSE = {"barn": 1.8, "cabin": 1.35, "chalet": 1.25, "refuge": 1.3}
OLD = {}
COUNT = [0]


class Poly(ak.Poly):
    def __init__(self, pts, col, smooth=False, ao=True, cast=True, mat=None, uv=None, tint=1.0, grp=0):
        super().__init__(pts, col, smooth, ao, cast)
        self.mat = mat
        self.uv = uv
        self.tint = tint
        self.grp = grp

    def turn(self):
        self.pts.reverse()

        if self.uv:
            self.uv.reverse()


def xform(self, m):
    mirrored = m.determinant() < 0

    for f in self:
        f.pts = [m @ p for p in f.pts]

        if mirrored:
            f.turn()

    return self


def copy(self):
    return ak.Part(Poly(f.pts, f.col, f.smooth, f.ao, f.cast, f.mat, list(f.uv) if f.uv else None, f.tint, f.grp) for f in self)


def flip(part):
    for f in part:
        f.turn()

    return part


ak.Part.xform = xform
ak.Part.copy = copy


def serial():
    COUNT[0] += 1

    return COUNT[0]


def fbm(p, scale, octaves=3):
    q = V(p) / scale
    total, gain, norm = 0.0, 1.0, 0.0

    for _ in range(octaves):
        total += noise.noise(q) * gain
        norm += gain
        gain *= 0.5
        q = q * 2.03 + V((7.1, 3.3, 5.7))

    return total / norm


def kind(col):
    return roles.family(roles.ident(ak.rgb(col)))


def surface(rows, mat, uvs, col, tint=1.0, out=None, closed=False, smooth=True):
    part = ak.Part()
    grp = serial()

    for j in range(len(rows) - 1):
        a, b = rows[j], rows[j + 1]
        n = len(a)

        for i in range(n if closed else n - 1):
            k = (i + 1) % n
            ids = ((a, uvs[j], i), (a, uvs[j], i + 1 if closed else k), (b, uvs[j + 1], i + 1 if closed else k), (b, uvs[j + 1], i))
            pts, st = [], []

            for ring, uv, s in ids:
                p = ring[s % n]

                if pts and (p - pts[-1]).length < 1e-5 or pts and (p - pts[0]).length < 1e-5:
                    continue

                pts.append(p)
                st.append(uv[s % len(uv)] if len(uv) == n else uv[s])

            if len(pts) < 3:
                continue

            for tri in ((0, 1, 2), (0, 2, 3)) if len(pts) == 4 else ((0, 1, 2),):
                part.append(Poly([pts[t] for t in tri], col, smooth, True, True, mat, [st[t] for t in tri], tint, grp))

    if out is not None and part:
        way = sum((f.normal().dot(V(out)) for f in part), 0.0)

        if way < 0:
            flip(part)

    return part


def flat(pts, mat, uv, col, tint=1.0, out=None, cast=True):
    f = Poly(pts, col, False, True, cast, mat, list(uv), tint)

    if out is not None and f.normal().dot(V(out)) < 0:
        f.turn()

    return ak.Part([f])


def timber_cell(col, *key):
    name = roles.ident(ak.rgb(col))

    if name in ("wood_g", "wood_gd", "wood_gk") and (NOW[0] is None or NOW[0].grey):
        return "board%d" % (6 + int(ak.hash01(*key, 3) * 1.99))

    return "board%d" % int(ak.hash01(*key, 3) * 3.99)


def deep(col):
    return {"wood_l": 1.42, "wood": 1.08, "wood_d": 0.84, "wood_k": 0.66, "wood_r": 0.95, "wood_g": 1.05, "wood_gd": 0.86, "wood_gk": 0.7}.get(roles.ident(ak.rgb(col)), 1.0)


def box(x0, y0, z0, x1, y1, z1, col, c=0.0, top=None, skip="", d=None, taper=(1.0, 1.0), ao=True, cast=True, shear=(0.0, 0.0)):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    size = (x1 - x0, y1 - y0, z1 - z0)
    fam = kind(col)
    thin = min(size)

    if fam in ("stone", "rock") and thin > 0.09 and max(size) < 2.4 and z0 > -0.5:
        return hewn((x0, y0, z0), (x1, y1, z1), col, skip)

    if fam == "snow" and thin > 0.03 and max(size) > 0.1:
        return pillow(x0, y0, x1, y1, z0, size[2], seed=int(abs(x0 * 71 + y0 * 37 + z0 * 13)))

    edge = max(c, min(0.016, thin * 0.2)) if thin > 0.028 else 0.0
    part = OLD["box"](x0, y0, z0, x1, y1, z1, col, edge, top, skip, d, taper, ao, cast, shear)

    if fam != "wood":
        return part

    axis = max(range(3), key=lambda i: size[i])
    side = [i for i in range(3) if i != axis]
    key = (x0, y0, z0, x1)
    cell = timber_cell(col, *key)
    shift = ak.hash01(*key, 9)
    tint = deep(col) * (0.9 + 0.2 * ak.hash01(*key, 11))
    lo = (x0, y0, z0)

    for f in part:
        n = f.normal()

        if abs(n[axis]) > 0.8:
            wide = max(size[side[0]], size[side[1]], 0.05)
            f.mat = "cut"
            f.uv = [(0.12 + 0.76 * (p[side[0]] - lo[side[0]]) / wide, 0.12 + 0.76 * (p[side[1]] - lo[side[1]]) / wide) for p in f.pts]
            f.tint = 0.95
            continue

        cross = side[0] if abs(n[side[1]]) > abs(n[side[0]]) else side[1]
        wide = max(size[cross], 0.02)
        rows = 0.76 if wide > 0.1 else 0.76 * wide / 0.1
        base = 0.12 + (0.76 - rows) * ak.hash01(*key, cross)
        f.mat = cell
        f.uv = [((p[axis] - lo[axis]) / 5.0 + shift, base + rows * (p[cross] - lo[cross]) / wide) for p in f.pts]
        f.tint = tint

    return part


def tube(pts, radii, sides, col, caps=(False, True), smooth=True, d=None, squash=(1.0, 1.0), phase=0.0, ao=True, cast=True):
    if isinstance(col, str) and kind(col) in ("ice", "snow") and len(pts) > 1 and max(radii if isinstance(radii, (list, tuple)) else [radii]) > 0.05:
        return column(pts, radii, col, squash)

    if sides >= 5:
        sides = min(22, max(12, int(sides * 2.2)))
        smooth = True
    elif sides == 3:
        sides = 7
        smooth = True

    return OLD["tube"](pts, radii, sides, col, caps, smooth, d, squash, phase, ao, cast)


def column(pts, radii, col, squash):
    pts = [V(p) for p in pts]
    radii = list(radii)
    seed = ak.hash01(*pts[0]) * 50
    ice = kind(col) == "ice"
    length = sum((b - a).length for a, b in zip(pts, pts[1:]))
    count = max(4, int(length / 0.24))
    n = 14 if ice else 12
    along = [0.0]

    for a, b in zip(pts, pts[1:]):
        along.append(along[-1] + (b - a).length)

    def spot(t):
        for i in range(len(pts) - 1):
            if t <= along[i + 1] + 1e-6:
                k = (t - along[i]) / max(along[i + 1] - along[i], 1e-6)
                k2 = k * k * (3 - 2 * k)

                return pts[i].lerp(pts[i + 1], k), radii[i] + (radii[i + 1] - radii[i]) * k2

        return pts[-1], radii[-1]

    rows, uvs = [], []
    frame = None

    for j in range(count + 1):
        t = length * j / count
        p, r = spot(t)
        q, _ = spot(min(length, t + 0.05))
        o, _ = spot(max(0.0, t - 0.05))
        way = (q - o).normalized()

        if frame is None:
            frame = ak.basis(way)[0]

        v = way.cross(frame).normalized()
        frame = v.cross(way).normalized()
        ring, st = [], []

        for i in range(n):
            a = 2 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            flute = noise.noise(V((c * 2.6 + seed, s * 2.6, t * 0.5))) * 0.26 + noise.noise(V((c * 1.2 + seed, s * 1.2, t * 3.1))) * 0.14 if ice else fbm(V((c + seed, s, t * 2)), 0.9, 2) * 0.2
            ring.append(p + (frame * c * squash[0] + v * s * squash[1]) * (r * (0.94 + flute)))

        for i in range(n + 1):
            st.append((i / n * 0.7 + seed, t / (2.2 if ice else 1.25) + seed))

        rows.append(ring)
        uvs.append(st)

    out = surface(rows, "ice" if ice else "snow", uvs, col, {"ice": 1.12, "ice_m": 0.98, "ice_d": 0.84}.get(roles.ident(ak.rgb(col)), 1.0), closed=True)

    if sum((f.center() - min((spot(length * k / 12)[0] for k in range(13)), key=lambda m: (m - f.center()).length)).dot(f.normal()) for f in out) < 0:
        flip(out)

    return out


def lathe(profile, sides, *args, **kw):
    return OLD["lathe"](profile, min(36, max(16, int(sides * 2.5))), *args, **kw)


def torus(center, R, r, col, segs=14, sides=6, **kw):
    return OLD["torus"](center, R, r, col, min(40, int(segs * 2.4)), max(10, sides + 3), **kw)


def wheel(center, R, col="blue", axis="Z", segs=14, spokes=6, w=0.14):
    return OLD["wheel"](center, R, col, axis, min(32, segs * 2), spokes, w)


def log(a, b, r, col="wood", end="end", sides=6, d=None, ends=(True, True), phase=0.0):
    a, b = V(a), V(b)
    ln = (b - a).length
    fam = kind(col)
    bark = fam == "bark"
    n = 12 if r > 0.13 else 9
    segs = max(1, int(round(ln / 0.55)))
    t = (b - a).normalized()
    u, v = ak.basis(t)
    key = (a.x, a.y, a.z, r)
    seed = ak.hash01(*key) * 90
    shift = ak.hash01(*key, 4)
    rows, uvs = [], []
    stops = [0.0, min(0.018, ln * 0.05)] + [ln * i / segs for i in range(1, segs)] + [ln - min(0.018, ln * 0.05), ln]

    for j, at in enumerate(stops):
        rim = 0.88 if j in (0, len(stops) - 1) else 1.0
        ring, st = [], []

        for i in range(n):
            ang = 2 * math.pi * i / n + phase
            way = u * math.cos(ang) + v * math.sin(ang)
            wobble = 1.0 + 0.07 * noise.noise(V((at * 1.7 + seed, math.cos(ang) * 0.9, math.sin(ang) * 0.9)))

            if bark:
                wobble += 0.06 * noise.noise(V((at * 6 + seed, math.cos(ang) * 3.5, math.sin(ang) * 3.5)))

            ring.append(a + t * at + way * (r * rim * min(1.03, wobble * 0.97)))

        for i in range(n + 1):
            around = i / n

            if bark:
                st.append((around * 2, at / 0.9 + shift))
            else:
                st.append((at / 5.0 + shift, 0.06 + 0.88 * abs(((around + shift) * 2) % 2 - 1)))

        rows.append(ring)
        uvs.append(st)

    tint = deep(col) * (0.88 + 0.24 * ak.hash01(*key, 6)) if fam == "wood" else 1.0
    out = surface(rows, "bark" if bark else "log", uvs, col, tint, closed=True)
    middle = (a + b) / 2

    if sum((f.center() - middle - t * (f.center() - middle).dot(t)).dot(f.normal()) for f in out) < 0:
        flip(out)

    for on, ring, at, way in ((ends[0], rows[0], a, -t), (ends[1], rows[-1], b, t)):
        if not on:
            continue

        spin = ak.hash01(*key, 8) * 6.28
        dish = at - way * 0.004
        grp = serial()

        for i in range(n):
            k = (i + 1) % n
            st = [(0.5, 0.5)] + [(0.5 + 0.44 * math.cos(2 * math.pi * s / n + spin), 0.5 + 0.44 * math.sin(2 * math.pi * s / n + spin)) for s in (i, i + 1)]
            f = Poly([dish, ring[i], ring[k]], end if isinstance(end, str) else "end", False, True, True, "end", st, 0.92 + 0.16 * ak.hash01(*key, 12), grp)

            if f.normal().dot(way) < 0:
                f.turn()

            out.append(f)

    return out


WIDE, TALL = 4.4, 1.62


def folded(stops, tile, shift):
    out = list(stops)
    k = math.ceil(shift)

    while (k - shift) * tile < stops[-1]:
        at = (k - shift) * tile
        k += 1

        if at <= stops[0]:
            continue

        i = min(range(len(out)), key=lambda j: abs(out[j] - at))

        if abs(out[i] - at) < 0.09 and 0 < i < len(out) - 1:
            out[i] = at
        elif abs(out[i] - at) > 1e-6:
            out.append(at)
            out.sort()

    return out


def fitted(lo, size, tile, seed):
    scale = max(tile, size / 0.98)

    if size > tile * 1.7:
        return lambda x: (x - lo) / tile + seed

    room = 1 - size / scale

    return lambda x: (x - lo) / scale + room * (seed % 1)


def dome(d, r):
    if d >= r:
        return 1.0

    t = 1 - max(d, 0.0) / r

    return math.sqrt(max(0.0, 1 - t * t))


def spread(length, r, step, both=True, first=True):
    r = min(r, length * (0.45 if both else 0.8))
    edge = [0.0, 0.05, 0.2, 0.5, 1.0]
    left = [r * e for e in edge] if first else [0.0]
    right = [length - r * e for e in reversed(edge)] if both else [length]
    a, b = left[-1], right[0]
    n = max(1, int(round((b - a) / step)))

    return left + [a + (b - a) * i / n for i in range(1, n)] + right


def slope_snow(e0, e1, r1, r0, th, seed=0, start=0.06, ridge=True, wave=0.07, cell=1.15, col="snow", d=None):
    e0, e1, r1, r0 = V(e0), V(e1), V(r1), V(r0)
    along = (e1 - e0).length
    up = (r0 - e0).length
    s_way = (e1 - e0).normalized()
    u_way = (r0 - e0).normalized()
    n = (e1 - e0).cross(r0 - e0).normalized()
    n = -n if n.z < 0 else n
    round_ = min(0.34, max(0.1, th * 0.9), along * 0.3, up * 0.4)
    ss = spread(along, round_, FINE["step"])
    ts = spread(up, round_, FINE["step"], both=not ridge)
    rows, uvs = [], []
    shift = ak.hash01(seed, along)
    ss, ts = folded(ss, WIDE, shift), folded(ts, TALL, shift)

    for t in ts:
        ring, st = [], []

        for s in ss:
            p = e0 + s_way * s + u_way * t
            near = min(s, along - s)
            lump = fbm(p, 0.95) * 0.34 + fbm(p + V((9, 4, 1)), 0.33, 2) * 0.1
            curl = max(0.0, 1 - t / (round_ * 1.5))
            hang = max(0.0, fbm(V((s, seed * 3.1, 0)), 0.8, 2) + 0.3) * 0.12
            back = start * up * (0.5 + 0.9 * max(0.0, fbm(V((s, seed * 1.7, 5)), 1.1, 2) + 0.2)) * curl
            rise = dome(t, round_)
            rise = min(rise, dome(near, round_)) if ridge or up - t > near else min(rise, dome(up - t, round_))
            high = th * (0.1 + 0.9 * rise) * (1 + lump * (0.35 + 0.65 * rise))
            blend = max(0.0, 1 - (up - t) / 0.55) if ridge else 0.0
            blend *= blend
            way = n.lerp(V((0, 0, 1 / max(n.z, 0.35))), blend)
            q = p + way * high * (1 - 0.1 * blend)
            q += u_way * (back * (1 - rise * 0.35) - hang * curl * rise * 0.55)
            q.z -= hang * curl * rise * 0.5
            ring.append(q)
            st.append((s / WIDE + shift, t / TALL + shift))

        rows.append(ring)
        uvs.append(st)

    out = surface(rows, "snow", uvs, col, out=n)
    lip = [e0 + s_way * s + u_way * (start * up * 0.6 + 0.16) + n * 0.01 for s in ss]
    out += surface([lip, rows[0]], "snow", [[(s / 3.4, 0.1) for s in ss], [(s / 3.4, 0.02) for s in ss]], "snow_s", out=-u_way)

    for ring in ([r[0] for r in rows], [r[-1] for r in rows]):
        base = [e0 + s_way * (0.05 if ring[0] is rows[0][0] else along - 0.05) + u_way * t for t in ts]
        side = -s_way if ring[0] is rows[0][0] else s_way
        out += surface([base, ring], "snow", [[(t / 3.4, 0.1) for t in ts], [(t / 3.4, 0.02) for t in ts]], "snow_s", out=side)

    if ridge and th > 0.15:
        out += fringe(rows[1], seed)

    return out


def fringe(edge, seed):
    out = ak.Part()

    for i in range(len(edge) - 1):
        a, b = edge[i], edge[i + 1]
        count = int((b - a).length / 0.085)
        cluster = fbm(V((a.x * 0.8, a.y * 0.8, seed * 2.7)), 0.7, 2)

        if cluster < 0.08:
            continue

        for k in range(count):
            h = ak.hash01(seed, i, k)

            if h > 0.35 + cluster:
                continue

            p = a.lerp(b, (k + h) / max(count, 1)) - V((0, 0, 0.015))
            ln = 0.06 + 0.3 * h * min(1.0, 0.5 + cluster)
            out += spike(p, ln, 0.008 + 0.012 * h)

    return out


def spike(p, ln, r, n=5):
    rows, uvs = [], []

    for j, (k, z) in enumerate(((1.0, 0.0), (0.72, 0.4), (0.4, 0.75), (0.02, 1.0))):
        rows.append([p + V((math.cos(2 * math.pi * i / n) * r * k, math.sin(2 * math.pi * i / n) * r * k, -ln * z)) for i in range(n)])
        uvs.append([(i / n * 0.4 + 0.2, z * 0.6 + 0.2) for i in range(n + 1)])

    out = surface(rows, "ice", uvs, "ice", 1.15, closed=True)

    if sum((f.center() - V((p.x, p.y, f.center().z))).dot(f.normal()) for f in out) < 0:
        flip(out)

    return out


def icicles(a, b, n, h, seed=0):
    out = ak.Part()
    a, b = V(a), V(b)

    for i in range(n * 2):
        p = a.lerp(b, (i + ak.hash01(seed, i) * 0.8) / (n * 2))
        out += spike(p, h * (0.3 + 0.95 * ak.hash01(seed, i, 4)), 0.014 + 0.026 * ak.hash01(seed, i, 6), 6)

    return out


def pillow(x0, y0, x1, y1, z, h, col="snow", seed=0, d=None, bevel=None, jit=0.06):
    w, l = x1 - x0, y1 - y0
    r = min(max(h * 1.3, 0.03), w * 0.45, l * 0.45)
    step = max(FINE["step"] * 0.8, min(w, l) / 7)
    xs, ys = spread(w, r, step), spread(l, r, step)

    if min(w, l) < 0.16:
        xs, ys = [spread(k, r, step)[::2] if k == min(w, l) else spread(k, r, max(step, 0.3)) for k in (w, l)]

    rows, uvs = [], []
    turned = l > w
    fu = fitted(0, l if turned else w, WIDE, seed * 0.37)
    fv = fitted(0, (w if turned else l) + h, TALL, seed * 0.61)

    for y in ys:
        ring, st = [], []

        for x in xs:
            dx, dy = min(x, w - x), min(y, l - y)
            p = V((x0 + x, y0 + y, z))
            k = min(dome(dx, r), dome(dy, r))
            crown = 1 + 0.12 * min(1.0, min(dx, dy) / max(0.5 * min(w, l), 1e-3))
            lump = 1 + 0.22 * fbm(p + V((seed, 0, 0)), 0.5) + 0.08 * fbm(p, 0.17, 2)
            slump = 0.25 * h * max(0.0, fbm(p + V((0, seed, 3)), 0.4, 2)) * (1 - k)
            ring.append(V((p.x, p.y, z + h * k * crown * lump - slump)))
            st.append((fu(y), fv(x + h * k)) if turned else (fu(x), fv(y + h * k)))

        rows.append(ring)
        uvs.append(st)

    return surface(rows, "snow", uvs, col, out=(0, 0, 1))


def mound(at, rx, ry, h, seed=0, col="snow", d=None, n=10, jit=0.07, coarsest=0):
    x, y, z = at
    big = max(rx, ry)
    n = max(14, min(36, int(2 * math.pi * big / max(FINE["step"], 0.12))))
    profile = ((1.0, 0.0), (0.95, 0.16), (0.88, 0.38), (0.76, 0.62), (0.6, 0.79), (0.42, 0.92), (0.2, 0.985))
    rows, uvs = [], []
    fu, fv = fitted(x - rx * 1.1, rx * 2.2, WIDE, seed * 0.37), fitted(y - ry * 1.1, ry * 2.2, TALL, seed * 0.61)

    for k, q in profile:
        ring, st = [], []

        for i in range(n + 1):
            a = 2 * math.pi * (i % n) / n
            c, s = math.cos(a), math.sin(a)
            edge = 1 + 0.16 * fbm(V((c * 1.1 + seed, s * 1.1, 0.0)), 0.7, 2) - 0.03
            px, py = x + c * rx * k * edge, y + s * ry * k * edge
            lump = fbm(V((px, py, seed)), 0.4) * 0.16 * q + fbm(V((px, py, seed + 4)), 0.14, 2) * 0.05 * q
            ring.append(V((px, py, z + h * min(1.03, q * (0.97 + lump)))))
            st.append((fu(px), fv(py)))

        rows.append(ring[:n])
        uvs.append(st)

    out = surface(rows, "snow", uvs, col, closed=True, out=(0, 0, 1))
    tip = V((x + rx * 0.05, y, z + h * (1 + 0.05 * noise.noise(V((seed, x, y))))))
    grp = out[0].grp

    for i in range(n):
        k = (i + 1) % n
        pts = [rows[-1][i], rows[-1][k], tip]
        f = Poly(pts, col, True, True, True, "snow", [(fu(p.x), fv(p.y)) for p in pts], 1.0, grp)

        if f.normal().z < 0:
            f.turn()

        out.append(f)

    return out


def drift(x0, x1, y, depth, h, seed=0, d=None, bank=False):
    if depth < 0.02:
        return OLD["drift"](x0, x1, y, depth, h, seed, d, bank)

    w = x1 - x0
    xs = [w * i / max(6, int(w / 0.22)) for i in range(max(6, int(w / 0.22)) + 1)]
    ts = [0.0, 0.08, 0.2, 0.34, 0.48, 0.62, 0.76, 0.88, 0.96, 1.0]
    rows, uvs = [], []
    shift = ak.hash01(seed, w)
    xs = folded(xs, WIDE, shift) if w > WIDE * 0.9 else xs
    fu = (lambda x: x / WIDE + shift) if w > WIDE * 0.9 else fitted(0, w, WIDE, seed * 0.37)
    fv = fitted(0, depth * 1.2 + h * 1.1, TALL, seed * 0.61)

    for t in ts:
        ring, st = [], []

        for x in xs:
            end = dome(min(x, w - x), min(0.9, w * 0.35))
            body = (0.62 + 0.38 * end) * end * (0.95 + 0.26 * fbm(V((x, seed * 2.3, 0)), 1.9, 1))
            reach = depth * (0.25 + 0.75 * end) * (0.96 + 0.3 * fbm(V((x, seed * 1.3, 4)), 0.9, 2)) + 0.05
            fall = 1 - (3 * t * t - 2 * t * t * t) if bank else (1 - t) ** 1.35
            p = V((x0 + x, y - reach * t, 0))
            lump = 1 + (0.13 * fbm(p, 0.5, 2) + 0.03 * fbm(p, 0.16, 1)) * min(1.0, 0.25 + t * 3)
            p.z = max(0.0, h * body * fall * lump) if t < 1 else 0.0
            ring.append(p)
            st.append((fu(x), fv(y - p.y + h * 1.1 - p.z)))

        rows.append(ring)
        uvs.append(st)

    out = surface(rows, "snow", uvs, "snow", 0.72, out=(0, -0.7, 0.7))
    foot = [V((p.x, p.y, 0.0)) for p in rows[0]]

    return out + surface([foot, rows[0]], "snow", [[(p.x / 3.4, 0.0) for p in foot], [(p.x / 3.4, p.z / 1.25) for p in rows[0]]], "snow_s", out=(0, 1, 0))


def densify(polys, step):
    verts, index, tris = [], {}, []

    def spot(p):
        key = (round(p.x * 5000), round(p.y * 5000), round(p.z * 5000))

        if key not in index:
            index[key] = len(verts)
            verts.append(V(p))

        return index[key]

    for f in polys:
        ids = [spot(p) for p in f.pts]

        for i in range(1, len(ids) - 1):
            if len({ids[0], ids[i], ids[i + 1]}) == 3:
                tris.append(((ids[0], ids[i], ids[i + 1]), f))

    for _ in range(9):
        mids = {}

        def cut(a, b):
            if (verts[a] - verts[b]).length <= step:
                return None

            key = (min(a, b), max(a, b))

            if key not in mids:
                mids[key] = len(verts)
                verts.append((verts[a] + verts[b]) / 2)

            return mids[key]

        nxt = []

        for (a, b, c), f in tris:
            m = [cut(a, b), cut(b, c), cut(c, a)]
            hits = sum(k is not None for k in m)

            if hits == 0:
                nxt.append(((a, b, c), f))
            elif hits == 3:
                nxt += [((a, m[0], m[2]), f), ((m[0], b, m[1]), f), ((m[2], m[1], c), f), ((m[0], m[1], m[2]), f)]
            else:
                ring = [a, b, c]

                while (m[0] is None) if hits == 1 else (m[2] is not None):
                    ring = ring[1:] + ring[:1]
                    m = m[1:] + m[:1]

                a, b, c = ring

                if hits == 1:
                    nxt += [((a, m[0], c), f), ((m[0], b, c), f)]
                else:
                    nxt += [((m[0], b, m[1]), f), ((a, m[0], m[1]), f), ((a, m[1], c), f)]

        tris = nxt

        if not mids:
            break

    return verts, tris


def welded(verts, tris):
    normals = [V((0, 0, 0)) for _ in verts]

    for (a, b, c), _ in tris:
        n = (verts[b] - verts[a]).cross(verts[c] - verts[a])

        for i in (a, b, c):
            normals[i] += n

    return [n.normalized() if n.length > 1e-12 else V((0, 0, 1)) for n in normals]


def carve(polys, size, seed, step=None, mat="rock", metres=(4.4, 1.65), tint=1.0, depth=None, crown=None, dust=None):
    if not polys:
        return ak.Part()

    size = max(size, 0.05)
    step = (step or min(0.26, max(0.09, size * 0.24))) * COARSE.get(NOW[0].name, 1.0)
    depth = depth or min(0.16, size * 0.15)
    verts, tris = densify(polys, step)
    normals = welded(verts, tris)
    block = max(0.14, size * 0.6)
    off = V((seed * 1.37, seed * 0.71, seed * 2.11))
    moved = []

    for p, n in zip(verts, normals):
        q = V((p.x, p.y, p.z * 0.8)) / block + off
        q += noise.noise_vector(q * 0.9) * 0.12
        dist, spots = noise.voronoi(q)
        gap = min(1.0, (dist[1] - dist[0]) / 0.16)
        chunk = 0.5 + 0.5 * noise.cell(spots[0] * 9.7)
        tilt = noise.cell_vector(spots[0] * 5.3)
        lean_ = (q - spots[0]).dot(V((tilt.x - 0.5, tilt.y - 0.5, tilt.z - 0.5))) * 0.9
        amount = depth * (0.5 * chunk + max(-0.3, lean_) + 0.3 + 0.55 * (1 - gap) ** 2)

        if p.z < 0.03:
            amount *= 0.2

        if crown is not None:
            amount *= min(1.0, max(0.12, (crown - p.z) / (size * 0.45)))

        moved.append(p - n * min(max(0.0, amount), size * 0.22))

    out = ak.Part()
    grp = serial()
    shift = (ak.hash01(seed, 1), ak.hash01(seed, 2))
    fresh = welded(moved, tris) if dust is not None else None

    for (a, b, c), f in tris:
        pts = [moved[a], moved[b], moved[c]]
        n = f.normal()

        if fresh and (fresh[a].z + fresh[b].z + fresh[c].z) / 3 + 0.25 * fbm(pts[0], 0.4, 2) > dust:
            out.append(Poly(pts, "snow", True, f.ao, f.cast, "snow", [((p.x + p.z * 0.6) / WIDE + shift[0], (p.y - p.z * 0.8) / TALL + shift[1]) for p in pts], 1.0, grp))
            continue

        if abs(n.z) > 0.86:
            st = [(p.x / metres[0] + shift[0], p.y / metres[1] + shift[1]) for p in pts]
        else:
            turn = round((math.atan2(n.y, n.x) / (2 * math.pi)) * 4) % 4
            ang = turn * math.pi / 2
            level = V((-math.sin(ang), math.cos(ang), 0))
            st = [(p.dot(level) / metres[0] + shift[0] + turn * 0.31, -p.z / metres[1] + shift[1]) for p in pts]

        out.append(Poly(pts, f.col, True, f.ao, f.cast, mat, st, tint, -grp))

    return out


def soften(polys, size, seed, step=None):
    if not polys:
        return ak.Part()

    step = step or min(0.26, max(0.09, size * 0.34))
    verts, tris = densify(polys, step)
    normals = welded(verts, tris)
    near = [[] for _ in verts]

    for (a, b, c), _ in tris:
        near[a] += (b, c)
        near[b] += (a, c)
        near[c] += (a, b)

    held = {}

    for (a, b, c), _ in tris:
        for e in ((a, b), (b, c), (c, a)):
            key = (min(e), max(e))
            held[key] = held.get(key, 0) + 1

    rim = {i for e, count in held.items() if count == 1 for i in e}
    smooth = verts

    for _ in range(2):
        smooth = [p if i in rim or not near[i] else p.lerp(sum((smooth[k] for k in near[i]), V((0, 0, 0))) / len(near[i]), 0.55) for i, p in enumerate(smooth)]

    lump = min(0.05, size * 0.09)
    moved = [p + n * (lump * (fbm(p + V((seed, 0, 0)), max(0.14, size * 0.4)) + 0.25)) if i not in rim else p for i, (p, n) in enumerate(zip(smooth, normals))]
    out = ak.Part()
    grp = serial()
    a_ = [p.x + p.z * 0.6 for p in moved]
    b_ = [p.y - p.z * 0.8 for p in moved]
    fu, fv = fitted(min(a_), max(a_) - min(a_), WIDE, seed * 0.37), fitted(min(b_), max(b_) - min(b_), TALL, seed * 0.61)

    for (a, b, c), f in tris:
        pts = [moved[a], moved[b], moved[c]]
        out.append(Poly(pts, f.col, True, f.ao, f.cast, "snow", [(fu(p.x + p.z * 0.6), fv(p.y - p.z * 0.8)) for p in pts], 1.0, grp))

    return out


def rock(at, rx, ry, h, seed=0, tones=("rock", "rock_d", "rock_l"), cap=True, n=7, lean=(0.0, 0.0), d=None, top=0.6, capcol="snow"):
    part = OLD["rock"](at, rx, ry, h, seed, tones, cap, n, lean, None, top, capcol)
    size = min(max(rx, ry), h * 1.3)
    mixed = NOW[0].name == "falls" and kind(tones[0]) == "snow" and h > 0.6

    if mixed:
        for f in part[:3 * n * 2]:
            f.col = ak.rgb("rock")

    white = ak.Part(f for f in part if kind(f.col) == "snow")
    cold = ak.Part(f for f in part if kind(f.col) == "ice")
    stone = ak.Part(f for f in part if kind(f.col) not in ("snow", "ice"))
    own = size * 2 < 0.5
    wide = min(0.26, max(0.09, max(rx, ry, h) * (0.36 if max(rx, ry, h) < 0.5 else 0.2)))
    out = carve(stone, size, seed, step=wide, mat="block" if own else "rock", metres=(0.9, 0.7) if own else (4.4, 1.65), tint=0.94 + 0.14 * ak.hash01(seed, at[0], at[1]), crown=at[2] + h if cap else None, dust=0.2 if mixed else None if own or not cap else 0.62)
    out += carve(cold, size, seed, mat="ice", metres=(1.6, 1.2))

    return out + soften(white, size, seed, step=max(0.1, wide))


def hewn(lo, hi, col, skip="", tint=1.0):
    seed = int(ak.hash01(*lo, *hi) * 9999)
    part = OLD["box"](*lo, *hi, col, min(0.06, min(b - a for a, b in zip(lo, hi)) * 0.22), None, skip)
    size = min(b - a for a, b in zip(lo, hi))
    tone = {"stone_l": 1.12, "stone": 1.0, "stone_d": 0.86, "stone_k": 0.68}.get(roles.ident(ak.rgb(col)), 1.0)

    return carve(part, max(b - a for a, b in zip(lo, hi)), seed, step=max(0.12, max(b - a for a, b in zip(lo, hi)) / 4.5), mat="block", metres=(1.0, 0.75), tint=tint * tone * (0.92 + 0.16 * ak.hash01(seed, 5)), depth=min(0.035, size * 0.12))


def stones(x0, x1, z0, z1, tones=("stone", "stone_d", "stone_l"), rows=2, w=0.75, out=0.09, holes=(), seed=0):
    part = ak.Part()
    step = (z1 - z0) / rows
    r = random.Random(seed + 3)

    for j in range(rows):
        a = z0 + step * j
        x = x0

        while x < x1 - 0.05:
            b = min(x1, x + w * r.uniform(0.7, 1.3))

            if x1 - b < w * 0.35:
                b = x1

            blocked = any(b > h0 and x < h1 and a < h3 and a + step > h2 for h0, h1, h2, h3 in holes)

            if blocked:
                for h0, h1, h2, h3 in holes:
                    if b > h0 and x < h0:
                        b = h0
                        blocked = False
                    elif x < h1 and b > h1:
                        x = h1
                        blocked = False

            if not blocked and b - x > 0.06:
                part += cobble(x + 0.012, b - 0.012, a + 0.012, a + step - 0.012, out * r.uniform(0.85, 1.2), seed * 31 + j * 7 + int(x * 13), 0.84 + 0.32 * r.random())

            x = max(b, x + 0.05)

    part += flat([(x0, -out * 0.28, z0), (x1, -out * 0.28, z0), (x1, -out * 0.28, z1), (x0, -out * 0.28, z1)], "block", [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)], "stone_k", 0.45, out=(0, -1, 0), cast=False) if not holes else ak.Part()

    return part


def cobble(x0, x1, z0, z1, out, seed, tint):
    nx = max(4, min(7, int((x1 - x0) / 0.16)))
    nz = 4 if z1 - z0 < 0.5 else 5
    us = [0.0, 0.07] + [0.07 + 0.86 * i / (nx - 2) for i in range(1, nx - 2)] + [0.93, 1.0]
    vs = [0.0, 0.12] + [0.12 + 0.76 * i / (nz - 2) for i in range(1, nz - 2)] + [0.88, 1.0]
    rows, uvs = [], []
    su, sv = ak.hash01(seed, 1) * 0.4, ak.hash01(seed, 2) * 0.4

    for v in vs:
        ring, st = [], []

        for u in us:
            corner = abs(u * 2 - 1) ** 6 * abs(v * 2 - 1) ** 4
            px = x0 + (x1 - x0) * u + (0.5 - u) * corner * 0.07
            pz = z0 + (z1 - z0) * v + (0.5 - v) * corner * 0.07
            q = V((px, pz, seed * 0.77))
            rim = min(1.0, min(u, 1 - u) * (x1 - x0) / 0.05, min(v, 1 - v) * (z1 - z0) / 0.045)
            depth = out * (0.2 + 0.8 * math.sqrt(max(rim, 0.0))) * (1 + 0.3 * fbm(q, 0.22)) if rim > 0 else 0.0
            ring.append(V((px + 0.012 * noise.noise(q * 6), -depth, pz + 0.01 * noise.noise(q * 7))))
            st.append((0.05 + su + u * 0.5, 0.05 + sv + v * 0.5))

        rows.append(ring)
        uvs.append(st)

    part = surface(rows, "block", uvs, "stone", tint, out=(0, -1, 0))

    for f in part:
        f.grp = -abs(f.grp)

    return part


def lumber(x0, x1, z0, z1, y, thick, cell, tint, key, lean=0.0, upright=False):
    out = ak.Part()
    g = min(0.012, (z1 - z0) * 0.12)
    shift = ak.hash01(*key, 21)
    profile = ((z0, 0.004), (z0, -thick + g), (z0 + g, -thick), (z1 - g, -thick + lean), (z1, -thick + g + lean), (z1, 0.004))
    segs = max(1, int((x1 - x0) / 1.4))
    xs = [x0 + (x1 - x0) * i / segs for i in range(segs + 1)]
    bow = [0.006 * noise.noise(V((x * 0.9, key[0] * 3.1, key[1] * 1.7))) for x in xs]
    grain = (0.02, 0.1, 0.16, 0.84, 0.9, 0.98)

    for j in range(5):
        rows = [[V((x, y + profile[j + s][1] + k, profile[j + s][0])) for x, k in zip(xs, bow)] for s in (0, 1)]
        uvs = [[(x / 5.0 + shift, grain[j + s]) for x in xs] for s in (0, 1)]
        face_ = (0, 0, -1) if j == 0 else (0, 0, 1) if j == 4 else (0, -1, 0)
        out += surface(rows, cell, uvs, "wood", tint, out=face_, smooth=False)

    for x, k, way in ((x0, bow[0], -1), (x1, bow[-1], 1)):
        pts = [V((x, y + p[1] + k, p[0])) for p in profile]
        out += flat(pts, "cut", [(0.2 + (p.z - z0) * 1.6, 0.2 - (p.y - y) * 3) for p in pts], "end", 0.8, out=(way, 0, 0))

    return out


def spans_of(x0, x1, a, b, holes, seed, row):
    spans = [(x0, x1)]

    for h0, h1, h2, h3 in holes:
        if b <= h2 + 0.02 or a >= h3 - 0.02:
            continue

        spans = [s for s0, s1 in spans for s in (((s0, s1),) if h1 <= s0 or h0 >= s1 else ((s0, h0), (h1, s1))) if s[1] - s[0] > 0.03]

    return spans


def boards(x0, x1, z0, z1, tones, h=0.3, holes=(), out=0.045, seed=0, clip=None):
    part = ak.Part()
    n = max(1, int(round((z1 - z0) / (h * 0.72))))
    step = (z1 - z0) / n

    for j in range(n):
        a = z0 + j * step
        b = a + step
        lo, hi = clip(b) if clip else (x0, x1)

        for i, (s0, s1) in enumerate(spans_of(max(x0, lo), min(x1, hi), a, b, holes, seed, j)):
            cuts = [s0]

            while s1 - cuts[-1] > 4.2:
                cuts.append(cuts[-1] + 1.7 + 1.9 * ak.hash01(seed, j, i, len(cuts)))

            cuts.append(s1)

            for k in range(len(cuts) - 1):
                key = (seed + j * 0.37, k + i * 3.3, j)
                c = tones[int(ak.hash01(*key) * len(tones) * 0.999)]
                sag = 0.006 * (ak.hash01(*key, 2) - 0.5)
                gap = 0.004 if k else 0.0
                part += lumber(cuts[k] + gap, cuts[k + 1] - 0.004, a + 0.005 + sag, b - 0.006 + sag, 0.0, out * (0.75 + 0.45 * ak.hash01(*key, 5)), timber_cell(c, *key), deep(c) * (0.82 + 0.36 * ak.hash01(*key, 6)), key, lean=0.012)

    return part


def planks(x0, x1, z0, z1, tones, w=0.34, holes=(), out=0.045, seed=0, top=None):
    part = ak.Part()
    height = top or (lambda x: z1)
    n = max(1, int(round((x1 - x0) / (w * 0.7))))
    step = (x1 - x0) / n

    for i in range(n):
        a = x0 + i * step + 0.004
        b = a + step - 0.012
        peak = max(height(a), height(b))
        spans = [(z0, peak)]

        for h0, h1, h2, h3 in holes:
            if b <= h0 + 0.02 or a >= h1 - 0.02:
                continue

            spans = [s for s0, s1 in spans for s in (((s0, s1),) if h3 <= s0 or h2 >= s1 else ((s0, h2), (h3, s1))) if s[1] - s[0] > 0.03]

        c = tones[int(ak.hash01(seed, i, 2) * len(tones) * 0.999)]
        cell = timber_cell(c, seed, i)
        tint = deep(c) * (0.82 + 0.36 * ak.hash01(seed, i, 6))
        thick = out * (0.72 + 0.5 * ak.hash01(seed, i, 7))
        shift = ak.hash01(seed, i, 8)
        g = min(0.012, step * 0.1)

        for s0, s1 in spans:
            tail = 0.02 * ak.hash01(seed, i, 9)
            roof = s1 >= peak - 1e-6
            tops = [(height(x) if roof else s1) for x in (a, a, a + g, b - g, b, b)]
            xs = [a, a, a + g, b - g, b, b]
            ys = [0.004, -thick + g, -thick, -thick, -thick + g, 0.004]
            grain = (0.02, 0.1, 0.16, 0.84, 0.9, 0.98)

            if min(tops) - s0 < 0.04:
                continue

            low = [V((x, y, s0 + (tail if s0 == z0 else 0))) for x, y in zip(xs, ys)]
            high = [V((x, y, t)) for x, y, t in zip(xs, ys, tops)]

            for k in range(5):
                way = (-1, 0, 0) if k == 0 else (1, 0, 0) if k == 4 else (0, -1, 0)
                part += flat([low[k], low[k + 1], high[k + 1], high[k]], cell, [(low[k].z / 5 + shift, grain[k]), (low[k].z / 5 + shift, grain[k + 1]), (high[k + 1].z / 5 + shift, grain[k + 1]), (high[k].z / 5 + shift, grain[k])], c, tint, out=way)

            part += flat(low, "cut", [(0.2 + (p.x - a) * 1.6, 0.2 - p.y * 3) for p in low], "end", 0.7, out=(0, 0, -1))

    return part


def courses(e0, e1, r1, r0, col, alt, n=6, lift=0.05, seed=0, split=1.6):
    part = ak.Part()
    e0, e1, r1, r0 = V(e0), V(e1), V(r1), V(r0)
    nr = (e1 - e0).cross(r0 - e0).normalized()
    nr = -nr if nr.z < 0 else nr
    along, up = (e1 - e0).length, (r0 - e0).length
    s_way, u_way = (e1 - e0).normalized(), (r0 - e0).normalized()

    if NOW[0].name == "aframe":
        return corrugated(e0, s_way, u_way, nr, along, up, seed)

    rows = 3 if SNOWED[0] else max(3, int(up / 0.3))
    pitch = 0.2 if SNOWED[0] else up / rows
    wood = kind(col) in ("shingle", "wood")

    for j in range(rows):
        s = 0.0
        i = 0

        while s < along - 0.03:
            w = 0.13 + 0.13 * ak.hash01(seed, j, i)
            e = min(along, s + w)
            low = j * pitch - (0.035 * ak.hash01(seed, j, i, 2) if j else 0.0)
            high = min(up, (j + 1) * pitch + 0.03)
            th = lift * (0.45 + 0.5 * ak.hash01(seed, j, i, 3))
            at = lambda q, t, k: e0 + s_way * q + u_way * t + nr * k
            a, b = s + 0.005, e - 0.005
            cell = timber_cell("wood_g" if ak.hash01(seed, j, i, 4) > 0.45 else "wood", seed, i, j) if wood else "slates"
            shift = ak.hash01(seed, j, i, 6)
            tint = 0.62 + 0.4 * ak.hash01(seed, j, i, 5)
            st = [(shift, 0.15), (shift, 0.85), (shift + 0.06, 0.85), (shift + 0.06, 0.15)] if wood else [(shift, 0.12), (shift + 0.06, 0.12), (shift + 0.06, 0.2), (shift, 0.2)]
            part += flat([at(a, low, th), at(b, low, th), at(b, high, 0.006), at(a, high, 0.006)], cell, st, col, tint, out=nr)
            part += flat([at(a, low, 0), at(b, low, 0), at(b, low, th), at(a, low, th)], cell, [(q[0] * 0.3, q[1]) for q in st], col, tint * 0.7, out=-u_way)

            if ak.hash01(seed, j, i, 3) > 0.35:
                part += flat([at(b, low, 0), at(b, high, 0), at(b, high, 0.006), at(b, low, th)], cell, st, col, tint * 0.6, out=s_way)
                part += flat([at(a, low, 0), at(a, high, 0), at(a, high, 0.006), at(a, low, th)], cell, st, col, tint * 0.6, out=-s_way)

            s = e
            i += 1

    return part


def corrugated(e0, s_way, u_way, nr, along, up, seed):
    part = ak.Part()
    waves = max(4, int(along / 0.17))
    count = waves * 6
    sheets = max(1, int(round(up / 2.4)))

    for j in range(sheets):
        lo, hi = up * j / sheets, min(up, up * (j + 1) / sheets + 0.08)
        ts = [lo, lo + 0.02, (lo + hi) / 2, hi]
        rows, uvs = [], []

        for k, t in enumerate(ts):
            lift = 0.03 + (0.022 if t < lo + 0.05 else 0.022 * (hi - t) / (hi - lo))
            rows.append([e0 + s_way * (along * i / count) + u_way * t + nr * (lift + 0.017 * math.cos(2 * math.pi * i * waves / count) - (0.012 if k == 0 else 0)) for i in range(count + 1)])
            uvs.append([(along * i / count / 3.6 + ak.hash01(seed, j), t / 2.2 + ak.hash01(seed, j, 2)) for i in range(count + 1)])

        part += surface(rows, "tin", uvs, "tin", 0.98, out=nr)

    return part


SNOWED = [False]


def gable_roof(hx, y0, y1, eave, ridge, deck="slate", wood="wood", under="wood_d", th=0.2, snow=0.34, start=0.1, seed=0, bare=True, rafters=True, cx=0.0, tile=None, cell=1.15):
    SNOWED[0] = bool(snow)
    part = OLD["gable_roof"](hx, y0, y1, eave, ridge, deck, wood, under, th, snow, start, seed, bare, rafters, cx, tile, cell)
    SNOWED[0] = False
    hl, hr = hx if isinstance(hx, tuple) else (hx, hx)
    el, er = eave if isinstance(eave, tuple) else (eave, eave)

    if min(hl, hr) < 1.4:
        return part

    for s, h, e in ((-1, hl, el), (1, hr, er)):
        for k in (0.3, 0.62):
            x = cx + s * h * k
            z = ridge + (e - ridge) * k - th - 0.13

            for a, b in ((y0 + 0.03, y0 + 0.75), (y1 - 0.75, y1 - 0.03)):
                part += log((x, a, z), (x, b, z), 0.105, wood, "end")

    for a, b in ((y0 + 0.03, y0 + 0.75), (y1 - 0.75, y1 - 0.03)):
        part += log((cx, a, ridge - th - 0.15), (cx, b, ridge - th - 0.15), 0.12, wood, "end")

    return part


def shutter_leaf(a, b, h, col, seed):
    part = ak.Part()
    w = b - a
    stile = min(0.055, w * 0.16)
    tint = 0.94 + 0.12 * ak.hash01(seed, a)
    y1, y0 = -0.03, -0.085

    def bar(x0, x1, z0, z1, front, u, v):
        for f in OLD["box"](x0, front, z0, x1, y1, z1, col, 0.007, None, "b"):
            f.mat = "shutter"
            f.uv = [(u + 0.05 * (p.x - x0) / max(x1 - x0, 1e-3), v + 0.22 * (p.z - z0) / h) for p in f.pts]
            f.tint = tint
            part.append(f)

    bar(a, a + stile, -0.02, h + 0.02, y0, 0.03, 0.3)
    bar(b - stile, b, -0.02, h + 0.02, y0, 0.91, 0.3)

    for z in (-0.02, h * 0.48, h + 0.02 - stile * 1.3):
        bar(a + stile, b - stile, z, z + stile * 1.3, y0 + 0.004, 0.4, 0.03)

    count = max(6, int(h / 0.095))

    for k in range(count):
        z = 0.03 + (h - 0.06) * k / count
        t = (h - 0.06) / count
        x0, x1 = a + stile * 0.9, b - stile * 0.9
        band = 0.232 + 0.103 * (k % 6)
        front, back = [V((x0, y0 + 0.012, z)), V((x1, y0 + 0.012, z))], [V((x1, y1 - 0.002, z + t * 1.12)), V((x0, y1 - 0.002, z + t * 1.12))]
        part += flat(front + back, "shutter", [(0.2, band + 0.055), (0.8, band + 0.055), (0.8, band), (0.2, band)], col, tint, out=(0, -1, 0.4))
        part += flat([front[0], front[1], front[1] - V((0, -0.006, 0.014)), front[0] - V((0, -0.006, 0.014))], "shutter", [(0.2, band + 0.06), (0.8, band + 0.06), (0.8, band + 0.05), (0.2, band + 0.05)], col, tint * 1.12, out=(0, -1, -0.2))

    part += flat([(a, y1 + 0.004, 0), (b, y1 + 0.004, 0), (b, y1 + 0.004, h), (a, y1 + 0.004, h)], "shutter", [(0.2, 0.25), (0.8, 0.25), (0.8, 0.28), (0.2, 0.28)], col, 0.35, out=(0, -1, 0))

    return part


def window(w, h, frame="wood_l", shutters=None, sill=True, panes=2, rows=1, glass="glass", snow=True, f=0.1):
    part = OLD["window"](w, h, frame, None, sill, panes, rows, glass, False, f)

    if h > 0.6 and rows == 1:
        part += box(-w / 2, -0.105, h * 0.56 - 0.024, w / 2, -0.06, h * 0.56 + 0.024, frame, skip="blr")

    for s in (-1, 1):
        part += box(s * (w / 2 - 0.035) - 0.035, -0.1, 0.0, s * (w / 2 - 0.035) + 0.035, -0.06, h, frame, skip="bdt")

    if sill and snow:
        part += pillow(-w / 2 - f * 1.3, -0.235, w / 2 + f * 1.3, -0.05, f * 0.2, 0.085, seed=int(w * 100))

    if shutters:
        sw = w * 0.48

        for s in (-1, 1):
            a, b = sorted((s * (w / 2 + f * 0.7), s * (w / 2 + f * 0.7 + sw)))
            part += shutter_leaf(a + 0.008, b - 0.008, h, shutters, int(w * 100) + s)

    return part


def chimney_stack(x0, y0, x1, y1, z0, z1, seed=0):
    out = ak.Part(OLD["box"](x0 + 0.05, y0 + 0.05, z0, x1 - 0.05, y1 - 0.05, z1 - 0.05, "stone_k", 0, None, "d"))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rows = max(2, int((z1 - z0) / 0.34))

    for side, span, dist in (("f", (x1 - x0) / 2, (y1 - y0) / 2), ("b", (x1 - x0) / 2, (y1 - y0) / 2), ("l", (y1 - y0) / 2, (x1 - x0) / 2), ("r", (y1 - y0) / 2, (x1 - x0) / 2)):
        out += kit.face(stones(-span, span, z0, z1, rows=rows, w=0.62, out=0.07, seed=seed + ord(side)), side, dist - 0.05).move(cx, cy, 0)

    return out


def pylon():
    out = OLD_PYLON()
    out.append(pillow(-1.03, -0.95, -0.42, 0.95, 0.31, 0.15, seed=21))
    out.append(pillow(0.4, -0.95, 1.03, 0.95, 0.31, 0.13, seed=22))
    out.append(pillow(-0.5, 0.45, 0.48, 0.95, 0.31, 0.14, seed=23))

    for z, r in ((0.6, 0.43), (3.5, 0.36), (6.4, 0.31)):
        for i in range(20):
            s, t = (2 * math.pi * k / 20 + math.pi / 10 for k in (i, i + 1))
            out.append(ak.Part([Poly([(math.cos(w) * k, math.sin(w) * k, z + h) for w, k, h in ((s, r * 0.995, 0.138), (t, r * 0.995, 0.138), (t, 0.2, 0.15), (s, 0.2, 0.15))], "steel_d")]))

    return out


OLD_PYLON = gear.pylon
gear.ALL["pylon"] = (pylon, *gear.ALL["pylon"][1:])
MINE = dict(box=box, tube=tube, lathe=lathe, torus=torus, wheel=wheel, log=log, slope_snow=slope_snow, icicles=icicles, pad=pillow, mound=mound, drift=drift,
            rock=rock, stones=stones, boards=boards, planks=planks, courses=courses, gable_roof=gable_roof, window=window, chimney_stack=chimney_stack, flip=flip, Poly=Poly)

for name, fn in MINE.items():
    for mod in MODULES:
        if hasattr(mod, name):
            OLD.setdefault(name, getattr(mod, name))

for name, fn in MINE.items():
    for mod in MODULES:
        if getattr(mod, name, None) is OLD[name]:
            setattr(mod, name, fn)


def papers():
    image = bpy.data.images.load(os.path.join(ROOT, "src", "client", "assets", "textures", "alpine.jpg"))
    w, h = image.size
    px = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::-1, :, :3]
    k = w / 1024

    return {name: px[int((y + ch * 0.15) * k):int((y + ch * 0.85) * k), int((x + 4) * k):int((x + cw - 4) * k)].mean((0, 1)) for name, (x, y, cw, ch) in CELLS.items()}


PAPER = papers()


class Shipped:
    def __init__(self, name):
        self.name = name
        raw = open(os.path.join(SHIPPED, name + ".glb"), "rb").read()
        size = struct.unpack_from("<I", raw, 12)[0]
        doc = json.loads(raw[20:20 + size])
        blob = raw[28 + size:]
        kinds = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}

        def read(slot):
            acc = doc["accessors"][slot]
            view = doc["bufferViews"][acc["bufferView"]]
            t = kinds[acc["componentType"]]
            width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
            step = view.get("byteStride") or t().itemsize * width

            return np.ndarray((acc["count"], width), t, blob, view.get("byteOffset", 0) + acc.get("byteOffset", 0), (step, t().itemsize)).astype(float)

        prim = doc["meshes"][0]["primitives"][0]
        at = prim["attributes"]
        p = read(at["POSITION"]) * doc["nodes"][0].get("scale", [1, 1, 1])
        self.points = np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
        self.uv = read(at["TEXCOORD_0"]) / 65535 * 1024
        self.col = read(at["COLOR_0"])[:, :3]
        self.tris = read(prim["indices"]).astype(int).reshape(-1, 3)
        ao = os.path.join(SHIPPED, name + ".ao")

        if os.path.exists(ao):
            value = np.frombuffer(open(ao, "rb").read(), np.uint8)[1:]
            lum = self.col.sum(1) / 765
            grime = (value & 15) / 15 * 0.3 * (1 - 0.5 * lum)
            k = 1 - 0.72 * (1 - (value >> 4) / 15)
            dirt = 1 + (np.array([0.76, 0.77, 0.8]) - 1) * grime[:, None]
            self.col = np.minimum(self.col * np.maximum(k[:, None] * dirt, 0.52), 255)

        a, b, c = (self.points[self.tris[:, i]] for i in range(3))
        cross = np.cross(b - a, c - a)
        self.area = np.linalg.norm(cross, axis=1) / 2
        self.normal = cross / np.maximum(self.area[:, None] * 2, 1e-12)
        middle = self.uv[self.tris].mean(1)
        self.cell = [next((n for n, (x, y, w, h) in CELLS.items() if x <= u < x + w and y <= v < y + h), "paint") for u, v in middle]
        self.trees = {}
        faces = {}

        for i, n in enumerate(self.normal):
            if self.area[i] > 1e-7:
                faces.setdefault(self.bucket(n), []).append(i)

        for key, ids in faces.items():
            self.trees[key] = (BVHTree.FromPolygons([V(q) for q in self.points[self.tris[ids]].reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(ids))]), ids)

        self.grey = any(c in ("board6", "board7", "panelgrey") for c in self.cell)
        self.grey = self.grey or bool({i for i, c in enumerate(self.cell) if c == "panel" and self.uv[self.tris[i]].mean(0)[0] >= 832})
        self.mean = {}

        for cell in set(self.cell):
            ids = [i for i, c in enumerate(self.cell) if c == cell]
            w = self.area[ids]
            self.mean[cell] = (self.col[self.tris[ids]].mean(1) * w[:, None]).sum(0) / max(w.sum(), 1e-9)

        brown = [i for i, c in enumerate(self.cell) if c in WOOD and c not in ("cut", "end")]
        w = self.area[brown]
        self.wood = (self.col[self.tris[brown]].mean(1) * np.array([PAPER[self.cell[i]] for i in brown]).reshape(-1, 3) * w[:, None]).sum(0) / max(w.sum(), 1e-9) if brown else None

    @staticmethod
    def bucket(n):
        i = int(np.argmax(np.abs(n)))

        return i * 2 + (n[i] > 0)

    def near(self, p, n):
        best = None

        for key, (tree, ids) in self.trees.items():
            way = (1 if key % 2 else -1) * n[key // 2]

            if way < 0.35:
                continue

            hit = tree.find_nearest(p, 1.2)

            if hit[0] is None:
                continue

            i = ids[hit[2]]
            score = hit[3] + 0.25 * (1 - float(np.dot(self.normal[i], n)))

            if best is None or score < best[0]:
                best = (score, i)

        return best[1] if best else None

    def lay(self, i, p):
        a, b, c = self.points[self.tris[i]]
        u, v = b - a, c - a
        w = np.asarray(p) - a
        uu, uv, vv, wu, wv = u @ u, u @ v, v @ v, w @ u, w @ v
        den = uu * vv - uv * uv

        if abs(den) < 1e-12:
            return self.uv[self.tris[i][0]]

        s, t = (vv * wu - uv * wv) / den, (uu * wv - uv * wu) / den
        ta, tb, tc = self.uv[self.tris[i]]

        return ta + s * (tb - ta) + t * (tc - ta)


def wave(x):
    return 1 - abs((x % 2) - 1)


def texel(cell, u, v):
    x, y, w, h = CELLS[cell]
    gap = 1.5 if w > 200 and h in (32, 64) else 4
    side = 2 if gap < 4 else gap

    return x + side + wave(u) * (w - 2 * side), y + gap + wave(v) * (h - 2 * gap)


RAYS = 40


def fibonacci():
    out = []

    for i in range(RAYS):
        z = math.sqrt(1 - (i + 0.5) / RAYS)
        r = math.sqrt(1 - z * z)
        a = i * 2.399963
        out.append((r * math.cos(a), r * math.sin(a), z))

    return out


FAN = fibonacci()


def visibility(tree, p, n):
    t, b = ak.basis(n)
    start = p + n * 0.012
    lost = 0.0
    free = 0

    for x, y, z in FAN:
        way = t * x + b * y + n * z
        dist = tree.ray_cast(start, way, 40.0)[3]

        if dist is None:
            free += 1
        elif dist < 1.4:
            lost += (1 - dist / 1.4) ** 0.8

        if way.z < -0.05 and (dist is None or dist > start.z / -way.z) and 0 < start.z / -way.z < 1.4:
            lost += 0.25 * (1 - start.z / -way.z / 1.4)

    return 1 - lost / RAYS, free


def cook(name, fn, opts):
    ak.LOD, ak.LITE = 0, False
    COUNT[0] = 0
    ship = NOW[0] = Shipped(name)
    polys = ak.join(fn())
    tree = ak.tree_of(polys)
    polys = ak.cull(polys, tree, opts.get("ground", True))
    table, smooth = {}, {}

    for f in polys:
        f.n = f.normal()

        if f.smooth:
            area = sum(((f.pts[i] - f.pts[0]).cross(f.pts[i + 1] - f.pts[0])).length for i in range(1, len(f.pts) - 1))

            for p in f.pts:
                smooth.setdefault((f.grp, round(p.x, 3), round(p.y, 3), round(p.z, 3)), []).append((f.n, area))

    for f in polys:
        f.ref = None

        if f.mat is None:
            f.ref = ship.near(f.center(), f.n)
            f.mat = ship.cell[f.ref] if f.ref is not None else "paint"

    verts, data, tris, cells, seen = {}, [], [], [], {}
    hidden = 0

    for f in polys:
        corner = []
        open_ = 0
        centre = f.center()
        wide = max((p - centre).length for p in f.pts)
        middle = visibility(tree, centre, f.n) if wide > 0.28 else (0.0, 0)
        least = middle[0] - 0.36 + 0.28 * min(1.0, max(0.0, wide - 0.3)) if wide > 0.28 else 0.0

        for at, p in enumerate(f.pts):
            n = f.n

            if f.smooth:
                limit = 0.8 if f.grp < 0 else 0.3 if f.mat == "snow" else 0.55
                acc = V((0, 0, 0))

                for m, area in smooth[(f.grp, round(p.x, 3), round(p.y, 3), round(p.z, 3))]:
                    if m.dot(f.n) > limit:
                        acc += m * area

                n = acc.normalized() if acc.length > 1e-9 else f.n

            spot = p if f.smooth else ak.inset_point(p, f.center())
            key = (round(spot.x, 2), round(spot.y, 2), round(spot.z, 2), round(n.x, 1), round(n.y, 1), round(n.z, 1))

            if key not in seen:
                seen[key] = visibility(tree, spot, n)

            vis, free = seen[key]
            open_ += free
            vis = max(vis, least)

            if f.uv:
                u, v = texel(f.mat, *f.uv[at])
                base = SNOW if f.mat == "snow" else None
            else:
                x, y, w, h = CELLS[f.mat]
                u, v = ship.lay(f.ref, p) if f.ref is not None else (x + w / 2, y + h / 2)
                u, v = min(max(u, x + 2), x + w - 2), min(max(v, y + 2), y + h - 2)
                base = ship.col[ship.tris[f.ref]].mean(0) if f.ref is not None and f.mat != "snow" else SNOW if f.mat == "snow" else np.array([200.0] * 3)

            corner.append((p, n, vis, u, v, base))

        if open_ == 0 and wide < 0.5 and middle[1] == 0 and visibility(tree, centre + f.n * 0.04, f.n)[1] == 0:
            hidden += 1
            continue

        ids = []

        for p, n, vis, u, v, base in corner:
            key = (round(p.x, 4), round(p.y, 4), round(p.z, 4), round(n.x, 2), round(n.y, 2), round(n.z, 2), round(u, 1), round(v, 1), f.mat, round(f.tint, 2))

            if key not in verts:
                verts[key] = len(data)
                data.append((p, n, vis, u, v, base, f.mat, f.tint))

            ids.append(verts[key])

        flat_ = ak.basis(f.n)
        order = [(0, 1, 2)] if len(ids) == 3 else None

        if order is None:
            order = ak.tessellate_polygon([[V((p.dot(flat_[0]), p.dot(flat_[1]), 0)) for p in f.pts]])

        for a, b, c in order:
            if (f.pts[b] - f.pts[a]).cross(f.pts[c] - f.pts[a]).dot(f.n) < 0:
                b, c = c, b

            if len({ids[a], ids[b], ids[c]}) == 3 and (f.pts[b] - f.pts[a]).cross(f.pts[c] - f.pts[a]).length > 1e-8:
                tris.append((ids[a], ids[b], ids[c]))
                cells.append(f.mat)

    vis = np.array([d[2] for d in data])
    shade = np.maximum(1 - 0.78 * (1 - vis), 0.36)
    tint = np.array([d[7] for d in data])
    pos = np.array([tuple(d[0]) for d in data])
    index = np.array(tris)
    area = np.linalg.norm(np.cross(pos[index[:, 1]] - pos[index[:, 0]], pos[index[:, 2]] - pos[index[:, 0]]), axis=1) / 2
    weight = np.zeros(len(data))
    np.add.at(weight, index.ravel(), np.repeat(area / 3, 3))
    col = np.zeros((len(data), 3))
    mats = np.array([d[6] for d in data])
    up = np.array([d[1].z for d in data])

    for cell in set(mats):
        on = mats == cell
        own = np.array([d[5] is None for d in data]) & on
        given = on & ~own

        if cell == "snow":
            cold = np.clip((1 - shade[on]) * 1.5, 0, 1)[:, None]
            side = np.clip((0.35 - up[on]) / 0.9, 0, 1)[:, None]
            banked = (1 - np.minimum(tint[on], 1))[:, None]
            col[on] = SNOW * (1 - cold * [0.62, 0.5, 0.34]) * (1 - side * [0.13, 0.08, 0.02]) * (1 - banked * [1.0, 0.8, 0.35])
            continue

        if own.any():
            want = next((ship.mean[c] for c in (cell, *FALLBACK.get(cell, ())) if c in ship.mean), np.array([190.0, 185.0, 180.0]))

            if cell in WOOD and cell not in ("cut", "end") and ship.wood is not None:
                want = ship.wood * [1.17, 1.11, 1.02] / PAPER[cell]

            if name == "patrol" and cell in ("board6", "board7"):
                want = np.array([45.0, 61.0, 54.0]) / PAPER[cell]

            if name == "pylon" and cell == "block":
                want = CONCRETE / PAPER[cell]

            raw = (shade * tint)[own]
            col[own] = want * (raw / max((raw * weight[own]).sum() / max(weight[own].sum(), 1e-9), 1e-3))[:, None]

        if given.any():
            mean = (shade[given] * weight[given]).sum() / max(weight[given].sum(), 1e-9)
            tone = np.array([data[i][5] for i in np.flatnonzero(given)])

            if name in ("pylon", "base", "top", "tow"):
                cyan = tone[:, 2] > tone[:, 0] * 1.35
                tone[cyan] = tone[cyan].mean(1)[:, None] * [0.42, 0.5, 0.46]

            col[given] = tone * (shade[given] / max(mean, 1e-3))[:, None]

    foot = np.clip(pos[:, 2] / 0.45, 0, 1)
    dirt = np.isin(mats, list(WOOD) + ["block", "masonry", "lime", "front"])
    col[dirt] *= (0.74 + 0.26 * foot[dirt])[:, None]
    normal, col, tex = np.array([tuple(d[1]) for d in data]), np.clip(col, 0, 255), np.array([(d[3], d[4]) for d in data])
    raw = len(index)
    counts = []
    share = {}

    for m in cells:
        share[m] = share.get(m, 0) + 1

    if os.environ.get("SHARE"):
        print("SHARE", name, raw, dict(sorted(share.items(), key=lambda k: -k[1])[:9]), flush=True)

    fine = float(os.environ["FINE"]) if "FINE" in os.environ else 0.001 if raw < 3000 else 0.0015 if raw < 5000 else 0.003 if raw < 12000 else 0.007 if raw > 24000 else 0.005

    for level, error in enumerate((fine, *ERRORS[1:])):
        index = slim(pos, normal, col, tex, index, error, level)
        path = os.path.join(OUT, name + (".pc.glb" if level == 0 else ".pc.lod%d.glb" % level))
        write(path, pos, normal, col, tex, index)
        counts.append(len(index))

    with open(os.path.join(OUT, name + ".pc.lods"), "w") as f:
        f.write(" ".join("%.5f" % e for e in ERRORS[1:]) + "\n")

    old = len(ship.tris)
    lo, hi = pos.min(0), pos.max(0)
    slo, shi = ship.points.min(0), ship.points.max(0)
    print("PC", name, old, "raw", raw, "->", counts, "x%.1f" % (counts[0] / old), "verts", len(data), "hidden", hidden, "KB", sum(os.path.getsize(os.path.join(OUT, name + e)) for e in (".pc.glb", *(".pc.lod%d.glb" % i for i in range(1, len(ERRORS))))) // 1024, "mats", dict(sorted(share.items(), key=lambda k: -k[1])[:7]), "grow", np.round(np.maximum(slo - lo, hi - shi), 2).tolist(), flush=True)


CONCRETE = np.array([168.0, 160.0, 150.0])
FALLBACK = {"log": ("panel", "board0", "board1"), "board0": ("board1", "board2", "board3", "panel", "log"), "board1": ("board0", "board2", "panel", "log"), "board2": ("board1", "board0", "panel", "log"),
            "board3": ("board2", "board0", "panel", "log"), "board6": ("board7", "panel"), "board7": ("board6", "panel"), "cut": ("end",), "end": ("cut",), "block": ("masonry", "rock"), "rock": ("block",),
            "shutter": ("paint",), "ice": ("lime",)}


LIB = ctypes.CDLL(os.path.expanduser("~/.cache/battle/libmeshopt.so"))
U32P, F32P, SIZE = ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_float), ctypes.c_size_t
LIB.meshopt_simplifyWithAttributes.restype = SIZE
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SIZE, F32P, SIZE, SIZE, F32P, SIZE, F32P, SIZE, ctypes.c_void_p, SIZE, ctypes.c_float, ctypes.c_uint, F32P]
LIB.meshopt_optimizeVertexCache.restype = None
LIB.meshopt_optimizeVertexCache.argtypes = [U32P, U32P, SIZE, SIZE]
ERRORS = (0.005, 0.02, 0.05)


def slim(pos, normal, col, uv, index, error, level):
    points = pos.astype("<f4").copy()
    attrs = np.concatenate([normal, col / 255, uv / 1024], 1).astype("<f4").copy()
    weights = np.array([0.012] * 3 + [0.05] * 3 + [0.35] * 2, "<f4")
    ids = index.astype("<u4").ravel().copy()
    out = np.zeros(len(ids), "<u4")
    hit = ctypes.c_float()
    as_ = lambda a, t: a.ctypes.data_as(t)
    options = 4 | (8 | 32 if level else 0)
    count = LIB.meshopt_simplifyWithAttributes(as_(out, U32P), as_(ids, U32P), len(ids), as_(points, F32P), len(points), 12, as_(attrs, F32P), 32, as_(weights, F32P), 8, None, 0, error, options, ctypes.byref(hit))
    out = out[:count].copy()
    done = np.zeros(count, "<u4")
    LIB.meshopt_optimizeVertexCache(as_(done, U32P), as_(out, U32P), count, len(points))

    return done.reshape(-1, 3).astype(int)


def write(path, pos, normal, col, uv, index):
    order = np.full(len(pos), -1)
    fresh = 0

    for i in index.ravel():
        if order[i] < 0:
            order[i] = fresh
            fresh += 1

    used = np.flatnonzero(order >= 0)
    used = used[np.argsort(order[used])]
    assert len(used) <= 65535, path
    pos, normal, col, uv, index = pos[used], normal[used], col[used], uv[used], order[index]
    p = np.stack([pos[:, 0], pos[:, 2], -pos[:, 1]], 1)
    n = np.stack([normal[:, 0], normal[:, 2], -normal[:, 1]], 1)
    step = max(np.abs(p).max(), 1e-3) / 32764
    q = np.zeros((len(p), 4), "<i2")
    q[:, :3] = np.rint(p / step / 4) * 4
    m = np.zeros((len(p), 4), "i1")
    m[:, :3] = np.clip(np.rint(n * 127), -127, 127)
    c = np.full((len(p), 4), 255, "u1")
    c[:, :3] = np.clip(np.rint(col / 2) * 2, 0, 255)
    t = np.clip(np.rint(uv / 1024 * 8191.875) * 8, 0, 65535).astype("<u2")
    chunks = [(q.tobytes(), 34962, 8), (m.tobytes(), 34962, 4), (c.tobytes(), 34962, None), (index.astype("<u2").tobytes(), 34963, None), (t.tobytes(), 34962, None)]
    blob, views = bytearray(), []

    for data, target, stride in chunks:
        while len(blob) % 4:
            blob.append(0)

        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target}

        if stride:
            view["byteStride"] = stride

        views.append(view)
        blob.extend(data)

    while len(blob) % 4:
        blob.append(0)

    doc = {
        "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
        "asset": {"version": "2.0", "generator": "ironflare alpinekit pc"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "scale": [step] * 3}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2, "TEXCOORD_0": 4}, "indices": 3, "material": 0}]}],
        "materials": [{"name": "kit", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}}],
        "buffers": [{"byteLength": len(blob)}], "bufferViews": views,
        "accessors": [
            {"bufferView": 0, "componentType": 5122, "count": len(p), "type": "VEC3", "min": q[:, :3].min(0).tolist(), "max": q[:, :3].max(0).tolist()},
            {"bufferView": 1, "componentType": 5120, "normalized": True, "count": len(p), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5121, "normalized": True, "count": len(p), "type": "VEC4"},
            {"bufferView": 3, "componentType": 5123, "count": index.size, "type": "SCALAR"},
            {"bufferView": 4, "componentType": 5123, "normalized": True, "count": len(p), "type": "VEC2"},
        ],
    }
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


STEPS = {}
os.makedirs(OUT, exist_ok=True)

for mod in (houses, nature, gear):
    for name, (fn, opts) in mod.ALL.items():
        if name in ("spruce", "larch", "rowan", "pine", "pines", "dwarf") or ONLY and name not in ONLY:
            continue

        if os.path.exists(os.path.join(SHIPPED, name + ".glb")):
            FINE["step"] = STEPS.get(name, 0.26)
            cook(name, fn, opts)
