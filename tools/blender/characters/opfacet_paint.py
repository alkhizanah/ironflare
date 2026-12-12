import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
from opaint import KEY_A, KEY_B, band, bevel, dashes, fbm, gauss, hard, line, mix, nylon, rect, rgb, smooth, stable, stitch, tone, vnoise


def hashed(t, seed, scale=311.0):
    q = np.round(t.FN * scale).astype(np.float64)
    v = np.sin(q[:, 0] * 127.1 + q[:, 1] * 311.7 + q[:, 2] * 74.7 + seed * 13.13) * 43758.5453

    return (v - np.floor(v)).astype(np.float32)


def facets(t, c, seed, jitter=0.16, light=0.2, tint=0.06):
    r = hashed(t, seed)
    key = np.clip(t.FN @ KEY_A, -1, 1) * 0.65 + np.clip(t.FN @ KEY_B, -1, 1) * 0.35
    c = c * (1 + (r - 0.5) * jitter + (key - 0.25) * light)[:, None]
    shift = (hashed(t, seed + 7) - 0.5) * tint

    return c * (1 + shift[:, None] * np.array((1.0, 0.0, -1.0), np.float32))


def folds(t, c, light, seed, strength=1.0):
    stretch = np.array((1.0, 2.7, 1.0), np.float32)
    near = fbm(t.P * stretch, 27, seed + 21, 2)
    near_up = fbm((t.P + np.array((0.0015, 0.007, 0.0), np.float32)) * stretch, 27, seed + 21, 2)
    slant = np.array((1.9, 1.9, 1.2), np.float32)
    far = fbm(t.P * slant, 9.5, seed + 23, 2)
    far_up = fbm((t.P + np.array((0.008, 0.012, 0.0), np.float32)) * slant, 9.5, seed + 23, 2)
    d = np.clip(((near - near_up) * 0.34 + (far - far_up) * 0.95) * strength, -0.26, 0.26)

    return np.where((d < 0)[:, None], c * (1 + d[:, None] * np.array((1.1, 1.04, 0.86), np.float32)), mix(c, np.clip(light * 1.12, 0, 1), np.clip(d * 1.5, 0, 1)))


def body_folds(t, c, seed):
    if not t.name.startswith("body_low"):
        return op.s3.weave(t, c, 0.8, seed + 40)

    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    side = np.where(x >= 0, 1.0, -1.0)
    lx = (x - side * 0.1) * side
    lm, am = leg.astype(np.float32), arm.astype(np.float32)
    base_crease = op.s3.crease
    crease = lambda c, f, sp_, m, d=0.22, l=0.12, w=0.16: base_crease(c, f, sp_, m, d * 1.3, l * 1.3, w)
    c = op.s3.weave(t, c, 1.0, seed + 40)
    jitter = (fbm(t.P, 9, seed + 41, 2) - 0.5).astype(np.float32)
    broken = smooth(0.32, 0.62, fbm(t.P, 16, seed + 42, 2))
    boot = lm * smooth(0.262, 0.292, y) * (1 - smooth(0.37, 0.43, y))
    c = crease(c, y + 0.03 * np.sin(th * 1.6 + side) + 0.016 * np.sin(th * 4.2 + 2 * side) + 0.045 * jitter, 0.042, boot * broken, 0.3, 0.14, 0.12)
    knee_back = lm * smooth(2.1, 2.6, np.abs(th)) * smooth(0.49, 0.51, y) * (1 - smooth(0.565, 0.59, y))
    c = crease(c, y + 0.022 * (np.abs(th) - math.pi) ** 2 + 0.02 * jitter, 0.027, knee_back, 0.2, 0.08, 0.13)
    whisker = lm * smooth(1.5, 0.6, np.abs(th)) * smooth(0.7, 0.76, y) * (1 - smooth(0.86, 0.9, y))
    c = crease(c, y * 0.72 + lx * 0.7 + 0.02 * jitter, 0.034, whisker * smooth(0.0, 0.05, -lx + 0.06) * broken, 0.16, 0.08, 0.13)
    elbow_in = am * (1 - smooth(0.04, 0.075, np.abs(ax - 0.47))) * smooth(-0.4, 0.6, -np.cos(ath + 0.4))
    c = crease(c, ax + 0.016 * np.sin(ath * 2.0) + 0.01 * jitter, 0.017, elbow_in, 0.28, 0.12, 0.14)
    cuff = am * smooth(0.58, 0.61, ax) * (1 - smooth(0.66, 0.672, ax))
    c = crease(c, ax + 0.012 * np.sin(ath * 3.0 + 1.0) + 0.008 * jitter, 0.019, cuff, 0.24, 0.1, 0.15)
    upper = am * smooth(0.2, 0.25, ax) * (1 - smooth(0.36, 0.4, ax))
    c = crease(c, ax * 0.8 + (y - 1.438) * 0.6 + 0.012 * jitter, 0.03, upper, 0.14, 0.08, 0.16)
    waist = (torso * smooth(0.97, 0.99, y) * (1 - smooth(1.035, 1.05, y))).astype(np.float32)
    c = crease(c, y + 0.006 * np.sin(x * 34 + z * 20) + 0.004 * jitter, 0.016, waist, 0.16, 0.08, 0.16)
    rub = smooth(0.55, 0.8, fbm(t.P, 20, seed + 43, 2)) * np.clip(gauss(t.d, 0.006) * 1.2, 0, 1)
    c = mix(c, np.clip(c * 1.28 + 0.01, 0, 1), rub * 0.45)
    splash = smooth(0.36, 0.27, y) * smooth(0.6, 0.72, vnoise(t.P, 160, seed + 44)) * 0.22 * lm

    return mix(c, np.clip(c * 1.25 + np.array((0.05, 0.04, 0.025), np.float32), 0, 1), splash)


def cloth(t, base, deep, light, seed, jitter=0.17, facet_light=0.22, dust=None):
    c = t.fill(base)
    c = mix(c, deep, smooth(0.40, 0.70, fbm(t.P, 4.2, seed, 2)) * 0.7)
    c = mix(c, light, smooth(0.52, 0.80, fbm(t.P, 6.0, seed + 1, 2)) * 0.6)
    warm = base * np.array((1.14, 1.0, 0.86), np.float32)
    c = mix(c, np.clip(warm, 0, 1), smooth(0.55, 0.82, fbm(t.P, 8.5, seed + 6, 2)) * 0.6)
    limb = t.name.startswith("body_low")
    c = facets(t, c, seed + 2, jitter * (0.3 if limb else 0.4), facet_light * (0.45 if limb else 0.85))
    c = folds(t, c, light, seed, 1.55)
    c *= (1 + (vnoise(t.P, 340, seed + 3) - 0.5) * 0.055 + (fbm(t.P, 60, seed + 4, 2) - 0.5) * 0.035)[:, None]
    c = mix(c, np.clip(light * 1.3, 0, 1), np.clip(gauss(t.d, 0.004) * 0.3 * (0.65 + 0.35 * t.up), 0, 1))
    c *= (1 - 0.26 * gauss(t.dv, 0.008))[:, None]
    c = body_folds(t, c, seed)

    if dust is not None:
        low = smooth(0.46, 0.24, t.y) * smooth(0.35, 0.75, fbm(t.P, 11, seed + 13, 2)) * 0.34
        c = mix(c, dust, low)

    return c


def sleeve_cloth(t, base, deep, light, seed=11, creases=True):
    ax = np.abs(t.x)
    ath = np.arctan2(t.y - 1.438, t.z + 0.064).astype(np.float32)
    c = t.fill(base)
    c = mix(c, deep, smooth(0.45, 0.78, fbm(t.P, 5.0, seed, 2)) * 0.4)
    c = mix(c, light, smooth(0.55, 0.84, fbm(t.P, 6.5, seed + 1, 2)) * 0.35)
    r = hashed(t, seed + 2)
    key = np.clip(t.FN @ KEY_A, -1, 1) * 0.65 + np.clip(t.FN @ KEY_B, -1, 1) * 0.35
    c = c * (1 + (r - 0.5) * 0.065 + (key - 0.25) * 0.13)[:, None]
    up = t.N[:, 1]
    c = mix(c, np.clip(light * 1.08, 0, 1), smooth(0.15, 0.95, up) * 0.5)
    c = mix(c, deep * 0.82, smooth(0.05, -0.85, up) * 0.62)
    c = folds(t, c, light, seed, 0.45)

    for k, (at, spread, width) in enumerate(((0.262, 1.1, 0.0045), (0.335, 0.8, 0.0038))):
        slope = at + 0.028 * np.sin(ath + k * 2.4)
        d = ax - slope
        c = c * (1 - 0.2 * gauss(d, width))[:, None]
        c = mix(c, np.clip(light * 1.1, 0, 1), gauss(d - 0.010, width * 1.5) * 0.22)

    if creases:
        for k, (at, amp, tilt) in enumerate(((0.424, 0.55, 0.012), (0.449, 0.95, -0.007), (0.488, 0.9, 0.008), (0.522, 0.45, -0.014))):
            d = ax - at - tilt * np.sin(ath * 1.0 + k)
            fade = 0.55 + 0.45 * np.clip(t.N[:, 2], 0, 1)
            c = c * (1 - 0.34 * amp * gauss(d, 0.0042) * fade)[:, None]
            c = mix(c, np.clip(light * 1.15, 0, 1), gauss(d - 0.0085, 0.0045) * amp * 0.4)

    c *= (1 + (vnoise(t.P, 340, seed + 3) - 0.5) * 0.05)[:, None]
    c = mix(c, np.clip(light * 1.2, 0, 1), np.clip(gauss(t.d, 0.0028) * 0.14, 0, 1))

    return op.s3.weave(t, c, 1.0, seed + 40)


def rib_cuff(t, color, light):
    ath = np.arctan2(t.y - 1.438, t.z + 0.064).astype(np.float32)
    c = tone(t, color, 9, 0.6)
    wave = np.sin(ath * 0.056 / 0.0082 * math.tau)
    c *= (1 + 0.24 * wave)[:, None]
    c = mix(c, light, np.clip(smooth(0.2, 0.95, t.N[:, 1]) * 0.35, 0, 1))
    ax = np.abs(t.x)
    c = c * (1 - 0.4 * (band(ax - 0.652, 0.0022) + band(ax - 0.681, 0.0022)))[:, None]

    return c


def seam(c, d, mask, dark=0.28, light=0.14, width=0.0018):
    return line(c, d, mask, dark, light, width)


def stitch_line(c, d, along, mask, color, strength=0.45):
    return mix(c, color, band(d, 0.0013, 0.0009) * dashes(along, 0.0095) * mask * min(strength * 1.15, 1.0))


def worn(t, c, color, seed, amount=0.35, width=0.0034):
    chip = smooth(0.44, 0.72, fbm(t.P, 48, seed, 2))

    return mix(c, color, np.clip(gauss(t.d, width) * chip * amount * 1.6, 0, 1))


def gear(color, edge, inset=0.0075, seed=None, jitter=0.1, weave=0.075):
    def paint(t):
        k = stable(t.name.split("_")[0]) if seed is None else seed
        c = tone(t, color * (0.93 + 0.14 * (k % 5) / 4), k, 0.9)
        c = facets(t, c, k, jitter * 0.7, 0.12, 0.05)
        c *= (1 + (vnoise(t.P, 300, k + 5) - 0.5) * weave)[:, None]
        c *= (1 + (fbm(t.P, 38, k + 6, 2) - 0.5) * 0.12)[:, None]
        c = stitch(t, c, inset, 0.5)
        c = bevel(t, c, 0.55, 0.0036, 0.26, np.clip(edge * 1.28, 0, 1))

        return worn(t, c, np.clip(edge * 1.2, 0, 1), k + 9, 0.35)

    return paint


def pouch(color, edge, facing=None):
    base = gear(color, edge)

    def paint(t):
        c = base(t)
        u, v, face, hu, hv = op.frame_of(t, facing)
        c *= (0.84 + 0.26 * smooth(-hv, hv * 0.8, v))[:, None]
        d = rect(u, v + hv * 0.22, hu * 0.64, hv * 0.52, 0.008)
        c = line(c, d, face * (hv > 0.035), 0.4, 0.34, 0.0019)
        c = stitch_line(c, d + 0.005, u + v, face * (hv > 0.035), np.clip(edge * 1.3, 0, 1), 0.6)
        c = c * (1 - 0.38 * gauss(v - hv * 0.28, 0.0045) * face * (hv > 0.045))[:, None]
        lid = op.BOUNDS.get(t.name.split("_")[0] + "_flap")

        if lid is not None:
            gap = lid[0][1] - t.y
            c = c * (1 - 0.5 * gauss(gap, 0.013) * (gap > -0.002))[:, None]

        return mix(c, c * 0.8 + np.array((0.05, 0.042, 0.03), np.float32), smooth(-hv * 0.2, -hv * 0.95, v) * smooth(0.42, 0.78, fbm(t.P, 14, 77, 3)) * 0.4)

    return paint


def flap(color, edge):
    base = gear(color, edge, 0.0062)

    def paint(t):
        c = base(t)
        u, v, face, hu, hv = op.frame_of(t)
        c *= (0.92 + 0.18 * smooth(-hv, hv, v))[:, None]
        c = mix(c, np.clip(edge * 1.3, 0, 1), gauss(v + hv - 0.0034, 0.0026) * face * 0.85)

        return c * (1 - 0.26 * gauss(v + hv - 0.011, 0.003) * face)[:, None]

    return paint


def plastic(color, edge, shine=0.22, wear=0.4):
    def paint(t):
        k = stable(t.name)
        c = hard(t, color, k, 0.55, shine, wear)
        c = facets(t, c, k, 0.07, 0.12, 0.03)
        c = bevel(t, c, 0.6, 0.0036, 0.2, np.clip(edge * 1.25, 0, 1))

        return worn(t, c, np.clip(edge * 1.2, 0, 1), k + 3, 0.5, 0.0045)

    return paint


def strap(color, edge):
    def paint(t):
        k = stable(t.name)
        c = tone(t, color, k, 0.8)
        c = facets(t, c, k, 0.08, 0.1, 0.03)
        c *= (1 + 0.05 * np.sin((t.y + (t.x + t.z) * 0.4) * 1150))[:, None]
        c = stitch(t, c, 0.0058, 0.55, 5e-5)
        c = bevel(t, c, 0.5, 0.003, 0.24, np.clip(edge * 1.25, 0, 1))

        return worn(t, c, np.clip(edge * 1.2, 0, 1), k + 5, 0.25)

    return paint


def leather(color, edge):
    def paint(t):
        k = stable(t.name.split("_")[0])
        c = tone(t, color, k, 1.0)
        c = facets(t, c, k, 0.12, 0.16, 0.05)
        c *= (1 + (fbm(t.P, 90, k + 7, 2) - 0.5) * 0.1)[:, None]
        spec = np.clip(t.facet @ KEY_A, 0, 1) ** 6
        c = mix(c, edge, np.clip(spec * 0.3, 0, 1))
        c = stitch(t, c, 0.0065, 0.45, 8e-5)
        c = mix(c, edge, np.clip(gauss(t.d, 0.003) * 0.45, 0, 1))

        return worn(t, c, edge, k + 11, 0.35)

    return paint


def knee_cap(color, edge, dust):
    def paint(t):
        k = stable(t.name)
        c = hard(t, color, k, 0.5, 0.16, 0.4)
        c = facets(t, c, k, 0.09, 0.18, 0.04)
        c = bevel(t, c, 0.7, 0.0042, 0.24, np.clip(edge * 1.2, 0, 1))
        c = worn(t, c, np.clip(edge * 1.15, 0, 1), k + 1, 0.55, 0.006)
        scuff = smooth(0.56, 0.78, fbm(t.P, 28, k + 2, 2))
        c = mix(c, dust, scuff * 0.32)
        u = t.x - t.mid[0]
        v = t.y - t.mid[1]
        face = (t.FN[:, 2] > 0.3).astype(np.float32)

        if t.name.startswith("kneecap"):
            for su in (-1, 1):
                for sv in (-1, 1):
                    r = np.hypot(u - su * 0.048, v - sv * 0.048)
                    c = c * (1 - 0.5 * gauss(r - 0.0062, 0.0022) * face)[:, None]
                    c = mix(c, t.fill(edge), (1 - smooth(0.0036, 0.005, r)) * face * 0.8)

        return c * (0.9 + 0.17 * smooth(-0.07, 0.06, v))[:, None]

    return paint


def boot(color, deep, edge, lace):
    def paint(t):
        k = stable(t.name[-1]) + 101
        c = tone(t, color, k, 1.0)
        c = facets(t, c, k, 0.09, 0.16, 0.05)
        c *= (1 + (fbm(t.P, 90, k + 7, 2) - 0.5) * 0.12)[:, None]
        side = np.sign(t.mid[0])
        u = t.x - side * 0.103
        y, z = t.y, t.z
        spec = np.clip(t.facet @ KEY_A, 0, 1) ** 6
        c = mix(c, edge, np.clip(spec * 0.25, 0, 1))

        if t.name.startswith("toecap"):
            c = mix(c, deep, 0.45)
        elif t.name.startswith("heelcup"):
            c = mix(c, deep, 0.35)
            c = stitch_line(c, y - 0.118, z, (z < -0.07).astype(np.float32), edge, 0.7)
        elif t.name.startswith("boot"):
            c = mix(c, deep, (y < 0.082) * 0.35)
            c = line(c, y - 0.084, np.ones(t.n, np.float32), 0.36, 0.26, 0.0019)
            c = stitch_line(c, y - 0.095, z + np.abs(u), 1.0, edge, 0.6)
        else:
            c = line(c, np.abs(u) - 0.044, (z > 0.02).astype(np.float32), 0.34, 0.26, 0.0019)
            c = line(c, u, (z < -0.02).astype(np.float32), 0.3, 0.22, 0.0019)
            c = mix(c, deep, band(y - 0.15, 0.012, 0.002) * (z < 0.02) * 0.5)

            for j in range(5):
                r = np.hypot(np.abs(u) - 0.036, y - (0.150 + 0.028 * j))
                c = mix(c, t.fill(lace), band(r - 0.0042, 0.0016) * (z > 0.03) * 0.85)

        c = bevel(t, c, 0.62, 0.0038, 0.3, np.clip(edge * 1.2, 0, 1))
        c = worn(t, c, np.clip(edge * 1.1, 0, 1), k + 4, 0.3, 0.005)
        dust = smooth(0.09, 0.04, y) * smooth(0.35, 0.75, fbm(t.P, 22, k + 2, 2))

        return mix(c, rgb(118, 100, 82), dust * 0.28)

    return paint


def sole(color, edge, welt):
    def paint(t):
        c = tone(t, color, stable(t.name))
        side = (np.abs(t.FN[:, 1]) < 0.7).astype(np.float32)
        h = t.z + np.abs(t.x) * 0.8
        lug = band((np.mod(h / 0.028, 1.0) - 0.5) * 0.028, 0.0038)
        c = c * (1 - 0.45 * lug * (t.y < 0.03) * side)[:, None]
        c = mix(c, tone(t, welt, 117), band(t.y - 0.047, 0.0052, 0.001) * side)
        c = line(c, t.y - 0.0385, side, 0.38, 0.3, 0.0018)
        dust = smooth(0.022, 0.0, t.y) * 0.45 + smooth(0.55, 0.8, fbm(t.P, 30, 113, 2)) * 0.2
        c = mix(c, rgb(112, 96, 78), np.clip(dust, 0, 0.5))

        return bevel(t, c, 0.55, 0.0036, 0.22, edge)

    return paint


def glove(color, palm_color, edge):
    base = op.glove_paint(color, palm_color)

    def paint(t):
        c = base(t)
        c = facets(t, c, stable(t.name), 0.08, 0.1, 0.02)

        return mix(c, edge, np.clip(gauss(t.d, 0.0018) * 0.3, 0, 1))

    return paint


def flat_cloth(color, deep, light, seed=5, jitter=0.18, facet_light=0.22):
    return lambda t: cloth(t, color, deep, light, stable(t.name) + seed, jitter, facet_light)


def common(p):
    boot_paint = boot(p["boot"], p["boot_deep"], p["boot_edge"], p["lace"])

    return (
        ("*_flap", flap(p["flap"], p["edge"])),
        ("*_tab", strap(p["strap"], p["edge"])),
        ("*_snap", plastic(p["metal"] * 1.1, p["metal_edge"], 0.45, 0.3)),
        ("plate", gear(p["vest"], p["edge"], 0.012)),
        ("cummer", gear(p["vest"] * 1.05, p["edge"], 0.01)),
        ("strappad", gear(p["strap"], p["edge"], 0.008)),
        ("strapbuckle", plastic(p["buckle"], p["buckle_edge"])),
        ("strap", strap(p["strap"], p["edge"])),
        ("magp", pouch(p["pouch"], p["edge"])),
        ("upper", pouch(p["pouch"] * 0.95, p["edge"])),
        ("side", pouch(p["pouch"] * 0.92, p["edge"])),
        ("flank", pouch(p["pouch"] * 0.86, p["edge"])),
        ("admin", pouch(p["pouch"], p["edge"])),
        ("radio_band", strap(p["strap"], p["edge"])),
        ("radio", plastic(rgb(42, 40, 44), rgb(130, 124, 124))),
        ("antenna", plastic(rgb(34, 32, 36), rgb(110, 106, 110))),
        ("pack_strap", strap(p["strap"], p["edge"])),
        ("pack_clip", plastic(p["buckle"], p["buckle_edge"])),
        ("pack_pocket", pouch(p["pack"] * 1.08, p["edge"], (0.0, 0.0, -1.0))),
        ("pack_side", pouch(p["pack"] * 0.95, p["edge"])),
        ("pack", pouch(p["pack"], p["edge"], (0.0, 0.0, -1.0))),
        ("lumbar", pouch(p["pack"] * 0.96, p["edge"], (0.0, 0.0, -1.0))),
        ("beltloop", strap(p["belt"] * 0.9, p["edge"])),
        ("beltpouch", pouch(p["belt_pouch"], p["edge"])),
        ("belt", strap(p["belt"], p["edge"])),
        ("buckle_bar", plastic(p["metal"], p["metal_edge"], 0.4, 0.3)),
        ("buckle", plastic(p["metal"] * 0.85, p["metal_edge"], 0.35, 0.35)),
        ("legbuckle", plastic(p["buckle"], p["buckle_edge"])),
        ("legbar", plastic(p["buckle"] * 0.75, p["buckle_edge"])),
        ("legstrap", strap(p["legweb"], p["edge"])),
        ("kneestrap", strap(p["legweb"] * 0.9, p["edge"])),
        ("hanger", strap(p["legweb"], p["edge"])),
        ("platform", gear(p["legweb"] * 1.1, p["edge"], 0.01)),
        ("holster_clip", plastic(p["buckle"], p["buckle_edge"])),
        ("holster", leather(p["holster"], p["holster_edge"])),
        ("grip", plastic(rgb(44, 40, 42), rgb(140, 128, 118), 0.25, 0.4)),
        ("slide_end", plastic(rgb(70, 68, 72), rgb(180, 176, 168), 0.45, 0.4)),
        ("legpouch", pouch(p["belt_pouch"], p["edge"])),
        ("kneesoft", gear(p["knee_soft"], p["edge"], 0.008)),
        ("kneecap", knee_cap(p["knee"], p["knee_edge"], p["dust"])),
        ("kneeplate", knee_cap(p["knee_plate"], p["knee_edge"], p["dust"])),
        ("handpad", plastic(p["knuckle"], p["buckle_edge"])),
        ("handpatch", gear(p["patch"], p["edge"], 0.004)),
        ("wriststrap", strap(p["glove"] * 1.1, p["edge"])),
        ("wristtab", plastic(p["buckle"], p["buckle_edge"])),
        ("knuckle", plastic(p["knuckle"], p["buckle_edge"])),
        ("gtab", plastic(p["buckle"], p["buckle_edge"])),
        ("gcuff", gear(p["glove"], p["edge"], 0.007)),
        ("finger", glove(p["glove"], p["palm"], p["edge"])),
        ("thumb", glove(p["glove"], p["palm"], p["edge"])),
        ("thenar", glove(p["glove"], p["palm"], p["edge"])),
        ("palm", glove(p["glove"], p["palm"], p["edge"])),
        ("lod2_mitt", glove(p["glove"], p["palm"], p["edge"])),
        ("boottongue", leather(p["boot_deep"], p["boot_edge"])),
        ("bootlace", strap(p["lace"], p["boot_edge"])),
        ("bootcollar", gear(p["boot_deep"], p["boot_edge"], 0.007)),
        ("boot", boot_paint),
        ("shaft", boot_paint),
        ("toecap", boot_paint),
        ("heelcup", boot_paint),
        ("tread", sole(p["sole"] * 0.9, p["boot_edge"], p["welt"])),
        ("ankstrap", strap(p["legweb"], p["edge"])),
        ("sole", sole(p["sole"], p["boot_edge"], p["welt"])),
    )


GEAR = ("body_low_leg", "body_low_pelvis", "plate", "cummer", "strap", "magp", "upper", "side", "flank", "admin", "pack", "lumbar", "belt", "buckle", "legbuckle", "legbar", "legstrap", "kneestrap", "hanger", "platform", "holster", "legpouch", "kneesoft", "kneecap", "kneeplate")
HANDS = ("finger", "palm", "thenar", "thumb", "knuckle", "gtab", "lod2_mitt", "gcuff", "handpad", "handpatch", "wriststrap", "wristtab", "boot", "sole", "shaft", "toecap", "heelcup", "tread")


def sleeve_hands(base, deep, light):
    import swat_hands

    def paint(t):
        c = swat_hands.base_sleeve(t)
        lum = c @ np.array((0.3, 0.59, 0.11), np.float32)
        k = np.floor(t.u * 11).astype(np.float32) * 17.0 + np.floor(t.s / 0.035).astype(np.float32) * 31.0
        r = np.sin(k * 12.9898) * 43758.5453
        r = (r - np.floor(r)).astype(np.float32)
        tri = ((np.mod(t.u * 11, 1.0) + np.mod(t.s / 0.035, 1.0)) > 1.0).astype(np.float32)
        r = np.mod(r + tri * 0.47, 1.0)
        c = mix(c, deep, smooth(0.62, 0.95, r) * 0.18)
        c = mix(c, light, smooth(0.36, 0.05, r) * 0.13)
        c *= (1 + (vnoise(t.P, 1400, 395) - 0.5) * 0.1 + (vnoise(t.P * np.array((1.0, 5.0, 1.0), np.float32), 500, 396) - 0.5) * 0.08)[:, None]

        return c * (0.96 + 0.08 * (lum > 0.0))[:, None]

    if not hasattr(swat_hands, "base_sleeve"):
        swat_hands.base_sleeve = swat_hands.sleeve

    return paint
