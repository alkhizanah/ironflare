import io
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import soften
import swat3_head
import swat_paint as sp

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

MODEL = os.path.expanduser(os.environ.get("MODEL", "~/.cache/df-patches/char/swat3/model"))
OUT = os.path.expanduser(os.environ.get("OUT", "~/.cache/df-patches/char/swat3/new"))
WORK = os.path.expanduser(os.environ.get("WORK", "~/.cache/df-patches/char/swat3/work"))
SIZE, SS = 2048, int(os.environ.get("SS", "2"))
rgb, smooth, band, gauss, mix, fbm, dashes = sp.rgb, sp.smooth, sp.band, sp.gauss, sp.mix, sp.fbm, sp.dashes

CLOTH = rgb(75, 72, 79)
CLOTH_COOL = rgb(63, 64, 76)
CLOTH_WARM = rgb(84, 78, 79)
VEST = rgb(43, 38, 33)
WEB = rgb(72, 59, 44)
POUCH = rgb(78, 65, 49)
FLAP = rgb(89, 74, 56)
LATCH = rgb(48, 40, 32)
BELT = rgb(55, 49, 44)
BUCKLE = rgb(116, 96, 72)
STRAP = rgb(66, 55, 43)
PAD = rgb(114, 94, 74)
SOFT = rgb(46, 41, 37)
HOLSTER = rgb(62, 56, 55)
METAL = rgb(92, 90, 92)
BOOT = rgb(50, 44, 43)
SOLE = rgb(36, 32, 31)
LACE = rgb(72, 63, 57)
GLOVE = rgb(52, 48, 50)
PALM = rgb(72, 62, 54)
MASK = rgb(33, 31, 34)
HELMET = rgb(50, 47, 52)
CUP = rgb(112, 89, 65)
RED = rgb(133, 42, 34)

KEY_A = np.array((0.42, 0.72, 0.55), np.float32)
KEY_B = np.array((-0.50, 0.62, -0.60), np.float32)
KEY_A /= np.linalg.norm(KEY_A)
KEY_B /= np.linalg.norm(KEY_B)


class Texels:
    def __init__(self, name, P, N, FN, ao, contact, area, ridge, valley, lo, hi):
        self.name = name
        self.P, self.N, self.FN = P, N, FN
        self.ao, self.contact, self.area = ao, contact, area
        self.x, self.y, self.z = P[:, 0], P[:, 1], P[:, 2]
        self.n = len(P)
        self.lo, self.hi = lo, hi
        self.mid = (lo + hi) / 2
        self.d, self.along, self.up = sp.nearest_edge(P, ridge)
        self.dv = sp.nearest_edge(P, valley)[0]
        k = 0.62 if name.startswith("body_low") else 0.7
        self.facet = FN * k + N * (1 - k)
        self.facet /= np.maximum(np.linalg.norm(self.facet, axis=1), 1e-6)[:, None]

        if name.startswith("kneecap"):
            self.facet = N

    def fill(self, color):
        return np.broadcast_to(color, (self.n, 3)).astype(np.float32).copy()


BOUNDS = {}


def weave(t, c, amount=1.0, seed=7):
    a = np.abs(t.N)
    ux = np.where(a[:, 0] > np.maximum(a[:, 1], a[:, 2]), t.z, t.x)
    uy = np.where(a[:, 1] > np.maximum(a[:, 0], a[:, 2]), t.z, t.y)
    q = np.stack((ux, uy, np.zeros(t.n, np.float32)), 1)
    warp = sp.vnoise(q, (1500, 260, 1), seed)
    weft = sp.vnoise(q, (260, 1500, 1), seed + 1)
    grid = band((np.mod(ux / 0.0068, 1.0) - 0.5) * 0.0068, 0.0005, 0.0005) + band((np.mod(uy / 0.0068, 1.0) - 0.5) * 0.0068, 0.0005, 0.0005)
    k = 1 + ((warp - 0.5) * 0.06 + (weft - 0.5) * 0.04 + np.clip(grid, 0, 1) * 0.035) * amount

    return c * k[:, None]


def crease(c, f, spacing, mask, depth=0.22, lift=0.12, width=0.16):
    s = np.mod(f / spacing, 1.0) - 0.5
    width = width * 1.5
    valley = gauss(s, width)
    ridge = gauss(s + 0.26, width * 1.5)

    return c * (1 - depth * valley * mask + lift * ridge * mask)[:, None]


def grime(t, c, color, amount, seed):
    n = smooth(0.42, 0.78, fbm(t.P, 14, seed, 3))

    return mix(c, color, np.clip(n * amount, 0, 1))


def tone(t, color, seed, amount=1.0, warm=None):
    c = t.fill(color)
    a = fbm(t.P, 7.5, seed, 2)
    b = fbm(t.P, 17, seed + 3, 2)
    c *= (1 + ((a - 0.5) * 0.17 + (b - 0.5) * 0.08) * amount)[:, None]
    shift = ((fbm(t.P, 5.5, seed + 9, 2) - 0.5) * 0.12 * amount)[:, None]

    return c * (1 + shift * np.array((1.0, 0.1, -0.8), np.float32))


def bevel(t, c, strength=0.32, width=0.0034, valley=0.22, light=rgb(196, 176, 150)):
    w = gauss(t.d, width) * strength * (0.65 + 0.35 * t.up)
    c = mix(c, np.maximum(c * 1.55, light * 0.45), np.clip(w, 0, 1))

    return c * (1 - valley * gauss(t.dv, width * 1.4))[:, None]


def stitch(t, c, inset, strength=0.5, min_area=3e-4):
    line = band(t.d - inset, 0.0015, 0.001) * (t.area > min_area)
    c = c * (1 - 0.14 * band(t.d - inset, 0.003, 0.002) * (t.area > min_area))[:, None]

    return mix(c, np.clip(c * 1.65, 0, 1), line * dashes(t.along, 0.0095) * strength)


def line(c, d, mask, dark=0.3, light=0.16, width=0.0022):
    c = c * (1 - dark * band(d, width, width) * mask)[:, None]

    return c * (1 + light * band(d - width * 2.1, width * 0.9, width) * mask)[:, None]


def nylon(t, color, seed, inset=0.01, edge=0.34, sew=True):
    c = tone(t, color, seed)
    c *= (1 + (sp.vnoise(t.P, 340, seed + 5) - 0.5) * 0.055)[:, None]
    c = weave(t, c, 0.8, seed + 13)
    c = c * (1 - 0.12 * band(t.d - inset * 0.55, 0.0011, 0.001) * (t.area > 3e-4))[:, None]

    if sew:
        c = stitch(t, c, inset)

    c = mix(c, np.clip(c * 1.45 + 0.02, 0, 1), smooth(0.6, 0.8, fbm(t.P, 60, seed + 17, 2)) * gauss(t.d, 0.0035) * 0.5)

    return bevel(t, c, edge)


def hard(t, color, seed, edge=0.55, gloss=0.2, scuff=0.35):
    c = tone(t, color, seed, 0.65)
    spec = np.clip(t.facet @ KEY_A, 0, 1) ** 9 + 0.6 * np.clip(t.facet @ KEY_B, 0, 1) ** 9
    c = mix(c, np.clip(c * 1.55 + 0.03, 0, 1), np.clip(spec * gloss * 1.6, 0, 1))
    chip = smooth(0.62, 0.78, fbm(t.P, 55, seed + 11, 2)) * gauss(t.d, 0.0075)
    c = mix(c, np.clip(c * 1.8, 0, 1), chip * scuff)

    return bevel(t, c, edge, 0.0036)


def uniform(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    c = t.fill(CLOTH)
    c = mix(c, CLOTH_COOL, smooth(0.38, 0.66, fbm(t.P, 5.5, 1, 2)) * 0.75)
    c = mix(c, CLOTH_WARM, smooth(0.52, 0.78, fbm(t.P, 8.5, 2, 2)) * 0.65)
    c *= (1 + (fbm(t.P, 26, 3, 2) - 0.5) * 0.07 + (sp.vnoise(t.P, 300, 4) - 0.5) * 0.045)[:, None]
    arm = (ax > 0.2) & (y > 1.3)
    leg = (y < 0.93) & ~arm
    torso = ~arm & ~leg
    c = mix(c, np.clip(c * 1.22, 0, 1), np.clip(gauss(t.d, 0.0045) * 0.28, 0, 1))
    c *= (1 - 0.24 * gauss(t.dv, 0.009))[:, None]
    side = np.where(x >= 0, 1.0, -1.0)
    lx = (x - side * 0.1) * side
    th = np.arctan2(lx, z).astype(np.float32)
    lm = leg.astype(np.float32)
    outer = np.angle(np.exp(1j * (th - 1.72))).astype(np.float32) * 0.095
    c = line(c, outer, lm * (y < 0.9), 0.26, 0.12)
    c = mix(c, c * 1.35, (band(outer + 0.006, 0.0009) * dashes(y, 0.01) * lm * (y < 0.9)) * 0.7)
    pocket = y - (0.95 - 0.07 * smooth(0.2, 1.35, th))
    c = line(c, pocket, lm * (th > 0.15) * (th < 1.45) * (y > 0.84), 0.34, 0.2)
    knee = sp.rect(th * 0.082, y - 0.528, 0.12, 0.1, 0.03)
    c = c * np.where((knee < 0) & leg, 0.9, 1.0)[:, None]
    c = line(c, knee, lm, 0.2, 0.1, 0.0018)
    front = ((y > 0.8) & (y < 0.945) & (z > 0.0)).astype(np.float32)
    c = line(c, x - 0.006, front, 0.34, 0.14)
    c = mix(c, c * 1.35, band(x + 0.016, 0.0009) * dashes(y, 0.009) * front * (y > 0.83) * 0.7)
    back = ((y > 0.78) & (y < 0.945) & (z < 0.0)).astype(np.float32)
    c = line(c, x, back, 0.3, 0.1)
    am = arm.astype(np.float32)
    ath = np.arctan2(y - 1.438, z + 0.064).astype(np.float32)
    under = np.angle(np.exp(1j * (ath + 1.75))).astype(np.float32) * 0.07
    c = line(c, under, am * (ax < 0.67), 0.24, 0.1)
    c = line(c, ax - 0.232, ((ax > 0.17) & (y > 1.3)).astype(np.float32), 0.28, 0.14)
    cuff = smooth(0.674, 0.678, ax) * am
    c = c * (1 - 0.14 * cuff)[:, None]
    c = line(c, ax - 0.677, am, 0.45, 0.22, 0.0018)
    c = line(c, ax - 0.704, am, 0.2, 0.12, 0.0016)
    tab = sp.rect(ax - 0.698, np.angle(np.exp(1j * (ath - 1.45))).astype(np.float32) * 0.055, 0.017, 0.022, 0.005)
    c = c * np.where((tab < 0) & arm, 0.82, 1.0)[:, None]
    c = line(c, tab, am, 0.3, 0.2, 0.0016)
    collar = smooth(1.452, 1.458, y) * (ax < 0.13)
    c = mix(c, c * 0.88, collar)
    c = line(c, y - 1.522, ((ax < 0.12) & (y > 1.48)).astype(np.float32), 0.26, 0.2, 0.0016)
    zipper = ((y > 1.3) & (y < 1.47) & (z > 0.0)).astype(np.float32)
    c = line(c, x, zipper, 0.42, 0.2, 0.0026)
    c = c * (1 - 0.1 * (torso & (y > 1.04)))[:, None]
    c = c * (1 - 0.14 * torso * smooth(1.07, 1.03, y) * smooth(0.97, 1.0, y))[:, None]
    c = line(c, y - 1.006, (torso & (y < 1.03)).astype(np.float32), 0.3, 0.14)
    c = weave(t, c, 1.0, 5)
    jitter = (fbm(t.P, 9, 31, 2) - 0.5).astype(np.float32)
    boot = lm * smooth(0.262, 0.292, y) * (1 - smooth(0.37, 0.43, y))
    broken = smooth(0.32, 0.62, fbm(t.P, 16, 39, 2))
    c = crease(c, y + 0.03 * np.sin(th * 1.6 + side) + 0.016 * np.sin(th * 4.2 + 2 * side) + 0.045 * jitter, 0.042, boot * broken, 0.3, 0.14, 0.12)
    knee_back = lm * smooth(2.1, 2.6, np.abs(th)) * smooth(0.49, 0.51, y) * (1 - smooth(0.565, 0.59, y))
    c = crease(c, y + 0.022 * (np.abs(th) - math.pi) ** 2 + 0.02 * jitter, 0.027, knee_back, 0.2, 0.08, 0.13)
    whisker = lm * smooth(1.5, 0.6, np.abs(th)) * smooth(0.7, 0.76, y) * (1 - smooth(0.86, 0.9, y))
    c = crease(c, y * 0.72 + lx * 0.7 + 0.02 * jitter, 0.034, whisker * smooth(0.0, 0.05, -lx + 0.06) * broken, 0.16, 0.08, 0.13)
    shin = lm * smooth(0.4, 0.43, y) * (1 - smooth(0.47, 0.49, y)) * smooth(1.6, 0.8, np.abs(th))
    c = crease(c, y - 0.02 * th + 0.01 * jitter, 0.024, shin, 0.18, 0.1, 0.14)
    elbow_in = am * (1 - smooth(0.04, 0.075, np.abs(ax - 0.47))) * smooth(-0.4, 0.6, -np.cos(ath + 0.4))
    c = crease(c, ax + 0.016 * np.sin(ath * 2.0) + 0.01 * jitter, 0.017, elbow_in, 0.28, 0.12, 0.14)
    cuff_bunch = am * smooth(0.58, 0.61, ax) * (1 - smooth(0.66, 0.672, ax))
    c = crease(c, ax + 0.012 * np.sin(ath * 3.0 + 1.0) + 0.008 * jitter, 0.019, cuff_bunch, 0.24, 0.1, 0.15)
    upper = am * smooth(0.2, 0.25, ax) * (1 - smooth(0.36, 0.4, ax))
    c = crease(c, ax * 0.8 + (y - 1.438) * 0.6 + 0.012 * jitter, 0.03, upper, 0.14, 0.08, 0.16)
    waist = torso * smooth(0.97, 0.99, y) * (1 - smooth(1.035, 1.05, y))
    c = crease(c, y + 0.006 * np.sin(x * 34 + z * 20) + 0.004 * jitter, 0.016, waist.astype(np.float32), 0.16, 0.08, 0.16)
    rub = smooth(0.55, 0.8, fbm(t.P, 20, 33, 2)) * np.clip(gauss(t.d, 0.006) * 1.2, 0, 1)
    c = mix(c, np.clip(c * 1.28 + 0.01, 0, 1), rub * 0.45)
    seat = lm * smooth(2.2, 2.9, np.abs(th)) * smooth(0.8, 0.88, y)
    c = c * (1 + 0.06 * seat)[:, None]
    dust = smooth(0.44, 0.27, y) * smooth(0.35, 0.75, fbm(t.P, 11, 14, 2)) * 0.24
    c = mix(c, rgb(104, 92, 76), dust)
    splash = smooth(0.36, 0.27, y) * smooth(0.6, 0.72, sp.vnoise(t.P, 160, 37)) * 0.25

    return mix(c, rgb(112, 98, 80), splash * lm)


def molle(t, c, h, y0, y1, face, pitch=0.043, width=0.024):
    inside = face * smooth(y0 - 0.001, y0 + 0.001, t.y) * (1 - smooth(y1 - 0.001, y1 + 0.001, t.y))
    ph = np.mod(t.y - y0, pitch)
    web = c * 1.2
    web *= (1 + 0.26 * gauss(ph - width + 0.003, 0.0022) - 0.28 * gauss(ph - 0.0016, 0.002))[:, None]
    cell = np.mod(h / 0.036, 1.0) - 0.5
    web *= (1 - 0.34 * band(cell * 0.036, 0.0019))[:, None]
    strip = smooth(0.0, 0.0014, ph) * (1 - smooth(width - 0.0014, width, ph))
    c = c * (1 - 0.28 * inside * gauss(ph - pitch + 0.004, 0.0046))[:, None]

    return mix(c, web, strip * inside)


def plate(t):
    c = nylon(t, VEST, 21, 0.013, 0.42)
    front = t.name == "plate_front"
    sign = 1 if front else -1
    face = (t.FN[:, 2] * sign > 0.35).astype(np.float32)
    u = t.x * sign

    if front:
        c = molle(t, c, u, 1.205, 1.246, face)
        d = sp.rect(u, t.y - 1.357, 0.082, 0.03, 0.01)
    else:
        c = molle(t, c, u, 1.09, 1.39, face * (np.abs(u) > 0.108))
        d = sp.rect(u, t.y - 1.385, 0.095, 0.028, 0.01)

    c = c * np.where((d < 0) & (face > 0), 1.14, 1.0)[:, None]

    return line(c, d, face, 0.28, 0.2)


def cummer(t):
    c = nylon(t, VEST * 1.04, 23, 0.011, 0.38)
    radial = np.stack((t.x, np.zeros(t.n, np.float32), t.z), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-5)[:, None]

    return molle(t, c, np.arctan2(t.x, t.z) * 0.19, 1.087, 1.235, ((t.FN * radial).sum(1) > 0.35).astype(np.float32))


def stable(name):
    return sum((i + 1) * ord(ch) for i, ch in enumerate(name)) % 997


def frame_of(t):
    n = (t.FN * t.area[:, None]).sum(0)

    if t.name.startswith(("legpouch", "platform", "holster", "side")) and not t.name.startswith("sidepouch"):
        f = np.array((np.sign(t.mid[0]), 0.0, 0.0), np.float32)
    else:
        f = np.array((t.mid[0], 0.0, t.mid[2] - 0.0), np.float32)
        f /= max(np.linalg.norm(f), 1e-5)

        if t.name.startswith(("magp", "admin", "radio")):
            f = np.array((t.mid[0] * 1.6, 0.0, 1.0 * max(t.mid[2], 0.05)), np.float32)
            f /= np.linalg.norm(f)

    r = np.cross((0.0, 1.0, 0.0), f).astype(np.float32)
    r /= max(np.linalg.norm(r), 1e-5)
    rel = t.P - t.mid
    u, v = rel @ r, rel[:, 1]
    face = smooth(0.45, 0.75, t.FN @ f)

    return u, v, face, max(float(np.abs(u).max()), 1e-3), max(float(np.abs(v).max()), 1e-3)


def pouch(t):
    seed = stable(t.name.split("_")[0])
    k = 0.93 + 0.13 * (seed % 5) / 4
    base = VEST * 1.2 if t.name.startswith(("radio", "hydro")) else POUCH * k
    c = nylon(t, base, seed, 0.0075, 0.42)
    u, v, face, hu, hv = frame_of(t)
    c *= (0.86 + 0.24 * smooth(-hv, hv * 0.7, v))[:, None]
    d = sp.rect(u, v + hv * 0.28, hu * 0.62, hv * 0.46, 0.008)
    c = line(c, d, face * (hv > 0.03), 0.3, 0.2, 0.0019)
    flap = BOUNDS.get(t.name.split("_")[0] + "_flap")

    if flap is not None:
        gap = flap[0][1] - t.y
        c = c * (1 - 0.55 * gauss(gap, 0.014) * (gap > -0.002) * smooth(0.0, 0.3, t.FN[:, 1] + 0.9))[:, None]

    low = smooth(-hv * 0.2, -hv * 0.95, v)

    return grime(t, c, rgb(96, 84, 66), low * 0.4, seed + 21)


def flap(t):
    seed = stable(t.name.split("_")[0])
    base = VEST * 1.34 if t.name.startswith("hydro") else FLAP * (0.93 + 0.13 * (seed % 5) / 4)
    c = nylon(t, base, seed + 1, 0.0065, 0.5)
    u, v, face, hu, hv = frame_of(t)
    c *= (0.9 + 0.2 * smooth(-hv, hv, v))[:, None]
    c = mix(c, np.clip(c * 1.35, 0, 1), gauss(v + hv - 0.0035, 0.0026) * face * 0.7)

    if t.name.startswith("hydro"):
        c = sp.id_panel(t, c, face > 0.5, u, v, 0.062, 0.021, rgb(104, 86, 62), rgb(222, 204, 172), 75)

    return c


def latch(t):
    c = hard(t, LATCH, stable(t.name), 0.6, 0.15, 0.2)
    u, v, face, hu, hv = frame_of(t)
    d = sp.rect(u, v - hv * 0.05, hu * 0.4, hv * 0.34, 0.0018)
    c = c * (1 - 0.55 * (1 - smooth(-0.0004, 0.0004, d)) * face)[:, None]

    return mix(c, np.clip(c * 1.8, 0, 1), gauss(d - 0.0016, 0.0011) * face * 0.6)


def shoulder(t):
    c = nylon(t, WEB, 41, 0.009, 0.45)
    u = np.abs(t.x) - np.abs(t.mid[0])
    c = c * (1 + 0.14 * band(u, 0.016) - 0.28 * band(np.abs(u) - 0.019, 0.0022))[:, None]
    s = t.y * 1.0 + t.z * 0.55

    return c * (1 - 0.3 * band(np.mod(s / 0.042, 1.0) * 0.042 - 0.021, 0.002) * band(u, 0.016))[:, None]


def webbing(t, color, seed):
    c = tone(t, color, seed, 0.8)
    c *= (1 + 0.04 * np.sin((t.y + (t.x + t.z) * 0.4) * 1250))[:, None]
    c = stitch(t, c, 0.0065, 0.45, 6e-5)

    return bevel(t, c, 0.45, 0.0028)


def belt(t):
    c = webbing(t, BELT, 51)
    v = t.y - 0.967
    c = c * (1 + 0.13 * band(v, 0.014) - 0.3 * band(np.abs(v) - 0.017, 0.0022))[:, None]
    h = np.arctan2(t.x, t.z) * 0.18

    return c * (1 - 0.3 * band((np.mod(h / 0.055, 1.0) - 0.5) * 0.055, 0.0026))[:, None]


def buckle(t):
    c = hard(t, BUCKLE * 0.9, stable(t.name), 0.7, 0.3, 0.35)
    u = t.x - t.mid[0]
    v = t.y - t.mid[1]
    hv = (t.hi[1] - t.lo[1]) / 2
    face = (t.FN[:, 2] > 0.5).astype(np.float32)

    if t.name == "buckle":
        slot = band(np.abs(u) - 0.02, 0.0034) * (np.abs(v) < hv * 0.5)
    else:
        slot = band(u, 0.0026) * (np.abs(v) < hv * 0.5)

    return c * (1 - 0.58 * slot * face)[:, None]


def leg_buckle(t):
    c = hard(t, BUCKLE, stable(t.name), 0.7, 0.3, 0.3)
    side = np.sign(t.mid[0])
    a = math.radians(side * 20)
    u = (t.x - t.mid[0]) * math.cos(a) - (t.z - t.mid[2]) * math.sin(a)
    v = t.y - t.mid[1]
    face = (t.FN @ np.array((math.sin(a), 0.0, math.cos(a)), np.float32) > 0.6).astype(np.float32)
    slot = band(np.abs(u) - 0.012, 0.0045) * (np.abs(v) < 0.012)
    c = c * (1 - 0.62 * slot * face)[:, None]

    return c * (1 - 0.35 * band(u, 0.0016) * face)[:, None]


def knee_cap(t):
    c = hard(t, PAD, stable(t.name), 0.6, 0.2, 0.5)
    u = t.x - t.mid[0]
    v = t.y - t.mid[1]
    face = (t.FN[:, 2] > 0.2).astype(np.float32)

    for su in (-1, 1):
        for sv in (-1, 1):
            r = np.hypot(u - su * 0.047, v - sv * 0.047)
            c = c * (1 - 0.5 * gauss(r - 0.0058, 0.002) * face)[:, None]
            c = mix(c, t.fill(rgb(80, 66, 52)), (1 - smooth(0.0036, 0.0048, r)) * face)

    c *= (0.9 + 0.16 * smooth(-0.07, 0.06, v))[:, None]
    c *= (1 + (sp.vnoise(t.P, 620, 62) - 0.5) * 0.08)[:, None]
    ring = sp.rect(u, v, 0.056, 0.058, 0.02)
    c = line(c, ring, face, 0.22, 0.16, 0.0016)
    dirt = smooth(0.5, 0.76, fbm(t.P, 24, 61, 2)) * smooth(0.01, -0.06, v)

    return mix(c, rgb(92, 76, 60), dirt * 0.4)


def knee_soft(t):
    return nylon(t, SOFT, stable(t.name), 0.008, 0.45)


def shoulder_pad(t):
    c = nylon(t, VEST * 1.22, stable(t.name), 0.01, 0.5)

    return c * (1 - 0.28 * band(np.abs(t.x) - 0.226, 0.0022))[:, None]


def sleeve_patch(t):
    c = tone(t, POUCH * 0.86, stable(t.name))
    c *= (1 + (sp.vnoise(t.P, 420, 63) - 0.5) * 0.1)[:, None]
    u = np.abs(t.x) - np.abs(t.mid[0])
    v = t.z - t.mid[2]
    d = sp.rect(u, v, 0.022, 0.026, 0.006)
    inside = 1 - smooth(-0.0006, 0.0006, d)
    c = mix(c, c * 0.62, inside)

    for off in (-0.01, 0.006):
        c = mix(c, t.fill(rgb(184, 166, 134)), inside * band(u - off - 0.5 * np.abs(v), 0.0032) * 0.85)

    c = c * (1 + 0.3 * band(d - 0.003, 0.0014))[:, None]

    return bevel(t, c, 0.45)


def helmet(t):
    c = hard(t, HELMET, 71, 0.5, 0.34, 0.3)
    c *= (0.86 + 0.24 * smooth(1.68, 1.82, t.y))[:, None]
    c *= (1 + (sp.vnoise(t.P, 760, 72) - 0.5) * 0.07 + (sp.vnoise(t.P, 240, 73) - 0.5) * 0.04)[:, None]
    scratch = smooth(0.74, 0.8, sp.vnoise(t.P * np.array((1.0, 6.0, 1.0), np.float32), 70, 74)) * smooth(0.45, 0.7, fbm(t.P, 12, 75, 2))
    c = mix(c, np.clip(c * 1.5 + 0.03, 0, 1), scratch * 0.35)
    rim = 1.708 + 0.012 * np.clip(t.z / 0.15, 0, 1) - 0.046 * np.clip(-t.z / 0.14, 0, 1) ** 0.8
    over = t.y - rim
    trim = (1 - smooth(0.009, 0.0115, over)) * (t.FN[:, 1] > -0.5)
    c = mix(c, c * 0.62, trim)
    c = line(c, over - 0.0125, np.ones(t.n, np.float32), 0.28, 0.2, 0.0017)
    edge = gauss(over - 0.011, 0.0022) * smooth(0.45, 0.65, fbm(t.P, 40, 76, 2))
    c = mix(c, np.clip(c * 1.9 + 0.04, 0, 1), edge * 0.6)
    lat = np.abs(t.x)
    top = ((t.y > 1.772) & (t.FN[:, 1] > 0.4)).astype(np.float32)
    c = line(c, lat - 0.05, top, 0.3, 0.2, 0.0019)
    sd = sp.rect(t.z + 0.09, t.y - 1.756, 0.026, 0.016, 0.006)
    side = (np.abs(t.FN[:, 0]) > 0.45).astype(np.float32)
    c = c * np.where((sd < 0) & (side > 0), 0.84, 1.0)[:, None]
    c = line(c, sd, side, 0.28, 0.2, 0.0016)

    for bx, by, bz in ((0.052, 1.752, 0.125), (0.118, 1.748, 0.052), (0.094, 1.742, -0.095)):
        r = np.linalg.norm(np.stack((lat - bx, t.y - by, t.z - bz), 1), axis=1)
        c = c * (1 - 0.45 * gauss(r - 0.0095, 0.003))[:, None]
        c = mix(c, t.fill(rgb(104, 96, 90)), 1 - smooth(0.0055, 0.0075, r))

    return c


def ear_cup(t):
    c = hard(t, CUP, stable(t.name), 0.62, 0.25, 0.35)
    r = np.hypot(t.y - t.mid[1], (t.z - t.mid[2]) * 1.15)
    side = (np.abs(t.FN[:, 0]) > 0.7).astype(np.float32)

    return line(c, r - 0.024, side, 0.32, 0.2, 0.0019)


def visor(t):
    x, y = t.x, t.y
    a = np.arctan2(x, np.maximum(t.z, 1e-3)).astype(np.float32)
    f = np.clip((y - 1.653) / 0.056, 0, 1)
    q = np.stack((a, f * 0.3, np.zeros(t.n, np.float32)), 1)
    hz = 0.44 + 0.04 * np.sin(a * 2.3 + 0.6) + 0.035 * (sp.vnoise(q, (9, 1, 1), 3) - 0.5)
    sky = mix(t.fill(rgb(62, 94, 122)), rgb(170, 200, 216), smooth(hz, 0.96, f))
    cloud = smooth(0.5, 0.75, fbm(np.stack((a * 0.4, f * 0.25, np.zeros(t.n, np.float32)), 1), (3, 5, 1), 9, 3))
    sky = mix(sky, rgb(196, 214, 222), cloud * smooth(hz + 0.1, 0.9, f) * 0.35)
    skyline = smooth(0.55, 0.62, sp.vnoise(q, (26, 1, 1), 5)) * 0.1 + smooth(0.5, 0.8, sp.vnoise(q, (60, 1, 1), 6)) * 0.04
    sky = mix(sky, rgb(34, 44, 54), (f < hz + skyline).astype(np.float32) * 0.9)
    ground = mix(t.fill(rgb(20, 23, 27)), rgb(58, 56, 52), smooth(0.0, hz, f))
    c = mix(ground, sky, smooth(hz - 0.012, hz + 0.012, f))
    c = mix(c, rgb(150, 176, 190), gauss(f - hz - 0.02, 0.035) * 0.35)
    c = mix(c, rgb(30, 38, 48), smooth(0.88, 1.0, f) * 0.75)
    c = mix(c, rgb(20, 24, 30), smooth(0.12, 0.0, f) * 0.6)
    skew = x * 0.9 + (y - 1.683) * 1.1

    for pos, w, k in ((-0.058, 0.014, 0.42), (-0.03, 0.004, 0.55), (0.078, 0.008, 0.2)):
        c = mix(c, rgb(226, 238, 244), (1 - smooth(w * 0.5, w, np.abs(skew - pos))) * k * smooth(0.1, 0.35, f))

    c = mix(c, np.clip(c * 1.2 + 0.03, 0, 1), smooth(0.7, 1.35, np.abs(a)) * 0.45)

    return mix(c, c * 0.5, smooth(1.3, 1.45, np.abs(a)) * 0.7)


def frame_trim(t):
    return hard(t, rgb(40, 38, 42), stable(t.name), 0.6, 0.3, 0.2)


def mask_cloth(t):
    c = tone(t, MASK, 81, 0.7)
    c *= (1 + (sp.vnoise(t.P, 330, 82) - 0.5) * 0.07)[:, None]

    if t.name == "headmask":
        front = (t.z > 0.04).astype(np.float32)
        nose = np.abs(t.x) - 0.026 - (1.655 - t.y) * 0.34
        c = line(c, nose, front * (t.y > 1.58), 0.4, 0.55, 0.0018)

        for k in range(3):
            slit = np.hypot(np.maximum(np.abs(t.x) - 0.016, 0), t.y - (1.572 + 0.011 * k))
            c = c * (1 - 0.5 * band(slit, 0.0022) * front)[:, None]

    return bevel(t, c, 0.5, 0.003, 0.2, rgb(130, 122, 124))


def rail(t):
    c = hard(t, rgb(44, 42, 45), stable(t.name), 0.62, 0.28, 0.3)

    return c * (1 - 0.45 * band(np.mod(t.z / 0.017, 1.0) * 0.017 - 0.0085, 0.0024) * (np.abs(t.FN[:, 0]) > 0.6))[:, None]


def glove(t):
    c = tone(t, GLOVE, 91, 0.8)
    palm = smooth(-0.25, -0.65, t.N[:, 1])
    c = mix(c, tone(t, PALM, 93, 0.9), palm)
    c = c * (1 - 0.25 * band(t.N[:, 1] + 0.12, 0.08))[:, None]
    c = mix(c, c * 1.45, band(t.N[:, 1] - 0.05, 0.05) * dashes(t.x + t.z, 0.01) * 0.6)

    if t.name.startswith(("finger", "thumb")):
        span = max(float(t.hi[0] - t.lo[0]), 1e-4)
        s = (np.abs(t.x) - min(abs(float(t.lo[0])), abs(float(t.hi[0])))) / span

        for at in (0.34, 0.66):
            c = c * (1 - 0.34 * gauss(s - at, 0.035))[:, None]
            c = c * (1 + 0.22 * gauss(s - at - 0.07, 0.035) * (1 - palm))[:, None]
    else:
        ax = np.abs(t.x)
        d = sp.rect(ax - 0.8, t.z + 0.067, 0.033, 0.032, 0.012)
        c = line(c, d, (t.N[:, 1] > 0.4).astype(np.float32), 0.35, 0.25, 0.0019)

    return bevel(t, c, 0.35, 0.0026)


def glove_cuff(t):
    c = nylon(t, GLOVE * 0.9, stable(t.name), 0.007, 0.45)

    return c * (1 - 0.28 * band(np.abs(t.x) - 0.728, 0.0022))[:, None]


def leather(t, color, seed):
    c = tone(t, color, seed, 1.0)
    c *= (1 + (fbm(t.P, 90, seed + 7, 2) - 0.5) * 0.07)[:, None]
    spec = np.clip(t.facet @ KEY_A, 0, 1) ** 6 + 0.6 * np.clip(t.facet @ KEY_B, 0, 1) ** 6
    c = mix(c, np.clip(c * 1.5 + 0.025, 0, 1), np.clip(spec * 0.45, 0, 1))

    return bevel(t, c, 0.5, 0.0038, 0.28)


def boot(t):
    c = leather(t, BOOT, stable(t.name[-1]) + 101)
    side = np.sign(t.mid[0])
    u = t.x - side * 0.1
    y, z = t.y, t.z

    if t.name.startswith("boot"):
        toe = z - (0.128 - 4.0 * u * u)
        c = line(c, toe, (z > 0.08).astype(np.float32), 0.36, 0.28, 0.002)
        c = mix(c, c * 1.4, band(toe - 0.009, 0.001) * dashes(u, 0.01) * (z > 0.08) * 0.7)
        heel = sp.rect(z + 0.095, y - 0.085, 0.048, 0.05, 0.026)
        c = line(c, heel, (z < -0.02).astype(np.float32), 0.3, 0.24, 0.002)

        for k, at in enumerate((0.088, 0.11)):
            d = z - at - 0.2 * u * (1 if k else -1)
            c = c * (1 - 0.22 * gauss(d, 0.0035) * (y > 0.07))[:, None]
            c = c * (1 + 0.16 * gauss(d - 0.006, 0.004) * (y > 0.07))[:, None]
    else:
        c = line(c, np.abs(u) - 0.041, (z > 0.02).astype(np.float32), 0.32, 0.24, 0.0019)
        c = line(c, u, (z < -0.02).astype(np.float32), 0.3, 0.2, 0.0019)

        for at in (0.155, 0.17):
            c = c * (1 - 0.2 * gauss(y - at - 0.2 * u, 0.0032) * (z < 0.03))[:, None]

        for k in range(5):
            r = np.hypot(np.abs(u) - 0.033, y - (0.168 + 0.026 * k))
            c = mix(c, t.fill(rgb(122, 108, 92)), band(r - 0.0042, 0.0016) * (z > 0.03) * 0.8)

    if t.name.startswith("boot"):
        flex = (z > 0.04) * smooth(0.07, 0.085, y) * (1 - smooth(0.13, 0.15, y))
        c = crease(c, y - 0.35 * np.abs(u) + 0.004 * (fbm(t.P, 30, 104, 2) - 0.5), 0.011, flex.astype(np.float32), 0.26, 0.16, 0.13)
        scuff = (z > 0.09) * smooth(0.55, 0.75, fbm(t.P, 34, 105, 2))
        c = mix(c, np.clip(c * 1.55 + 0.035, 0, 1), scuff * 0.45)
    else:
        flex = (z > 0.0) * smooth(0.12, 0.14, y) * (1 - smooth(0.2, 0.22, y))
        c = crease(c, y + 0.3 * np.abs(u) + 0.004 * (fbm(t.P, 30, 106, 2) - 0.5), 0.013, flex.astype(np.float32), 0.2, 0.12, 0.13)

    c *= (1 + (sp.vnoise(t.P, 520, 107) - 0.5) * 0.06)[:, None]
    dust = smooth(0.1, 0.03, y) * smooth(0.3, 0.7, fbm(t.P, 22, 103, 2))

    return mix(c, rgb(104, 90, 72), dust * 0.4)


def tongue(t):
    return leather(t, BOOT * 0.8, 111)


def lace(t):
    c = tone(t, LACE, stable(t.name), 0.8)

    return c * (1 + 0.14 * np.sin((t.x + t.y) * 1600))[:, None]


def boot_collar(t):
    c = nylon(t, BOOT * 0.92, stable(t.name), 0.007, 0.5, False)

    return line(c, t.y - 0.287, np.ones(t.n, np.float32), 0.35, 0.22, 0.002)


def sole(t):
    c = tone(t, SOLE, stable(t.name))
    side = (np.abs(t.FN[:, 1]) < 0.7).astype(np.float32)
    h = t.z + np.abs(t.x) * 0.8
    lug = band((np.mod(h / 0.03, 1.0) - 0.5) * 0.03, 0.0042)
    c = c * (1 - 0.5 * lug * (t.y < 0.017) * side)[:, None]
    c = line(c, t.y - 0.0285, side, 0.38, 0.3, 0.0018)
    mid = side * smooth(0.012, 0.015, t.y) * (1 - smooth(0.024, 0.027, t.y))
    c = mix(c, c * 1.38 + 0.015, mid * 0.8)
    c = line(c, t.y - 0.0125, side, 0.3, 0.12, 0.0012)
    dust = smooth(0.016, 0.0, t.y) * 0.5 + smooth(0.55, 0.8, fbm(t.P, 30, 113, 2)) * 0.2
    c = mix(c, rgb(104, 90, 72), np.clip(dust, 0, 0.55))

    return bevel(t, c, 0.55, 0.004)


def holster(t):
    c = hard(t, HOLSTER, stable(t.name), 0.62, 0.24, 0.35)
    u, v, face, hu, hv = frame_of(t)
    d = sp.rect(u, v, hu * 0.55, hv * 0.62, 0.012)

    return line(c, d, face, 0.32, 0.24, 0.0022)


def platform(t):
    c = nylon(t, STRAP * 0.92, stable(t.name), 0.01, 0.45)
    u, v, face, hu, hv = frame_of(t)

    return molle(t, c, u, t.lo[1] + 0.01, t.hi[1] - 0.012, face, 0.04, 0.022)


def grip(t):
    c = tone(t, rgb(40, 37, 37), 121)
    c *= (1 + 0.2 * smooth(0.5, 0.7, sp.vnoise(t.P, 250, 122)) - 0.08)[:, None]

    return bevel(t, c, 0.55)


def metal(t):
    c = tone(t, METAL, stable(t.name), 0.7)
    c = mix(c, rgb(190, 184, 176), np.clip(t.facet @ KEY_A, 0, 1) ** 5 * 0.4)

    return bevel(t, c, 0.75, 0.0028)


def dark_rubber(t):
    return hard(t, rgb(34, 32, 34), stable(t.name), 0.5, 0.2, 0.15)


RULES = (
    ("body_low", uniform),
    ("plate", plate),
    ("cummer", cummer),
    ("strapbuckle", buckle),
    ("strap", shoulder),
    ("belt", belt),
    ("buckle", buckle),
    ("legbuckle", leg_buckle),
    ("legstrap", lambda t: webbing(t, STRAP, stable(t.name))),
    ("kneestrap", lambda t: webbing(t, STRAP * 0.84, stable(t.name))),
    ("hanger", lambda t: webbing(t, STRAP * 0.92, stable(t.name))),
    ("drag", lambda t: webbing(t, WEB * 0.85, 131)),
    ("platform", platform),
    ("holster", holster),
    ("grip", grip),
    ("slide_end", metal),
    ("kneecap", knee_cap),
    ("kneesoft", knee_soft),
    ("elbow", lambda t: hard(t, rgb(66, 59, 54), stable(t.name), 0.65, 0.22, 0.4)),
    ("shoulderpad", shoulder_pad),
    ("sleevepatch", sleeve_patch),
    ("headmask", mask_cloth),
    ("head", mask_cloth),
    ("helmet_top", lambda t: nylon(t, WEB * 0.9, 133, 0.006, 0.45)),
    ("helmet", helmet),
    ("visor_arm", frame_trim),
    ("visor_gasket", frame_trim),
    ("visor_rim", frame_trim),
    ("visor", visor),
    ("cup", ear_cup),
    ("rail", rail),
    ("shroud", frame_trim),
    ("antenna", dark_rubber),
    ("radio_body", dark_rubber),
    ("knuckle", dark_rubber),
    ("gtab", lambda t: hard(t, rgb(116, 94, 70), stable(t.name), 0.6, 0.15, 0.2)),
    ("gcuff", glove_cuff),
    ("finger", glove),
    ("thumb", glove),
    ("thenar", glove),
    ("palm", glove),
    ("lod2_mitt", glove),
    ("boottongue", tongue),
    ("bootlace", lace),
    ("bootcollar", boot_collar),
    ("boot", boot),
    ("shaft", boot),
    ("sole", sole),
)


def painter(name):
    if name.endswith("_tab"):
        return latch

    if name.endswith("_flap"):
        return flap

    for prefix, fn in RULES:
        if name.startswith(prefix):
            return fn

    return pouch


FLAT = ("visor", "bootlace")


def limb_axis(t):
    axis = np.zeros((t.n, 3), np.float32)
    arm = (np.abs(t.x) > 0.2) & (t.y > 1.3)
    axis[arm, 0] = 1.0
    axis[~arm, 1] = 1.0

    return axis


def damp(n, axis, k):
    n = n - axis * ((n * axis).sum(1) * (1 - k))[:, None]

    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-6)[:, None]


def finish(t, c):
    cloth = t.name.startswith("body_low")
    facet = damp(t.facet, limb_axis(t), 0.4) if cloth else t.facet
    key = np.maximum(facet @ KEY_A, (facet @ KEY_B) * 0.86)
    amount = 0.56 if t.name.startswith("body_low") else 0.38

    if t.name.startswith(FLAT):
        amount = 0.12

    light = 1 - amount * 0.5 + amount * smooth(-0.25, 1.0, key) + 0.05 * facet[:, 1]
    ao = smooth(0.06, 0.9, t.ao)
    contact = smooth(0.08, 0.95, t.contact)
    floor = 0.66 if t.name.startswith(("legstrap", "kneestrap", "belt")) else 0.74 if cloth else 0.58

    if t.name.startswith(("visor", "bootlace", "kneecap", "cup")):
        floor = 0.8

    if not cloth and not t.name.startswith(FLAT):
        ao = ao ** 1.35
        floor -= 0.08

    shade = (floor + (1 - floor) * ao) * (0.72 + 0.28 * contact)
    cool = np.array((0.9, 0.93, 1.08), np.float32)
    dn = t.FN - t.N

    if cloth:
        axis = limb_axis(t)
        dn = dn - axis * ((dn * axis).sum(1) * 0.65)[:, None]

    crisp = dn @ KEY_A + 0.7 * (dn @ KEY_B) + 0.5 * dn[:, 1]
    light = light * (1 + np.clip(crisp, -0.4, 0.4) * (0.36 if t.name.startswith("body_low") else 0.0 if t.name.startswith("kneecap") else 0.3))
    c = c * (light * shade)[:, None] * mix(np.ones((t.n, 3), np.float32), np.broadcast_to(cool, (t.n, 3)), np.clip((1.04 - light * shade) * 1.2, 0, 1))
    warm = np.array((1.06, 1.0, 0.93), np.float32)
    c = c * mix(np.ones((t.n, 3), np.float32), np.broadcast_to(warm, (t.n, 3)), smooth(0.55, 1.0, key))

    if not cloth and not t.name.startswith(FLAT + ("visor",)):
        rim = gauss(t.d, 0.0026) * smooth(-0.3, 0.7, t.up) * smooth(0.25, 0.7, ao)
        c = mix(c, np.clip(c * 1.4 + 0.035, 0, 1), rim * 0.5)
        c = c * (1 + 0.08 * np.clip(facet[:, 1], 0, 1))[:, None]

    return np.clip(c * (0.93 + 0.13 * smooth(0.15, 1.75, t.y))[:, None], 0, 1)


def edges(P, tris, angle):
    q = P[tris]
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    keys = {}
    ids = np.array([keys.setdefault(tuple(np.round(p, 5)), len(keys)) for p in P[tris.ravel()]]).reshape(-1, 3)
    table = {}

    for f in range(len(tris)):
        for i in range(3):
            a, b = ids[f, i], ids[f, (i + 1) % 3]
            table.setdefault((min(a, b), max(a, b)), []).append((f, i, (i + 2) % 3))

    out = ([], [], []), ([], [], [])
    limit = math.cos(math.radians(angle))

    for use in table.values():
        f, i, _ = use[0]
        a, b = q[f, i], q[f, (i + 1) % 3]
        kind = 0

        if len(use) == 2:
            g, _, og = use[1]

            if float(fn[f] @ fn[g]) > limit:
                continue

            if float(fn[f] @ (q[g, og] - a)) > 1e-5:
                kind = 1

        out[kind][0].append(a)
        out[kind][1].append(b)
        out[kind][2].append(float(np.clip((fn[f][1] + fn[use[-1][0]][1]) / 2, -1, 1)))

    return [(np.array(a, np.float32).reshape(-1, 3), np.array(b, np.float32).reshape(-1, 3), np.array(u, np.float32)) for a, b, u in out]


UNIFORM_PREFIX = "body_low"


def mask_of(name):
    if name.startswith(UNIFORM_PREFIX):
        return 0

    return original_mask(name)


original_mask = sp.mask_of
sp.mask_of = mask_of


def body():
    sp.PARTS = os.path.join(MODEL, "parts.json")
    doc, blob = sp.read(os.path.join(MODEL, "swat.glb"))
    prim = doc["meshes"][0]["primitives"][0]
    P = sp.accessor(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
    N = sp.accessor(doc, blob, prim["attributes"]["NORMAL"]).astype(np.float32)
    uv = sp.accessor(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
    tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    res = SIZE * SS
    tid, bary = sp.raster(uv, tris, res)
    names, face_part = sp.part_names(uv, tris)
    lifted = np.flatnonzero([n.startswith(swat3_head.PARTS) for n in names])
    P[np.unique(tris[np.isin(face_part, lifted)]), 1] -= swat3_head.LIFT
    ao_map = np.load(os.path.join(WORK, "ao.npy")).astype(np.float32)
    contact_map = np.load(os.path.join(WORK, "contact.npy")).astype(np.float32)
    q = P[tris]
    cross = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    face_n = (cross / np.maximum(area * 2, 1e-12)[:, None]).astype(np.float32)
    flip = np.sign((face_n * N[tris].mean(1)).sum(1))
    face_n *= np.where(flip == 0, 1, flip)[:, None].astype(np.float32)
    canvas = np.zeros((res, res, 3), np.float32)
    flat = tid.ravel()
    covered = np.flatnonzero(flat >= 0)
    owner = face_part[flat[covered]]
    order = np.argsort(owner, kind="stable")
    covered, owner = covered[order], owner[order]
    starts = np.searchsorted(owner, np.arange(len(names) + 1))

    for k, name in enumerate(names):
        corners = P[tris[face_part == k].ravel()]

        if len(corners):
            BOUNDS[name] = (corners.min(0), corners.max(0))

    for k, name in enumerate(names):
        pix = covered[starts[k] : starts[k + 1]]

        if len(pix) == 0:
            continue

        faces = np.flatnonzero(face_part == k)
        ridge, valley = edges(P, tris[faces], 24 if name.startswith("body_low") else 25)
        corners = P[tris[faces].ravel()]

        for chunk in np.array_split(pix, max(1, len(pix) // 500_000 + 1)):
            f = flat[chunk]
            b = bary.reshape(-1, 2)[chunk]
            w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
            pos = (P[tris[f]] * w[..., None]).sum(1)
            nor = (N[tris[f]] * w[..., None]).sum(1)
            nor /= np.maximum(np.linalg.norm(nor, axis=1), 1e-6)[:, None]
            tex = np.stack(((chunk % res + 0.5) / res, (chunk // res + 0.5) / res), 1)
            t = Texels(name, pos, nor, face_n[f], sp.bilinear(ao_map, tex), sp.bilinear(contact_map, tex), area[f].astype(np.float32), ridge, valley, corners.min(0), corners.max(0))
            canvas.reshape(-1, 3)[chunk] = finish(t, painter(name)(t))

    out = sp.downsample(canvas, (tid >= 0).astype(np.float32), SIZE)
    im = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.UnsharpMask(radius=0.8, percent=40, threshold=1))
    im.save(os.path.join(OUT, "swat_base.png"))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=int(os.environ.get("JQ", "88")), optimize=True, subsampling=0)
    data = buf.getvalue()
    sp.replace_image(os.path.join(MODEL, "swat.glb"), os.path.join(OUT, "swat.glb"), data)

    for name in ("swat.lod1.glb", "swat.lod2.glb"):
        strip_image(os.path.join(MODEL, name), os.path.join(OUT, name))

    soften.run(OUT, os.path.join(MODEL, "parts.json"), 0.45, "swat")

    decoded = Image.open(io.BytesIO(data))
    sp.etc(decoded, os.path.join(OUT, "swat.m1.etc"), 1024)
    means = sp.mask(decoded, os.path.join(OUT, "swat.mask"))
    means[1] *= 1.12
    open(os.path.join(OUT, "swat.parts"), "wb").write(struct.pack("<3f", *means))
    print("BODY jpeg", len(data), "means", [round(m, 4) for m in means])


def strip_image(src, dst):
    sp.replace_image(src, dst, b"")
    doc, blob = sp.read(dst)
    view = doc["images"][0]["bufferView"]

    for key in ("images", "textures", "samplers"):
        doc.pop(key, None)

    for m in doc.get("materials", []):
        m.get("pbrMetallicRoughness", {}).pop("baseColorTexture", None)

    out = bytearray()
    views = []
    remap = {}

    for i, v in enumerate(doc["bufferViews"]):
        if i == view:
            continue

        chunk = blob[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]]

        while len(out) % 4:
            out.append(0)

        remap[i] = len(views)
        views.append({**v, "byteOffset": len(out)})
        out += chunk

    for a in doc["accessors"]:
        a["bufferView"] = remap[a["bufferView"]]

    while len(out) % 4:
        out.append(0)

    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(out)}]
    save(dst, doc, bytes(out))


def save(path, doc, blob):
    import json

    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 28 + len(js) + len(blob)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


def hands():
    import swat_hands

    sp.UNIFORM = CLOTH
    sp.UNIFORM_DEEP = CLOTH_COOL * 0.86
    sp.UNIFORM_FADE = CLOTH_WARM * 1.12
    sp.UNIFORM_LIGHT = rgb(126, 120, 126)
    sp.SEAM = rgb(112, 106, 114)
    sp.GLOVE = GLOVE
    sp.SUEDE = PALM
    sp.LEGWEB = STRAP
    sp.BUCKLE = BUCKLE
    sp.THREAD = rgb(118, 100, 80)
    swat_hands.main(OUT, sp.HANDS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)

    if "hands" not in sys.argv[1:]:
        body()

    if "body" not in sys.argv[1:]:
        hands()
