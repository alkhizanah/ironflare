import json
import math
import os

import numpy as np
from PIL import Image, ImageFilter

import swat_paint as sp

RES = 1024
SS = 2
FINGERS = ("index", "middle", "ring", "pinky", "thumb")


class Tube(sp.Part):
    def __init__(self, name, u, v, ppm, px, py):
        self.name = name
        self.u = u.ravel().astype(np.float32)
        self.v = v.ravel().astype(np.float32)
        self.n = len(self.u)
        self.w = px / ppm
        self.h = py / ppm
        radius = self.w / math.tau
        a = self.u * math.tau
        self.P = np.stack((radius * np.sin(a), self.v * self.h, radius * np.cos(a)), 1).astype(np.float32) + np.float32(sp.stable(name) * 0.013)
        self.N = np.stack((np.sin(a) * 0.7, np.cos(a), np.sin(a) * 0.5), 1).astype(np.float32)
        self.N /= np.linalg.norm(self.N, axis=1)[:, None]
        self.FN = self.N
        self.x, self.y, self.z = self.P[:, 0], self.P[:, 1], self.P[:, 2]
        self.s = self.v * self.h
        self.c = (np.mod(self.u + 0.5, 1.0) - 0.5) * self.w
        self.palm = (np.mod(self.u, 1.0) - 0.5) * self.w
        self.area = np.full(self.n, 1.0, np.float32)
        self.d = np.minimum(self.s, self.h - self.s)
        self.along = self.u * self.w
        self.up = np.zeros(self.n, np.float32)


def glove_base(t, palm_mask):
    c = t.fill(sp.GLOVE * 1.08)
    c *= (0.86 + 0.28 * sp.fbm(t.P, 60, 301))[:, None]
    knit = np.sin(t.c * 3300) * np.sin(t.s * 3300)
    c *= (1 + 0.09 * knit + (sp.vnoise(t.P, 900, 302) - 0.5) * 0.2)[:, None]
    c = sp.mix(c, sp.rgb(86, 87, 90), t.spec(4) * 0.3)
    suede = t.fill(sp.SUEDE * 1.04) * (0.84 + 0.32 * sp.fbm(t.P, 110, 303))[:, None] * sp.grain(t.P, 1100, 304, 0.16)[:, None]
    suede = sp.mix(suede, sp.SUEDE * 0.62, sp.smooth(0.5, 0.78, sp.fbm(t.P, 48, 305)) * 0.5)

    return sp.mix(c, suede, palm_mask), suede


def grip(t, c, mask):
    pitch = 0.0052
    row = np.floor(t.s / pitch)
    gx = np.mod(t.palm / pitch + 0.5 * np.mod(row, 2), 1.0) - 0.5
    gy = np.mod(t.s / pitch, 1.0) - 0.5
    r = np.hypot(gx, gy) * pitch
    dot = (1 - sp.smooth(0.0011, 0.0017, r)) * mask
    lift = sp.gauss(np.hypot(gx * pitch, gy * pitch - 0.0007), 0.0007) * mask
    c = sp.mix(c, c * 0.58, dot)

    return c * (1 + 0.28 * lift)[:, None]


def finger(t):
    w, h = t.w, t.h
    side = np.abs(t.palm)
    palm = 1 - sp.smooth(0.21 * w, 0.23 * w, side)
    c, suede = glove_base(t, palm)
    c = grip(t, c, palm * (t.v > 0.12) * (t.v < 0.9))

    for at, sign in ((0.25, 1), (0.75, -1)):
        d = (t.u - at) * w
        c = sp.seam_line(c, d * sign, t.s, np.ones(t.n, np.float32), False)
        c = sp.mix(c, sp.THREAD, sp.band(d * sign - 0.0034, 0.00055) * sp.dashes(t.s, 0.0042) * 0.5)

    back = sp.band(t.c, 0.19 * w, 0.002)
    plate = sp.rect(t.c, t.s - 0.27 * h, 0.13 * w, 0.12 * h, 0.004)
    inside = 1 - sp.smooth(-0.0004, 0.0004, plate)
    top = sp.hardshell(t, sp.rgb(50, 50, 48), sp.HARD_EDGE, 311, 0.35, 0.0, 0.18)
    top = sp.mix(top, sp.HARD_EDGE, sp.gauss(t.s - (0.385 * h), 0.0016) * 0.8)
    c = c * (1 - 0.45 * sp.gauss(plate - 0.0016, 0.0013))[:, None]
    c = sp.mix(c, top, inside)
    c = sp.mix(c, sp.THREAD, sp.band(plate + 0.0024, 0.0005) * sp.dashes(t.s + t.c, 0.004) * 0.55)

    for k, at in enumerate((0.48, 0.69)):
        wob = 0.0012 * np.sin(t.u * math.tau * 2 + k)
        for off, amp in ((0.0, 1.0), (0.034, 0.65), (-0.03, 0.55)):
            d = t.s - (at + off) * h + wob
            c = c * (1 - 0.42 * amp * sp.gauss(d, 0.0013) * back)[:, None]
            c = sp.mix(c, sp.rgb(100, 99, 96), sp.gauss(d - 0.0024, 0.0017) * back * 0.4 * amp)

    tip_at = 0.8 if t.name != "thumb" else 0.76
    tip = sp.smooth(tip_at * h - 0.0005, tip_at * h + 0.0005, t.s) * (1 - palm)
    c = sp.mix(c, suede * 0.96, tip)
    c = sp.seam_line(c, t.s - tip_at * h, t.c, (1 - palm), False)

    for at in (0.45, 0.68):
        c = c * (1 - 0.3 * sp.gauss(t.s - at * h, 0.0014) * palm)[:, None]
        c = c * (1 + 0.14 * sp.gauss(t.s - at * h - 0.003, 0.002) * palm)[:, None]

    return c * (0.9 + 0.14 * sp.smooth(0.0, 0.3, t.v))[:, None]


def palm(t):
    w, h = t.w, t.h
    mask = 1 - sp.smooth(0.215 * w, 0.23 * w, np.abs(t.palm))
    c, suede = glove_base(t, mask)
    reinforce = sp.rect(t.palm, t.s - 0.49 * h, 0.17 * w, 0.37 * h, 0.01)
    m = (np.abs(t.palm) < 0.24 * w).astype(np.float32)
    c = sp.panel(c, reinforce, t.s + t.palm, m, suede * 0.86, sp.THREAD * 1.1, 0.26)
    c = sp.panel(c, reinforce + 0.006, t.s - t.palm, m, None, sp.THREAD, 0.0)
    c = grip(t, c, (reinforce < -0.011).astype(np.float32))

    for k, at in enumerate((0.34, 0.6)):
        d = t.s - at * h - 0.18 * t.palm
        c = c * (1 - 0.26 * sp.gauss(d, 0.0025) * mask)[:, None]
        c = c * (1 + 0.15 * sp.gauss(d - 0.0045, 0.0035) * mask)[:, None]

    for at, sign in ((0.25, 1), (0.75, -1)):
        c = sp.seam_line(c, (t.u - at) * w * sign, t.s, (t.v < 0.92).astype(np.float32), False)

    stretch = sp.rect(t.c, t.s - 0.375 * h, 0.115 * w, 0.185 * h, 0.012)
    back = (np.abs(t.c) < 0.2 * w).astype(np.float32)
    mesh = t.fill(sp.rgb(43, 44, 47)) * (1 + 0.28 * np.sin(t.c * 2500) * np.sin(t.s * 2500) + (sp.vnoise(t.P, 800, 321) - 0.5) * 0.2)[:, None]
    c = sp.panel(c, stretch, t.s + t.c, back, mesh, sp.THREAD, 0.3)
    knuckles = sp.gauss(t.s - 0.86 * h, 0.006) * back
    c = sp.mix(c, sp.rgb(88, 88, 86), knuckles * 0.45)
    c = c * (1 - 0.35 * sp.gauss(t.s - 0.74 * h, 0.0018) * back)[:, None]

    return sp.mix(c, sp.THREAD, sp.band(t.s - 0.715 * h, 0.0005) * sp.dashes(t.c, 0.0042) * back * 0.55)


def pad(t):
    c = sp.hardshell(t, sp.rgb(58, 58, 54), sp.HARD_EDGE * 1.05, 331, 0.32, 0.0, 0.45)
    top = (np.abs(t.c) < 0.31 * t.w).astype(np.float32)

    for at in (0.27, 0.5, 0.73):
        d = t.s - at * t.h
        c = c * (1 - 0.5 * sp.gauss(d, 0.0016) * top)[:, None]
        c = sp.mix(c, sp.HARD_EDGE, sp.gauss(d + 0.0028, 0.0013) * top * 0.65)
        c = sp.mix(c, sp.HARD_EDGE, sp.gauss(d - 0.0095, 0.006) * top * 0.2)

    edge = np.abs(np.abs(t.c) - 0.3 * t.w)
    c = sp.mix(c, sp.HARD_EDGE, sp.gauss(edge, 0.0016) * 0.5)
    c = c * (1 - 0.4 * sp.gauss(np.abs(t.c) - 0.34 * t.w, 0.0018))[:, None]

    return sp.mix(c, sp.DUST * 0.8, sp.smooth(0.55, 0.78, sp.fbm(t.P, 120, 332)) * 0.3)


def tab(t):
    c = t.fill(sp.rgb(122, 115, 98)) * (0.84 + 0.32 * sp.vnoise(t.P, 1000, 341))[:, None]
    m = np.ones(t.n, np.float32)
    d = sp.rect(t.c, t.s - 0.5 * t.h, 0.3 * t.w, 0.36 * t.h, 0.003)
    c = sp.panel(c, d, t.c + t.s, m, c * 1.1, sp.rgb(66, 62, 52), 0.25)

    return c * (0.86 + 0.26 * t.v)[:, None]


def cuff(t):
    c = sp.cordura(t, sp.rgb(36, 36, 35), 351, bind=False, stitch=False)
    ribs = np.sin(t.c * math.tau / 0.0058)
    c *= (1 + 0.1 * ribs)[:, None]

    for at, sign in ((0.12, -1), (0.88, 1)):
        d = (t.s - at * t.h) * sign
        c = sp.seam_line(c, d, t.c, np.ones(t.n, np.float32), False)
        c = sp.mix(c, sp.THREAD, sp.band(d + 0.0036, 0.00055) * sp.dashes(t.c, 0.0042) * 0.7)

    c = sp.seam_line(c, (t.u - 0.5) * t.w, t.s, ((t.v > 0.12) & (t.v < 0.88)).astype(np.float32), False)

    return sp.mix(c, sp.NYLON_EDGE, sp.gauss(t.s - 0.96 * t.h, 0.0028) * 0.55)


def strap(t):
    c = sp.webbing(t, sp.LEGWEB * 0.9, 361, False)
    c *= (1 + (sp.vnoise(t.P, 1000, 362) - 0.5) * 0.24)[:, None]

    for at in (0.18, 0.82):
        c = c * (1 - 0.3 * sp.gauss(t.s - at * t.h, 0.0012))[:, None]
        c = sp.mix(c, sp.THREAD * 1.1, sp.band(t.s - at * t.h, 0.00055) * sp.dashes(t.u * t.w, 0.0042) * 0.8)

    c = c * (0.8 + 0.36 * t.v)[:, None]
    buckle = sp.rect(t.c - 0.12 * t.w, t.s - 0.5 * t.h, 0.011, 0.42 * t.h, 0.002)
    inside = 1 - sp.smooth(-0.0004, 0.0004, buckle)
    plastic = sp.hardshell(t, sp.BUCKLE * 0.9, sp.rgb(180, 172, 152), 363, 0.3, 0.0, 0.3)

    return sp.mix(c, plastic, inside)


def sleeve(t):
    c = t.fill(sp.UNIFORM)
    c = sp.mix(c, sp.UNIFORM_DEEP, sp.smooth(0.4, 0.72, sp.fbm(t.P, 16, 371)))
    c = sp.mix(c, sp.UNIFORM_FADE, sp.smooth(0.52, 0.82, sp.fbm(t.P, 23, 372)) * 0.55)
    c *= (1 + (sp.fbm(t.P, 90, 373) - 0.5) * 0.16 + (sp.vnoise(t.P, 700, 374) - 0.5) * 0.14)[:, None]
    grid = np.maximum(sp.band(np.mod(t.c, 0.0095) - 0.00475, 0.0006, 0.0007), sp.band(np.mod(t.s, 0.0095) - 0.00475, 0.0006, 0.0007))
    c *= (1 + 0.09 * grid)[:, None]
    shade = np.zeros(t.n, np.float32)
    wob = (sp.fbm(t.P, 40, 375, 2) - 0.5) * 0.016
    folds = (
        (0.095, 0.15, 1.9, 0.0042, 0.36, 0.12),
        (0.128, -0.3, 1.5, 0.0052, 0.32, -0.22),
        (0.168, 0.35, 1.2, 0.0058, 0.34, 0.28),
        (0.215, -0.15, 1.8, 0.0065, 0.26, -0.18),
        (0.275, 0.25, 1.1, 0.008, 0.3, 0.45),
        (0.35, -0.35, 1.3, 0.009, 0.24, -0.5),
        (0.46, 0.1, 1.2, 0.011, 0.28, 0.55),
        (0.6, -0.2, 1.4, 0.013, 0.22, -0.4),
        (0.76, 0.3, 1.2, 0.016, 0.2, 0.35),
    )
    angle = (np.mod(t.u + 0.5, 1.0) - 0.5) * math.tau

    for k, (at, th0, spread, width, strength, tilt) in enumerate(folds):
        shade += sp.crease(t.s, angle, t.w / math.tau, at * t.h, th0, spread, width * 0.9, strength, tilt, wob)
        shade += sp.crease(t.s, angle, t.w / math.tau, (at + 0.022) * t.h, th0 + 2.7, spread * 0.8, width, strength * 0.65, -tilt, wob)

    soft = sp.fbm(t.P * np.array((1.0, 2.6, 1.0), np.float32), 28, 376, 2)
    soft_up = sp.fbm((t.P + np.array((0, 0.007, 0), np.float32)) * np.array((1.0, 2.6, 1.0), np.float32), 28, 376, 2)
    shade = np.clip(shade * 1.3 + (soft - soft_up) * 0.85, -0.5, 0.42)
    c = np.where((shade < 0)[:, None], c * (1 + shade[:, None] * np.array((1.12, 1.07, 0.88), np.float32)), sp.mix(c, sp.UNIFORM_LIGHT, np.clip(shade * 1.35, 0, 1)))
    m = np.ones(t.n, np.float32)
    c = sp.seam_line(c, t.c, t.s, (t.v > 0.065).astype(np.float32), True)
    band = 1 - sp.smooth(0.052 * t.h, 0.056 * t.h, t.s)
    c = sp.mix(c, c * 0.8, band)
    c = sp.seam_line(c, t.s - 0.056 * t.h, t.c, m, True)
    c = sp.mix(c, sp.UNIFORM_LIGHT, sp.gauss(t.s - 0.012 * t.h, 0.0022) * 0.55)
    tab_d = sp.rect(t.c - 0.14 * t.w, t.s - 0.03 * t.h, 0.028, 0.018 * t.h, 0.004)
    c = sp.panel(c, tab_d, t.c, m, t.fill(sp.rgb(47, 52, 63)) * sp.grain(t.P, 900, 377, 0.18)[:, None], sp.UNIFORM_LIGHT, 0.28)
    c = sp.mix(c, sp.UNIFORM_FADE, sp.smooth(0.3, 0.95, t.N[:, 1]) * (0.06 + 0.16 * sp.fbm(t.P, 50, 378)))

    return c * np.array((0.86, 0.87, 0.9), np.float32)


PAINT = {"sleeve": sleeve, "palm": palm, "pad": pad, "tab": tab, "cuff": cuff, "strap": strap, **{f: finger for f in FINGERS}}


def main(out, work):
    rects = json.load(open(os.path.join(work, "rects.json")))
    size = RES * SS
    ao_img = Image.open(os.path.join(work, "ao.png")).convert("L").resize((size, size), Image.BILINEAR)
    ao = np.asarray(ao_img.filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255.0
    canvas = np.zeros((size, size, 3), np.float32)
    cover = np.zeros((size, size), np.float32)
    pad_px = 6 * SS

    for name, (x, y, w, h) in rects.items():
        x0, x1 = int(round(x * size)), int(round((x + w) * size))
        y0, y1 = int(round((1 - y - h) * size)), int(round((1 - y) * size))
        cx0, cx1 = max(0, x0 - pad_px), min(size, x1 + pad_px)
        cy0, cy1 = max(0, y0 - pad_px), min(size, y1 + pad_px)
        ys, xs = np.mgrid[cy0:cy1, cx0:cx1]
        u = (xs - x0 + 0.5) / (x1 - x0)
        v = np.clip(1 - (ys - y0 + 0.5) / (y1 - y0), 0, 1)
        ppm = (930 if name == "sleeve" else 1500) * SS
        t = Tube(name, u, v, ppm, x1 - x0, y1 - y0)
        c = PAINT[name](t)
        a = ao[cy0:cy1, cx0:cx1].ravel()

        if name != "sleeve":
            grime = sp.smooth(0.85, 0.35, a) * sp.smooth(0.4, 0.75, sp.fbm(t.P, 70, 391, 2))
            c = sp.mix(c, c * 0.72 + sp.DUST * 0.22, grime * 0.5)
            rub = sp.smooth(0.6, 0.82, sp.fbm(t.P, 140, 392, 2)) * sp.smooth(0.2, 0.9, t.N[:, 1])
            c = sp.mix(c, np.clip(c * 1.35 + 0.025, 0, 1), rub * 0.35)
        else:
            stretch = np.array((1.0, 2.4, 1.0), np.float32)
            relief = sp.fbm(t.P * stretch, 30, 394, 2) - sp.fbm((t.P + np.array((0.0, 0.006, 0.0), np.float32)) * stretch, 30, 394, 2)
            c = c * (1 + np.clip(relief * 1.4, -0.16, 0.16))[:, None]
            dust = sp.smooth(0.25, 0.0, t.v) * sp.smooth(0.45, 0.8, sp.fbm(t.P, 30, 393, 2))
            c = sp.mix(c, c * 0.85 + sp.DUST * 0.2, dust * 0.4)
        floor = 0.7 if name == "sleeve" else 0.64
        shade = floor + (1 - floor) * sp.smooth(0.1, 0.95, a)
        c = c * shade[:, None] * (0.93 + 0.14 * sp.smooth(-0.8, 0.9, t.N[:, 1]))[:, None]
        canvas[cy0:cy1, cx0:cx1] = np.clip(c, 0, 1).reshape(cy1 - cy0, cx1 - cx0, 3)
        cover[cy0:cy1, cx0:cx1] = 1

    img = sp.downsample(canvas, cover, RES)
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    im = im.filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=1))
    im.save(os.path.join(out, "vmhands_swat.png"))
    im.save(os.path.join(out, "vmhands_swat.jpg"), quality=90, subsampling=0)
    sp.etc(Image.open(os.path.join(out, "vmhands_swat.jpg")), os.path.join(out, "vmhands_swat.etc"), RES)
    print("HANDS", os.path.getsize(os.path.join(out, "vmhands_swat.jpg")))
