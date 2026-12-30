import ctypes
import io
import json
import math
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lattice(seed, shape):
    return np.random.default_rng(seed).random(shape)


def noise(u, v, cells_u, cells_v, seed):
    g = lattice(seed, (cells_u, cells_v + 2))
    x = u * cells_u
    y = np.clip(v, 0, 0.9999) * cells_v
    i = np.floor(x).astype(int)
    j = np.floor(y).astype(int)
    fx = x - i
    fy = y - j
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = g[i % cells_u, j] * (1 - fx) + g[(i + 1) % cells_u, j] * fx
    b = g[i % cells_u, j + 1] * (1 - fx) + g[(i + 1) % cells_u, j + 1] * fx
    return a * (1 - fy) + b * fy


def fractal(u, v, cu, cv, seed, octaves=5):
    out = 0
    part = 0.5
    for k in range(octaves):
        out = out + part * noise(u, v, cu << k, cv << k, seed + k * 13)
        part *= 0.5
    return out / (1 - 0.5 ** octaves)


def blocks(u, v, cu, cv, seed):
    rng = np.random.default_rng(seed)
    jx = 0.15 + 0.7 * rng.random((cu, cv + 4))
    jy = 0.15 + 0.7 * rng.random((cu, cv + 4))
    tone = rng.random((cu, cv + 4))
    lean = rng.random((cu, cv + 4, 2)) - 0.5
    x = u * cu
    y = v * cv
    i = np.floor(x).astype(int)
    j = np.floor(y).astype(int)
    best = np.full(np.shape(x), 9.0)
    second = np.full(np.shape(x), 9.0)
    high = np.zeros(np.shape(x))
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            ci = (i + di) % cu
            cj = np.clip(j + dj + 1, 0, cv + 3)
            dx = i + di + jx[ci, cj] - x
            dy = j + dj + jy[ci, cj] - y
            d = np.maximum(np.abs(dx) + np.abs(dy) * 0.35, np.abs(dy) + np.abs(dx) * 0.35)
            h = tone[ci, cj] + dx * lean[ci, cj, 0] * 1.3 + dy * lean[ci, cj, 1] * 1.3
            closer = d < best
            second = np.where(closer, best, np.minimum(second, d))
            high = np.where(closer, h, high)
            best = np.minimum(best, d)
    return high, second - best


def stack_radius(u, v, spec, fine=True):
    seed = spec['seed']
    ang = u * math.tau
    bend = noise(u, v, 3, 3, seed + 90) - 0.5
    lobe = 1 + spec['flat'] * np.cos(2 * ang + spec['turn']) + 0.10 * np.cos(3 * ang + spec['turn'] * 2.1)
    y = v
    body = np.interp(y, spec['at'], spec['r'])
    crown = spec['crown']
    peak = noise(u, np.zeros_like(u), 5, 1, seed + 50) * 0.6 + noise(u, np.zeros_like(u), 11, 1, seed + 51) * 0.4
    top = 1 - crown * peak
    r = body * lobe * (1 + bend * 0.35)
    r = r * (1 - 0.34 * smooth(top - 0.10, top + 0.02, y))
    big, gap = blocks(u + bend * 0.05, v, 7, 9, seed + 5)
    mid, gap2 = blocks(u + bend * 0.03, v, 17, 24, seed + 6)
    r = r * (1 + 0.36 * (big - 0.5) + 0.15 * (mid - 0.5))
    r = r - 0.55 * np.exp(-gap * 9) - 0.22 * np.exp(-gap2 * 9)
    if fine:
        small, gap3 = blocks(u, v, 46, 64, seed + 7)
        r = r + 0.34 * (small - 0.5) - 0.16 * np.exp(-gap3 * 7) + 0.5 * (fractal(u, v, 24, 32, seed + 8, 4) - 0.5)
    return np.maximum(r, 0.35)


def stack_texture(spec, size):
    u, v = np.meshgrid((np.arange(size) + 0.5) / size, 1 - (np.arange(size) + 0.5) / size)
    r = stack_radius(u, v, spec)
    broad = (r + np.roll(r, size // 40, 0) + np.roll(r, -size // 40, 0) + np.roll(r, size // 40, 1) + np.roll(r, -size // 40, 1)) / 5
    cavity = np.clip((r - broad) * 0.9, -0.55, 0.5)
    above = np.roll(r, 3, 0)
    ledge = np.clip((r - above) * 1.5, -0.5, 0.55)
    tone = fractal(u, v, 6, 8, spec['seed'] + 20, 6)
    grain = fractal(u, v, 128, 160, spec['seed'] + 30, 3) - 0.5
    base = 70 + 46 * (tone - 0.5) + 26 * grain
    lum = base * (1 + cavity) * (1 + ledge)
    c = np.stack([lum * 1.02, lum, lum * 0.985], -1)
    stain = smooth(0.52, 0.72, fractal(u, v, 7, 10, spec['seed'] + 40, 5))[..., None]
    c = c * (1 - stain * 0.55) + lum[..., None] * np.array([1.26, 1.0, 0.80]) * stain * 0.55
    moss = (smooth(0.62, 0.92, v) * smooth(0.0, 0.18, ledge) * smooth(0.42, 0.6, tone))[..., None]
    c = c * (1 - moss * 0.75) + np.array([92, 96, 52]) * (0.7 + 0.6 * tone[..., None]) * moss * 0.75
    tide = (1 - smooth(0.40, 0.46, v + 0.03 * (tone - 0.5)))[..., None]
    c = c * (1 - 0.55 * tide)
    salt = (smooth(0.445, 0.46, v) * (1 - smooth(0.46, 0.51, v)) * smooth(0.45, 0.6, tone))[..., None]
    c = c * (1 + 0.12 * salt)
    return np.clip(c, 6, 235).astype(np.uint8)


def stack_mesh(spec, nu, nv):
    low, high = spec['low'], spec['high']
    vs = np.linspace(0, 1, nv + 1)
    us = np.arange(nu + 1) / nu
    pos = []
    uv = []
    for v in vs:
        r = stack_radius(us, np.full(nu + 1, v), spec, fine=nu > 40)
        r[-1] = r[0]
        shift = spec['lean'] * v * v
        a = us * math.tau
        rise = noise(us, np.zeros(nu + 1), 5, 1, spec['seed'] + 70) * 0.6 + noise(us, np.zeros(nu + 1), 9, 1, spec['seed'] + 71) * 0.4
        lift = (rise - 0.62) * 13 * smooth(0.70, 1.0, np.float64(v))
        pos.append(np.stack([np.cos(a) * r + shift, low + (high - low) * v + lift, np.sin(a) * r], -1))
        uv.append(np.stack([us, np.full(nu + 1, 1 - v)], -1))
    pos = np.array(pos)
    uv = np.array(uv)
    crest = pos[-1, :-1].mean(0)
    p = pos.reshape(-1, 3)
    t = uv.reshape(-1, 2)
    row = nu + 1
    tri = []
    for j in range(nv):
        for i in range(nu):
            a, b, c, d = j * row + i, j * row + i + 1, (j + 1) * row + i, (j + 1) * row + i + 1
            tri += [[a, c, b], [b, c, d]]
    tip = len(p)
    p = np.vstack([p, crest + [0, 0.4, 0]])
    t = np.vstack([t, [0.5, 0.001]])
    for i in range(nu):
        tri.append([nv * row + i, tip, nv * row + i + 1])
    return p, t, np.array(tri), 62 if nu > 40 else 80


def shade(p, t, tri, limit):
    edge = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    face = edge / np.maximum(np.linalg.norm(edge, axis=1, keepdims=True), 1e-9)
    key = {}
    group = np.empty(len(p), int)
    for i, q in enumerate(np.round(p, 4)):
        group[i] = key.setdefault(tuple(q), len(key))
    around = [[] for _ in range(len(key))]
    for f, c in enumerate(tri):
        for k in c:
            around[group[k]].append(f)
    want = math.cos(math.radians(limit))
    out = {}
    verts = []
    index = []
    for f, c in enumerate(tri):
        for k in c:
            near = [g for g in around[group[k]] if face[g] @ face[f] > want]
            n = edge[near].sum(0)
            n = n / max(np.linalg.norm(n), 1e-9)
            key2 = (k, tuple(np.round(n, 2)))
            if key2 not in out:
                out[key2] = len(verts)
                verts.append((p[k], n, t[k]))
            index.append(out[key2])
    return [np.array([v[i] for v in verts], np.float32) for i in range(3)], np.array(index, np.uint16)


def glb(path, name, mesh, image=None):
    p, t, tri, limit = mesh
    (pos, nrm, uv), index = shade(np.asarray(p, float), np.asarray(t, float), np.asarray(tri), limit)
    colour = np.full((len(pos), 4), 255, np.uint8)
    chunks = [pos.tobytes(), nrm.tobytes(), uv.tobytes(), colour.tobytes(), index.tobytes()]
    pbr = {'metallicFactor': 0, 'roughnessFactor': 1}
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
           'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2, 'COLOR_0': 3}, 'indices': 4, 'material': 0}]}],
           'materials': [{'name': name, 'pbrMetallicRoughness': pbr}],
           'accessors': [
               {'bufferView': 0, 'componentType': 5126, 'count': len(pos), 'type': 'VEC3', 'min': pos.min(0).tolist(), 'max': pos.max(0).tolist()},
               {'bufferView': 1, 'componentType': 5126, 'count': len(pos), 'type': 'VEC3'},
               {'bufferView': 2, 'componentType': 5126, 'count': len(pos), 'type': 'VEC2'},
               {'bufferView': 3, 'componentType': 5121, 'normalized': True, 'count': len(pos), 'type': 'VEC4'},
               {'bufferView': 4, 'componentType': 5123, 'count': len(index), 'type': 'SCALAR'}]}
    if image is not None:
        held = io.BytesIO()
        Image.fromarray(image).save(held, 'JPEG', quality=88)
        chunks.append(held.getvalue())
        pbr['baseColorTexture'] = {'index': 0}
        doc['images'] = [{'bufferView': 5, 'mimeType': 'image/jpeg'}]
        doc['textures'] = [{'source': 0}]
    views = []
    body = b''
    for k, c in enumerate(chunks):
        body += b'\0' * (-len(body) % 4)
        views.append({'buffer': 0, 'byteOffset': len(body), 'byteLength': len(c)})
        if k < 5:
            views[-1]['target'] = 34963 if k == 4 else 34962
        body += c
    body += b'\0' * (-len(body) % 4)
    doc['bufferViews'] = views
    doc['buffers'] = [{'byteLength': len(body)}]
    head = json.dumps(doc, separators=(',', ':')).encode()
    head += b' ' * (-len(head) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(head) + len(body)) + struct.pack('<II', len(head), 0x4E4F534A) + head + struct.pack('<II', len(body), 0x004E4942) + body)
    print(os.path.basename(path), len(index) // 3, pos.min(0).round(2), pos.max(0).round(2))


class Build:
    def __init__(self):
        self.p, self.t, self.f = [], [], []

    def quad(self, corners, box, flip=False):
        n = len(self.p)
        u0, v0, u1, v1 = box
        self.p += [list(c) for c in corners]
        self.t += [[u0, v1], [u1, v1], [u1, v0], [u0, v0]]
        self.f += [[n, n + 2, n + 1], [n, n + 3, n + 2]] if flip else [[n, n + 1, n + 2], [n, n + 2, n + 3]]

    def box(self, a, b, side, top=None):
        x0, y0, z0 = a
        x1, y1, z1 = b
        top = top or side
        self.quad([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], side)
        self.quad([(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], side)
        self.quad([(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], side)
        self.quad([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], side)
        self.quad([(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], top)

    def rod(self, a, b, r, box, n=6):
        a = np.array(a, float)
        b = np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        s = np.cross(d, [0, 0, 1] if abs(d[1]) > 0.7 else [0, 1, 0])
        s /= np.linalg.norm(s)
        w = np.cross(d, s)
        for i in range(n):
            q = [s * math.cos(k * math.tau / n) + w * math.sin(k * math.tau / n) for k in (i, i + 1)]
            self.quad([a + q[1] * r, a + q[0] * r, b + q[0] * r, b + q[1] * r], box, True)

    def lathe(self, profile, n, box):
        u0, v0, u1, v1 = box
        for k in range(len(profile) - 1):
            r0, y0 = profile[k]
            r1, y1 = profile[k + 1]
            for i in range(n):
                a, b = i * math.tau / n, (i + 1) * math.tau / n
                lo = v1 + (v0 - v1) * k / (len(profile) - 1)
                hi = v1 + (v0 - v1) * (k + 1) / (len(profile) - 1)
                self.quad([(math.cos(b) * r0, y0, math.sin(b) * r0), (math.cos(a) * r0, y0, math.sin(a) * r0), (math.cos(a) * r1, y1, math.sin(a) * r1), (math.cos(b) * r1, y1, math.sin(b) * r1)],
                          (u0 + (u1 - u0) * (i + 1) / n, hi, u0 + (u1 - u0) * i / n, lo))

    def mesh(self, limit):
        p = np.array(self.p)
        t = np.array(self.t)
        f = np.array(self.f)
        area = np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1)
        return p, t, f[area > 1e-7], limit


HULL = (0.0, 0.0, 1.0, 0.36)
WHITE = (0.0, 0.40, 0.48, 0.60)
WALL = (0.0, 0.62, 0.48, 0.70)
DECK = (0.52, 0.40, 1.0, 0.66)
IRON = (0.02, 0.74, 0.22, 0.80)
RUST = (0.26, 0.74, 0.46, 0.96)
CREAM = (0.52, 0.70, 0.98, 0.96)
DARK = (0.02, 0.86, 0.22, 0.96)


def ship_texture(size):
    u, v = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size)
    wide = fractal(u, v, 8, 8, 301, 6)
    fine = fractal(u, v, 96, 96, 302, 3)
    streak = fractal(u, v * 0.12, 90, 6, 303, 4)
    c = np.zeros((size, size, 3))

    def paint(box, colour, dirt=0.16):
        inside = (u >= box[0]) & (u <= box[2]) & (v >= box[1] - 0.012) & (v <= box[3] + 0.012)
        c[inside] = (np.array(colour) * (1 + (wide[..., None] - 0.5) * dirt * 2 + (fine[..., None] - 0.5) * 0.18))[inside]

    high = 1 - v / 0.36
    paint(HULL, (34, 78, 128))
    boot = v > 0.36 * (1 - 0.47)
    red = (v <= 0.375) & boot
    c[red] = (np.array([112, 44, 34]) * (1 + (wide[..., None] - 0.5) * 0.5 + (fine[..., None] - 0.5) * 0.25))[red]
    band = (v <= 0.03)
    c[band] = (np.array([176, 178, 174]) * (0.85 + 0.3 * wide[..., None]))[band]
    seam = (v < 0.375) & ((np.abs((u * 26) % 1 - 0.5) > 0.485) | (np.abs((v * 26) % 1 - 0.5) > 0.47))
    c[seam] *= 0.86
    run = (v < 0.375) * smooth(0.55, 0.72, streak) * (0.35 + 0.65 * smooth(0.0, 0.5, 1 - high))
    c[:] = c * (1 - run[..., None] * 0.7) + np.array([124, 70, 40]) * run[..., None] * 0.7
    paint(WHITE, (214, 212, 202), 0.10)
    glass = (v > 0.455) & (v < 0.525) & (u < 0.48) & (np.abs((u * 25) % 1 - 0.5) < 0.31)
    c[glass] = (np.array([34, 46, 56]) * (0.8 + 0.6 * wide[..., None]))[glass]
    paint(WALL, (206, 204, 194), 0.12)
    paint(DECK, (98, 62, 48), 0.25)
    paint(IRON, (188, 188, 182), 0.15)
    paint(RUST, (122, 70, 42), 0.6)
    paint(CREAM, (196, 178, 130), 0.2)
    paint(DARK, (30, 31, 33), 0.2)
    drip = ((v > 0.38) & (v < 0.72) & (u < 0.49)) * smooth(0.62, 0.78, streak) * 0.55
    c[:] = c * (1 - drip[..., None]) + np.array([142, 92, 58]) * drip[..., None]
    return np.clip(c, 4, 240).astype(np.uint8)


def freighter(full):
    b = Build()
    half, beam = 21.0, 4.3
    stations = 17 if full else 10
    levels = 7 if full else 4
    grid = []
    for i in range(stations):
        s = i / (stations - 1)
        z = -half + 2 * half * s
        bow = smooth(0.66, 1.0, np.float64(s))
        stern = 1 - smooth(0.0, 0.10, np.float64(s))
        sheer = 3.1 + 1.9 * bow * bow + 0.7 * stern + (1.1 if s > 0.80 else 0)
        row = []
        for j in range(levels):
            k = j / (levels - 1)
            y = -2.6 + (sheer + 2.6) * k
            full_at = beam * (1 - 0.35 * (1 - k) ** 3)
            pinch = (1 - bow ** (1.15 + 1.9 * k)) * (1 - 0.32 * stern * (1.1 - k))
            row.append((max(0.05, full_at * pinch), y, z + 2.2 * bow * k * k))
        grid.append(row)
    for side in (1, -1):
        for i in range(stations - 1):
            for j in range(levels - 1):
                a, c, d, e = grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]
                u0, u1 = i / (stations - 1), (i + 1) / (stations - 1)
                box = (u0, 0.36 * (1 - (j + 1) / (levels - 1)), u1, 0.36 * (1 - j / (levels - 1)))
                b.quad([(side * q[0], q[1], q[2]) for q in (a, c, d, e)], box, side > 0)
    top = levels - 1
    for i in range(stations - 1):
        a, c = grid[i][top], grid[i + 1][top]
        s = 0.95
        b.quad([(-a[0] * s, a[1] - s, a[2]), (a[0] * s, a[1] - s, a[2]), (c[0] * s, c[1] - s, c[2]), (-c[0] * s, c[1] - s, c[2])], DECK, True)
        for side in (1, -1):
            b.quad([(side * a[0] * 0.95, a[1] - s, a[2]), (side * c[0] * 0.95, c[1] - s, c[2]), (side * c[0] * 0.96, c[1], c[2]), (side * a[0] * 0.96, a[1], a[2])], WALL, side < 0)
    for j in range(levels - 1):
        a, c = grid[0][j], grid[0][j + 1]
        b.quad([(a[0], a[1], a[2]), (-a[0], a[1], a[2]), (-c[0], c[1], c[2]), (c[0], c[1], c[2])], (0.0, 0.36 * (1 - (j + 1) / (levels - 1)), 0.18, 0.36 * (1 - j / (levels - 1))))
    b.box((-3.5, 2.2, -18.4), (3.5, 5.4, -9.4), WALL, DECK)
    b.box((-3.1, 5.4, -17.6), (3.1, 8.0, -10.2), WHITE, DECK)
    b.box((-4.0, 7.95, -16.8), (4.0, 8.2, -9.8), WALL, WALL)
    b.box((-2.7, 8.2, -15.2), (2.7, 10.6, -10.8), WHITE, WALL)
    b.box((-1.1, 8.2, -17.4), (1.1, 11.6, -15.6), CREAM, DARK)
    b.box((-2.6, 2.2, -7.4), (2.6, 3.3, -0.2), WALL, CREAM)
    b.box((-2.6, 2.2, 1.6), (2.6, 3.3, 9.4), WALL, CREAM)
    for z, tall in ((-13.0, 17.4), (0.7, 14.6), (12.2, 12.6)):
        base = 10.6 if z < -9 else 2.2
        b.rod((0, base, z), (0, tall, z), 0.20, IRON, 6)
        b.rod((-1.1, tall - 0.1, z), (1.1, tall - 0.1, z), 0.09, IRON, 4)
        b.box((-0.5, tall - 3.0, z - 0.5), (0.5, tall - 2.85, z + 0.5), IRON)
    b.rod((0.0, 3.4, 0.9), (1.6, 11.6, 8.8), 0.13, CREAM, 5)
    b.rod((0.0, 3.4, 0.5), (-1.6, 11.6, -7.6), 0.13, CREAM, 5)
    b.box((-0.9, 3.2, 14.0), (0.9, 4.6, 15.6), RUST, RUST)
    if full:
        for side in (-1, 1):
            for k, (y0, z0, z1, x) in enumerate(((5.4, -18.2, -9.6, 3.45), (8.2, -16.6, -9.9, 3.9))):
                for y in (0.5, 1.0):
                    b.rod((side * x, y0 + y, z0), (side * x, y0 + y, z1), 0.035, IRON, 4)
                for i in range(6):
                    z = z0 + (z1 - z0) * i / 5
                    b.rod((side * x, y0, z), (side * x, y0 + 1.0, z), 0.04, IRON, 4)
            b.rod((side * 2.9, 6.2, -8.8), (side * 2.9, 6.2, -5.6), 0.62, CREAM, 8)
            b.rod((side * 0.0, 14.4, 0.7), (side * 3.9, 3.6, -3.2), 0.03, DARK, 3)
            b.rod((side * 0.0, 14.4, 0.7), (side * 3.9, 3.6, 4.6), 0.03, DARK, 3)
        b.rod((0, 17.2, -13.0), (0, 14.4, 0.7), 0.025, DARK, 3)
        b.rod((0, 14.4, 0.7), (0, 12.4, 12.2), 0.025, DARK, 3)
        b.rod((-1.0, 11.4, -12.6), (1.0, 11.4, -12.6), 0.14, IRON, 5)
    return b.mesh(38)


def rust_texture(size):
    u, v = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size)
    wide = fractal(u, v, 6, 6, 411, 6)[..., None]
    fine = fractal(u, v, 48, 48, 412, 4)[..., None]
    c = np.array([104, 66, 46]) * (0.62 + 0.8 * wide) * (0.72 + 0.6 * fine)
    flake = smooth(0.56, 0.62, wide + (fine - 0.5) * 0.3)
    c = c * (1 - flake * 0.7) + np.array([146, 92, 58]) * (0.7 + 0.5 * fine) * flake * 0.7
    paint = smooth(0.60, 0.66, fractal(u, v, 9, 9, 431, 5))[..., None]
    c = c * (1 - paint * 0.6) + np.array([70, 72, 72]) * paint * 0.6
    return np.clip(c, 8, 220).astype(np.uint8)


def bollard(full):
    b = Build()
    n = 16 if full else 8
    b.box((-0.52, 0, -0.52), (0.52, 0.07, 0.52), (0.0, 0.0, 0.5, 0.2), (0.0, 0.3, 0.5, 0.8))
    b.lathe([(0.40, 0.07), (0.30, 0.16), (0.27, 0.42), (0.32, 0.50), (0.46, 0.55), (0.48, 0.66), (0.40, 0.72), (0.0, 0.74)], n, (0.0, 0.0, 1.0, 1.0))
    if full:
        for x in (-0.42, 0.42):
            for z in (-0.42, 0.42):
                b.box((x - 0.05, 0.07, z - 0.05), (x + 0.05, 0.12, z + 0.05), (0.6, 0.6, 0.7, 0.7))
    return b.mesh(48)


def hexes(full, coarse=False):
    b = Build()
    rng = np.random.default_rng(77)
    pitch = 1.9 if coarse else 1.0
    row = pitch * 0.866
    size = pitch / math.sqrt(3)
    lift = {}
    for j in range(-6, 7):
        for i in range(-8, 9):
            x, z = pitch * (i + 0.5 * (j % 2)), row * j
            q = math.hypot(x / 4.6, z / 3.2) + rng.random() * 0.16
            grain = rng.random()
            if q > 1.02:
                continue
            tall = 3.1 * max(0.0, 1 - math.hypot((x - 0.5) / 4.4, (z + 0.9) / 3.0)) ** 0.85
            lift[i, j] = (x, z, 0.12 + tall * (0.72 + 0.5 * grain) + 0.5 * (rng.random() - 0.4))
    top = max(v[2] for v in lift.values())
    seat = {}

    def vertex(x, z):
        key = (round(x / pitch * 6), round(z / row * 6))
        if key not in seat:
            seat[key] = (rng.random(2) - 0.5) * 0.20 * pitch
        return np.array([x, z]) + seat[key]

    for (i, j), (x, z, h) in lift.items():
        h = min(3.38, h * 3.3 / top)
        ring = [vertex(x + size * math.sin(k * math.tau / 6), z + size * math.cos(k * math.tau / 6)) for k in range(6)]
        middle = np.mean(ring, 0)
        ring = [middle + (r - middle) * 1.0 for r in ring]
        inner = [middle + (r - middle) * 0.91 for r in ring]
        tilt = (rng.random(2) - 0.5) * 0.10
        level = lambda q: h + float((q - middle) @ tilt)
        near = [(i, j + 1), (i + 1, j), (i, j - 1), (i - 1, j)]
        shift = rng.random()
        patch = rng.random(2) * np.array([0.30, 0.62])
        steps = [(i + (j % 2), j + 1), (i + 1, j), (i + (j % 2), j - 1), (i - 1 + (j % 2), j - 1), (i - 1, j), (i - 1 + (j % 2), j + 1)]
        for k in range(6):
            a, c = ring[k], ring[(k + 1) % 6]
            other = lift.get(steps[k])
            low = -6.0 if other is None else min(other[2] * 3.3 / top, 3.38) - 0.4
            if low < h - 0.05:
                u = 0.02 + ((shift + k * 0.137) % 1) * 0.40
                ya, yc = level(a) - (0.05 if full else 0), level(c) - (0.05 if full else 0)
                v = lambda y: 0.02 + 0.96 * (3.4 - max(y, -2.0)) / 5.4
                n = len(b.p)
                b.p += [[a[0], low, a[1]], [c[0], low, c[1]], [c[0], yc, c[1]], [a[0], ya, a[1]]]
                b.t += [[u, v(low)], [u + 0.075, v(low)], [u + 0.075, v(yc)], [u, v(ya)]]
                b.f += [[n, n + 1, n + 2], [n, n + 2, n + 3]]
            if full:
                n = len(b.p)
                b.p += [[a[0], level(a) - 0.05, a[1]], [c[0], level(c) - 0.05, c[1]], [inner[(k + 1) % 6][0], level(c), inner[(k + 1) % 6][1]], [inner[k][0], level(a), inner[k][1]]]
                b.t += [[0.52 + patch[0] + 0.14 * (q[0] - middle[0]), 0.16 + patch[1] + 0.14 * (q[1] - middle[1])] for q in (a, c, inner[(k + 1) % 6], inner[k])]
                b.f += [[n, n + 1, n + 2], [n, n + 2, n + 3]]
        rim = inner if full else ring
        n = len(b.p)
        b.p += [[q[0], level(q), q[1]] for q in rim]
        b.t += [[0.60 + patch[0] + 0.14 * (q[0] - middle[0]) / pitch, 0.16 + patch[1] + 0.14 * (q[1] - middle[1]) / pitch] for q in rim]
        b.f += [[n, n + k, n + k + 1] for k in range(1, 5)]
    return b.mesh(30)


def hex_texture(size):
    u, v = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size)
    wide = fractal(u, v, 7, 7, 611, 6)
    fine = fractal(u, v, 80, 80, 612, 4) - 0.5
    pit = smooth(0.66, 0.74, fractal(u, v, 128, 128, 613, 2))
    c = (np.array([70, 69, 70]) * (0.72 + 0.62 * wide[..., None]) * (1 + 0.42 * fine[..., None])) * (1 - 0.22 * pit[..., None])
    side = u < 0.5
    streak = fractal(u, v * 0.35, 90, 5, 614, 4) - 0.5
    _, gap = blocks(u + 0.012 * (fractal(u, v, 9, 9, 616, 4) - 0.5), v + 0.02 * (wide - 0.5), 6, 5, 615)
    crack = np.exp(-gap * 42)
    c = np.where(side[..., None], c * (1 + 0.55 * streak[..., None]) * (1 - 0.55 * crack[..., None]) * (0.62 + 0.5 * (1 - smooth(0.0, 0.62, v)))[..., None], c * 1.24 * (1 - 0.35 * crack[..., None]))
    pale = smooth(0.60, 0.67, fractal(u, v, 26, 26, 621, 5)) * smooth(0.42, 0.60, fractal(u, v, 5, 5, 622, 3)) * (0.35 + 0.65 * ~side)
    c = c * (1 - 0.72 * pale[..., None]) + np.array([158, 156, 136]) * (0.8 + 0.7 * fine[..., None]) * 0.72 * pale[..., None]
    rusty = smooth(0.62, 0.72, fractal(u, v, 18, 18, 631, 5))
    c = c * (1 - 0.4 * rusty[..., None]) + np.array([112, 84, 58]) * 0.4 * rusty[..., None]
    return np.clip(c, 5, 225).astype(np.uint8)


STACKS = {
    'stack_a': {'seed': 11, 'low': -23.0, 'high': 34.6, 'flat': 0.13, 'turn': 0.6, 'lean': 1.6, 'crown': 0.22,
                'at': [0, 0.36, 0.46, 0.58, 0.70, 0.82, 0.92, 1], 'r': [12.4, 11.6, 9.4, 7.4, 6.2, 5.0, 4.3, 2.9]},
    'stack_b': {'seed': 47, 'low': -23.0, 'high': 28.6, 'flat': 0.20, 'turn': 2.0, 'lean': -2.2, 'crown': 0.34,
                'at': [0, 0.40, 0.50, 0.62, 0.74, 0.86, 1], 'r': [11.8, 10.9, 9.2, 7.6, 6.4, 5.3, 3.4]},
}


def spread(field, n):
    total = field.copy()
    for k in range(1, n + 1):
        for axis in (0, 1):
            total = total + np.roll(field, k, axis) + np.roll(field, -k, axis)
    return total / (1 + 4 * n)


def flow_height(x, z, spec, fine=True):
    u, v = (x + 5) / 10, (z + 5) / 10
    warp_x = (fractal(u, v, 4, 4, spec['seed'], 4) - 0.5) * 1.5
    warp_z = (fractal(u, v, 4, 4, spec['seed'] + 1, 4) - 0.5) * 1.5
    out = np.full(np.shape(x), -1.6)
    seam = np.zeros(np.shape(x))
    for k, (cx, cz, long, wide, turn, tall) in enumerate(spec['toes']):
        dx, dz = x + warp_x - cx, z + warp_z - cz
        a = dx * math.cos(turn) + dz * math.sin(turn)
        c = -dx * math.sin(turn) + dz * math.cos(turn)
        q = np.sqrt((a / long) ** 2 + (c / wide) ** 2)
        dome = tall * (1 - np.clip(q, 0, 3) ** 2.6)
        if fine:
            drag = a / long + 0.55 * (c / wide) ** 2
            gather = smooth(-0.75, 0.25, a / long - 0.25 * (c / wide) ** 2) * (1 - smooth(0.86, 1.02, q))
            wander = fractal(u, v, 7, 7, spec['seed'] + 11 + k, 3) - 0.5
            coil = drag * long * 13 + wander * 15
            fold = 1 - np.abs(np.sin(coil * 0.5))
            dome = dome - fold ** 2.2 * 0.15 * gather
            if fine > 1:
                strand = np.abs(np.sin(coil * 1.5 + wander * 6 + (c / wide) * 2.2))
                dome = dome - (1 - strand) ** 2.4 * 0.036 * gather
        best = np.maximum(out, dome)
        seam = np.maximum(seam * (dome < out), np.exp(-np.abs(dome - out) * 14) * (np.minimum(dome, out) > -1.2))
        out = best
    if fine:
        out = out - 0.10 * seam + 0.07 * (fractal(u, v, 12, 12, spec['seed'] + 40, 5) - 0.5)
        split, gap = blocks(u + warp_x * 0.03, v + warp_z * 0.03, 5, 5, spec['seed'] + 60)
        out = out - 0.10 * np.exp(-gap * 34) * smooth(0.42, 0.6, fractal(u, v, 3, 3, spec['seed'] + 61, 3))
    return np.maximum(out, -1.6)


def flow_texture(spec, size):
    x, z = np.meshgrid((np.arange(size) + 0.5) / size * 10 - 5, (np.arange(size) + 0.5) / size * 10 - 5)
    u, v = (x + 5) / 10, (z + 5) / 10
    h = flow_height(x, z, spec, 2)
    step = 10 / size
    grain = fractal(u, v, 300, 300, spec['seed'] + 70, 3) - 0.5
    pits = smooth(0.62, 0.74, fractal(u, v, 210, 210, spec['seed'] + 71, 2))
    h = h + grain * 0.020 - pits * 0.012
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * step)
    gz = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * step)
    wide = 0
    for reach in (3, 10, 34):
        wide = wide + np.clip((h - spread(h, reach * size // 1024 + 1)) * (9 / reach ** 0.35), -0.42, 0.26)
    up = 1 / np.sqrt(1 + (gx * 0.8) ** 2 + (gz * 0.8) ** 2)
    tone = fractal(u, v, 5, 5, spec['seed'] + 80, 6)
    lum = 58 * (0.74 + 0.52 * tone) * np.clip(1 + wide, 0.16, 1.7) * (0.50 + 0.58 * up) * (1 + 1.1 * grain) * (1 - 0.14 * pits)
    glaze = smooth(0.50, 0.66, fractal(u, v, 9, 9, spec['seed'] + 90, 4)) * up
    c = np.stack([lum * 1.02, lum, lum * 0.99], -1) * (1 + 0.42 * glaze[..., None] * np.array([0.96, 1.0, 1.06]))
    rusty = (smooth(0.55, 0.70, fractal(u, v, 6, 6, spec['seed'] + 95, 6)) * 0.55)[..., None]
    c = c * (1 - rusty) + lum[..., None] * np.array([1.50, 1.04, 0.80]) * rusty
    return np.clip(c, 5, 225).astype(np.uint8)


def flow_mesh(spec, cells):
    ax = np.linspace(-5, 5, cells + 1)
    x, z = np.meshgrid(ax, ax)
    h = flow_height(x, z, spec, cells > 40)
    keep = h > -0.85
    n = cells + 1
    p = np.stack([x, h, z], -1).reshape(-1, 3)
    t = np.stack([(x + 5) / 10, (z + 5) / 10], -1).reshape(-1, 2)
    tri = []
    for j in range(cells):
        for i in range(cells):
            a, b, c, d = j * n + i, j * n + i + 1, (j + 1) * n + i, (j + 1) * n + i + 1
            if not (keep[j, i] or keep[j, i + 1] or keep[j + 1, i] or keep[j + 1, i + 1]):
                continue
            tri += [[a, c, b], [b, c, d]] if (i + j) % 2 else [[a, c, d], [a, d, b]]
    tri = np.array(tri)
    used = np.unique(tri)
    seat = np.zeros(len(p), int)
    seat[used] = np.arange(len(used))
    return p[used], t[used], seat[tri], 70


def reducer():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'meshlod', 'meshoptimizer')
    out = os.path.join(tempfile.mkdtemp(), 'reducer.so')
    names = ('simplifier', 'allocator', 'indexgenerator', 'vcacheoptimizer')
    subprocess.run(['g++', '-O2', '-shared', '-fPIC', '-o', out] + [os.path.join(here, n + '.cpp') for n in names], check=True)
    lib = ctypes.CDLL(out)
    size, held = ctypes.c_size_t, ctypes.c_void_p
    lib.meshopt_simplify.restype = size
    lib.meshopt_simplify.argtypes = [held, held, size, held, size, size, size, ctypes.c_float, ctypes.c_uint, held]
    lib.meshopt_simplifyScale.restype = ctypes.c_float
    lib.meshopt_simplifyScale.argtypes = [held, size, size]
    return lib


def slim(lib, mesh, want):
    p, t, tri, limit = mesh
    pos = np.ascontiguousarray(p, np.float32)
    index = np.ascontiguousarray(np.asarray(tri).reshape(-1), np.uint32)
    out = np.zeros_like(index)
    err = ctypes.c_float()
    n = lib.meshopt_simplify(out.ctypes.data, index.ctypes.data, len(index), pos.ctypes.data, len(pos), 12, want * 3, 1.0, 0, ctypes.addressof(err))
    left = out[:n].reshape(-1, 3)
    used = np.unique(left)
    seat = np.zeros(len(pos), int)
    seat[used] = np.arange(len(used))
    return (np.asarray(p)[used], np.asarray(t)[used], seat[left], limit), err.value * lib.meshopt_simplifyScale(pos.ctypes.data, len(pos), 12)


FLOWS = {
    'flow_a': {'seed': 801, 'toes': [(-2.0, -1.2, 2.7, 1.7, 0.4, 0.78), (0.9, -1.7, 2.5, 1.6, 0.1, 0.92), (-0.7, 0.8, 2.8, 1.8, 0.7, 0.66), (2.2, 0.7, 2.1, 1.5, 0.5, 0.58), (0.7, 2.4, 2.2, 1.4, 1.1, 0.46), (-2.7, 1.9, 1.7, 1.2, 1.4, 0.42)]},
    'flow_b': {'seed': 907, 'toes': [(-1.6, 0.0, 2.9, 1.5, 0.2, 0.62), (1.5, -0.7, 2.6, 1.7, 0.5, 0.70), (0.2, 1.6, 2.4, 1.3, 0.9, 0.44), (2.7, 1.2, 1.6, 1.1, 0.9, 0.38), (-2.5, -1.8, 1.8, 1.2, 5.9, 0.46)]},
}

SHEET = 0.60
STEEL = (0.62, 0.02, 0.78, 0.98)
RUSTY = (0.80, 0.02, 0.98, 0.50)
BLACK = (0.80, 0.54, 0.98, 0.98)
WIDE, TALL, PITCH = 3.4, 7.2, 0.17


def rib(x):
    k = (x / PITCH) % 1
    return np.interp(k, [0, 0.16, 0.34, 0.66, 0.84, 1], [0, 0, 1, 1, 0, 0])


def sheet_v(y):
    return np.interp(y, [0, 3.2, TALL], [1.0, 0.30, 0.0])


def door_texture(size):
    u, v = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size)
    x = u / SHEET * WIDE
    y = np.interp(v, [0, 0.30, 1.0], [TALL, 3.2, 0])
    lift = rib(x)
    flank = np.gradient(lift, axis=1) * size / 1024
    tone = fractal(u, v, 6, 6, 1001, 6)
    fine = fractal(u, v, 200, 200, 1002, 3) - 0.5
    flake = fractal(u, v, 70, 70, 1003, 3)
    streak = fractal(u, v * 0.14, 120, 6, 1004, 4)
    lum = 214 * (0.80 + 0.40 * tone) * (0.40 + 0.60 * lift) * (1 + np.clip(flank * 2.6, -0.24, 0.24)) * (1 + 0.42 * fine) * (0.90 + 0.24 * flake)
    c = lum[..., None] * np.array([0.985, 1.0, 1.0])
    grime = smooth(0.46, 0.68, streak)[..., None] * 0.44
    c = c * (1 - grime) + np.array([64, 58, 52]) * (0.6 + 0.6 * lift[..., None]) * grime
    edge = 0.95 * (1 - smooth(0.02, 0.5 + 0.5 * (streak - 0.5) * 4, y))
    drip = smooth(0.60, 0.76, fractal(u, v * 0.22, 60, 7, 1005, 4)) * (0.30 + 0.70 * (1 - smooth(0.4, 3.0, y)))
    rust = np.clip(edge * smooth(0.30, 0.56, flake * 0.4 + tone * 0.6 + edge * 0.18) + drip * 0.72, 0, 0.94)[..., None]
    c = c * (1 - rust) + np.array([106, 70, 47]) * (0.50 + 0.9 * flake[..., None]) * (0.52 + 0.55 * lift[..., None]) * rust
    for line in (0.32, 1.95, 3.7, 5.5):
        col = np.floor(x / PITCH)
        dx, dy = x - (col + 0.5) * PITCH, y - line
        r = np.hypot(dx, dy)
        head = (r < 0.016) & (col % 2 == 0)
        halo = np.exp(-np.maximum(r - 0.016, 0) * 60) * (col % 2 == 0)
        run = (np.abs(dx) < 0.011 + 0.010 * fine) & (dy < 0) & (dy > -0.38 * tone * 1.4) & (col % 2 == 0)
        c = c * (1 - 0.55 * halo[..., None])
        c[run] = c[run] * 0.55 + np.array([110, 66, 40]) * 0.45
        c[head] = np.array([104, 84, 68]) * (0.8 + 0.6 * flake[head][..., None])
    seam = np.exp(-np.abs(y - 3.72) * 90)[..., None]
    c = c * (1 - 0.5 * seam)
    steel = (u > 0.61) & (u < 0.79)
    plain = 142 * (0.70 + 0.55 * tone) * (1 + 0.45 * fine) * (0.88 + 0.26 * flake)
    worn = smooth(0.50, 0.66, fractal(u, v, 22, 22, 1010, 5))[..., None] * 0.62
    cs = plain[..., None] * np.array([0.98, 1.0, 0.98]) * (1 - worn) + np.array([92, 66, 49]) * (0.6 + 0.8 * flake[..., None]) * worn
    c[steel] = cs[steel]
    heavy = (u >= 0.79) & (v < 0.52)
    cr = np.array([96, 70, 53]) * (0.52 + 0.55 * tone[..., None] + 0.55 * flake[..., None]) * (1 + 0.6 * fine[..., None])
    c[heavy] = cr[heavy]
    dim = (u >= 0.79) & (v >= 0.52)
    c[dim] = (np.array([52, 50, 48]) * (0.6 + 0.9 * tone[..., None]) * (1 + 0.6 * fine[..., None]))[dim]
    return np.clip(c, 5, 235).astype(np.uint8)


def hangar_door(level):
    b = Build()
    cuts = [0, 0.16, 0.34, 0.66, 0.84] if level < 2 else [0.25, 0.75]
    xs = [0.0]
    for k in range(int(WIDE / PITCH)):
        xs += [(k + q) * PITCH for q in cuts if (k + q) * PITCH > xs[-1] + 1e-6]
    xs.append(WIDE)
    for low, high in ((0.0, 3.2), (3.2, TALL)):
        for a, c in zip(xs, xs[1:]):
            za, zc = rib(a) * 0.045, rib(c) * 0.045
            box = (a / WIDE * SHEET, sheet_v(high), c / WIDE * SHEET, sheet_v(low))
            b.quad([(-a, low, za), (-c, low, zc), (-c, high, zc), (-a, high, za)], box, True)
    b.box((-0.13, -0.02, -0.02), (0.03, TALL + 0.05, 0.085), STEEL)
    if level == 2:
        return b.mesh(30)
    b.box((-WIDE, 0.0, 0.0), (-0.13, 0.05, 0.06), RUSTY)
    b.box((-WIDE, 3.66, 0.0), (-0.13, 3.72, 0.06), STEEL)
    n = 8 if level == 0 else 5
    for y in (2.0, 2.72):
        b.box((-0.44, y - 0.055, 0.045), (-0.17, y + 0.055, 0.075), STEEL)
        b.box((-0.12, y - 0.075, 0.08), (0.02, y + 0.075, 0.105), STEEL)
        b.rod((-0.52, y, 0.125), (0.10, y, 0.125), 0.019, RUSTY, n)
        for x in (-0.40, -0.23, -0.05):
            b.box((x - 0.022, y - 0.045, 0.07), (x + 0.022, y + 0.045, 0.158), RUSTY)
        b.rod((-0.30, y, 0.125), (-0.30, y - 0.05, 0.19), 0.014, RUSTY, n)
        if level == 0:
            for x in (-0.10, -0.045):
                b.rod((x, y + 0.02, 0.135), (x, y - 0.24, 0.135), 0.011, RUSTY, 6)
            b.rod((-0.10, y - 0.24, 0.135), (-0.045, y - 0.24, 0.135), 0.011, RUSTY, 6)
            for x in (-0.42, -0.19, -0.105, 0.005):
                for d in (-0.04, 0.04):
                    b.rod((x, y + d, 0.07), (x, y + d, 0.112), 0.012, RUSTY, 6)
    b.box((-0.52, 0.0, 0.05), (-0.10, 0.17, 0.085), RUSTY)
    b.box((-0.40, -0.10, 0.075), (-0.36, 0.12, 0.10), BLACK)
    b.box((-0.40, -0.10, 0.175), (-0.36, 0.12, 0.20), BLACK)
    b.box((-0.40, 0.09, 0.075), (-0.18, 0.125, 0.20), RUSTY)
    b.box((-0.22, -0.10, 0.075), (-0.18, 0.12, 0.10), BLACK)
    hub = (-0.29, -0.045)
    m = 16 if level == 0 else 9
    for r, z0, z1, box in ((0.115, 0.108, 0.165, BLACK), (0.045, 0.10, 0.205, RUSTY)):
        for k in range(m):
            p, q = k * math.tau / m, (k + 1) * math.tau / m
            P = (hub[0] + r * math.cos(p), hub[1] + r * math.sin(p))
            Q = (hub[0] + r * math.cos(q), hub[1] + r * math.sin(q))
            b.quad([(P[0], P[1], z0), (Q[0], Q[1], z0), (Q[0], Q[1], z1), (P[0], P[1], z1)], box, True)
            b.quad([(hub[0], hub[1], z1), (P[0], P[1], z1), (Q[0], Q[1], z1), (hub[0], hub[1], z1)], box)
    return b.mesh(34)


def main(out):
    os.makedirs(out, exist_ok=True)
    at = lambda name: os.path.join(out, name)
    if len(sys.argv) < 3 or sys.argv[2] == 'door':
        big, small = door_texture(1024), door_texture(512)
        for kind, level, image in (('.hd', 0, big), ('.ph', 1, small), ('', 1, small)):
            glb(at('hangardoor' + kind + '.glb'), 'hangardoor', hangar_door(level), image)
            glb(at('hangardoor' + kind + '.lod.glb'), 'hangardoor', hangar_door(2))
    if len(sys.argv) < 3 or sys.argv[2] == 'flow':
        lib = reducer()
        for name, spec in FLOWS.items():
            big, small = flow_texture(spec, 2048), flow_texture(spec, 512)
            dense = flow_mesh(spec, 92)
            near, _ = slim(lib, dense, 2600)
            mid, err = slim(lib, dense, 900)
            glb(at(name + '.hd.glb'), name, near, big)
            glb(at(name + '.hd.lod1.glb'), name, mid)
            far, wide = slim(lib, dense, 300)
            glb(at(name + '.hd.lod2.glb'), name, far)
            glb(at(name + '.hd.lod.glb'), name, flow_mesh(spec, 14))
            open(at(name + '.hd.lods'), 'w').write(f'{err:.5f} {wide:.5f} 0.45000\n')
            glb(at(name + '.ph.glb'), name, flow_mesh(spec, 20), small)
            glb(at(name + '.ph.lod.glb'), name, flow_mesh(spec, 10))
            glb(at(name + '.glb'), name, flow_mesh(spec, 20), small)
    if len(sys.argv) > 2:
        return
    for name, spec in STACKS.items():
        glb(at(name + '.hd.glb'), name, stack_mesh(spec, 64, 56), stack_texture(spec, 1024))
        glb(at(name + '.hd.lod1.glb'), name, stack_mesh(spec, 34, 28))
        glb(at(name + '.hd.lod2.glb'), name, stack_mesh(spec, 20, 16))
        glb(at(name + '.hd.lod.glb'), name, stack_mesh(spec, 11, 9))
        glb(at(name + '.ph.glb'), name, stack_mesh(spec, 28, 22), stack_texture(spec, 512))
        glb(at(name + '.ph.lod1.glb'), name, stack_mesh(spec, 18, 14))
        glb(at(name + '.ph.lod.glb'), name, stack_mesh(spec, 9, 8))
        glb(at(name + '.glb'), name, stack_mesh(spec, 28, 22), stack_texture(spec, 512))
        open(at(name + '.hd.lods'), 'w').write('0.45000 0.95000\n')
        open(at(name + '.ph.lods'), 'w').write('0.75000 chain\n')
    big, small = hex_texture(1024), hex_texture(512)
    for kind, image in (('.hd', big), ('.pc', big), ('.ph', small), ('', small)):
        glb(at('steps' + kind + '.glb'), 'steps', hexes(kind in ('.hd', '.pc')), image)
        glb(at('steps' + kind + '.lod1.glb'), 'steps', hexes(False) if kind != '' else hexes(False, True))
        glb(at('steps' + kind + '.lod2.glb'), 'steps', hexes(False, True))
        glb(at('steps' + kind + '.lod.glb'), 'steps', hexes(False, True))
    open(at('steps.hd.lods'), 'w').write('0.05000 0.30000\n')
    open(at('steps.pc.lods'), 'w').write('0.05000 0.30000\n')
    open(at('steps.ph.lods'), 'w').write('0.24000 0.40000 chain\n')
    open(at('steps.lods'), 'w').write('0.30000\n')
    for name, make, paint, small in (('freighter', freighter, ship_texture, 512), ('bollard', bollard, rust_texture, 256)):
        glb(at(name + '.hd.glb'), name, make(True), paint(1024 if name == 'freighter' else 512))
        glb(at(name + '.hd.lod.glb'), name, make(False))
        glb(at(name + '.ph.glb'), name, make(False), paint(small))
        glb(at(name + '.ph.lod.glb'), name, make(False))
        glb(at(name + '.glb'), name, make(False), paint(small))


main(sys.argv[1])
