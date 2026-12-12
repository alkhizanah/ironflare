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

NAVY = op.rgb(52, 54, 74)
NAVY_DEEP = op.rgb(31, 31, 46)
NAVY_LIGHT = op.rgb(72, 70, 90)
GREEN = op.rgb(94, 128, 38)
GREEN_DEEP = op.rgb(66, 94, 28)
GREEN_LIGHT = op.rgb(166, 204, 70)
GLOW = op.rgb(180, 255, 112)
FACE = op.rgb(46, 44, 56)
FACE_DEEP = op.rgb(30, 29, 40)
FACE_LIGHT = op.rgb(66, 62, 76)
ARMOUR = op.rgb(52, 49, 59)
EDGE = op.rgb(150, 140, 160)

P = {
    "vest": op.rgb(58, 53, 56),
    "pouch": op.rgb(70, 72, 52),
    "flap": op.rgb(82, 85, 60),
    "strap": op.rgb(72, 62, 54),
    "edge": op.rgb(136, 126, 110),
    "pack": op.rgb(52, 49, 54),
    "belt": op.rgb(72, 61, 51),
    "belt_pouch": op.rgb(88, 76, 63),
    "metal": op.rgb(94, 90, 90),
    "metal_edge": op.rgb(176, 170, 166),
    "buckle": op.rgb(108, 94, 78),
    "buckle_edge": op.rgb(188, 164, 134),
    "legweb": op.rgb(74, 62, 52),
    "holster": op.rgb(54, 49, 52),
    "holster_edge": op.rgb(156, 140, 126),
    "knee": op.rgb(80, 72, 71),
    "knee_edge": op.rgb(132, 118, 112),
    "knee_plate": op.rgb(88, 79, 77),
    "knee_soft": op.rgb(40, 35, 39),
    "dust": op.rgb(108, 94, 82),
    "knuckle": op.rgb(56, 53, 62),
    "patch": GREEN,
    "glove": op.rgb(38, 36, 46),
    "palm": op.rgb(56, 48, 49),
    "boot": op.rgb(68, 56, 52),
    "boot_deep": op.rgb(37, 33, 36),
    "boot_edge": op.rgb(156, 136, 118),
    "lace": op.rgb(33, 29, 31),
    "sole": op.rgb(36, 32, 33),
    "welt": op.rgb(76, 67, 60),
}


def jacket(t):
    ax = np.abs(t.x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    c = fp.cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, 11, 0.17, 0.22)
    c = fp.seam(c, ax - 0.215, am, 0.36, 0.2)
    c = fp.seam(c, op.wrap_angle(ath + 1.75) * 0.09, am * (ax < 0.65), 0.4, 0.22)
    c = fp.stitch_line(c, op.wrap_angle(ath + 1.75) * 0.09 - 0.006, ax, am * (ax < 0.65), EDGE, 0.7)
    c = v.creases(t, c, v.ARM_FOLDS, ax, ath, 0.09, am, EDGE * 0.62)
    panel = op.rect(ax - 0.4, op.wrap_angle(ath + 0.1) * 0.085, 0.07, 0.05, 0.02)
    c = op.mix(c, fp.cloth(t, ARMOUR, ARMOUR * 0.7, ARMOUR * 1.3, 15), (1 - op.smooth(-0.0008, 0.0008, panel)) * am)
    c = fp.seam(c, panel, am, 0.34, 0.24)

    return op.bevel(t, c, 0.18, 0.003, 0.16, EDGE)


def trousers(t):
    x, y, z = t.x, t.y, t.z
    arm, leg, torso, th, ath = op.regions(t)
    c = fp.cloth(t, NAVY * 1.04, NAVY_DEEP, NAVY_LIGHT, 23, 0.18, 0.22)
    outer = op.wrap_angle(th - 1.72) * 0.11
    c = fp.seam(c, outer, (y < 0.9).astype(np.float32), 0.36, 0.2)
    c = fp.stitch_line(c, outer - 0.006, y, (y < 0.9).astype(np.float32), EDGE, 0.65)
    c = fp.seam(c, x, ((y > 0.8) & (y < 0.95)).astype(np.float32), 0.36, 0.2)
    c = v.creases(t, c, v.LEG_FOLDS, y, th, 0.1, np.ones(t.n, np.float32), EDGE * 0.62)
    low = op.smooth(0.46, 0.25, y) * op.smooth(0.35, 0.75, op.fbm(t.P, 11, 25, 2))
    c = op.mix(c, P["dust"], low * 0.22)

    return op.bevel(t, c, 0.16, 0.003, 0.16, EDGE)


def sleeves(t):
    ax = np.abs(t.x)
    ath = np.arctan2(t.y - 1.438, t.z + 0.064).astype(np.float32)
    c = fp.sleeve_cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, 17)
    panel = op.rect(ax - 0.356, op.wrap_angle(ath + 0.1) * 0.08, 0.05, 0.045, 0.018)
    c = op.mix(c, fp.cloth(t, ARMOUR, ARMOUR * 0.7, ARMOUR * 1.3, 15), 1 - op.smooth(-0.0008, 0.0008, panel))
    c = fp.seam(c, panel, np.ones(t.n, np.float32), 0.34, 0.24)
    c = fp.stitch_line(c, op.wrap_angle(ath + 1.75) * 0.085, ax, (ax < 0.65).astype(np.float32), EDGE, 0.7)
    c = op.mix(c, fp.rib_cuff(t, NAVY_DEEP, NAVY_LIGHT), op.smooth(0.65, 0.652, ax))

    return c


def collar(t):
    c = fp.cloth(t, NAVY * 1.06, NAVY_DEEP, NAVY_LIGHT, 31)
    c = op.line(c, t.y - 1.515, np.ones(t.n, np.float32), 0.35, 0.2, 0.002)

    return op.bevel(t, c, 0.45, 0.0036, 0.2, EDGE)


def green(t):
    k = op.stable(t.name)
    c = op.tone(t, GREEN, k, 0.8)
    c = fp.facets(t, c, k, 0.15, 0.22, 0.05)
    c *= (1 + (op.vnoise(t.P, 380, k + 3) - 0.5) * 0.08)[:, None]
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 7 + 0.6 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 7
    c = op.mix(c, GREEN_LIGHT, np.clip(spec * 0.45, 0, 1))
    grime = op.smooth(0.55, 0.8, op.fbm(t.P, 22, k + 5, 2))
    c = op.mix(c, GREEN_DEEP * 0.8, grime * 0.5)
    c = op.stitch(t, c, 0.006, 0.25, 1e-4)
    chip = op.smooth(0.6, 0.78, op.fbm(t.P, 62, k + 7, 2)) * op.gauss(t.d, 0.006)
    c = op.mix(c, ARMOUR, chip * 0.7)

    return op.bevel(t, c, 0.55, 0.0032, 0.28, GREEN_LIGHT * 1.15)


def glow(t):
    axis = (t.FN * t.area[:, None]).sum(0)
    axis /= max(np.linalg.norm(axis), 1e-6)
    rel = t.P - t.mid
    r = np.linalg.norm(rel - np.outer(rel @ axis, axis), axis=1)
    c = op.mix(t.fill(op.rgb(226, 255, 190)), GLOW, op.smooth(0.006, 0.018, r))
    c = op.mix(c, GREEN, op.smooth(0.018, 0.026, r))

    return op.mix(c, ARMOUR * 0.8, op.smooth(0.03, 0.034, r))


def armour(t):
    k = op.stable(t.name)
    c = op.hard(t, ARMOUR, k, 0.55, 0.2, 0.45)
    c = fp.facets(t, c, k, 0.13, 0.2, 0.04)
    c = op.stitch(t, c, 0.008, 0.3)

    return fp.worn(t, c, EDGE, k + 3, 0.5, 0.0046)


def face(seed, color):
    def paint(t):
        c = fp.cloth(t, color, FACE_DEEP, FACE_LIGHT, seed, 0.2, 0.26)
        weave = np.sin((t.x + t.y) * 1300) * np.sin((t.z - t.y) * 1300)
        c *= (1 + 0.05 * weave)[:, None]
        x, y, z = t.x, t.y, t.z
        ax = np.abs(x)
        front = (z > 0.02).astype(np.float32)
        c = fp.seam(c, ax - 0.03 - (1.65 - y) * 0.75, front * (y < 1.645), 0.34, 0.2)

        if t.name == "face_flap":
            c = fp.seam(c, y - 1.6 + 0.2 * ax, front, 0.3, 0.2)
            c = op.line(c, y - 1.646, front, 0.34, 0.3, 0.0022)
        else:
            c = fp.seam(c, x, front * (y > 1.69), 0.2, 0.12)

        return op.bevel(t, c, 0.22, 0.0028, 0.18, FACE_LIGHT * 1.4)

    return paint


def cap(color):
    def paint(t):
        k = op.stable(t.name)
        c = fp.cloth(t, color, FACE_DEEP * 0.9, FACE_LIGHT, k, 0.12, 0.2)
        c *= (1 + (op.vnoise(t.P, 520, k + 1) - 0.5) * 0.14)[:, None]
        angle = np.arctan2(t.x, t.z + 0.008).astype(np.float32)
        panel = (np.mod(angle / (math.tau / 6) + 0.5, 1.0) - 0.5) * math.tau / 6 * 0.11

        if t.name == "cap_crown":
            c = fp.seam(c, panel, (t.y > 1.757).astype(np.float32), 0.36, 0.26)
            c = op.stitch(t, c, 0.006, 0.2)

        c = op.stitch(t, c, 0.0055, 0.4, 5e-5)

        return op.bevel(t, c, 0.4, 0.0032, 0.22, FACE_LIGHT * 1.7)

    return paint


def balaclava(t):
    c = op.tone(t, op.rgb(24, 23, 30), 91, 0.6)

    return c * (1 + (op.vnoise(t.P, 340, 92) - 0.5) * 0.14)[:, None]


RULES = (
    ("body_low_collar", collar),
    ("body_low_arm", sleeves),
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", jacket),
    ("glow", glow),
    ("accent", green),
    ("pauld", armour),
    ("elbowpad", armour),
    ("armguard", armour),
    ("elbowstrap", fp.strap(P["legweb"], P["edge"])),
    ("wristcuff", fp.gear(P["vest"], P["edge"], 0.007)),
    ("face_tie", fp.strap(FACE_DEEP * 1.2, EDGE)),
    ("face_flap", face(41, FACE * 1.12)),
    ("face_mask", face(43, FACE)),
    ("cap_brim", cap(FACE * 0.9)),
    ("cap_band", cap(FACE * 0.8)),
    ("cap_crown", cap(FACE * 1.04)),
    ("cap_", cap(FACE * 0.75)),
) + fp.common(P)

def shaded(fn):
    return lambda t: v.cavity(t, fn(t), 0.26)


RULES = tuple((prefix, shaded(fn) if prefix != "glow" else fn) for prefix, fn in RULES)

GROUPS = op.mask_groups(
    ("body_low",),
    ("plate", "cummer", "strap", "magp", "upper", "side", "admin", "radio", "pack", "lumbar", "belt", "buckle", "pauld", "elbowpad", "armguard", "elbowstrap", "legbuckle", "legbar", "legstrap", "kneestrap", "hanger", "platform", "holster", "legpouch", "kneesoft", "kneecap", "kneeplate"),
    ("finger", "palm", "thenar", "thumb", "knuckle", "gtab", "lod2_mitt", "gcuff", "handpad", "handpatch", "wriststrap", "wristtab", "wristcuff", "boot", "sole", "shaft", "toecap", "heelcup", "tread"),
)


def sleeve(t):
    c = swat_hands.sleeve(t) if not hasattr(swat_hands, "base_sleeve") else swat_hands.base_sleeve(t)
    start, end = 0.08 * t.h, 0.44 * t.h
    width = (0.22 - 0.03 * (t.s - start) / (end - start)) * t.w
    d = np.maximum(np.maximum(start - t.s, t.s - end), np.abs(t.c) - width)
    plate = sp.hardshell(t, ARMOUR, EDGE, 107, 0.25, 0.5, 0.4)
    inside = 1 - op.smooth(-0.0006, 0.0006, d)
    c = c * (1 - 0.45 * op.gauss(d - 0.004, 0.004))[:, None]
    c = op.mix(c, plate, inside)
    panel = np.maximum(np.maximum(0.15 * t.h - t.s, t.s - 0.39 * t.h), np.abs(t.c) - width * 0.45 + (t.s - 0.27 * t.h) * 0.06)
    green_c = sp.hardshell(t, GREEN, GREEN_LIGHT, 109, 0.3, 0.45, 0.35)
    c = c * (1 - 0.4 * op.gauss(panel - 0.002, 0.002) * inside)[:, None]
    c = op.mix(c, green_c, (1 - op.smooth(-0.0006, 0.0006, panel)) * inside)
    c = c * (1 - 0.4 * op.band(t.s - 0.27 * t.h, 0.0018) * inside)[:, None]
    cuff = op.band(t.s - 0.05 * t.h, 0.02, 0.002)
    c = op.mix(c, sp.webbing(t, P["vest"], 111, False), cuff)

    return op.mix(c, green_c, op.band(t.s - 0.56 * t.h, 0.012, 0.002) * (np.abs(t.c) < 0.2 * t.w))


def hand_pad(t):
    c = sp.hardshell(t, ARMOUR, EDGE, 113, 0.28, 0.45, 0.35)

    for at in (0.27, 0.5, 0.73):
        c = c * (1 - 0.5 * op.gauss(t.s - at * t.h, 0.0016))[:, None]

    return op.mix(c, GREEN, op.band(t.c, 0.004, 0.001))


HAND_COLORS = {
    "UNIFORM": NAVY,
    "UNIFORM_DEEP": NAVY_DEEP,
    "UNIFORM_FADE": NAVY_LIGHT,
    "UNIFORM_LIGHT": op.rgb(104, 100, 126),
    "SEAM": op.rgb(96, 92, 114),
    "GLOVE": P["glove"],
    "SUEDE": P["palm"],
    "LEGWEB": P["legweb"],
    "BUCKLE": P["buckle_edge"],
    "THREAD": op.rgb(122, 112, 108),
}

if __name__ == "__main__":
    op.run("volt", RULES, GROUPS, HAND_COLORS, {"sleeve": sleeve, "pad": hand_pad}, style={"cloth": ("body_low", "face_"), "flat": ("glow", "bootlace"), "bright": ("glow", "bootlace"), "cool": (0.9, 0.9, 1.08), "warm": (1.06, 1.0, 0.94)})
