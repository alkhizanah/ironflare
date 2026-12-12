import io
import json
import math
import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SRC = os.path.expanduser(os.environ.get("SRC", os.path.join(REPO, "src/client/assets/characters")))
OUT = os.path.expanduser(os.environ.get("OUT", "~/.cache/df-patches/char/swat/new"))
WORK = os.path.expanduser(os.environ.get("WORK", "~/.cache/df-patches/char/swat/work"))
PARTS = os.path.expanduser(os.environ.get("PARTS", "~/.cache/df-patches/realchar/work_swat2/parts.json"))
HANDS = os.path.expanduser(os.environ.get("HANDS", "~/.cache/df-patches/rpgview/hands/work"))
SIZE = 2048
SS = int(os.environ.get("SS", "2"))
FONT = "/usr/share/fonts/noto/NotoSans-CondensedExtraBold.ttf"


def rgb(r, g, b):
    return np.array((r, g, b), np.float32) / 255.0


UNIFORM = rgb(68, 76, 92)
UNIFORM_DEEP = rgb(55, 62, 79)
UNIFORM_FADE = rgb(89, 95, 106)
UNIFORM_LIGHT = rgb(110, 117, 131)
SEAM = rgb(96, 102, 116)
DUST = rgb(112, 99, 79)
PLATE = rgb(33, 33, 33)
POUCH = rgb(41, 40, 38)
FLAP = rgb(48, 47, 44)
NYLON_EDGE = rgb(98, 95, 88)
THREAD = rgb(100, 96, 87)
MOLLE = rgb(46, 45, 42)
STRAP = rgb(38, 37, 35)
LEGWEB = rgb(52, 49, 43)
BUCKLE = rgb(106, 103, 96)
KNEE = rgb(66, 68, 70)
KNEE_EDGE = rgb(118, 120, 120)
HARD = rgb(52, 53, 51)
HARD_EDGE = rgb(122, 122, 114)
POLY = rgb(36, 37, 39)
POLY_EDGE = rgb(98, 101, 104)
METAL = rgb(80, 80, 78)
METAL_EDGE = rgb(178, 174, 160)
HELMET = rgb(37, 40, 42)
HELMET_LIGHT = rgb(88, 96, 102)
CUP = rgb(84, 79, 68)
KNIT = rgb(33, 33, 35)
GLOVE = rgb(35, 35, 37)
SUEDE = rgb(72, 67, 59)
LEATHER = rgb(25, 24, 24)
LEATHER_LIGHT = rgb(80, 75, 70)
LACE = rgb(58, 56, 52)
SOLE = rgb(27, 26, 26)
RED = rgb(133, 42, 34)

LIGHT_F = np.array((0.30, 0.78, 0.55), np.float32)
LIGHT_B = np.array((-0.30, 0.78, -0.55), np.float32)
LIGHT_F /= np.linalg.norm(LIGHT_F)
LIGHT_B /= np.linalg.norm(LIGHT_B)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)

    return t * t * (3 - 2 * t)


def mix(a, b, f):
    f = np.asarray(f, np.float32)

    if f.ndim == 1:
        f = f[:, None]

    return a + (b - a) * f


def lattice(i, j, k, seed):
    h = (i.astype(np.uint32) * np.uint32(374761393)) ^ (j.astype(np.uint32) * np.uint32(668265263)) ^ (k.astype(np.uint32) * np.uint32(2246822519)) ^ np.uint32((seed * 3266489917) & 0xFFFFFFFF)
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h ^= h >> np.uint32(16)

    return (h & np.uint32(0xFFFFFF)).astype(np.float32) / float(0xFFFFFF)


def vnoise(p, scale, seed=0):
    q = p * np.asarray(scale, np.float32)
    f = np.floor(q)
    t = q - f
    t = t * t * (3 - 2 * t)
    i = f.astype(np.int32)
    x, y, z = i[:, 0], i[:, 1], i[:, 2]
    tx, ty, tz = t[:, 0], t[:, 1], t[:, 2]
    out = np.zeros(len(p), np.float32)

    for dx in (0, 1):
        wx = tx if dx else 1 - tx

        for dy in (0, 1):
            wy = ty if dy else 1 - ty

            for dz in (0, 1):
                wz = tz if dz else 1 - tz
                out += lattice(x + dx, y + dy, z + dz, seed) * wx * wy * wz

    return out


def fbm(p, scale, seed=0, octaves=3, gain=0.55):
    s = np.broadcast_to(np.asarray(scale, np.float32), (3,)).copy()
    out = np.zeros(len(p), np.float32)
    total = 0.0
    a = 1.0

    for o in range(octaves):
        out += a * vnoise(p, s, seed + o * 17)
        total += a
        a *= gain
        s *= 2.07

    return out / total


def grain(p, scale, seed, amount):
    return 1 + (vnoise(p, scale, seed) - 0.5) * 2 * amount


def band(d, w, soft=None):
    soft = w * 0.6 if soft is None else soft

    return 1 - smooth(w - soft * 0.5, w + soft * 0.5, np.abs(d))


def gauss(d, w):
    return np.exp(-((d / w) ** 2))


def dashes(along, period=0.0075, duty=0.62):
    f = np.mod(along / period, 1.0)

    return smooth(0.0, 0.12, f) * (1 - smooth(duty, duty + 0.12, f))


class Part:
    def __init__(self, name, P, N, FN, ao, contact, area, edges):
        self.name = name
        self.P = P
        self.N = N
        self.FN = FN
        self.ao = ao
        self.contact = contact
        self.area = area
        self.x, self.y, self.z = P[:, 0], P[:, 1], P[:, 2]
        self.n = len(P)
        self.lo = P.min(0)
        self.hi = P.max(0)
        self.mid = (self.lo + self.hi) / 2
        self.d, self.along, self.up = nearest_edge(P, edges)

    def fill(self, color):
        return np.broadcast_to(color, (self.n, 3)).astype(np.float32).copy()

    def spec(self, power):
        a = np.clip(self.N @ LIGHT_F, 0, 1)
        b = np.clip(self.N @ LIGHT_B, 0, 1)

        return np.maximum(a, b) ** power


def nearest_edge(P, edges):
    n = len(P)
    best = np.full(n, 10.0, np.float32)
    along = np.zeros(n, np.float32)
    up = np.zeros(n, np.float32)

    if edges is None or len(edges[0]) == 0:
        return best, along, up

    A, B, U = edges
    AB = B - A
    L = np.maximum((AB * AB).sum(1), 1e-12)
    D = AB / np.sqrt(L)[:, None]
    flip = np.where(np.abs(D[:, 0]) > 0.5, np.sign(D[:, 0]), np.where(np.abs(D[:, 1]) > 0.5, np.sign(D[:, 1]), np.sign(D[:, 2] + 1e-9)))
    D = D * flip[:, None]
    step = max(1, 1_500_000 // len(A))

    for s in range(0, n, step):
        q = P[s : s + step][:, None, :]
        rel = q - A[None]
        t = np.clip((rel * AB[None]).sum(2) / L[None], 0, 1)
        off = rel - AB[None] * t[..., None]
        dd = (off * off).sum(2)
        k = dd.argmin(1)
        r = np.arange(len(k))
        best[s : s + step] = np.sqrt(dd[r, k])
        along[s : s + step] = (q[:, 0, :] * D[k]).sum(1)
        up[s : s + step] = U[k]

    return best, along, up


def edge_light(t, color, tint, width, strength, seed=5):
    w = gauss(t.d, width)
    n = 0.45 + 1.1 * fbm(t.P, 38, seed, 2)
    f = np.clip(w * n * strength * (0.75 + 0.35 * t.up), 0, 1)

    return mix(color, tint, f)


def stitches(t, color, inset, thread=THREAD, strength=0.75, min_area=2.5e-4):
    big = t.area > min_area
    line = band(t.d - inset, 0.0011, 0.0009) * big
    groove = band(t.d - inset, 0.0027, 0.002) * big
    color = color * (1 - 0.22 * groove)[:, None]

    return mix(color, thread, line * dashes(t.along) * strength)


def scratches(t, color, tint, seed, amount, mask=None):
    out = color

    for k, axis in enumerate(((1.0, 0.35, 0.2), (0.3, 1.0, -0.25), (0.8, -0.6, 0.4))):
        a = np.array(axis, np.float32) / np.linalg.norm(axis)
        u = t.P @ a
        q = t.P - np.outer(u, a)
        q = q + a * (u * 0.06)[:, None]
        s = vnoise(q, 330, seed + k * 7)
        keep = smooth(0.58, 0.72, vnoise(t.P, 26, seed + 40 + k))
        f = smooth(0.80, 0.92, s) * keep * amount

        if mask is not None:
            f = f * mask

        out = mix(out, tint, f)

    return out


def cordura(t, base, seed, edge=NYLON_EDGE, bind=True, stitch=True):
    c = t.fill(base)
    c = mix(c, c * rgb(282, 272, 252), smooth(0.45, 0.75, fbm(t.P, 11, seed)) * 0.55)
    c = mix(c, c * 0.72, smooth(0.5, 0.78, fbm(t.P, 17, seed + 3)))
    weave = vnoise(t.P, 430, seed + 9) - 0.5
    cell = np.sin(t.x * 1650) * np.sin(t.y * 1650) + np.sin(t.z * 1650) * np.sin(t.y * 1650)
    c *= (1 + weave * 0.22 + cell * 0.035)[:, None]
    wr = fbm(t.P * np.array((1.0, 2.4, 1.0), np.float32), 34, seed + 21, 2)
    wr2 = fbm((t.P + np.array((0, 0.004, 0), np.float32)) * np.array((1.0, 2.4, 1.0), np.float32), 34, seed + 21, 2)
    c *= (1 + np.clip((wr - wr2) * 1.9, -0.2, 0.24))[:, None]

    if bind:
        tape = 1 - smooth(0.0065, 0.0085, t.d)
        c = mix(c, c * 0.82, tape * (t.area > 2.5e-4))
        c *= (1 - 0.3 * band(t.d - 0.0082, 0.0009))[:, None]

    if stitch:
        c = stitches(t, c, 0.0115, strength=0.62)

    return edge_light(t, c, edge, 0.0032, 0.62, seed + 2)


def webbing(t, base, seed, stitch=True, inset=0.0055):
    c = t.fill(base)
    c *= (0.9 + 0.2 * fbm(t.P, 16, seed))[:, None]
    diag = np.sin((t.y * 1.0 + (t.x + t.z) * 0.55) * 1500)
    rows = np.sin(t.y * 760 + (t.x - t.z) * 90)
    c *= (1 + 0.075 * diag + 0.06 * rows + (vnoise(t.P, 520, seed + 1) - 0.5) * 0.16)[:, None]

    if stitch:
        c = stitches(t, c, inset, strength=0.6, min_area=8e-5)

    return edge_light(t, c, mix(c, NYLON_EDGE, 0.85), 0.0026, 0.8, seed + 2)


def hardshell(t, base, edge, seed, gloss=0.2, wear=0.8, scratch=0.55):
    c = t.fill(base)
    c *= (0.9 + 0.2 * fbm(t.P, 14, seed))[:, None]
    c = mix(c, c * rgb(272, 264, 246), smooth(0.55, 0.8, fbm(t.P, 31, seed + 1)) * 0.2)
    c *= grain(t.P, 560, seed + 2, 0.075)[:, None]
    c = mix(c, mix(c, edge, 0.75), t.spec(7) * gloss * 1.6)
    c *= (1 - 0.2 * smooth(0.0, -0.8, t.N[:, 1]))[:, None]
    c = scratches(t, c, edge, seed + 5, scratch)
    chip = smooth(0.55, 0.68, fbm(t.P, 95, seed + 6, 2)) * gauss(t.d, 0.008)
    c = mix(c, edge * 1.05, chip * wear)

    return edge_light(t, c, edge, 0.0028, wear, seed + 3)


def metal(t, seed, base=METAL):
    c = t.fill(base)
    c *= (0.85 + 0.3 * fbm(t.P, 60, seed))[:, None]
    brushed = vnoise(t.P, (90, 900, 90), seed + 1) - 0.5
    c *= (1 + brushed * 0.18)[:, None]
    c = mix(c, METAL_EDGE, t.spec(5) * 0.45)

    return edge_light(t, c, METAL_EDGE, 0.0022, 0.95, seed + 2)


def rubber(t, base, seed):
    c = t.fill(base)
    c *= (0.88 + 0.24 * fbm(t.P, 40, seed))[:, None]
    c *= grain(t.P, 420, seed + 1, 0.09)[:, None]
    c = mix(c, rgb(78, 77, 74), t.spec(5) * 0.28)

    return edge_light(t, c, rgb(82, 80, 74), 0.0025, 0.55, seed + 2)


def velcro(t, mask, color, seed, tone):
    loop = color * tone * (1 + (vnoise(t.P, 650, seed) - 0.5) * 0.45 + (vnoise(t.P, 260, seed + 1) - 0.5) * 0.25)[:, None]

    return mix(color, loop, mask)


def rect(u, v, hu, hv, r=0.004):
    qu = np.abs(u) - hu + r
    qv = np.abs(v) - hv + r

    return np.hypot(np.maximum(qu, 0), np.maximum(qv, 0)) + np.minimum(np.maximum(qu, qv), 0) - r


def panel(c, d, along, mask, fill=None, thread=THREAD, raise_=0.2):
    inside = (1 - smooth(-0.0006, 0.0006, d)) * mask

    if fill is not None:
        c = mix(c, fill, inside)

    c = c * (1 - 0.42 * band(d, 0.0014, 0.0012) * mask)[:, None]
    c = c * (1 + raise_ * band(d + 0.0028, 0.0013, 0.0012) * mask)[:, None]

    return mix(c, thread, band(d + 0.0058, 0.0009) * dashes(along) * mask * 0.6)


def lettering(text, aspect):
    w, h = 768, int(768 / aspect)
    im = Image.new("L", (w, h), 0)
    pen = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, int(h * 0.86))
    gap = h * 0.12
    widths = [pen.textlength(ch, font=font) for ch in text]
    x = (w - sum(widths) - gap * (len(text) - 1)) / 2
    box = pen.textbbox((0, 0), text, font=font)
    y = (h - (box[3] - box[1])) / 2 - box[1]

    for ch, cw in zip(text, widths):
        pen.text((x, y), ch, 255, font=font)
        x += cw + gap

    return np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0


def sample(img, u, v):
    h, w = img.shape
    x = np.clip(u * w - 0.5, 0, w - 1.001)
    y = np.clip((1 - v) * h - 0.5, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = x - i, y - j
    inside = (u > 0) & (u < 1) & (v > 0) & (v < 1)

    return (img[j, i] * (1 - fx) * (1 - fy) + img[j, i + 1] * fx * (1 - fy) + img[j + 1, i] * (1 - fx) * fy + img[j + 1, i + 1] * fx * fy) * inside


def id_panel(t, c, face, u, v, hu, hv, back_color, ink, seed):
    d = rect(u, v, hu, hv)
    m = face.astype(np.float32)
    c = velcro(t, (1 - smooth(-0.0005, 0.0005, d - 0.0055)) * m, c, seed, 0.78)
    c = panel(c, d - 0.0055, u + v, m, None, THREAD, 0.1)
    inner = (1 - smooth(-0.0005, 0.0005, d)) * m
    cloth = t.fill(back_color) * (1 + (vnoise(t.P, 520, seed + 4) - 0.5) * 0.2 + (fbm(t.P, 40, seed + 5) - 0.5) * 0.24)[:, None]
    c = mix(c, cloth, inner)
    c = c * (1 + 0.28 * band(d + 0.0016, 0.0011) * m - 0.35 * band(d, 0.0009) * m)[:, None]
    text = lettering("SWAT", (hu * 1.62) / (hv * 1.3))
    tu = u / (hu * 1.62) + 0.5
    tv = v / (hv * 1.3) + 0.5
    shadow = sample(text, tu, tv + 0.035) * inner
    c = c * (1 - 0.35 * shadow)[:, None]
    glyph = sample(text, tu, tv) * inner
    ink_c = t.fill(ink) * (0.88 + 0.24 * vnoise(t.P, 380, seed + 6))[:, None]

    return mix(c, ink_c, glyph)


def molle(t, c, h, y0, y1, mask, seed, period=0.047, width=0.025):
    inside = mask * smooth(y0 - 0.001, y0 + 0.001, t.y) * (1 - smooth(y1 - 0.001, y1 + 0.001, t.y))
    ph = np.mod(t.y - y0, period)
    strip = smooth(0.0, 0.0012, ph) * (1 - smooth(width - 0.0012, width, ph))
    web = t.fill(MOLLE)
    web *= (1 + 0.09 * np.sin(t.y * 1900) + (vnoise(t.P, 480, seed) - 0.5) * 0.18 + (fbm(t.P, 24, seed + 1) - 0.5) * 0.2)[:, None]
    ph_h = np.mod(h / 0.038, 1.0) - 0.5
    web *= (1 + 0.17 * np.cos(ph_h * math.tau) * -1)[:, None]
    web = mix(web, NYLON_EDGE, gauss(ph - width + 0.0024, 0.0019) * 0.75)
    web *= (1 - 0.34 * gauss(ph - 0.0016, 0.0018))[:, None]
    web = mix(web, THREAD, band(ph - width + 0.0062, 0.0008) * dashes(h, 0.0065) * 0.45)
    tack = band((np.abs(ph_h) - 0.5) * 0.038, 0.0022)
    web *= (1 - 0.5 * tack * strip)[:, None]
    web = mix(web, THREAD, tack * band(np.mod(ph, 0.0052) - 0.0026, 0.0009) * 0.65)
    c = mix(c, c * 0.55, inside * gauss(ph - period + 0.0035, 0.0045))

    return mix(c, web, strip * inside)


def crease(s, th, r, s0, th0, spread, width, strength, tilt, wob):
    dth = np.angle(np.exp(1j * (th - th0))).astype(np.float32)
    d = s - s0 - tilt * dth * r + wob
    env = np.exp(-((dth / spread) ** 2))
    dark = gauss(d, width)
    light = gauss(d - width * 1.75, width * 1.35)

    return strength * env * (light * 0.9 - dark)


def seam_line(c, d, along, mask, double=True):
    c = c * (1 - 0.34 * band(d, 0.0016, 0.0014) * mask)[:, None]
    c = c * (1 + 0.16 * band(d - 0.0035, 0.0017, 0.0015) * mask)[:, None]
    st = band(d + 0.0045, 0.0009)

    if double:
        st = st + band(d - 0.0075, 0.0009)

    return mix(c, SEAM, np.clip(st, 0, 1) * dashes(along) * mask * 0.55)


CELL = 0.0035

COVERS = (
    (("legstrap",), LEGWEB, 1),
    (("kneestrap",), STRAP, 1),
    (("belt",), STRAP, 1),
    (("bootcollar", "shaft"), rgb(29, 28, 27), 1),
    (("cummer", "plate", "strapL", "strapR"), PLATE, 1),
    (("dump", "ifak", "pmag", "side"), POUCH, 1),
)


def cell_key(p):
    q = np.floor(p / CELL).astype(np.int64) + 2048

    return (q[:, 0] << 24) | (q[:, 1] << 12) | q[:, 2]


def voxels(points, reach):
    keys = []

    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            for dz in range(-reach, reach + 1):
                keys.append(np.unique(cell_key(points + np.array((dx, dy, dz), np.float32) * CELL)))

    return np.unique(np.concatenate(keys))


def surface_points(P, tris, spacing=0.0025):
    out = []

    for tri in tris:
        a, b, c = P[tri]
        n = int(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / spacing) + 2
        i, j = np.mgrid[0:n, 0:n]
        keep = i + j <= n - 1
        u, v = i[keep] / (n - 1), j[keep] / (n - 1)
        out.append(a + np.outer(u, b - a) + np.outer(v, c - a))

    return np.concatenate(out).astype(np.float32)


def uniform(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    side = np.where(x >= 0, 1.0, -1.0)
    P = t.P
    c = t.fill(UNIFORM)
    c = mix(c, UNIFORM_DEEP, smooth(0.38, 0.72, fbm(P, 7, 1)) * 0.8)
    c = mix(c, UNIFORM_FADE, smooth(0.52, 0.82, fbm(P, 10.5, 2)) * 0.55)
    c = mix(c, rgb(66, 76, 82), smooth(0.55, 0.8, fbm(P, 5, 3)) * 0.4)
    c *= (1 + (fbm(P, 46, 4) - 0.5) * 0.1 + (vnoise(P, 460, 5) - 0.5) * 0.11)[:, None]
    grid = np.zeros(t.n, np.float32)

    for axis in range(3):
        facing = 1 - np.abs(t.N[:, axis])
        line = band(np.mod(P[:, axis] + 0.0007 * np.sin(P[:, (axis + 1) % 3] * 90), 0.0115) - 0.00575, 0.0009, 0.0009)
        grid = np.maximum(grid, line * smooth(0.35, 0.75, facing))

    c *= (1 + 0.06 * grid)[:, None]
    wob = (fbm(P, 24, 6, 2) - 0.5) * 0.017
    shade = np.zeros(t.n, np.float32)
    arm = (ax > 0.2) & (y > 1.28)
    leg = y < 0.93
    torso = ~arm & ~leg
    zc = np.where(y > 0.532, 0.0, -0.035 * np.clip((0.532 - y) / 0.43, 0, 1))
    lx = (x - side * 0.089) * side
    th = np.arctan2(lx, z - zc).astype(np.float32)
    lr = np.maximum(np.hypot(lx, z - zc), 0.04)
    leg_folds = (
        (0.635, 0.15, 1.0, 0.0065, 0.27, 0.28),
        (0.668, -0.45, 0.75, 0.0075, 0.22, -0.4),
        (0.705, 0.7, 0.8, 0.009, 0.17, 0.55),
        (0.77, -0.75, 0.7, 0.0085, 0.19, -0.7),
        (0.848, -0.55, 0.65, 0.007, 0.3, -0.75),
        (0.882, -0.3, 0.6, 0.0065, 0.28, -0.55),
        (0.815, -0.95, 0.6, 0.0075, 0.24, -0.9),
        (0.432, 0.3, 0.9, 0.0065, 0.26, -0.35),
        (0.398, -0.5, 0.8, 0.008, 0.19, 0.45),
        (0.495, 3.14, 0.9, 0.0055, 0.33, 0.22),
        (0.525, -2.85, 0.8, 0.0048, 0.36, -0.3),
        (0.552, 2.9, 0.9, 0.0055, 0.3, 0.35),
        (0.585, 3.14, 0.7, 0.0065, 0.2, -0.45),
        (0.835, 3.14, 0.8, 0.0075, 0.26, 0.3),
        (0.74, 2.6, 0.9, 0.01, 0.15, -0.6),
        (0.288, 0.2, 1.7, 0.0058, 0.34, 0.24),
        (0.314, 2.4, 1.6, 0.0065, 0.32, -0.3),
        (0.34, -0.9, 1.5, 0.0075, 0.27, 0.38),
        (0.372, 1.6, 1.3, 0.009, 0.2, -0.42),
        (0.30, -2.4, 1.0, 0.006, 0.26, -0.2),
    )

    for k, (s0, th0, spread, width, strength, tilt) in enumerate(leg_folds):
        for sx, ds, dt in ((1.0, 0.0, 0.0), (-1.0, 0.007 * math.sin(k * 2.3), 0.18 * math.cos(k * 1.7))):
            m = leg & (side == sx)
            shade[m] += crease(y[m], th[m], lr[m], s0 + ds, th0 + dt, spread, width, strength, tilt, wob[m])

    dy = y - 1.441
    dz = z + 0.065
    ath = np.arctan2(dy, dz).astype(np.float32)
    ar = np.maximum(np.hypot(dy, dz), 0.03)
    arm_folds = (
        (0.425, 0.1, 1.2, 0.0055, 0.3, 0.35),
        (0.452, -0.4, 1.1, 0.0048, 0.38, -0.4),
        (0.478, 0.4, 1.2, 0.0052, 0.34, 0.3),
        (0.508, -0.2, 1.0, 0.0065, 0.24, -0.5),
        (0.45, 1.8, 0.8, 0.006, 0.2, 0.6),
        (0.215, -1.2, 1.0, 0.0065, 0.3, 0.9),
        (0.255, -0.5, 0.9, 0.0075, 0.24, 1.1),
        (0.24, 2.3, 0.8, 0.008, 0.2, -1.0),
        (0.405, -1.4, 0.8, 0.007, 0.2, -0.8),
        (0.34, 0.1, 0.9, 0.009, 0.16, 0.85),
        (0.585, 0.5, 1.1, 0.0085, 0.17, 0.9),
        (0.625, -1.0, 1.1, 0.007, 0.2, -0.6),
        (0.652, 1.0, 1.4, 0.0055, 0.28, 0.35),
        (0.673, -0.6, 1.5, 0.0045, 0.3, -0.3),
        (0.55, -2.2, 0.9, 0.007, 0.2, 0.7),
    )

    for k, (s0, th0, spread, width, strength, tilt) in enumerate(arm_folds):
        for sx, ds in ((1.0, 0.0), (-1.0, 0.006 * math.sin(k * 3.1))):
            m = arm & (side == sx)
            shade[m] += crease(-ax[m], ath[m], ar[m], -(s0 + ds), th0, spread, width, strength, -tilt, wob[m])

    tth = np.arctan2(x, z + 0.01).astype(np.float32)
    tr = np.maximum(np.hypot(x, z + 0.01), 0.07)
    torso_folds = (
        (1.012, 0.35, 1.0, 0.0055, 0.3, 0.12),
        (1.036, -0.7, 0.9, 0.0048, 0.34, -0.2),
        (1.064, 0.9, 0.8, 0.0065, 0.24, 0.25),
        (1.02, 3.0, 1.2, 0.0055, 0.3, -0.12),
        (1.052, -2.4, 0.9, 0.0065, 0.25, 0.2),
        (1.09, 1.6, 0.7, 0.008, 0.22, 0.4),
        (1.09, -1.6, 0.7, 0.008, 0.22, -0.4),
        (1.27, 1.5, 0.6, 0.008, 0.22, 0.65),
        (1.27, -1.5, 0.6, 0.008, 0.22, -0.65),
        (1.405, 0.55, 0.45, 0.006, 0.18, 0.7),
        (1.405, -0.55, 0.45, 0.006, 0.18, -0.7),
    )

    for s0, th0, spread, width, strength, tilt in torso_folds:
        shade[torso] += crease(y[torso], th[torso] * 0 + tth[torso], tr[torso], s0, th0, spread, width, strength, tilt, wob[torso])

    soft = fbm(P * np.array((1.0, 3.2, 1.0), np.float32), 15, 8, 2)
    soft_up = fbm((P + np.array((0, 0.008, 0), np.float32)) * np.array((1.0, 3.2, 1.0), np.float32), 15, 8, 2)
    armsoft = fbm(P * np.array((3.0, 1.0, 1.0), np.float32), 16, 9, 2)
    armsoft_up = fbm((P - np.outer(side * 0.008, (1, 0, 0)).astype(np.float32)) * np.array((3.0, 1.0, 1.0), np.float32), 16, 9, 2)
    shade += np.where(arm, armsoft - armsoft_up, soft - soft_up) * 0.62
    shade = np.clip(shade, -0.46, 0.38)
    c = np.where((shade < 0)[:, None], c * (1 + shade[:, None] * np.array((1.12, 1.07, 0.88), np.float32)), mix(c, UNIFORM_LIGHT, np.clip(shade * 1.35, 0, 1)))
    lm = (leg).astype(np.float32)
    outer = np.angle(np.exp(1j * (th - 1.62))).astype(np.float32) * lr
    inner = np.angle(np.exp(1j * (th + 1.62))).astype(np.float32) * lr
    c = seam_line(c, outer, y, lm * (y < 0.9))
    c = seam_line(c, inner, y, lm * (y < 0.82), False)
    knee = rect(th * 0.075, y - 0.535, 0.11, 0.122, 0.035)
    c = panel(c, knee, y + th * 0.075, lm, c * np.array((0.84, 0.85, 0.87), np.float32), SEAM, 0.2)
    c = panel(c, knee + 0.0105, y - th * 0.075, lm, None, SEAM, 0.05)
    c = seam_line(c, y - (0.645 + 0.018 * np.cos(th)), th * 0.08, lm * (np.abs(th) > 1.75))
    pocket = y - (0.952 - 0.082 * smooth(0.2, 1.35, th))
    c = seam_line(c, pocket, th * 0.09, lm * (th > 0.2) * (th < 1.4) * (y > 0.82))
    back = np.angle(np.exp(1j * (th - math.pi))).astype(np.float32) * 0.085
    flap = rect(back, y - 0.842, 0.045, 0.016, 0.008)
    pocket_back = rect(back, y - 0.812, 0.043, 0.042, 0.012)
    bm = lm * (np.abs(back) < 0.07)
    c = panel(c, pocket_back, y + back, bm, None, SEAM, 0.14)
    c = panel(c, flap, y - back, bm, c * 1.06, SEAM, 0.2)
    c = c * (1 - 0.35 * gauss(y - 0.822, 0.004) * (np.abs(back) < 0.043) * bm)[:, None]
    c = seam_line(c, x, y, ((y > 0.8) & (y < 0.945) & (z > 0.0)).astype(np.float32))
    c = seam_line(c, x - 0.017, y, ((y > 0.835) & (y < 0.94) & (z > 0.0)).astype(np.float32), False)
    c = seam_line(c, x, y, ((y > 0.78) & (y < 0.945) & (z < 0.0)).astype(np.float32), False)
    c = seam_line(c, y - 0.932, tth * 0.14, ((y > 0.9) & (y < 0.96) & ~arm).astype(np.float32))
    am = arm.astype(np.float32)
    under = np.angle(np.exp(1j * (ath + 1.75))).astype(np.float32) * ar
    c = seam_line(c, under, ax, am)
    c = seam_line(c, ax - (0.215 + 0.03 * np.sin(ath)), ath * 0.06, ((ax > 0.17) & (y > 1.3)).astype(np.float32))
    elbow_u = np.angle(np.exp(1j * (ath - math.pi))).astype(np.float32) * 0.055
    patch = rect(ax - 0.468, elbow_u, 0.098, 0.07, 0.03)
    c = panel(c, patch, ax + elbow_u, am, c * np.array((0.82, 0.83, 0.86), np.float32), SEAM, 0.2)
    top = np.angle(np.exp(1j * (ath - 1.15))).astype(np.float32) * 0.058
    sleeve = rect(ax - 0.338, top, 0.06, 0.05, 0.01)
    c = panel(c, sleeve, ax + top, am, c * 1.05, SEAM, 0.24)
    loop = rect(ax - 0.347, top, 0.035, 0.034, 0.005)
    c = velcro(t, (1 - smooth(-0.0006, 0.0006, loop)) * am, c, 31, rgb(200, 205, 212))
    c = panel(c, loop, ax - top, am, None, SEAM, 0.16)
    badge = rect(ax - 0.347, top, 0.025, 0.025, 0.005)
    inside = (1 - smooth(-0.0006, 0.0006, badge)) * am
    c = mix(c, t.fill(rgb(46, 49, 56)) * grain(P, 500, 33, 0.14)[:, None], inside)

    for off, col in ((-0.011, rgb(138, 140, 136)), (0.003, rgb(100, 104, 108))):
        c = mix(c, col, inside * band(ax - 0.347 - off - 0.45 * np.abs(top), 0.0033))

    c = c * (1 + 0.3 * band(badge + 0.0018, 0.0012) * am)[:, None]
    c = c * (1 - 0.45 * gauss(ax - 0.2745, 0.0024) * (np.abs(top) < 0.05) * am)[:, None]
    cuff = smooth(0.688, 0.692, ax) * am
    c = mix(c, c * 0.8, cuff)
    c = seam_line(c, ax - 0.69, ath * 0.04, am)
    tab = rect(ax - 0.71, np.angle(np.exp(1j * (ath - 1.5))).astype(np.float32) * 0.04, 0.014, 0.026, 0.004)
    c = panel(c, tab, ath * 0.04, am, t.fill(rgb(48, 52, 62)) * grain(P, 600, 35, 0.18)[:, None], SEAM, 0.26)
    tm = torso.astype(np.float32)
    side_t = (np.abs(tth) - 1.57) * tr
    c = seam_line(c, side_t, y, tm * (y < 1.36))
    ragl = (y - (1.50 - 0.95 * np.clip(ax - 0.05, 0, 1))) * 0.72
    c = seam_line(c, ragl, ax, ((ax > 0.055) & (ax < 0.2) & (y > 1.32)).astype(np.float32))
    collar = smooth(1.462, 1.466, y) * (ax < 0.12)
    c = mix(c, c * (0.86 + 0.12 * np.sin(x * 900))[:, None], collar)
    c = seam_line(c, y - 1.462, tth * 0.09, ((ax < 0.12) & (y > 1.43)).astype(np.float32))
    c = mix(c, UNIFORM_LIGHT, gauss(y - 1.495, 0.004) * (ax < 0.1) * 0.5)
    zipper = ((y > 1.33) & (y < 1.5) & (z > 0.0)).astype(np.float32)
    c = c * (1 - 0.35 * band(x, 0.0075) * zipper)[:, None]
    c = mix(c, rgb(120, 122, 122), band(x, 0.0024) * dashes(y, 0.006, 0.5) * zipper * 0.8)
    c = mix(c, UNIFORM_LIGHT, band(np.abs(x) - 0.01, 0.0009) * dashes(y) * zipper * 0.6)
    up = smooth(0.15, 0.95, t.N[:, 1])
    c = mix(c, UNIFORM_FADE, up * (0.18 + 0.3 * fbm(P, 22, 12)))
    rub = gauss(y - 0.64, 0.03) * smooth(0.5, 0.9, t.N[:, 2]) + gauss(ax - 0.5, 0.035) * am
    c = mix(c, UNIFORM_FADE, np.clip(rub, 0, 1) * smooth(0.42, 0.72, fbm(P, 52, 13)) * 0.4)
    dust = smooth(0.52, 0.24, y) * smooth(0.36, 0.72, fbm(P, 19, 14)) * 0.42
    dust += gauss(y - 0.45, 0.05) * smooth(0.3, 0.9, t.N[:, 2]) * smooth(0.5, 0.75, fbm(P, 33, 15)) * 0.32
    c = mix(c, DUST, np.clip(dust, 0, 0.5) * (0.7 + 0.6 * vnoise(P, 210, 16)))
    ankle = smooth(0.272, 0.25, y)[:, None]
    boot = rgb(29, 28, 27) * (0.85 + 0.3 * fbm(P, 60, 17))[:, None] * (1 + 0.18 * np.sin(y * 700))[:, None]
    c = c + (boot - c) * ankle
    t.ao = np.maximum(t.ao, ankle[:, 0] * 0.7)

    for words, color, reach in COVERS:
        key = voxels(t.cover[words], reach)
        hit = np.isin(cell_key(P), key)
        cloth = color * (0.86 + 0.28 * fbm(P, 45, 18))[:, None] * (1 + (vnoise(P, 430, 19) - 0.5) * 0.18)[:, None]
        c = np.where(hit[:, None], cloth, c)
        t.ao = np.where(hit, np.maximum(t.ao, 0.72), t.ao)
        t.contact = np.where(hit, np.maximum(t.contact, 0.75), t.contact)

        if words == ("legstrap",):
            c = strap_buckles(t, c, hit)

    return c


def gear_front(t, axis=2, sign=1, thresh=0.62):
    return (t.FN[:, axis] * sign > thresh).astype(np.float32)


def plate(t, front, seed):
    c = cordura(t, PLATE, seed)
    face = gear_front(t, 2, 1 if front else -1, 0.5)
    u = t.x if front else -t.x

    if front:
        c = molle(t, c, u, 1.058, 1.245, face, seed + 4)
        top = rect(u, t.y - 1.325, 0.088, 0.048, 0.016)
        c = panel(c, top, u + t.y, face, c * 1.1)
        c = velcro(t, (1 - smooth(-0.0006, 0.0006, rect(u, t.y - 1.325, 0.068, 0.03, 0.006))) * face, c, seed + 6, 0.8)
        c = panel(c, rect(u, t.y - 1.325, 0.068, 0.03, 0.006), u - t.y, face, None, THREAD, 0.12)
    else:
        edge_u = (np.abs(u) > 0.108).astype(np.float32)
        c = molle(t, c, u, 1.08, 1.4, face * edge_u, seed + 4)
        c = panel(c, rect(u, t.y - 1.245, 0.138, 0.17, 0.03), u + t.y, face, None, THREAD, 0.18)

    return c


def hydro(t):
    c = cordura(t, rgb(39, 40, 37), 71)
    face = gear_front(t, 2, -1, 0.6)
    u = -t.x
    c = molle(t, c, u, 1.108, 1.255, face * (np.abs(u) < 0.098), 73)
    c = panel(c, rect(u, t.y - 1.178, 0.108, 0.09, 0.016), u + t.y, face, None, THREAD, 0.2)

    return id_panel(t, c, face > 0.5, u, t.y - 1.3, 0.074, 0.024, rgb(62, 64, 62), rgb(172, 170, 156), 75)


def cummer(t, seed):
    c = cordura(t, rgb(38, 39, 36), seed)
    h = np.arctan2(t.x, t.z) * 0.18
    radial = np.stack((t.x, np.zeros(t.n, np.float32), t.z), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-5)[:, None]
    face = ((t.FN * radial).sum(1) > 0.35).astype(np.float32)

    return molle(t, c, h, 1.073, 1.245, face, seed + 2)


def admin(t):
    c = cordura(t, POUCH, 81)
    face = gear_front(t, 2, 1, 0.62)

    return id_panel(t, c, face > 0.5, t.x, t.y - 1.2315, 0.046, 0.0148, rgb(112, 110, 99), rgb(32, 33, 31), 83)


def stable(name):
    return sum((i + 1) * ord(ch) for i, ch in enumerate(name)) % 997


def front_axes(t):
    n = (t.FN * t.area[:, None]).sum(0)
    c = np.array((t.mid[0], 0.0, t.mid[2]), np.float32)

    if t.name.startswith(("leg", "platform", "holster", "grip")):
        c = np.array((np.sign(t.mid[0]), 0.0, 0.0), np.float32)
    elif t.name.startswith("side"):
        c = np.array((np.sign(t.mid[0]), 0.0, 0.0), np.float32)
    else:
        c = np.array((0.0, 0.0, np.sign(t.mid[2] + 1e-6)), np.float32)

    f = c / max(np.linalg.norm(c), 1e-5)
    r = np.cross((0.0, 1.0, 0.0), f).astype(np.float32)
    rel = t.P - t.mid

    return rel @ r, rel[:, 1], (t.FN @ f > 0.6).astype(np.float32), float(np.ptp(rel @ r)) / 2, float(np.ptp(rel[:, 1])) / 2


def pouch(t):
    seed = stable(t.name)
    tone = 0.94 + 0.13 * (seed % 7) / 6
    c = cordura(t, POUCH * tone, seed)
    u, v, face, hu, hv = front_axes(t)
    d = rect(u, v + 0.006, hu * 0.66, hv * 0.6, 0.008)
    c = panel(c, d, u + v, face, c * 1.08, THREAD, 0.2)
    c = c * (1 - 0.3 * gauss(np.abs(u) - hu * 0.4, 0.0035) * face * (v < hv * 0.4))[:, None]
    c = mix(c, NYLON_EDGE, gauss(np.abs(u) - hu * 0.4 + 0.005, 0.003) * face * (v < hv * 0.4) * 0.35)
    c *= (0.84 + 0.24 * smooth(-hv, hv, v))[:, None]

    return c


def flap(t):
    seed = stable(t.name)
    c = cordura(t, FLAP * (0.95 + 0.1 * (seed % 5) / 4), seed)
    u, v, face, hu, hv = front_axes(t)
    c = c * (0.86 + 0.28 * smooth(-hv, hv, v))[:, None]
    c = mix(c, NYLON_EDGE, gauss(v + hv - 0.003, 0.0028) * face * 0.7)
    tab = rect(u, v + hv * 0.35, 0.0095, hv * 0.62, 0.004)
    web = t.fill(STRAP * 1.18) * (1 + 0.14 * np.sin(t.y * 1700))[:, None]
    color = RED if t.name.startswith("ifak") else None

    if color is not None:
        web = t.fill(color) * (1 + 0.13 * np.sin(t.y * 1700) + (vnoise(t.P, 400, 3) - 0.5) * 0.2)[:, None]

    c = panel(c, tab, u * 3 + v, face, web, THREAD, 0.3)
    r = np.hypot(u, v + hv * 0.52)
    snap = (1 - smooth(0.0056, 0.0066, r)) * face
    cap = t.fill(rgb(64, 64, 60)) * (1 + 1.1 * gauss(np.hypot(u + 0.0017, v + hv * 0.52 - 0.0019), 0.0028))[:, None]
    c = c * (1 - 0.45 * gauss(r - 0.0075, 0.0018) * face)[:, None]

    return mix(c, cap, snap)


def magazine(t):
    c = hardshell(t, rgb(40, 41, 40), POLY_EDGE, 91, 0.2, 0.75, 0.25)
    ribs = np.sin(t.y * math.tau / 0.012)
    c *= (1 + 0.16 * ribs - 0.12 * smooth(0.6, 1.0, -ribs))[:, None]

    return c


def mag_tab(t):
    if t.name.startswith("pmag"):
        c = t.fill(RED) * (1 + 0.15 * np.sin(t.y * 1700) + (vnoise(t.P, 380, 93) - 0.5) * 0.25)[:, None]

        return edge_light(t, c, rgb(190, 92, 74), 0.0025, 0.7)

    return webbing(t, STRAP * 1.2, 95)


def bungee(t):
    c = rubber(t, rgb(32, 32, 31), 97)

    return c * (1 + 0.24 * np.sin((t.x + t.y * 0.8) * 1400))[:, None]


def belt(t):
    c = webbing(t, STRAP, 101, False)
    face = (np.abs(t.FN[:, 1]) < 0.6).astype(np.float32)
    h = np.arctan2(t.x, t.z) * 0.17

    for off in (-0.019, 0.019):
        v = t.y - 0.972 - off
        c = c * (1 - 0.28 * band(v, 0.002) * face)[:, None]
        c = mix(c, THREAD, band(v, 0.0009) * dashes(h) * face * 0.7)

    inner = gauss(t.y - 0.972, 0.011) * face
    c = mix(c, MOLLE * 1.08, inner * 0.8)
    loops = band((np.mod(h / 0.052, 1.0) - 0.5) * 0.052, 0.0055)
    c = c * (1 + 0.2 * loops * face - 0.4 * band((np.mod(h / 0.052, 1.0) - 0.5) * 0.052 - 0.0068, 0.0014) * face)[:, None]

    return mix(c, NYLON_EDGE, gauss(t.y - 0.9945, 0.0028) * 0.6)


def buckle(t):
    c = hardshell(t, BUCKLE * 0.92, rgb(184, 176, 156), 103, 0.35, 0.8, 0.45)
    face = gear_front(t, 2, 1, 0.55)
    u = t.x + 0.004
    v = t.y - 0.97
    slots = np.maximum(band(u, 0.0017) * (np.abs(v) < 0.015), band(np.abs(u) - 0.019, 0.0055) * band(v, 0.0034))
    c = mix(c, c * 0.4, slots * face)
    c = mix(c, rgb(176, 172, 160), band(v - 0.0125, 0.0014) * (np.abs(u) < 0.03) * face * 0.55)

    return c


def shoulder_strap(t):
    c = cordura(t, PLATE * 1.12, 111)
    u = t.x - np.sign(t.mid[0]) * np.abs(t.mid[0])
    web = np.abs(u) < 0.0135
    stripe = t.fill(MOLLE) * (1 + 0.14 * np.sin((t.y + t.z) * 1600) + (vnoise(t.P, 400, 112) - 0.5) * 0.16)[:, None]
    c = mix(c, stripe, web.astype(np.float32))
    c = c * (1 - 0.4 * band(np.abs(u) - 0.0145, 0.0016))[:, None]
    c = mix(c, THREAD, band(np.abs(u) - 0.0105, 0.0009) * dashes(t.y + t.z) * 0.65)
    s = t.y * 1.0 + t.z * 0.6
    c = c * (1 - 0.45 * band(np.mod(s / 0.045, 1.0) * 0.045 - 0.022, 0.0022) * web)[:, None]

    return c


def strap_buckles(t, c, mask):
    out_x = np.abs(t.x) - 0.089
    u = out_x - 0.022

    for side, height in t.cover["buckles"]:
        v = t.y - height
        m = (mask & (t.x * side > 0) & (t.z > 0.02) & (np.abs(v) < 0.03)).astype(np.float32)

        if not m.any():
            continue

        frame = rect(u, v, 0.021, 0.0145, 0.005)
        plastic = t.fill(BUCKLE * 0.9) * (0.9 + 0.2 * fbm(t.P, 70, 121))[:, None]
        plastic = mix(plastic, rgb(156, 152, 140), gauss(v - 0.0095, 0.0035) * 0.7)
        plastic *= (1 - 0.32 * gauss(v + 0.011, 0.004))[:, None]
        plastic = mix(plastic, plastic * 0.4, band(u, 0.0024) * (np.abs(v) < 0.0085))
        c = c * (1 - 0.45 * gauss(frame - 0.003, 0.003) * m)[:, None]
        c = mix(c, plastic, (1 - smooth(-0.0008, 0.0008, frame)) * m)

    return c


def leg_strap(t):
    c = t.fill(LEGWEB)
    c *= (0.9 + 0.2 * fbm(t.P, 16, 117))[:, None]
    c *= (1 + 0.07 * np.sin((t.y + (t.x + t.z) * 0.55) * 1500) + (vnoise(t.P, 520, 118) - 0.5) * 0.15)[:, None]
    c = edge_light(t, c, NYLON_EDGE, 0.0022, 0.45, 119)
    c = strap_buckles(t, c, t.FN[:, 2] > 0.2)
    inner = smooth(0.045, 0.022, np.abs(t.x)) * (t.z > -0.02)

    return mix(c, UNIFORM_DEEP * 0.8, inner)


def platform(t):
    c = cordura(t, POUCH * 0.92, stable(t.name))
    side = np.sign(t.mid[0])
    face = (t.FN[:, 0] * side > 0.5).astype(np.float32)

    return molle(t, c, t.z, t.lo[1] + 0.012, t.hi[1] - 0.012, face, 131, 0.044, 0.023)


def knee_cap(t):
    c = hardshell(t, KNEE, KNEE_EDGE, stable(t.name), 0.26, 0.72, 0.4)
    u = t.x - t.mid[0]
    v = t.y - t.mid[1]
    hu = (t.hi[0] - t.lo[0]) / 2
    hv = (t.hi[1] - t.lo[1]) / 2
    face = gear_front(t, 2, 1, 0.15)
    d = rect(u, v + 0.002, hu * 0.64, hv * 0.62, 0.022)
    c = c * (1 - 0.34 * band(d, 0.0017) * face)[:, None]
    c = mix(c, KNEE_EDGE, band(d + 0.0032, 0.0014) * face * 0.5)
    c = c * np.where(d < 0, 1.07, 0.93)[:, None] ** face[:, None]

    for k in (-0.5, 0.5):
        g = band(v - k * 0.019, 0.0021) * (np.abs(u) < hu * 0.34) * face
        c = c * (1 - 0.3 * g)[:, None]
        c = mix(c, KNEE_EDGE, band(v - k * 0.019 + 0.0036, 0.0013) * (np.abs(u) < hu * 0.34) * face * 0.38)

    for su in (-1, 1):
        for sv in (-1, 1):
            r = np.hypot(u - su * hu * 0.74, v - sv * hv * 0.58)
            c = c * (1 - 0.5 * gauss(r - 0.0062, 0.002) * face)[:, None]
            head = t.fill(rgb(58, 56, 50)) * (1 + 1.5 * gauss(np.hypot(u - su * hu * 0.74 + 0.0018, v - sv * hv * 0.58 - 0.0018), 0.0025))[:, None]
            c = mix(c, head, (1 - smooth(0.0042, 0.0054, r)) * face)

    low = smooth(0.012, -0.04, v) * face
    c = scratches(t, c, rgb(148, 148, 144), 141, 0.6, low)
    grime = smooth(0.46, 0.72, fbm(t.P, 38, 143)) * (0.25 + 0.5 * low)

    return mix(c, rgb(82, 76, 66), grime * 0.5)


def knee_soft(t):
    c = cordura(t, rgb(34, 34, 33), stable(t.name))

    return mix(c, DUST * 0.6, smooth(0.5, 0.75, fbm(t.P, 29, 145)) * 0.28)


def elbow(t):
    c = hardshell(t, HARD, HARD_EDGE, stable(t.name), 0.22, 0.85, 0.6)
    d = rect(np.abs(t.x) - np.abs(t.mid[0]), t.y - t.mid[1], 0.03, 0.045, 0.015)
    c = c * (1 - 0.35 * band(d, 0.0017))[:, None]

    return mix(c, HARD_EDGE, band(d + 0.0032, 0.0013) * 0.4)


def shoulder_pad(t):
    c = cordura(t, rgb(37, 39, 40), stable(t.name))
    u = np.abs(t.x) - np.abs(t.mid[0])
    v = t.z - t.mid[2]
    d = rect(u, v, 0.037, 0.062, 0.022)
    c = panel(c, d, u + v, np.ones(t.n, np.float32), c * 1.12, THREAD, 0.22)
    ribs = band(np.mod(v / 0.024, 1.0) * 0.024 - 0.012, 0.0018) * (d < -0.008)

    return c * (1 - 0.35 * ribs)[:, None]


def knit(t):
    c = t.fill(KNIT)
    c *= (0.86 + 0.28 * fbm(t.P, 16, 151))[:, None]
    ribs = np.sin(t.y * math.tau / 0.0068 + 2.0 * (fbm(t.P, 22, 152) - 0.5) * 3)
    c *= (1 + 0.14 * ribs + (vnoise(t.P, 480, 153) - 0.5) * 0.26)[:, None]
    shade = np.zeros(t.n, np.float32)

    for s0, tilt, k in ((1.605, 0.35, 0), (1.588, -0.25, 1), (1.63, 0.15, 2)):
        d = t.y - s0 - tilt * np.abs(t.x) + (fbm(t.P, 30, 154 + k) - 0.5) * 0.012
        shade += 0.28 * (gauss(d - 0.006, 0.006) - gauss(d, 0.0045))

    c *= (1 + shade)[:, None]

    return mix(c, rgb(66, 66, 68), t.spec(3) * 0.2)


def helmet(t):
    x, y, z = t.x, t.y, t.z
    c = t.fill(HELMET)
    c *= (0.9 + 0.2 * fbm(t.P, 13, 161))[:, None]
    c = mix(c, rgb(52, 50, 43), smooth(0.52, 0.78, fbm(t.P, 24, 162)) * 0.45)
    c *= (1 + (vnoise(t.P, 520, 163) - 0.5) * 0.17 + (vnoise(t.P, 230, 164) - 0.5) * 0.08)[:, None]
    c = mix(c, HELMET_LIGHT, t.spec(5) * 0.6)
    c = mix(c, HELMET_LIGHT, t.spec(28) * 0.3)
    c *= (1 - 0.22 * smooth(1.76, 1.68, y))[:, None]
    lat = np.abs(x)
    ridge = lat - 0.052 - 0.018 * smooth(-0.1, 0.08, z)
    crown = ((y > 1.755) & (z < 0.075) & (z > -0.11)).astype(np.float32)
    c = c * (1 - 0.3 * band(ridge, 0.0019) * crown)[:, None]
    c = mix(c, HELMET_LIGHT, band(ridge + 0.0036, 0.0014) * crown * 0.5)
    top = ((t.FN[:, 1] > 0.55) & (z < 0.01)).astype(np.float32)
    d = rect(x, z + 0.056, 0.032, 0.036, 0.01)
    c = velcro(t, (1 - smooth(-0.0006, 0.0006, d)) * top, c, 165, 0.82)
    c = panel(c, d, x + z, top, None, THREAD * 0.9, 0.14)
    sm = ((np.abs(t.FN[:, 0]) > 0.6) & (y > 1.715)).astype(np.float32)
    d = rect(z + 0.07, y - 1.742, 0.03, 0.019, 0.006)
    c = velcro(t, (1 - smooth(-0.0006, 0.0006, d)) * sm, c, 167, 0.82)
    c = panel(c, d, z + y, sm, None, THREAD * 0.9, 0.14)
    rim = 1 - smooth(0.0085, 0.0105, t.d)
    low = (y < 1.742).astype(np.float32) + ((z > 0.06) & (y < 1.76))
    rim = rim * np.clip(low, 0, 1)
    trim = t.fill(rgb(27, 28, 28)) * grain(t.P, 380, 169, 0.14)[:, None]
    c = mix(c, trim, rim)
    c = mix(c, rgb(110, 112, 108), band(t.d - 0.011, 0.0012) * np.clip(low, 0, 1) * 0.5)
    c = mix(c, rgb(92, 94, 92), gauss(t.d - 0.0035, 0.0018) * rim * 0.55)

    for bx, by, bz in ((0.062, 1.782, 0.072), (0.105, 1.728, 0.045), (0.088, 1.742, -0.1)):
        r = np.linalg.norm(np.stack((lat - bx, y - by, z - bz), 1), axis=1)
        c = c * (1 - 0.5 * gauss(r - 0.0095, 0.0028))[:, None]
        head = t.fill(rgb(80, 80, 76)) * (0.7 + 0.8 * t.spec(3))[:, None]
        c = mix(c, head, 1 - smooth(0.0062, 0.0078, r))

    c = scratches(t, c, rgb(128, 130, 124), 171, 0.45)

    return edge_light(t, c, rgb(104, 108, 108), 0.0026, 0.55, 173)


def visor(t):
    x, y, z = t.x, t.y, t.z
    f = np.clip((y - 1.62) / 0.115, 0, 1)
    c = mix(t.fill(rgb(34, 45, 53)), rgb(86, 110, 124), smooth(0.05, 0.62, f))
    c = mix(c, rgb(132, 158, 170), gauss(f - 0.6, 0.14) * (0.55 + 0.45 * smooth(-0.1, 0.1, x)))
    c = mix(c, rgb(30, 42, 52), smooth(0.76, 0.94, f))
    horizon = f - 0.34 - 0.03 * np.sin(x * 46) - (fbm(t.P, 28, 181) - 0.5) * 0.12
    c = mix(c, rgb(24, 34, 40), smooth(0.02, -0.025, horizon) * smooth(0.04, 0.2, f) * 0.7)
    c = mix(c, rgb(126, 150, 156), gauss(horizon - 0.012, 0.016) * 0.65)
    skew = x * 0.95 + (y - 1.68) * 1.0

    for pos, w, a in ((-0.062, 0.012, 0.3), (-0.034, 0.0034, 0.3), (0.088, 0.006, 0.14)):
        c = mix(c, rgb(190, 210, 216), (1 - smooth(w * 0.5, w, np.abs(skew - pos))) * a * smooth(0.12, 0.4, f))

    c = mix(c, rgb(96, 120, 134), smooth(0.075, 0.125, np.abs(x)) * 0.35 * smooth(0.2, 0.6, f))
    c *= (1 + (fbm(t.P, 60, 183) - 0.5) * 0.08)[:, None]
    c = mix(c, c * 0.4, gauss(t.d, 0.0075) * 0.85)

    return mix(c, rgb(178, 204, 212), gauss(t.d - 0.0078, 0.0018) * smooth(0.45, 0.75, f) * 0.6)


def ear_cup(t):
    c = hardshell(t, CUP, KNEE_EDGE * 0.92, stable(t.name), 0.26, 0.6, 0.35)
    r = np.hypot(t.y - t.mid[1], (t.z - t.mid[2]) * 1.08)
    side = (np.abs(t.FN[:, 0]) > 0.55).astype(np.float32)
    c = c * (1 - 0.38 * band(r - 0.029, 0.0022) * side)[:, None]
    c = mix(c, KNEE_EDGE, band(r - 0.025, 0.0015) * side * 0.35)

    return c * (1 - 0.18 * (r < 0.027) * side)[:, None]


def cup_ring(t):
    c = rubber(t, rgb(30, 30, 29), stable(t.name))
    r = np.hypot(t.y - t.mid[1], t.z - t.mid[2])

    return c * (1 + 0.22 * np.sin(r * math.tau / 0.008))[:, None]


def glove(t):
    c = t.fill(GLOVE)
    c *= (0.86 + 0.28 * fbm(t.P, 26, 191))[:, None]
    knitted = np.sin(t.x * 1500) * np.sin(t.z * 1500)
    c *= (1 + 0.07 * knitted + (vnoise(t.P, 430, 192) - 0.5) * 0.22)[:, None]
    palm = smooth(-0.2, -0.65, t.N[:, 1])
    suede = t.fill(SUEDE) * (0.82 + 0.36 * fbm(t.P, 55, 193))[:, None] * grain(t.P, 500, 194, 0.15)[:, None]
    c = mix(c, suede, palm)
    c = c * (1 - 0.35 * band(t.N[:, 1] + 0.1, 0.07))[:, None]
    c = mix(c, THREAD, band(t.N[:, 1] - 0.06, 0.045) * dashes(t.x + t.z, 0.007) * 0.55)
    ax = np.abs(t.x)

    if t.name.startswith(("finger", "thumb")):
        s = (ax - np.abs(t.lo[0] if t.lo[0] > 0 else t.hi[0])) / max(t.hi[0] - t.lo[0], 1e-4)

        for at in (0.34, 0.66):
            c = c * (1 - 0.36 * gauss(s - at, 0.032))[:, None]
            c = mix(c, rgb(86, 85, 82), gauss(s - at - 0.065, 0.032) * (1 - palm) * 0.5)

        c = mix(c, suede, smooth(0.8, 0.88, s) * (1 - palm) * 0.85)
        c = c * (1 - 0.35 * gauss(s - 0.81, 0.016))[:, None]
    else:
        wrist = 1 - smooth(0.742, 0.748, ax)
        strap = t.fill(STRAP * 1.12) * (1 + 0.13 * np.sin((t.x + t.y) * 1500) + (vnoise(t.P, 420, 195) - 0.5) * 0.18)[:, None]
        c = mix(c, strap, wrist)
        c = seam_line(c, ax - 0.746, t.z, np.ones(t.n, np.float32), False)
        c = c * (1 - 0.3 * band(ax - 0.727, 0.0016))[:, None]
        panel_d = rect(ax - 0.797, t.z + 0.07, 0.034, 0.031, 0.012)
        c = panel(c, panel_d, ax + t.z, (t.N[:, 1] > 0.45).astype(np.float32), c * 1.18, THREAD, 0.22)

    c = mix(c, rgb(92, 91, 88), t.spec(4) * 0.2 * (1 - palm))

    return edge_light(t, c, rgb(92, 88, 78), 0.0024, 0.45, 196)


def knuckle(t):
    c = hardshell(t, rgb(55, 55, 52), HARD_EDGE, stable(t.name), 0.35, 0.85, 0.4)

    for k in (0.048, 0.071, 0.093):
        g = band(np.abs(t.z) - k, 0.0022)
        c = c * (1 - 0.45 * g)[:, None]

    return c


def glove_tab(t):
    c = t.fill(rgb(118, 111, 95)) * (0.82 + 0.36 * vnoise(t.P, 520, 197))[:, None]
    d = rect(np.abs(t.x) - np.abs(t.mid[0]), t.z - t.mid[2], 0.0095, 0.0135, 0.003)
    c = c * (1 - 0.3 * band(d, 0.0013))[:, None]

    return edge_light(t, c, rgb(160, 152, 132), 0.0024, 0.7, 198)


def boot_leather(t):
    c = t.fill(LEATHER)
    c = mix(c, rgb(37, 33, 30), smooth(0.45, 0.75, fbm(t.P, 17, 201)) * 0.6)
    c = mix(c, rgb(24, 23, 24), smooth(0.5, 0.8, fbm(t.P, 11, 202)) * 0.65)
    pebble = vnoise(t.P, 290, 203)
    pebble_up = vnoise(t.P + np.array((0, 0.0016, 0), np.float32), 290, 203)
    c *= (1 + (pebble - pebble_up) * 0.42 + (pebble - 0.5) * 0.1)[:, None]
    c = mix(c, LEATHER_LIGHT, t.spec(5) * 0.4)
    side = np.sign(t.mid[0])
    u = t.x - side * 0.089
    y, z = t.y, t.z
    w = (fbm(t.P, 36, 204) - 0.5) * 0.012
    crease_v = np.zeros(t.n, np.float32)

    if t.name.startswith("boot"):
        for k, (s0, a) in enumerate(((0.062, 0.34), (0.078, 0.42), (0.093, 0.28))):
            d = z - s0 - 0.28 * u * (1 if k % 2 else -1) + w
            env = smooth(0.045, 0.072, y)
            crease_v += a * env * (gauss(d - 0.0058, 0.0045) - gauss(d, 0.0032))

        c = np.where((crease_v < 0)[:, None], c * (1 + crease_v[:, None]), mix(c, LEATHER_LIGHT, np.clip(crease_v * 1.7, 0, 1)))
        toe_line = z - (0.128 - 5.0 * u * u)
        c = panel(c, -toe_line, u * 3 + y, (z > 0.08).astype(np.float32), None, LACE * 1.35, 0.3)
        c = mix(c, LEATHER_LIGHT, smooth(0.125, 0.18, z) * smooth(0.4, 0.75, fbm(t.P, 70, 205)) * 0.62)
        heel = rect(z + 0.07, y - 0.075, 0.05, 0.055, 0.03)
        c = panel(c, heel, z + y, (z < 0.0).astype(np.float32), c * 0.88, LACE * 1.3, 0.28)
        c = seam_line(c, y - (0.062 + 0.35 * np.clip(0.07 - z, 0, 0.2)), z, ((z < 0.09) & (z > -0.04) & (np.abs(u) > 0.024)).astype(np.float32), False)
        lace_zone = (t.N[:, 1] > 0.3) & (z > 0.012) & (z < 0.108) & (y > 0.065)
        run = z
        span = (0.014, 0.104)
    else:
        for k, (s0, a) in enumerate(((0.128, 0.36), (0.148, 0.26))):
            d = y - s0 - 0.35 * u * (1 if k % 2 else -1) + w
            env = smooth(0.02, -0.02, z) + smooth(0.01, 0.035, np.abs(u))
            crease_v += a * np.clip(env, 0, 1) * (gauss(d - 0.0058, 0.0045) - gauss(d, 0.0032))

        c = np.where((crease_v < 0)[:, None], c * (1 + crease_v[:, None]), mix(c, LEATHER_LIGHT, np.clip(crease_v * 1.7, 0, 1)))
        back = (z < 0.0).astype(np.float32)
        c = seam_line(c, u, y, back * (y < 0.215), False)
        c = panel(c, rect(u, y - 0.222, 0.055, 0.02, 0.012), u + y, back, c * 1.12, LACE * 1.3, 0.24)
        lace_zone = (z > 0.035) & (y > 0.085)
        run = y
        span = (0.09, 0.243)

    zone = lace_zone.astype(np.float32) * (np.abs(u) < 0.04)
    tongue = (1 - smooth(0.019, 0.021, np.abs(u))) * zone
    c = mix(c, c * 0.62, tongue)
    c = c * (1 - 0.45 * band(np.abs(u) - 0.021, 0.0017) * zone)[:, None]
    c = mix(c, LEATHER_LIGHT, band(np.abs(u) - 0.0245, 0.0016) * zone * 0.55)
    c = mix(c, LACE * 1.3, band(np.abs(u) - 0.0325, 0.0009) * dashes(run) * zone * 0.6)
    pitch = 0.0215
    ph = np.mod((run - span[0]) / pitch, 1.0)
    within = zone * (run > span[0]) * (run < span[1])

    for flip in (1.0, -1.0):
        line = (u * flip / 0.046 + 0.5) - ph
        d = line * pitch * 0.75
        cord = band(d, 0.0026, 0.0013) * (np.abs(u) < 0.023) * within
        c = c * (1 - 0.5 * band(d + 0.0036, 0.0022) * (np.abs(u) < 0.023) * within)[:, None]
        lace = t.fill(LACE) * (1 + 0.65 * gauss(d - 0.001, 0.0012) + 0.2 * np.sin((u + run) * 2600))[:, None]
        c = mix(c, lace, cord)

    for edge_ph in (0.0, 1.0):
        r = np.hypot(np.abs(u) - 0.0245, (ph - edge_ph) * pitch)
        c = c * (1 - 0.4 * gauss(r - 0.0054, 0.0016) * within)[:, None]
        c = mix(c, rgb(122, 112, 94), band(r - 0.0033, 0.0014) * within * 0.85)
        c = mix(c, rgb(12, 11, 10), (1 - smooth(0.0016, 0.0024, r)) * within)

    c = scratches(t, c, LEATHER_LIGHT * 1.1, 207, 0.3, smooth(0.11, 0.06, y))
    dust = smooth(0.085, 0.03, y) * smooth(0.34, 0.7, fbm(t.P, 34, 208)) + smooth(0.2, 0.9, t.N[:, 1]) * smooth(0.55, 0.78, fbm(t.P, 48, 209)) * 0.35 * (z > 0.1)
    c = mix(c, rgb(86, 81, 72), np.clip(dust, 0, 1) * 0.34 * (0.6 + 0.8 * vnoise(t.P, 230, 210)))

    return edge_light(t, c, LEATHER_LIGHT, 0.003, 0.5, 211)


def boot_collar(t):
    c = cordura(t, rgb(32, 31, 30), stable(t.name), bind=False, stitch=False)
    v = t.y - t.mid[1]
    c = c * (1 - 0.4 * band(v, 0.0018))[:, None]
    c = mix(c, NYLON_EDGE, gauss(v - 0.0075, 0.0028) * 0.5)

    return mix(c, THREAD, band(v + 0.0075, 0.0009) * dashes(t.x + t.z) * 0.55)


def sole(t):
    c = rubber(t, SOLE, stable(t.name))
    y = t.y
    side = (np.abs(t.FN[:, 1]) < 0.65).astype(np.float32)
    heel = np.maximum(t.z - 0.12, 0) * 0.12
    v = y - heel
    h = t.z + np.abs(t.x) * 0.9
    lug = band((np.mod(h / 0.021, 1.0) - 0.5) * 0.021, 0.0028)
    c = c * (1 - 0.62 * lug * (v < 0.0145) * side)[:, None]
    c = mix(c, rgb(80, 76, 68), band((np.mod(h / 0.021, 1.0) - 0.5) * 0.021 - 0.0045, 0.0014) * (v < 0.0145) * side * 0.55)
    c = c * (1 - 0.55 * band(v - 0.0158, 0.0015) * side)[:, None]
    c = mix(c, rgb(78, 72, 64), band(v - 0.0188, 0.0013) * side * 0.6)
    c = mix(c, rgb(110, 98, 80), band(v - 0.0243, 0.001) * dashes(h, 0.0075) * side * 0.75)
    dust = smooth(0.02, 0.002, v) * 0.55 + smooth(0.45, 0.75, fbm(t.P, 44, 213)) * 0.28

    return mix(c, DUST * 0.85, np.clip(dust, 0, 0.6) * (0.6 + 0.8 * vnoise(t.P, 260, 214)))


def holster(t):
    c = hardshell(t, rgb(34, 35, 36), POLY_EDGE, stable(t.name), 0.22, 0.8, 0.4)
    side = np.sign(t.mid[0])
    face = (t.FN[:, 0] * side > 0.5).astype(np.float32)
    d = rect(t.z - t.mid[2], t.y - t.mid[1] - 0.01, 0.022, (t.hi[1] - t.lo[1]) * 0.33, 0.008)
    c = panel(c, d, t.y, face, c * 1.14, rgb(36, 37, 38), 0.3)

    for sv, sz in ((0.35, 1), (-0.32, -1)):
        r = np.hypot(t.z - t.mid[2] - sz * 0.012, t.y - t.mid[1] - sv * (t.hi[1] - t.lo[1]))
        c = mix(c, t.fill(METAL_EDGE * 0.7), (1 - smooth(0.0035, 0.0048, r)) * face)

    return c


def grip(t):
    c = rubber(t, rgb(38, 37, 36), 215)
    stip = smooth(0.52, 0.68, vnoise(t.P, 310, 216))

    return c * (1 + 0.34 * stip - 0.12)[:, None]


def radio_body(t):
    c = hardshell(t, rgb(36, 37, 38), POLY_EDGE, 221, 0.25, 0.8, 0.3)
    face = gear_front(t, 2, 1, 0.55)
    v = t.y - t.mid[1]
    u = t.x - t.mid[0]
    grille = band(np.mod(v / 0.0062, 1.0) * 0.0062 - 0.0031, 0.0012) * (np.abs(u) < 0.019) * (v < 0.007) * face
    c = c * (1 - 0.55 * grille)[:, None]
    screen = rect(u, v - 0.0135, 0.015, 0.005, 0.0015)

    return mix(c, rgb(92, 108, 94), (1 - smooth(-0.0006, 0.0006, screen)) * face * 0.8)


def antenna(t):
    c = rubber(t, rgb(27, 27, 27), 223)

    return c * (1 + 0.2 * np.sin(t.y * 900))[:, None]


RULES = (
    ("body_low", uniform),
    ("plate_front", lambda t: plate(t, True, 51)),
    ("plate_back", lambda t: plate(t, False, 61)),
    ("hydro", hydro),
    ("cummer", lambda t: cummer(t, stable(t.name))),
    ("admin_flap", flap),
    ("admin", admin),
    ("radio_body", radio_body),
    ("radio", pouch),
    ("antenna", antenna),
    ("knob", lambda t: metal(t, 225)),
    ("drag", lambda t: webbing(t, STRAP * 1.12, 227)),
    ("belt", belt),
    ("buckle", buckle),
    ("strap", shoulder_strap),
    ("legstrap", leg_strap),
    ("kneestrap", lambda t: webbing(t, STRAP, stable(t.name))),
    ("hanger", lambda t: webbing(t, LEGWEB, stable(t.name))),
    ("platform", platform),
    ("holster", holster),
    ("grip", grip),
    ("slide_end", lambda t: metal(t, 229)),
    ("kneecap", knee_cap),
    ("kneesoft", knee_soft),
    ("elbow", elbow),
    ("shoulderpad", shoulder_pad),
    ("head", knit),
    ("helmet", helmet),
    ("visor_gasket", lambda t: rubber(t, rgb(25, 27, 29), 231)),
    ("visor_arm", lambda t: hardshell(t, HARD * 0.85, HARD_EDGE, 233, 0.25, 0.8, 0.2)),
    ("visor", visor),
    ("cupring", cup_ring),
    ("cup", ear_cup),
    ("hubcap", lambda t: metal(t, 235)),
    ("hub", lambda t: hardshell(t, HARD, HARD_EDGE, 237, 0.3, 0.8, 0.2)),
    ("rail", lambda t: hardshell(t, POLY, POLY_EDGE, 239, 0.3, 0.85, 0.3) * (1 - 0.4 * band(np.mod(t.z / 0.012, 1.0) * 0.012 - 0.006, 0.0018))[:, None]),
    ("shroud", lambda t: hardshell(t, rgb(46, 47, 45), HARD_EDGE, 241, 0.3, 0.85, 0.3)),
    ("chin", lambda t: webbing(t, STRAP * 1.05, 243)),
    ("finger", glove),
    ("thumb", glove),
    ("thenar", glove),
    ("palm", glove),
    ("knuckle", knuckle),
    ("gtab", glove_tab),
    ("bootcollar", boot_collar),
    ("boot", boot_leather),
    ("shaft", boot_leather),
    ("sole", sole),
)


def painter(name):
    if name.endswith("_bungee"):
        return bungee

    if name.endswith("_tab") and not name.startswith("gtab"):
        return mag_tab

    if name.endswith("_mag"):
        return magazine

    if name.endswith("_flap"):
        return flap

    for prefix, fn in RULES:
        if name.startswith(prefix):
            return fn

    return pouch


SOFT = ("body_low",)


def finish(t, c):
    ao = smooth(0.08, 0.92, t.ao)
    contact = smooth(0.1, 0.95, t.contact)

    if t.name.startswith(("legstrap", "kneestrap")):
        shade = (0.82 + 0.18 * ao) * (0.88 + 0.12 * contact)
    elif t.name in SOFT:
        shade = (0.54 + 0.46 * ao) * (0.68 + 0.32 * contact)
    elif t.name.startswith(("visor", "kneecap")):
        shade = (0.74 + 0.26 * ao) * (0.82 + 0.18 * contact)
    else:
        shade = (0.58 + 0.42 * ao) * (0.7 + 0.3 * contact)

    cool = np.array((0.9, 0.95, 1.08), np.float32)
    c = c * shade[:, None] * mix(np.ones((t.n, 3), np.float32), np.broadcast_to(cool, (t.n, 3)), np.clip((1 - shade) * 1.3, 0, 1))
    height = 0.9 + 0.17 * smooth(0.15, 1.75, t.y)
    sky = 1 + 0.09 * t.N[:, 1]
    c = c * (height * sky)[:, None]

    return np.clip(c, 0, 1)


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    doc = json.loads(b[20 : 20 + n])

    return doc, b[28 + n :]


def accessor(doc, blob, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)

    return np.frombuffer(blob, kind, a["count"] * width, start).reshape(a["count"], width).copy()


def raster(uv, tris, res):
    tid = np.full((res, res), -1, np.int32)
    bary = np.zeros((res, res, 2), np.float32)
    best = np.full((res, res), -1e9, np.float32)

    for k, tri in enumerate(tris):
        p = uv[tri] * res - 0.5
        lo = np.maximum(np.floor(p.min(0) - 1).astype(int), 0)
        hi = np.minimum(np.ceil(p.max(0) + 1).astype(int), res - 1)
        d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])

        if abs(d) < 1e-6:
            continue

        ys, xs = np.mgrid[lo[1] : hi[1] + 1, lo[0] : hi[0] + 1]
        b1 = ((xs - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (ys - p[0, 1])) / d
        b2 = ((p[1, 0] - p[0, 0]) * (ys - p[0, 1]) - (xs - p[0, 0]) * (p[1, 1] - p[0, 1])) / d
        b0 = 1 - b1 - b2
        sides = [np.linalg.norm(p[(i + 2) % 3] - p[(i + 1) % 3]) for i in range(3)]
        inside = np.minimum(np.minimum(b0 * abs(d) / max(sides[0], 1e-6), b1 * abs(d) / max(sides[1], 1e-6)), b2 * abs(d) / max(sides[2], 1e-6))
        sl = (slice(lo[1], hi[1] + 1), slice(lo[0], hi[0] + 1))
        score = np.minimum(inside, 0.0)
        take = (inside > -0.75) & (score > best[sl])
        best[sl] = np.where(take, score, best[sl])
        tid[sl] = np.where(take, k, tid[sl])
        bary[sl][take] = np.stack((np.clip(b1, 0, 1), np.clip(b2, 0, 1)), -1)[take]

    return tid, bary


def part_names(uv, tris):
    faces = json.load(open(PARTS))
    big = 8192
    names = sorted({n for n, _ in faces})
    index = {n: i for i, n in enumerate(names)}
    im = Image.new("I", (big, big), -1)
    pen = ImageDraw.Draw(im)

    for name, loop in faces:
        pen.polygon([(u * big - 0.5, (1 - v) * big - 0.5) for u, v in loop], fill=index[name])

    a = np.asarray(im)
    out = []
    missing = 0

    for tri in tris:
        pts = uv[tri]
        found = []

        for w in ((1 / 3, 1 / 3, 1 / 3), (0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6)):
            q = (np.array(w) @ pts) * big
            v = a[min(big - 1, int(q[1])), min(big - 1, int(q[0]))]

            if v >= 0:
                found.append(int(v))

        if not found:
            c = (pts.mean(0) * big).astype(int)
            patch = a[max(0, c[1] - 12) : c[1] + 12, max(0, c[0] - 12) : c[0] + 12]
            vals = patch[patch >= 0]
            found = [int(np.bincount(vals).argmax())] if len(vals) else [0]
            missing += 1

        out.append(max(set(found), key=found.count))

    print("PART fallback", missing)

    return names, np.array(out)


def part_edges(P, tris):
    q = P[tris]
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    keys = {}
    ids = [keys.setdefault(tuple(np.round(p, 5)), len(keys)) for p in P[tris.ravel()]]
    ids = np.array(ids).reshape(-1, 3)
    edges = {}

    for f in range(len(tris)):
        for i in range(3):
            a, b, o = ids[f, i], ids[f, (i + 1) % 3], (i + 2) % 3
            edges.setdefault((min(a, b), max(a, b)), []).append((f, i, o))

    A, B, U = [], [], []

    for use in edges.values():
        f, i, o = use[0]
        a, b = q[f, i], q[f, (i + 1) % 3]

        if len(use) == 2:
            g, _, og = use[1]
            cos = float(fn[f] @ fn[g])

            if cos > math.cos(math.radians(27)):
                continue

            if float(fn[f] @ (q[g, og] - a)) > 1e-5:
                continue

        up = float(np.clip((fn[f][1] + (fn[use[-1][0]][1])) / 2, -1, 1))
        A.append(a)
        B.append(b)
        U.append(up)

    return np.array(A, np.float32).reshape(-1, 3), np.array(B, np.float32).reshape(-1, 3), np.array(U, np.float32)


def bilinear(img, uv):
    h, w = img.shape
    x = np.clip(uv[:, 0] * w - 0.5, 0, w - 1.001)
    y = np.clip(uv[:, 1] * h - 0.5, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = (x - i).astype(np.float32), (y - j).astype(np.float32)

    return img[j, i] * (1 - fx) * (1 - fy) + img[j, i + 1] * fx * (1 - fy) + img[j + 1, i] * (1 - fx) * fy + img[j + 1, i + 1] * fx * fy


def pull_push(color, weight):
    if color.shape[0] == 1:
        return color / np.maximum(weight, 1e-6)[..., None]

    h = color.shape[0] // 2
    c = color.reshape(h, 2, h, 2, 3).sum((1, 3))
    w = weight.reshape(h, 2, h, 2).sum((1, 3))
    k = np.minimum(w, 1.0) / np.maximum(w, 1e-6)
    low = pull_push(c * k[..., None], w * k)
    up = low.repeat(2, 0).repeat(2, 1)
    a = np.clip(weight, 0, 1)[..., None]

    return color / np.maximum(weight, 1e-6)[..., None] * a + up * (1 - a)


def downsample(canvas, cover, size):
    k = canvas.shape[0] // size
    c = (canvas * cover[..., None]).reshape(size, k, size, k, 3).sum((1, 3))
    w = cover.reshape(size, k, size, k).sum((1, 3)).astype(np.float32)
    a = (w > 0).astype(np.float32)
    c = c / np.maximum(w, 1)[..., None]

    return pull_push(c * a[..., None], a)


def etc(im, path, size):
    im = im.convert("RGBA").resize((size, size), Image.LANCZOS)
    chain = [im]

    while min(chain[-1].size) > 4:
        w, h = chain[-1].size
        chain.append(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", size, size, len(chain), 0)

    for level in chain:
        w, h = level.size
        data = etcpak.compress_etc2_rgb(level.tobytes(), w, h)
        out += struct.pack("<I", len(data)) + data

    open(path, "wb").write(out)


UNIFORM_PARTS = ("body_low", "hood", "skirt")
HANDS_FEET = ("finger", "palm", "thenar", "thumb", "knuckle", "gtab", "lod2_mitt", "boot", "sole", "gaiter", "gcuff", "shaft")
KEEP = (
    "head", "helmet", "visor", "cup", "hub", "shroud", "rail", "vrail", "light", "chin", "antenna", "glass", "gog", "glens",
    "lens", "nvg", "tube", "batt", "cable", "mandible", "knob", "grip", "slide_end", "radio", "wrap", "scrim", "veil", "mat",
)


def mask_of(name):
    if name in UNIFORM_PARTS:
        return 0

    if name in ("gstrapL", "gstrapR") or name.startswith(HANDS_FEET):
        return 2

    if name == "gstrap" or name.endswith("_mag") or name.startswith(KEEP):
        return None

    return 1


def mask(base, path):
    faces = json.load(open(PARTS))
    big = 2048
    layers = [Image.new("L", (big, big), 0) for _ in range(3)]
    pens = [ImageDraw.Draw(m) for m in layers]

    for name, loop in faces:
        k = mask_of(name)

        if k is None:
            continue

        pens[k].polygon([(u * big, (1 - v) * big) for u, v in loop], fill=255)

    grown = [m.filter(ImageFilter.MaxFilter(9)).resize((512, 512), Image.BOX) for m in layers]
    out = Image.merge("RGB", grown)
    out.save(path + ".png", optimize=True)
    etc(out, path + ".etc", 512)
    lum = np.asarray(base.convert("RGB").resize((512, 512), Image.BOX), np.float32) @ np.array((0.3, 0.59, 0.11), np.float32)
    means = []

    for m in grown:
        w = np.asarray(m, np.float32) / 255
        means.append(float((lum * w).sum() / w.sum() / 255) if w.sum() > 0 else 0.5)

    return means


def replace_image(src, dst, data):
    doc, blob = read(src)
    target = doc["images"][0]["bufferView"]
    out = bytearray()

    for i, view in enumerate(doc["bufferViews"]):
        start = view.get("byteOffset", 0)
        chunk = data if i == target else blob[start : start + view["byteLength"]]

        while len(out) % 4:
            out.append(0)

        view["byteOffset"] = len(out)
        view["byteLength"] = len(chunk)
        out += chunk

    while len(out) % 4:
        out.append(0)

    doc["images"][0]["mimeType"] = "image/jpeg"
    doc["buffers"] = [{"byteLength": len(out)}]
    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 28 + len(js) + len(out)
    open(dst, "wb").write(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(out), 0x004E4942) + out)


def body():
    doc, blob = read(os.path.join(SRC, "swat.glb"))
    prim = doc["meshes"][0]["primitives"][0]
    P = accessor(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
    N = accessor(doc, blob, prim["attributes"]["NORMAL"]).astype(np.float32)
    uv = accessor(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
    tris = accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    res = SIZE * SS
    tid, bary = raster(uv, tris, res)
    names, face_part = part_names(uv, tris)
    ao_map = np.load(os.path.join(WORK, "ao.npy")).astype(np.float32)
    contact_map = np.load(os.path.join(WORK, "contact.npy")).astype(np.float32)
    q = P[tris]
    cross = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    face_n = (cross / np.maximum(area * 2, 1e-12)[:, None]).astype(np.float32)
    flip = np.sign((face_n * N[tris].mean(1)).sum(1))
    face_n *= np.where(flip == 0, 1, flip)[:, None].astype(np.float32)
    canvas = np.zeros((res, res, 3), np.float32)
    cover = {}

    for words, _, _ in COVERS:
        ids = [k for k, n in enumerate(names) if n.startswith(words)]
        cover[words] = surface_points(P, tris[np.isin(face_part, ids)])

    cover["buckles"] = []

    for k, n in enumerate(names):
        if not n.startswith("legstrap"):
            continue

        pts = surface_points(P, tris[face_part == k])

        for side in (1.0, -1.0):
            near = (pts[:, 0] * side > 0) & (pts[:, 2] > 0.03) & (np.abs(np.abs(pts[:, 0]) - 0.111) < 0.012)

            if near.sum() > 20:
                cover["buckles"].append((side, float((pts[near, 1].min() + pts[near, 1].max()) / 2)))

    flat = tid.ravel()
    covered = np.flatnonzero(flat >= 0)
    owner = face_part[flat[covered]]
    order = np.argsort(owner, kind="stable")
    covered = covered[order]
    owner = owner[order]
    starts = np.searchsorted(owner, np.arange(len(names) + 1))

    for k, name in enumerate(names):
        pix = covered[starts[k] : starts[k + 1]]

        if len(pix) == 0:
            continue

        faces = np.flatnonzero(face_part == k)
        edges = None if name == "body_low" else part_edges(P, tris[faces])
        pieces = max(1, len(pix) // 600_000 + 1)

        for chunk in np.array_split(pix, pieces):
            f = flat[chunk]
            b = bary.reshape(-1, 2)[chunk]
            w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
            pos = (P[tris[f]] * w[..., None]).sum(1)
            nor = (N[tris[f]] * w[..., None]).sum(1)
            nor /= np.maximum(np.linalg.norm(nor, axis=1), 1e-6)[:, None]
            tex = np.stack(((chunk % res + 0.5) / res, (chunk // res + 0.5) / res), 1)
            t = Part(name, pos, nor, face_n[f], bilinear(ao_map, tex), bilinear(contact_map, tex), area[f].astype(np.float32), edges)
            t.lo = P[tris[faces].ravel()].min(0)
            t.hi = P[tris[faces].ravel()].max(0)
            t.mid = (t.lo + t.hi) / 2
            t.cover = cover
            canvas.reshape(-1, 3)[chunk] = finish(t, painter(name)(t))

    out = downsample(canvas, (tid >= 0).astype(np.float32), SIZE)
    im = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=1))
    im.save(os.path.join(OUT, "swat_base.png"))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=int(os.environ.get("JQ", "88")), optimize=True, subsampling=0)
    data = buf.getvalue()
    replace_image(os.path.join(SRC, "swat.glb"), os.path.join(OUT, "swat.glb"), data)
    decoded = Image.open(io.BytesIO(data))
    etc(decoded, os.path.join(OUT, "swat.m1.etc"), 1024)
    means = mask(decoded, os.path.join(OUT, "swat.mask"))
    means[1] *= 1.12
    open(os.path.join(OUT, "swat.parts"), "wb").write(struct.pack("<3f", *means))
    print("BODY jpeg", len(data), "means", [round(m, 4) for m in means])


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)

    if "hands" not in sys.argv[1:]:
        body()

    if "body" not in sys.argv[1:]:
        import swat_hands

        swat_hands.main(OUT, HANDS)
