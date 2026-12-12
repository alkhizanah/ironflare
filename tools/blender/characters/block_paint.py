import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
from opaint import band, bevel, fbm, gauss, mix, rect, rgb, smooth, stable, tone, vnoise

BROWN = rgb(80, 50, 40)
BROWN_DEEP = rgb(46, 28, 26)
BROWN_LIGHT = rgb(116, 80, 60)
DARK = rgb(38, 38, 50)
DARK_DEEP = rgb(22, 22, 32)
DARK_LIGHT = rgb(62, 62, 78)
HOOD = rgb(34, 34, 45)
HOOD_DEEP = rgb(17, 17, 25)
HOOD_LIGHT = rgb(58, 58, 74)
MASK = rgb(50, 48, 55)
MASK_DEEP = rgb(18, 17, 22)
MASK_LIGHT = rgb(96, 90, 96)
MASK_RIM = rgb(140, 130, 132)
LEGS = rgb(62, 59, 70)
ORANGE = rgb(156, 86, 40)

P = {
    "vest": rgb(48, 43, 42),
    "pouch": rgb(66, 59, 58),
    "flap": rgb(80, 71, 68),
    "strap": rgb(74, 65, 60),
    "edge": rgb(130, 118, 112),
    "pack": rgb(66, 52, 40),
    "belt": rgb(48, 40, 38),
    "belt_pouch": rgb(70, 58, 52),
    "metal": rgb(102, 94, 88),
    "metal_edge": rgb(176, 164, 152),
    "buckle": rgb(94, 82, 72),
    "buckle_edge": rgb(158, 142, 128),
    "legweb": rgb(74, 66, 62),
    "holster": rgb(66, 54, 50),
    "holster_edge": rgb(144, 124, 110),
    "knee": rgb(82, 75, 74),
    "knee_edge": rgb(142, 130, 124),
    "knee_plate": rgb(90, 83, 80),
    "knee_soft": rgb(46, 42, 44),
    "dust": rgb(120, 106, 94),
    "knuckle": rgb(70, 58, 56),
    "patch": ORANGE,
    "glove": rgb(40, 37, 43),
    "palm": rgb(64, 52, 48),
    "boot": rgb(58, 48, 46),
    "boot_deep": rgb(36, 30, 30),
    "boot_edge": rgb(138, 118, 106),
    "lace": rgb(108, 76, 54),
    "sole": rgb(34, 29, 29),
    "welt": rgb(82, 66, 56),
}


def leather_cloth(t, base, deep, light, seed):
    c = fp.cloth(t, base, deep, light, seed, 0.18, 0.22)
    c *= (1 + (fbm(t.P, 80, seed + 8, 2) - 0.5) * 0.16)[:, None]
    wear = smooth(0.58, 0.80, fbm(t.P, 17, seed + 9, 2))

    return mix(c, light * 1.15, wear * 0.18)


def torso_cloth(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    ones = np.ones(t.n, np.float32)

    if t.name.startswith("body_low_arm"):
        brown = fp.sleeve_cloth(t, BROWN, BROWN_DEEP, BROWN_LIGHT, 11)
        brown *= (1 + (fbm(t.P, 80, 19, 2) - 0.5) * 0.12)[:, None]
        brown = fp.seam(brown, ax - 0.205, am, 0.42, 0.26)
        brown = fp.seam(brown, op.wrap_angle(ath + 1.75) * 0.08, am, 0.28, 0.14)
        brown = fp.stitch_line(brown, ax - 0.216, ath * 0.08, am, BROWN_LIGHT * 1.35, 0.6)
        under = fp.sleeve_cloth(t, DARK * 1.1, DARK_DEEP, DARK_LIGHT, 13, False)
        under = mix(under, fp.rib_cuff(t, rgb(30, 30, 40), DARK_LIGHT), smooth(0.650, 0.654, ax))

        return mix(brown, under, smooth(0.540, 0.546, ax))

    c = fp.cloth(t, DARK, DARK_DEEP, DARK_LIGHT, 15, 0.14, 0.18)
    front = (z > 0.06).astype(np.float32)
    chest = rect(x, y - 1.325, 0.040, 0.034, 0.02)
    c = mix(c, tone(t, rgb(76, 66, 66), 16), band(np.abs(x) - 0.030 + (y - 1.325) * 0.8, 0.004, 0.001) * (y < 1.355) * (y > 1.30) * front * 0.8)
    c = mix(c, tone(t, ORANGE, 17), band(y - 1.318 + np.abs(x) * 0.7, 0.003, 0.001) * (np.abs(x) < 0.03) * front * 0.8)

    return c


def hoodie_parts(t):
    c = fp.cloth(t, DARK * 1.06, DARK_DEEP, DARK_LIGHT, stable(t.name), 0.14, 0.18)

    if t.name == "hpocket":
        c = fp.stitch_line(c, t.d - 0.008, t.along, 1.0, DARK_LIGHT * 1.35, 0.7)
        c = bevel(t, c, 0.4, 0.003, 0.2, DARK_LIGHT * 1.6)

    return c


def trousers(t):
    x, y, z = t.x, t.y, t.z
    arm, leg, torso, th, ath = op.regions(t)
    c = fp.cloth(t, LEGS, rgb(34, 33, 43), rgb(100, 94, 106), 31, 0.16, 0.22, rgb(110, 94, 82))
    front = ((y > 0.8) & (y < 0.945) & (z > 0.0)).astype(np.float32)
    c = fp.seam(c, x - 0.006, front, 0.34, 0.16)
    pocket = y - (0.955 - 0.085 * smooth(0.2, 1.35, th))
    c = fp.seam(c, pocket, ((th > 0.15) & (th < 1.45) & (y > 0.84)).astype(np.float32), 0.34, 0.2)
    c = mix(c, tone(t, ORANGE, 33), band(pocket + 0.006, 0.0022, 0.001) * ((th > 0.5) & (th < 1.0) & (y > 0.86)) * 0.85)
    back = ((y > 0.78) & (y < 0.945) & (z < 0.0)).astype(np.float32)
    c = fp.seam(c, x, back, 0.3, 0.1)

    return fp.seam(c, rect(np.abs(x) - 0.080, y - 0.866, 0.046, 0.034, 0.008), back, 0.3, 0.2)


def jacket(t):
    c = leather_cloth(t, BROWN, BROWN_DEEP, BROWN_LIGHT, stable(t.name) + 3)
    x, y, z = t.x, t.y, t.z
    ones = np.ones(t.n, np.float32)

    if t.name == "jacket":
        c = fp.seam(c, y - 1.092, ones, 0.42, 0.24)
        c = fp.stitch_line(c, y - 1.081, x + z, ones, BROWN_LIGHT * 1.35, 0.65)
        c = fp.seam(c, np.abs(x) - 0.155 - (1.40 - y) * 0.12, (z > 0.0) * (y > 1.09), 0.34, 0.2)
        c = fp.stitch_line(c, np.abs(x) - 0.145 - (1.40 - y) * 0.12, y, (z > 0.0) * (y > 1.09), BROWN_LIGHT * 1.35, 0.6)
        c = fp.seam(c, y - 1.405, (z < -0.02).astype(np.float32), 0.34, 0.2)
        c = fp.seam(c, x, (z < -0.02) * (y < 1.40), 0.28, 0.14)
        c = mix(c, c * 0.78, smooth(1.095, 1.080, y))
    else:
        c = fp.stitch_line(c, t.d - 0.008, t.along, ones, BROWN_LIGHT * 1.4, 0.75)

    if t.name.startswith("lapel"):
        c = c * 1.12
        c = mix(c, BROWN_LIGHT * 1.6, np.clip(gauss(t.d, 0.0045) * 0.55, 0, 1))

    return mix(c, BROWN_LIGHT * 1.25, np.clip(gauss(t.d, 0.0028) * 0.45, 0, 1))


def zip_tape(t):
    c = tone(t, rgb(46, 34, 30) if t.name.startswith("jzip") else rgb(26, 26, 34), 55, 0.6)
    teeth = band(np.mod(t.y / 0.0070, 1.0) * 0.0070 - 0.0035, 0.0018) * (t.d > 0.0)

    return mix(c, P["metal_edge"] * 0.8, teeth * 0.7)


def cord(t):
    c = tone(t, rgb(80, 66, 58), stable(t.name), 0.7)

    return c * (1 + 0.14 * np.sin((t.y + t.x) * 1900))[:, None]


def aglet(t):
    return fp.plastic(ORANGE, rgb(230, 170, 110))(t)


def hood(t):
    c = fp.cloth(t, HOOD, HOOD_DEEP, HOOD_LIGHT, 67, 0.17, 0.24)
    rb = np.hypot(t.x, t.z - 0.016)
    c = fp.seam(c, t.x, ((t.z < 0.0) | (t.y > 1.84)).astype(np.float32), 0.3, 0.22)

    if t.name == "hoodrim":
        c = mix(c, HOOD_LIGHT * 1.15, 0.45)
        c = fp.stitch_line(c, t.d - 0.006, t.along, 1.0, HOOD_LIGHT * 1.7, 0.6)

    inner = np.clip(-(t.N[:, 0] * t.x + t.N[:, 2] * (t.z - 0.016)) / np.maximum(rb, 0.02), 0, 1)

    if t.name == "hood":
        c = c * (1 - 0.55 * smooth(0.2, 0.7, inner))[:, None]

    return c


def face_mask(t):
    x, y = t.x, t.y
    c = fp.cloth(t, MASK, MASK_DEEP, MASK_LIGHT, 83, 0.34, 0.46)
    c = c * (1 + (vnoise(t.P, 420, 85) - 0.5) * 0.1)[:, None]

    for off, tilt, span in ((1.642, 0.55, 1.0), (1.690, -0.45, 0.8), (1.604, -0.5, 0.7)):
        fold = y - off - tilt * x - 0.004 * np.sin(x * 70)
        keep = smooth(0.085, 0.03, np.abs(x - 0.03 * np.sign(tilt))) * span
        c = c * (1 - 0.5 * gauss(fold, 0.0032) * keep)[:, None]
        c = mix(c, MASK_RIM * 0.82, gauss(fold - 0.0062, 0.0036) * keep * 0.55)

    if t.name == "facecloth":
        return c * (1.08 - 0.36 * smooth(1.70, 1.76, y))[:, None]

    if t.name == "facefold":
        c = c * 1.22

        return mix(c, MASK_RIM, np.clip(gauss(t.d, 0.0036) * 0.55, 0, 1))

    return mix(c, MASK_RIM * 0.9, np.clip(gauss(t.d, 0.004) * 0.5, 0, 1))


def balaclava(t):
    c = op.knit(t, rgb(30, 26, 30), 61, 0.0075, 0.14)

    return bevel(t, c, 0.4, 0.003, 0.2, rgb(110, 90, 96))


def shoulder_patch(t):
    return fp.gear(rgb(54, 46, 48), P["edge"], 0.0055)(t)


def cuff(t):
    c = leather_cloth(t, BROWN * 0.9, BROWN_DEEP, BROWN_LIGHT, stable(t.name))
    c = fp.stitch_line(c, np.abs(t.x) - 0.52, np.arctan2(t.y - 1.438, t.z) * 0.08, 1.0, BROWN_LIGHT * 1.4, 0.6)

    return mix(c, BROWN_LIGHT * 1.2, np.clip(gauss(t.d, 0.0028) * 0.5, 0, 1))


def chest_pocket(t):
    c = jacket(t)
    u, v, face, hu, hv = op.frame_of(t)
    c *= (0.86 + 0.24 * smooth(-hv, hv * 0.8, v))[:, None]

    return fp.seam(c, u, face * (np.abs(v) < hv * 0.8), 0.3, 0.2)


RULES = (
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", torso_cloth),
    ("jzip", zip_tape),
    ("jacket", jacket),
    ("lapel", jacket),
    ("jcollar", jacket),
    ("chestpocket", chest_pocket),
    ("lowpocket", chest_pocket),
    ("pocketsnap", fp.plastic(rgb(96, 76, 60), rgb(190, 164, 136))),
    ("rollcuff", cuff),
    ("rolledge", cuff),
    ("shoulderpatch", shoulder_patch),
    ("shoulderflap", jacket),
    ("hzip", zip_tape),
    ("hpocket", hoodie_parts),
    ("cord", cord),
    ("aglet", aglet),
    ("hooddrape", hood),
    ("hood", hood),
    ("facecloth", face_mask),
    ("facefold", face_mask),
    ("facedrape", face_mask),
    ("headmask", balaclava),
    ("head", balaclava),
) + fp.common(P)

group = op.mask_groups(
    uniform=("body_low_torso", "body_low_arm", "body_low_collar", "jacket", "lapel", "jcollar", "chestpocket", "lowpocket", "rollcuff", "rolledge", "shoulderflap"),
    gear=fp.GEAR + ("hood", "hpocket"),
    hands=fp.HANDS,
)

HAND_COLORS = {
    "UNIFORM": DARK,
    "UNIFORM_DEEP": DARK_DEEP,
    "UNIFORM_FADE": DARK_LIGHT,
    "UNIFORM_LIGHT": rgb(84, 84, 102),
    "SEAM": rgb(92, 90, 108),
    "GLOVE": P["glove"],
    "SUEDE": P["palm"],
    "LEGWEB": P["strap"],
    "BUCKLE": P["buckle_edge"],
    "THREAD": rgb(130, 96, 70),
}


def jacket_sleeve():
    import swat_hands

    base = fp.sleeve_hands(DARK, DARK_DEEP, DARK_LIGHT)

    def paint(t):
        c = base(t)
        brown = c @ np.array((0.3, 0.59, 0.11), np.float32)
        tint = (BROWN * (brown / max(float(DARK @ np.array((0.3, 0.59, 0.11), np.float32)), 0.05))[:, None]).astype(np.float32)
        upper = smooth(0.50 * t.h, 0.505 * t.h, t.s)
        c = mix(c, np.clip(tint, 0, 1), upper)
        roll = band(t.s - 0.54 * t.h, 0.045 * t.h, 0.004)
        c = mix(c, np.clip(tint * 0.82, 0, 1), roll)
        c = c * (1 - 0.4 * band(t.s - 0.495 * t.h, 0.006 * t.h, 0.002))[:, None]

        return c * (1 - 0.3 * band(t.s - 0.585 * t.h, 0.004 * t.h, 0.002))[:, None]

    return paint


op.run("block", RULES, group, HAND_COLORS, {"sleeve": jacket_sleeve()}, style={"cloth": ("body_low", "jacket", "hood"), "flat": ("bootlace",), "bright": ("bootlace",)})
