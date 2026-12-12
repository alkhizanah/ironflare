import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
import swat_hands
import swat_paint as sp
import vsv_paint as v

COAT = op.rgb(53, 51, 60)
COAT_COOL = op.rgb(40, 41, 53)
COAT_WARM = op.rgb(66, 58, 59)
TROUSER = op.rgb(48, 46, 57)
TROUSER_COOL = op.rgb(37, 39, 58)
TROUSER_WARM = op.rgb(66, 57, 60)
TAN = op.rgb(100, 82, 70)
TAN_COOL = op.rgb(78, 63, 62)
TAN_WARM = op.rgb(138, 108, 84)
WEB = op.rgb(92, 70, 52)
POUCH = op.rgb(76, 63, 55)
FLAP = op.rgb(94, 78, 66)
METAL = op.rgb(158, 128, 94)
BRONZE = op.rgb(138, 112, 84)
KNEE = op.rgb(90, 78, 73)
BOOT = op.rgb(54, 44, 42)
SOLE = op.rgb(34, 29, 29)
GLOVE = op.rgb(54, 46, 48)
PALM = op.rgb(86, 68, 58)
MASK = op.rgb(36, 33, 40)
EDGE = op.rgb(172, 164, 184)
WARM_EDGE = op.rgb(222, 196, 168)
THREAD = op.rgb(150, 128, 108)
PALE = op.rgb(162, 142, 124)
HEMS = []


def edge(t, c, strength=0.42, width=0.0036, light=EDGE, valley=0.24):
    return op.bevel(t, c, strength, width, valley, light)


def fabric(t, color, cool, warm, seed, grain=0.07, shift=0.2):
    c = t.fill(color)
    c = op.mix(c, cool, op.smooth(0.34, 0.68, op.fbm(t.P, 4.2, seed, 2)) * 0.85)
    c = op.mix(c, warm, op.smooth(0.52, 0.8, op.fbm(t.P, 6.5, seed + 1, 2)) * 0.75)
    c *= (1 + (op.fbm(t.P, 7.5, seed + 2, 2) - 0.5) * shift + (op.fbm(t.P, 30, seed + 3, 2) - 0.5) * 0.08 + (op.vnoise(t.P, 340, seed + 4) - 0.5) * grain)[:, None]
    worn = op.smooth(0.6, 0.82, op.fbm(t.P, 15, seed + 5, 2))

    return op.mix(c, np.clip(c * 1.28 + 0.02, 0, 1), worn * 0.35)


def stitched(t, c, d, mask, strength=0.45, color=THREAD):
    strength = min(strength * 1.45, 0.85)
    c = op.line(c, d, mask, 0.4, 0.26, 0.0022)

    return op.mix(c, color, op.band(d + 0.0058, 0.0008) * op.dashes(t.x + t.y * 0.8 + t.z, 0.01) * mask * strength)


def dust(t, c, top, seed, amount=0.3):
    low = op.smooth(top, top - 0.2, t.y) * op.smooth(0.35, 0.75, op.fbm(t.P, 13, seed, 2))

    return op.mix(c, op.rgb(104, 88, 76), low * amount)


def faceted(t, color, seed):
    c = t.fill(color)
    c = op.mix(c, COAT_COOL, op.smooth(0.42, 0.74, op.fbm(t.P, 3.6, seed, 2)) * 0.7)
    c = op.mix(c, COAT_WARM, op.smooth(0.56, 0.84, op.fbm(t.P, 5.0, seed + 1, 2)) * 0.55)
    c = fp.facets(t, c, seed + 2, 0.13, 0.15, 0.05)
    c = fp.folds(t, c, EDGE * 0.5, seed + 3, 0.34)

    return c * (1 + (op.vnoise(t.P, 340, seed + 4) - 0.5) * 0.065)[:, None]


def coat(t):
    c = faceted(t, COAT, 1)
    c = op.mix(c, np.clip(c * 1.25, 0, 1), op.gauss(t.d, 0.0045) * 0.3)

    return v.cavity(t, edge(t, c, 0.3, 0.0034))


def torso(t):
    c = coat(t)
    ax = np.abs(t.x)
    one = np.ones(t.n, np.float32)
    front = (t.z > 0.03).astype(np.float32)
    c = stitched(t, c, ax - 0.128 + 0.1 * (t.y - 1.2), one * (t.y < 1.4))
    c = stitched(t, c, t.x + 0.058, front * (t.y > 1.1))

    return c


def collar(t):
    c = fabric(t, COAT * 1.08, COAT_COOL, COAT_WARM, 9)
    c = stitched(t, c, t.y - 1.515, np.ones(t.n, np.float32))

    return edge(t, c, 0.55, 0.004)


def trousers(t):
    x, y, z = t.x, t.y, t.z
    arm, leg, torso_, th, ath = op.regions(t)
    c = fabric(t, TROUSER, TROUSER_COOL, TROUSER_WARM, 11, 0.08, 0.24)
    c = op.mix(c, np.clip(c * 1.25, 0, 1), op.gauss(t.d, 0.004) * 0.24)
    c = v.creases(t, c, v.LEG_FOLDS, y, th, 0.1, np.ones(t.n, np.float32), EDGE * 0.6)
    c = stitched(t, c, op.wrap_angle(th - 1.72) * 0.11, (y < 0.9).astype(np.float32), 0.5)
    c = stitched(t, c, y - (0.93 - 0.09 * op.smooth(0.2, 1.35, th)), ((th > 0.15) & (th < 1.45) & (y > 0.8)).astype(np.float32), 0.5)
    c = dust(t, c, 0.46, 13, 0.3)

    return v.cavity(t, edge(t, c, 0.24, 0.0034))


def sleeve_cloth(t):
    c = fabric(t, TAN, TAN_COOL, TAN_WARM, 21, 0.08, 0.28)
    c = op.mix(c, np.clip(c * 1.22, 0, 1), op.gauss(t.d, 0.004) * 0.26)
    ath = np.arctan2(t.y - 1.438, t.z + 0.064).astype(np.float32)
    ax = np.abs(t.x)
    c = v.creases(t, c, v.ARM_FOLDS, ax, ath, 0.085, np.ones(t.n, np.float32), WARM_EDGE * 0.85)
    c = stitched(t, c, op.wrap_angle(ath + 1.75) * 0.085, (ax < 0.66).astype(np.float32), 0.55, op.rgb(214, 182, 144))
    c = stitched(t, c, op.wrap_angle(ath - 1.1) * 0.085, (ax < 0.66).astype(np.float32), 0.4, op.rgb(214, 182, 144))

    return v.cavity(t, edge(t, c, 0.26, 0.0032, WARM_EDGE), 0.26)


def sleeves(t):
    c = fp.sleeve_cloth(t, TAN, TAN_COOL * 0.8, TAN_WARM * 0.98, 21)
    ax = np.abs(t.x)
    ath = np.arctan2(t.y - 1.438, t.z + 0.064).astype(np.float32)
    c = stitched(t, c, op.wrap_angle(ath + 1.75) * 0.085, (ax < 0.65).astype(np.float32), 0.55, op.rgb(214, 182, 144))
    c = op.mix(c, fp.rib_cuff(t, TAN * 0.66, TAN_WARM), op.smooth(0.65, 0.652, ax))

    return v.cavity(t, c, 0.22)


def hem_distance(P):
    best = np.full(len(P), 1.0, np.float32)

    for line in HEMS:
        for a, b in zip(line, line[1:]):
            a = np.array(a, np.float32)
            ab = np.array(b, np.float32) - a
            k = np.clip((P - a) @ ab / max(float(ab @ ab), 1e-9), 0, 1)
            off = P - a - ab * k[:, None]
            best = np.minimum(best, np.sqrt((off * off).sum(1)).astype(np.float32))

    return best


def hemmed(t, c):
    d = hem_distance(t.P)
    along = t.x * 1.1 + t.y * 0.9 + t.z * 0.8
    tape = 1 - op.smooth(0.022, 0.024, d)
    c = op.mix(c, np.clip(c * 1.16 + 0.012, 0, 1), tape)
    c = c * (1 - 0.42 * op.band(d - 0.0248, 0.0022))[:, None]
    c = op.mix(c, PALE, op.band(d - 0.0175, 0.0014) * op.dashes(along, 0.012) * 0.8)
    c = op.mix(c, PALE, op.band(d - 0.0312, 0.0012) * op.dashes(along, 0.012) * 0.45)

    return op.mix(c, np.clip(c * 1.32 + 0.02, 0, 1), op.gauss(d - 0.004, 0.0035) * 0.6)


def yoke(t):
    c = faceted(t, COAT * 1.16, 35)
    c = hemmed(t, c)

    return v.cavity(t, edge(t, c, 0.5, 0.0038))


def bracer(t):
    c = op.leather(t, op.rgb(78, 60, 50), op.stable(t.name))
    c = stitched(t, c, t.d - 0.008, (t.area > 1e-4).astype(np.float32), 0.65)

    return v.cavity(t, edge(t, c, 0.65, 0.0038, WARM_EDGE))


def sheet(color, seed):
    def paint(t):
        c = faceted(t, color, seed)
        c = hemmed(t, c)
        low = op.smooth(0.74, 0.52, t.y) * op.smooth(0.35, 0.75, op.fbm(t.P, 12, seed + 7, 2))
        c = op.mix(c, op.rgb(98, 84, 74), low * 0.24)

        return v.cavity(t, edge(t, c, 0.26, 0.003))

    return paint


def cap(t):
    c = fabric(t, COAT * 1.1, COAT_COOL, COAT_WARM, 31)
    ax = np.abs(t.x)
    one = np.ones(t.n, np.float32)
    c = stitched(t, c, ax - 0.29, one, 0.5)
    c = stitched(t, c, t.z + 0.064, one * (t.N[:, 1] > 0.3), 0.35)

    return edge(t, c, 0.55, 0.0044)


def web(color=WEB):
    def paint(t):
        c = op.webbing(t, color, op.stable(t.name))
        c *= (1 + (op.fbm(t.P, 24, 41, 2) - 0.5) * 0.2)[:, None]
        c = stitched(t, c, t.d - 0.0062, (t.area > 6e-5).astype(np.float32), 0.5)

        return v.cavity(t, edge(t, c, 0.52, 0.003, WARM_EDGE))

    return paint


def metal(color=METAL):
    def paint(t):
        c = v.steel(t, color, op.stable(t.name))
        tarnish = op.smooth(0.5, 0.74, op.fbm(t.P, 44, 43, 2))

        return op.mix(c, c * np.array((0.55, 0.5, 0.48), np.float32), tarnish * 0.6)

    return paint


def buckle(t):
    c = metal(METAL * 0.82)(t)
    u, w, face, hu, hv = op.frame_of(t)
    d = op.rect(u, w, hu * 0.5, hv * 0.42, 0.003)

    return c * (1 - 0.6 * (1 - op.smooth(-0.0004, 0.0004, d)) * face)[:, None]


def pouch(t):
    c = fabric(t, POUCH * (0.94 + 0.12 * (op.stable(t.name.split("_")[1]) % 5) / 4), COAT_COOL, COAT_WARM, op.stable(t.name), 0.12, 0.1)
    u, w, face, hu, hv = op.frame_of(t)
    c *= (0.84 + 0.28 * op.smooth(-hv, hv * 0.7, w))[:, None]
    c = stitched(t, c, op.rect(u, w + hv * 0.24, hu * 0.68, hv * 0.5, 0.007), face * (hv > 0.02))
    c = op.line(c, u, face * (w < hv * 0.1), 0.3, 0.2, 0.0018)
    c = c * (1 - 0.42 * op.gauss(w - hv * 0.2, 0.006) * face)[:, None]

    return v.cavity(t, edge(t, c, 0.66, 0.0038, WARM_EDGE))


def flap(t):
    c = fabric(t, FLAP, COAT_COOL, COAT_WARM, op.stable(t.name), 0.12, 0.1)
    u, w, face, hu, hv = op.frame_of(t)
    c *= (0.9 + 0.22 * op.smooth(-hv, hv, w))[:, None]
    c = stitched(t, c, w + hv * 0.4, face)
    c = op.mix(c, np.clip(c * 1.3 + 0.02, 0, 1), op.gauss(w + hv - 0.004, 0.0028) * face * 0.8)
    strap = op.rect(u, w + hv * 0.1, 0.01, hv * 0.8, 0.002)
    c = c * (1 - 0.45 * op.gauss(strap - 0.0018, 0.0016) * face)[:, None]
    c = op.mix(c, t.fill(WEB * 0.7), (1 - op.smooth(-0.0006, 0.0006, strap)) * face)

    return v.cavity(t, edge(t, c, 0.66, 0.0036, WARM_EDGE))


def tab(t):
    return metal(METAL)(t)


def plain_patch(t):
    axis = (t.FN * t.area[:, None]).sum(0)
    axis /= max(np.linalg.norm(axis), 1e-6)
    rel = t.P - t.mid
    radial = rel - np.outer(rel @ axis, axis)
    r = np.linalg.norm(radial, axis=1)
    size = 0.062 if t.name == "rig_cpatch" else 0.04
    c = fabric(t, COAT * 0.8, COAT_COOL, COAT_WARM, 51, 0.14, 0.1)
    c = op.mix(c, t.fill(BRONZE) * (0.86 + 0.28 * op.fbm(t.P, 60, 53))[:, None], op.band(r - size * 0.74, size * 0.09, 0.0016))
    c = op.mix(c, t.fill(WEB * 1.1), 1 - op.smooth(size * 0.42, size * 0.46, r))
    c = op.mix(c, THREAD, op.band(r - size * 0.52, 0.001) * op.dashes(rel[:, 0] + rel[:, 1] + rel[:, 2], 0.007) * 0.7)

    return edge(t, c, 0.5, 0.0034, WARM_EDGE)


def knee_cap(t):
    c = op.tone(t, KNEE, op.stable(t.name), 0.8)
    c *= (1 + (op.vnoise(t.P, 330, 61) - 0.5) * 0.08)[:, None]
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 6 + 0.7 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 6
    c = op.mix(c, np.clip(c * 1.45 + 0.03, 0, 1), np.clip(spec * 0.5, 0, 1))
    u = t.x - t.mid[0]
    w = t.y - t.mid[1]
    face = (t.FN[:, 2] > 0.2).astype(np.float32)
    c = v.screws(t, c, u, w, ((-0.05, 0.05), (0.05, 0.05), (-0.05, -0.05), (0.05, -0.05)), face, 0.0048)
    c *= (0.86 + 0.24 * op.smooth(-0.08, 0.07, w))[:, None]
    scuff = op.smooth(0.56, 0.76, op.fbm(t.P, 38, 63, 2)) * op.gauss(t.d, 0.011)
    c = op.mix(c, op.rgb(184, 162, 142), scuff * 0.6)
    ring = t.d - 0.014
    c = c * (1 - 0.34 * op.band(ring, 0.0022) * face)[:, None]
    c = op.mix(c, np.clip(c * 1.3 + 0.02, 0, 1), op.band(ring - 0.0045, 0.0018) * face * 0.7)
    grime = op.smooth(0.5, 0.76, op.fbm(t.P, 20, 64, 2)) * op.smooth(0.02, -0.07, w)
    c = op.mix(c, op.rgb(92, 74, 62), grime * 0.5)

    return v.cavity(t, edge(t, c, 0.75, 0.0042, WARM_EDGE))


def knee_soft(t):
    c = fabric(t, op.rgb(38, 34, 40), COAT_COOL, COAT_WARM, 65, 0.14, 0.08)

    return edge(t, stitched(t, c, t.d - 0.008, (t.area > 2e-4).astype(np.float32)), 0.45)


def wrist(t):
    c = fabric(t, op.rgb(66, 52, 52), COAT_COOL, COAT_WARM, 67, 0.14, 0.1)
    ax = np.abs(t.x)
    c = op.line(c, ax - 0.662, np.ones(t.n, np.float32), 0.4, 0.25, 0.0022)

    return edge(t, c, 0.55, 0.0034, WARM_EDGE)


def armband(t):
    c = fabric(t, TAN * 0.72, TAN_COOL, TAN_WARM, 69, 0.14, 0.1)

    return edge(t, c, 0.5, 0.0034, WARM_EDGE)


def boot(t):
    c = op.leather(t, BOOT, op.stable(t.name[-1]) + 71)
    side = np.sign(t.mid[0])
    u = t.x - side * 0.1
    y, z = t.y, t.z
    one = np.ones(t.n, np.float32)

    if t.name.startswith("boot"):
        c = stitched(t, c, z - (0.13 - 4.0 * u * u), (z > 0.08).astype(np.float32))
        c = stitched(t, c, op.rect(z + 0.1, y - 0.09, 0.052, 0.052, 0.028), (z < -0.02).astype(np.float32))
    else:
        c = stitched(t, c, np.abs(u) - 0.048, one)

        for k in range(5):
            r = np.hypot(np.abs(u) - 0.035, y - (0.17 + 0.026 * k))
            c = op.mix(c, t.fill(METAL * 0.9), op.band(r - 0.0042, 0.0016) * (z > 0.03) * 0.85)

    c = dust(t, c, 0.13, 73, 0.4)

    return edge(t, c, 0.35, 0.004, WARM_EDGE)


def toe(t):
    c = op.leather(t, BOOT * 0.92, op.stable(t.name))
    c = stitched(t, c, t.y - 0.07, np.ones(t.n, np.float32))

    return edge(t, dust(t, c, 0.13, 75, 0.45), 0.55, 0.004, WARM_EDGE)


def sole(t):
    c = op.tone(t, SOLE, op.stable(t.name))
    side = (np.abs(t.FN[:, 1]) < 0.7).astype(np.float32)
    h = t.z + np.abs(t.x) * 0.8
    c = c * (1 - 0.5 * op.band((np.mod(h / 0.03, 1.0) - 0.5) * 0.03, 0.0042) * (t.y < 0.019) * side)[:, None]
    c = op.line(c, t.y - 0.036, side, 0.45, 0.3, 0.002)
    c = dust(t, c, 0.09, 77, 0.55)

    return edge(t, c, 0.6, 0.0044, WARM_EDGE)


def lace(t):
    return op.tone(t, op.rgb(84, 70, 66), op.stable(t.name), 0.8)


def glove(t):
    return edge(t, op.glove_paint(GLOVE, PALM)(t), 0.34, 0.0026)


def knuckle(t):
    return knee_cap(t) if t.name.startswith("knuckle") else metal(KNEE)(t)


def inside(t, c):
    centre = np.array((0.0, 1.668, -0.006), np.float32)
    rel = t.P - centre
    facing = (t.FN * rel).sum(1) / np.maximum(np.linalg.norm(rel, axis=1), 1e-5)

    return op.mix(c, c * 0.28, op.smooth(0.05, -0.2, facing))


def hood(t):
    c = fabric(t, COAT * 1.12, COAT_COOL, COAT_WARM, 81, 0.07, 0.16)
    one = np.ones(t.n, np.float32)
    ax = np.abs(t.x)
    c = stitched(t, c, ax - 0.05 - 0.2 * np.clip(1.86 - t.y, 0, 0.3), (t.y > 1.72).astype(np.float32), 0.4)
    c = stitched(t, c, t.z - 0.085 + 0.2 * (1.72 - t.y), one * (t.z > 0.02), 0.45)
    c = v.creases(t, c, ((1.62, 1.5, 0.8, 0.008, 0.34, 0.6), (1.72, -1.7, 0.8, 0.01, 0.28, -0.5), (1.6, -2.7, 0.9, 0.007, 0.36, 0.4), (1.78, 2.6, 0.9, 0.009, 0.24, 0.5)), t.y, np.arctan2(t.x, t.z + 0.006).astype(np.float32), 0.15, one, EDGE * 0.64)
    c = op.mix(edge(t, c, 0.55, 0.0044), c, op.smooth(-0.1, -0.14, t.z))

    return inside(t, c)


def hood_rim(t):
    c = fabric(t, COAT * 1.2, COAT_COOL, COAT_WARM, 83)

    return edge(t, c, 0.5, 0.003)


def balaclava(t):
    c = op.tone(t, op.rgb(22, 20, 26), 91, 0.6)

    return c * (1 + (op.vnoise(t.P, 340, 92) - 0.5) * 0.14)[:, None]


def polymer(color, shine=0.35):
    def paint(t):
        c = op.tone(t, color, op.stable(t.name), 0.7)
        c *= (1 + (op.vnoise(t.P, 420, 93) - 0.5) * 0.08)[:, None]
        spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 7 + 0.7 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 7
        c = op.mix(c, op.rgb(150, 142, 164), np.clip(spec * shine, 0, 1))
        scuff = op.smooth(0.6, 0.78, op.fbm(t.P, 60, 95, 2)) * op.gauss(t.d, 0.007)
        c = op.mix(c, op.rgb(140, 124, 120), scuff * 0.5)

        return edge(t, c, 0.75, 0.0034)

    return paint


def mask(t):
    c = polymer(MASK * 1.12)(t)
    ax = np.abs(t.x)
    front = (t.z > 0.05).astype(np.float32)
    c = op.line(c, t.y - 1.648 + 0.3 * ax, front, 0.5, 0.4, 0.0022)

    return op.line(c, ax - 0.032 - (1.648 - t.y) * 0.55, front * (t.y < 1.64), 0.5, 0.4, 0.002)


def canister(t):
    side = 1.0 if t.name.endswith("L") else -1.0
    axis = np.array((side * 0.66, -0.1, 0.74), np.float32)
    axis /= np.linalg.norm(axis)
    origin = np.array((side * 0.054, 1.602, 0.114), np.float32)
    h = (t.P - origin) @ axis
    c = polymer(MASK * 1.2, 0.4)(t)
    ring = np.maximum(op.band(h - 0.024, 0.0045, 0.0014), op.band(h - 0.054, 0.0055, 0.0014))
    bronze = metal(BRONZE)(t)
    c = op.mix(c, bronze, ring)

    return c * (1 - 0.4 * op.band(np.mod(h / 0.009, 1.0) - 0.5, 0.13) * (h > 0.03) * (h < 0.048))[:, None]


def grill(t):
    side = 1.0 if t.name.endswith("L") else -1.0
    axis = np.array((side * 0.66, -0.1, 0.74), np.float32)
    axis /= np.linalg.norm(axis)
    origin = np.array((side * 0.054, 1.602, 0.114), np.float32)
    rel = t.P - origin
    radial = rel - np.outer(rel @ axis, axis)
    r = np.linalg.norm(radial, axis=1)
    c = polymer(MASK * 0.92, 0.3)(t)

    for at in (0.009, 0.018):
        c = op.mix(c, t.fill(BRONZE * 0.66), op.band(r - at, 0.0018, 0.001) * 0.9)

    return c * (1 - 0.5 * op.band(radial[:, 0], 0.0016) * (r < 0.022))[:, None]


def valve(t):
    c = polymer(MASK * 1.15)(t)
    rel = np.hypot(t.x, t.y - 1.572)

    for k in range(3):
        c = c * (1 - 0.55 * op.band(t.y - (1.568 + 0.008 * k), 0.0016) * (np.abs(t.x) < 0.016))[:, None]

    return op.mix(c, t.fill(BRONZE * 0.7), op.band(rel - 0.024, 0.0022, 0.001) * 0.7)


def visor(t):
    x, y = t.x, t.y
    f = np.clip((y - 1.652) / 0.08, 0, 1)
    c = op.mix(t.fill(op.rgb(13, 13, 20)), op.rgb(32, 33, 48), op.smooth(0.1, 0.75, f))
    c = op.mix(c, op.rgb(58, 60, 82), op.gauss(f - 0.72, 0.17) * 0.75)
    horizon = f - 0.42 - 0.08 * np.sin(x * 34)
    c = op.mix(c, op.rgb(22, 22, 32), op.smooth(0.03, -0.06, horizon) * 0.6)
    skew = x * 0.9 + (y - 1.692) * 1.15

    for pos, w, a in ((-0.062, 0.009, 0.3), (-0.04, 0.003, 0.24), (0.074, 0.0035, 0.14)):
        c = op.mix(c, op.rgb(136, 140, 168), (1 - op.smooth(w * 0.55, w, np.abs(skew - pos))) * a)

    return op.mix(c, c * 0.5, op.smooth(0.08, 0.125, np.abs(x)) * 0.6)


RULES = (
    ("body_low_collar", collar),
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low_arm", sleeves),
    ("body_low", torso),
    ("coatcap", cap),
    ("coatyoke", yoke),
    ("coattab", yoke),
    ("bracestrap", web(WEB * 1.2)),
    ("bracebuckle", buckle),
    ("bracer", bracer),
    ("handpad", knee_cap),
    ("handpatch", knee_cap),
    ("coat_placket", sheet(COAT * 1.16, 33)),
    ("coat_tabard", sheet(COAT * 1.12, 35)),
    ("coat_front", sheet(COAT * 0.98, 37)),
    ("coat_side", sheet(COAT * 0.9, 39)),
    ("coat", sheet(COAT, 41)),
    ("cloak", sheet(COAT * 0.94, 43)),
    ("rig_cpatch", plain_patch),
    ("rig_shpatch", plain_patch),
    ("rig_patch", plain_patch),
    ("rig_cordtip", metal(BRONZE)),
    ("rig_cband", web(WEB * 1.02)),
    ("rig_cclasp", buckle),
    ("rig_radio", polymer(MASK * 1.3, 0.35)),
    ("rig_cord", web(op.rgb(112, 90, 72))),
    ("*_tab", tab),
    ("*_flap", flap),
    ("rig_buckle", buckle),
    ("rig_bbuckle", buckle),
    ("rig_bbar", metal(BRONZE)),
    ("rig_loop", web(WEB * 1.24)),
    ("rig_keeper", web(WEB * 1.24)),
    ("rig_cstrap", web(WEB * 1.08)),
    ("rig_strap", web()),
    ("rig_belt", web()),
    ("rig_", pouch),
    ("legpocket", sheet(TROUSER * 1.05, 45)),
    ("kneecap", knee_cap),
    ("kneesoft", knee_soft),
    ("kneestrap", web(WEB * 0.9)),
    ("legstrap", web()),
    ("legbuckle", buckle),
    ("ankle", web(TROUSER * 0.8)),
    ("wrist", wrist),
    ("armband", armband),
    ("bootlace", lace),
    ("bootcollar", op.nylon_paint(BOOT * 1.1, 0.007, 0.5, False)),
    ("boottongue", op.leather_paint(BOOT * 0.85)),
    ("bootheel", toe),
    ("boot", boot),
    ("shaft", boot),
    ("toecap", toe),
    ("sole", sole),
    ("lug", sole),
    ("headmask", mask),
    ("head", balaclava),
    ("visor", visor),
    ("gog_", polymer(MASK * 1.3, 0.45)),
    ("filter", canister),
    ("grill", grill),
    ("mask_valve", valve),
    ("mask_", polymer(MASK * 1.25, 0.4)),
    ("hoodrim", hood_rim),
    ("hood", hood),
    ("knuckle", knuckle),
    ("gtab", knuckle),
    ("gcuff", wrist),
    ("finger", glove),
    ("thumb", glove),
    ("thenar", glove),
    ("palm", glove),
    ("lod2_mitt", glove),
)

GROUPS = op.mask_groups(
    ("body_low", "hood", "coat", "cloak", "armband"),
    ("rig_", "bracer", "bracestrap", "bracebuckle", "legpocket", "kneecap", "kneesoft", "kneestrap", "legstrap", "legbuckle", "ankle"),
    ("palm", "finger", "thumb", "thenar", "knuckle", "gtab", "lod2_mitt", "gcuff", "handpad", "handpatch", "wrist", "boot", "sole", "shaft", "toecap", "lug"),
)


def sleeve(t):
    c = swat_hands.sleeve(t)
    cuff = op.band(t.s - 0.09 * t.h, 0.04, 0.003)
    leather = op.tone(t, op.rgb(66, 52, 52), 101, 0.8) * (1 + (op.vnoise(t.P, 640, 103) - 0.5) * 0.22)[:, None]
    c = c * (1 - 0.4 * op.gauss(t.s - 0.14 * t.h, 0.007))[:, None]
    c = op.mix(c, leather, cuff)

    for at in (0.06, 0.12):
        c = c * (1 - 0.35 * op.gauss(t.s - at * t.h, 0.0016))[:, None]
        c = op.mix(c, THREAD, op.band(t.s - at * t.h - 0.004, 0.0007) * op.dashes(t.c, 0.0042) * 0.7)

    bandage = op.band(t.s - 0.34 * t.h, 0.035, 0.003)
    c = op.mix(c, sp.webbing(t, TAN * 0.74, 105, False), bandage)

    return c


def hand_pad(t):
    c = sp.hardshell(t, KNEE, op.rgb(170, 150, 138), 107, 0.28, 0.45, 0.35)

    for at in (0.27, 0.5, 0.73):
        c = c * (1 - 0.5 * op.gauss(t.s - at * t.h, 0.0016))[:, None]

    return c


HAND_COLORS = {
    "UNIFORM": TAN * 1.6,
    "UNIFORM_DEEP": TAN_COOL * 1.35,
    "UNIFORM_FADE": TAN_WARM * 1.5,
    "UNIFORM_LIGHT": op.rgb(204, 172, 140),
    "SEAM": op.rgb(190, 158, 126),
    "GLOVE": GLOVE,
    "SUEDE": PALM,
    "LEGWEB": WEB,
    "BUCKLE": METAL,
    "THREAD": THREAD,
}

if __name__ == "__main__":
    HEMS.extend(json.load(open(os.path.join(op.paths("shade")[1], "hems.json"))))
    op.run("shade", RULES, GROUPS, HAND_COLORS, {"sleeve": sleeve, "pad": hand_pad}, style={"cloth": ("body_low", "hood", "coat", "cloak"), "flat": ("visor", "bootlace"), "bright": ("visor", "bootlace"), "cool": (0.93, 0.93, 1.04), "warm": (1.07, 1.0, 0.93)})
