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

NAVY = op.rgb(54, 50, 62)
NAVY_DEEP = op.rgb(36, 34, 46)
NAVY_LIGHT = op.rgb(78, 70, 78)
CAMO_MID = op.rgb(86, 72, 66)
CAMO_TAN = op.rgb(112, 92, 76)
SCARF = op.rgb(114, 84, 58)
SCARF_DEEP = op.rgb(74, 52, 39)
SCARF_LIGHT = op.rgb(134, 103, 72)
HELM = op.rgb(108, 93, 82)
HELM_DARK = op.rgb(78, 68, 66)
MASK = op.rgb(40, 37, 46)
EDGE = op.rgb(184, 158, 130)
COOL_EDGE = op.rgb(160, 150, 172)

P = {
    "vest": op.rgb(95, 79, 65),
    "pouch": op.rgb(87, 71, 58),
    "flap": op.rgb(102, 85, 69),
    "strap": op.rgb(69, 56, 47),
    "edge": op.rgb(120, 102, 86),
    "pack": op.rgb(81, 68, 59),
    "belt": op.rgb(62, 49, 41),
    "belt_pouch": op.rgb(90, 74, 59),
    "metal": op.rgb(83, 74, 67),
    "metal_edge": op.rgb(151, 138, 124),
    "buckle": op.rgb(99, 83, 67),
    "buckle_edge": op.rgb(165, 145, 120),
    "legweb": op.rgb(67, 54, 44),
    "holster": op.rgb(94, 76, 62),
    "holster_edge": op.rgb(145, 123, 103),
    "knee": op.rgb(92, 78, 66),
    "knee_edge": op.rgb(128, 110, 94),
    "knee_plate": op.rgb(100, 85, 72),
    "knee_soft": op.rgb(45, 39, 39),
    "dust": op.rgb(111, 96, 82),
    "knuckle": op.rgb(91, 76, 65),
    "patch": op.rgb(92, 79, 63),
    "glove": op.rgb(42, 38, 45),
    "palm": op.rgb(58, 48, 45),
    "boot": op.rgb(88, 71, 55),
    "boot_deep": op.rgb(62, 49, 41),
    "boot_edge": op.rgb(145, 122, 99),
    "lace": op.rgb(46, 36, 31),
    "sole": op.rgb(39, 32, 29),
    "welt": op.rgb(85, 69, 54),
}


def camo(t, seed, amount=0.0):
    r = fp.hashed(t, seed, 97.0)
    n = op.fbm(t.P, 8.5, seed + 1, 2)
    m = op.fbm(t.P, 15.0, seed + 5, 2)
    level = n + (r - 0.5) * 0.22 + amount
    c = fp.cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, seed + 2, 0.17, 0.2)
    mid = fp.cloth(t, CAMO_MID, CAMO_MID * 0.75, CAMO_MID * 1.2, seed + 3, 0.15, 0.18)
    tan = fp.cloth(t, CAMO_TAN, CAMO_TAN * 0.8, CAMO_TAN * 1.18, seed + 4, 0.14, 0.18)
    c = op.mix(c, mid, op.smooth(0.545, 0.558, level))
    c = op.mix(c, tan, op.smooth(0.625, 0.638, level))

    return op.mix(c, c * 0.62, op.smooth(0.6, 0.612, m + (r - 0.5) * 0.14) * (level < 0.545))


def jacket(t):
    ax = np.abs(t.x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    c = camo(t, 11, 0.01)
    c = fp.seam(c, ax - 0.215, am, 0.36, 0.2)
    c = fp.seam(c, op.wrap_angle(ath + 1.75) * 0.085, am * (ax < 0.655), 0.4, 0.2)
    c = fp.stitch_line(c, op.wrap_angle(ath + 1.75) * 0.085 - 0.006, ax, am * (ax < 0.65), EDGE, 0.7)
    c = fp.seam(c, op.wrap_angle(ath - 1.2) * 0.085, am * (ax < 0.5), 0.3, 0.16)
    c = v.creases(t, c, v.ARM_FOLDS, ax, ath, 0.085, am, EDGE * 0.7)

    return op.bevel(t, c, 0.28, 0.0032, 0.2, EDGE)


def trousers(t):
    x, y, z = t.x, t.y, t.z
    arm, leg, torso, th, ath = op.regions(t)
    c = camo(t, 23, -0.012)
    outer = op.wrap_angle(th - 1.72) * 0.11
    c = fp.seam(c, outer, (y < 0.9).astype(np.float32), 0.36, 0.2)
    c = fp.stitch_line(c, outer - 0.006, y, (y < 0.9).astype(np.float32), EDGE, 0.65)
    c = v.creases(t, c, v.LEG_FOLDS, y, th, 0.1, np.ones(t.n, np.float32), EDGE * 0.7)
    low = op.smooth(0.46, 0.25, y) * op.smooth(0.35, 0.75, op.fbm(t.P, 11, 25, 2))
    c = op.mix(c, P["dust"], low * 0.3)

    return op.bevel(t, c, 0.24, 0.0032, 0.2, EDGE)


def sleeves(t):
    ax = np.abs(t.x)
    c = fp.sleeve_cloth(t, NAVY * 1.04, NAVY_DEEP, NAVY_LIGHT, 17)
    level = op.fbm(t.P, 8.5, 18, 2) + (fp.hashed(t, 19, 97.0) - 0.5) * 0.18
    lum = np.clip((c @ np.array((0.3, 0.59, 0.11), np.float32)) / float(NAVY @ np.array((0.3, 0.59, 0.11), np.float32)), 0.55, 1.6)[:, None]
    c = op.mix(c, CAMO_MID * lum, op.smooth(0.555, 0.57, level))
    c = op.mix(c, CAMO_TAN * lum, op.smooth(0.635, 0.65, level))
    c = op.mix(c, fp.rib_cuff(t, NAVY_DEEP, NAVY_LIGHT), op.smooth(0.65, 0.652, ax))

    return c


def collar(t):
    return fp.cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, 31)


def scarf(t):
    turn = np.arctan2(t.x, t.z + 0.012).astype(np.float32)
    c = fp.cloth(t, SCARF, SCARF_DEEP, SCARF_LIGHT, 53, 0.1, 0.16)
    slant = (t.y + 0.026 * np.sin(turn * 2.0 + 0.7) + 0.012 * np.sin(turn * 5.0)) * 1.0
    wave = np.sin(slant * 150 + 2.2 * np.sin(turn * 3.0 + slant * 31))
    patch = op.smooth(0.36, 0.64, op.fbm(t.P, 9.0, 59, 2))
    c = op.mix(c, SCARF_DEEP, op.smooth(0.25, 0.95, -wave) * (0.3 + 0.4 * patch))
    c = op.mix(c, SCARF_LIGHT, op.smooth(0.35, 0.95, wave) * (0.2 + 0.35 * (1 - patch)))
    weave = np.sin((t.x + t.y) * 900) * np.sin((t.x - t.y) * 900)
    c *= (1 + 0.05 * weave)[:, None]
    c *= (1 - 0.16 * op.smooth(0.2, -0.7, t.N[:, 1]))[:, None]
    c *= (1 - 0.12 * op.smooth(-0.04, -0.12, t.z))[:, None]

    return op.mix(c, SCARF_LIGHT, op.gauss(t.d, 0.003) * 0.16)


def helm_shell(t):
    k = op.stable(t.name)
    c = op.tone(t, HELM, k, 0.7)
    c = fp.facets(t, c, k, 0.1, 0.18, 0.04)
    blot = op.fbm(t.P, 15, 41, 2) + (fp.hashed(t, 43, 60.0) - 0.5) * 0.2
    c = op.mix(c, op.tone(t, HELM_DARK, 45, 0.7), op.smooth(0.55, 0.562, blot))
    c *= (1 + (op.vnoise(t.P, 380, 47) - 0.5) * 0.08)[:, None]
    ax = np.abs(t.x)
    one = np.ones(t.n, np.float32)
    c = op.line(c, ax - 0.05, ((t.y > 1.766) & (t.FN[:, 1] > 0.3)).astype(np.float32), 0.35, 0.22, 0.002)
    c = fp.worn(t, c, P["edge"], 49, 0.4, 0.004)

    for bx, by, bz in ((0.054, 1.752, 0.13), (0.122, 1.748, 0.05), (0.096, 1.744, -0.1)):
        r = np.linalg.norm(np.stack((ax - bx, t.y - by, t.z - bz), 1), axis=1)
        c = c * (1 - 0.45 * op.gauss(r - 0.0095, 0.003))[:, None]
        c = op.mix(c, t.fill(P["metal"]), 1 - op.smooth(0.0055, 0.0075, r))

    return op.bevel(t, c, 0.4, 0.0036, 0.24, EDGE)


def cup(t):
    c = fp.plastic(HELM * 0.96, EDGE, 0.2, 0.4)(t)
    r = np.hypot(t.y - 1.662, (t.z + 0.014) * 1.1)
    side = (np.abs(t.FN[:, 0]) > 0.6).astype(np.float32)

    return op.line(c, r - 0.028, side, 0.4, 0.25, 0.0022)


def polymer(color, shine=0.3):
    def paint(t):
        c = op.tone(t, color, op.stable(t.name), 0.7)
        c *= (1 + (op.vnoise(t.P, 420, 93) - 0.5) * 0.08)[:, None]
        spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 7 + 0.7 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 7
        c = op.mix(c, op.rgb(138, 130, 150), np.clip(spec * shine, 0, 1))

        return op.bevel(t, c, 0.65, 0.0034, 0.24, COOL_EDGE)

    return paint


def mask(t):
    c = polymer(MASK)(t)
    ax = np.abs(t.x)
    front = (t.z > 0.05).astype(np.float32)
    c = op.line(c, t.y - 1.646 + 0.3 * ax, front, 0.5, 0.4, 0.0022)
    c = op.line(c, ax - 0.034 - (1.646 - t.y) * 0.55, front * (t.y < 1.638), 0.5, 0.4, 0.002)

    for k in range(3):
        slot = np.hypot(np.maximum(np.abs(ax - 0.044) - 0.008, 0), t.y - (1.578 + 0.01 * k))
        c = c * (1 - 0.55 * op.band(slot, 0.002) * front)[:, None]

    return c


def balaclava(t):
    c = op.tone(t, op.rgb(24, 22, 29), 91, 0.6)

    return c * (1 + (op.vnoise(t.P, 340, 92) - 0.5) * 0.14)[:, None]


def visor(t):
    x, y = t.x, t.y
    f = np.clip((y - 1.652) / 0.076, 0, 1)
    c = op.mix(t.fill(op.rgb(14, 15, 24)), op.rgb(34, 38, 58), op.smooth(0.1, 0.75, f))
    c = op.mix(c, op.rgb(66, 72, 100), op.gauss(f - 0.72, 0.17) * 0.75)
    horizon = f - 0.42 - 0.08 * np.sin(x * 34)
    c = op.mix(c, op.rgb(16, 16, 26), op.smooth(0.03, -0.06, horizon) * 0.6)
    skew = x * 0.9 + (y - 1.692) * 1.15

    for pos, w, a in ((-0.062, 0.01, 0.34), (-0.038, 0.0032, 0.28), (0.074, 0.004, 0.15)):
        c = op.mix(c, op.rgb(150, 158, 190), (1 - op.smooth(w * 0.55, w, np.abs(skew - pos))) * a)

    return op.mix(c, c * 0.5, op.smooth(0.082, 0.128, np.abs(x)) * 0.6)


def plate_pad(t):
    k = op.stable(t.name)
    c = op.hard(t, P["knee"] * 0.9, k, 0.5, 0.12, 0.3)
    c = fp.facets(t, c, k, 0.1, 0.16, 0.04)
    blot = op.fbm(t.P, 13, k + 2, 2) + (fp.hashed(t, k + 4, 80.0) - 0.5) * 0.2
    c = op.mix(c, c * np.array((0.7, 0.68, 0.72), np.float32), op.smooth(0.55, 0.565, blot))
    c = op.bevel(t, c, 0.34, 0.0036, 0.26, P["knee_edge"])

    return fp.worn(t, c, P["knee_edge"], k + 1, 0.3, 0.005)


RULES = (
    ("body_low_collar", collar),
    ("body_low_arm", sleeves),
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", jacket),
    ("shplate", plate_pad),
    ("elbowpad", plate_pad),
    ("armguard", plate_pad),
    ("elbowstrap", fp.strap(P["legweb"], P["edge"])),
    ("wristcuff", fp.gear(P["vest"] * 0.86, P["edge"], 0.007)),
    ("wristband", fp.strap(P["strap"], P["edge"])),
    ("handpad", fp.plastic(P["knuckle"] * 0.72, P["edge"] * 0.8)),
    ("knuckle", fp.plastic(P["knuckle"] * 0.7, P["edge"] * 0.75)),
    ("gtab", fp.plastic(P["buckle"] * 0.68, P["edge"] * 0.75)),
    ("xstrap", fp.strap(P["strap"] * 0.72, P["edge"])),
    ("xbuckle", fp.plastic(P["buckle"], P["buckle_edge"])),
    ("helm_cupplate", fp.plastic(HELM_DARK * 0.8, EDGE)),
    ("helm_cup", cup),
    ("helm_band", fp.strap(HELM_DARK * 0.8, EDGE)),
    ("helm_strap", fp.strap(P["strap"] * 0.8, P["edge"])),
    ("helm_rail", polymer(op.rgb(52, 44, 44))),
    ("helm_shroud", polymer(op.rgb(46, 40, 42))),
    ("helm_mount", polymer(op.rgb(34, 30, 36))),
    ("helm_clip", polymer(op.rgb(52, 44, 44))),
    ("helm_top", fp.gear(HELM_DARK, EDGE, 0.006)),
    ("helm_counter", fp.gear(HELM_DARK * 1.05, EDGE, 0.007)),
    ("helmrim", polymer(op.rgb(56, 46, 44), 0.2)),
    ("helm", helm_shell),
    ("headmask", mask),
    ("head", balaclava),
    ("visor", visor),
    ("gog_", polymer(MASK * 1.2, 0.4)),
    ("mask_", polymer(MASK * 1.18, 0.36)),
) + fp.common(P)

def shaded(fn):
    return lambda t: v.cavity(t, fn(t), 0.26)


RULES = (("scarf", scarf),) + tuple((prefix, shaded(fn)) for prefix, fn in RULES)

GROUPS = op.mask_groups(
    ("body_low", "scarf"),
    ("plate", "cummer", "strap", "xstrap", "xbuckle", "magp", "upper", "side", "radio", "pack", "lumbar", "belt", "buckle", "shplate", "elbowpad", "armguard", "elbowstrap", "legbuckle", "legbar", "legstrap", "kneestrap", "hanger", "platform", "holster", "legpouch", "kneesoft", "kneecap", "kneeplate"),
    ("finger", "palm", "thenar", "thumb", "knuckle", "gtab", "lod2_mitt", "gcuff", "handpad", "handpatch", "wriststrap", "wristtab", "wristcuff", "wristband", "boot", "sole", "shaft", "toecap", "heelcup", "tread"),
)


def sleeve(t):
    c = swat_hands.sleeve(t) if not hasattr(swat_hands, "base_sleeve") else swat_hands.base_sleeve(t)
    angle = np.mod(t.u + 0.5, 1.0) - 0.5
    k = np.floor(t.u * 9).astype(np.float32) * 17.0 + np.floor((t.s + angle * 0.06) / 0.045).astype(np.float32) * 31.0
    r = np.sin(k * 12.9898) * 43758.5453
    r = (r - np.floor(r)).astype(np.float32)
    tri = ((np.mod(t.u * 9, 1.0) + np.mod((t.s + angle * 0.06) / 0.045, 1.0)) > 1.0).astype(np.float32)
    r = np.mod(r + tri * 0.47, 1.0)
    lum = (c @ np.array((0.3, 0.59, 0.11), np.float32)) / float(NAVY @ np.array((0.3, 0.59, 0.11), np.float32))
    c = op.mix(c, CAMO_MID * np.clip(lum, 0.6, 1.5)[:, None], op.smooth(0.64, 0.66, r))
    c = op.mix(c, CAMO_TAN * np.clip(lum, 0.6, 1.5)[:, None], op.smooth(0.84, 0.86, r))
    start, end = 0.14 * t.h, 0.42 * t.h
    d = np.maximum(np.maximum(start - t.s, t.s - end), np.abs(t.c) - 0.19 * t.w)
    plate = sp.hardshell(t, P["knee"], P["knee_edge"], 107, 0.25, 0.5, 0.4)
    inside = 1 - op.smooth(-0.0006, 0.0006, d)
    c = c * (1 - 0.45 * op.gauss(d - 0.004, 0.004))[:, None]
    c = op.mix(c, plate, inside)
    c = op.mix(c, plate * 0.72, op.band(d + 0.006, 0.0016) * inside)
    cuff = op.band(t.s - 0.07 * t.h, 0.028, 0.002)
    c = op.mix(c, sp.webbing(t, P["vest"] * 0.86, 109, False), cuff)

    return c


def hand_pad(t):
    c = sp.hardshell(t, P["knuckle"], P["knee_edge"], 111, 0.28, 0.45, 0.35)

    for at in (0.27, 0.5, 0.73):
        c = c * (1 - 0.5 * op.gauss(t.s - at * t.h, 0.0016))[:, None]

    return c


HAND_COLORS = {
    "UNIFORM": NAVY,
    "UNIFORM_DEEP": NAVY_DEEP,
    "UNIFORM_FADE": NAVY_LIGHT,
    "UNIFORM_LIGHT": op.rgb(120, 104, 100),
    "SEAM": op.rgb(110, 96, 96),
    "GLOVE": P["glove"],
    "SUEDE": P["palm"],
    "LEGWEB": P["legweb"],
    "BUCKLE": P["buckle_edge"],
    "THREAD": op.rgb(150, 126, 104),
}

if __name__ == "__main__":
    op.run("vagrant", RULES, GROUPS, HAND_COLORS, {"sleeve": sleeve, "pad": hand_pad}, style={"cloth": ("body_low", "scarf"), "flat": ("visor", "bootlace"), "bright": ("visor", "bootlace"), "cool": (0.9, 0.9, 1.07), "warm": (1.07, 1.0, 0.93)})
