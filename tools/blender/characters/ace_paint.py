import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
from opaint import band, bevel, fbm, gauss, mix, rect, rgb, smooth, stable, tone, vnoise

RED = rgb(122, 44, 44)
RED_DEEP = rgb(74, 24, 32)
RED_LIGHT = rgb(152, 64, 56)
NAVY = rgb(64, 68, 86)
NAVY_DEEP = rgb(40, 42, 56)
NAVY_LIGHT = rgb(100, 104, 122)
SCARF = rgb(46, 64, 100)
SCARF_DEEP = rgb(24, 34, 60)
SCARF_LIGHT = rgb(84, 108, 148)
MASK = rgb(30, 32, 44)
CAP = rgb(42, 40, 48)

P = {
    "vest": rgb(62, 49, 40),
    "pouch": rgb(94, 74, 56),
    "flap": rgb(108, 86, 64),
    "strap": rgb(96, 75, 56),
    "edge": rgb(150, 124, 100),
    "pack": rgb(70, 66, 48),
    "belt": rgb(70, 52, 38),
    "belt_pouch": rgb(100, 72, 54),
    "metal": rgb(134, 120, 104),
    "metal_edge": rgb(214, 196, 170),
    "buckle": rgb(128, 104, 78),
    "buckle_edge": rgb(200, 172, 138),
    "legweb": rgb(94, 72, 52),
    "holster": rgb(116, 82, 58),
    "holster_edge": rgb(180, 142, 112),
    "knee": rgb(112, 90, 70),
    "knee_edge": rgb(182, 154, 126),
    "knee_plate": rgb(124, 100, 78),
    "knee_soft": rgb(54, 44, 40),
    "dust": rgb(140, 118, 96),
    "knuckle": rgb(70, 58, 58),
    "patch": rgb(112, 138, 60),
    "glove": rgb(52, 48, 60),
    "palm": rgb(86, 66, 52),
    "boot": rgb(94, 72, 54),
    "boot_deep": rgb(60, 45, 36),
    "boot_edge": rgb(170, 140, 112),
    "lace": rgb(128, 102, 76),
    "sole": rgb(44, 36, 33),
    "welt": rgb(116, 90, 66),
}

def shirt(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    red = fp.cloth(t, RED, RED_DEEP, RED_LIGHT, 11, 0.16, 0.18)
    navy = fp.cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, 13, 0.15, 0.2)

    if t.name.startswith("body_low_arm"):
        c = fp.sleeve_cloth(t, RED, RED_DEEP, RED_LIGHT, 11)
        c = fp.seam(c, ax - 0.205, am, 0.4, 0.24)
        c = fp.stitch_line(c, ax - 0.216, ath * 0.08, am, RED_LIGHT, 0.6)
        c = fp.seam(c, op.wrap_angle(ath + 1.75) * 0.075, am * (ax < 0.645), 0.24, 0.12)
        c = mix(c, fp.rib_cuff(t, rgb(96, 32, 38), RED_LIGHT), smooth(0.650, 0.654, ax))

        return c

    if t.name == "body_low_collar":
        return navy

    shoulder = (y > 1.35 + 0.0) * smooth(0.085, 0.11, ax)

    return mix(navy, red, shoulder.astype(np.float32))


def trousers(t):
    x, y, z = t.x, t.y, t.z
    arm, leg, torso, th, ath = op.regions(t)
    c = fp.cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, 31, 0.15, 0.19, rgb(98, 82, 68))
    front = ((y > 0.8) & (y < 0.945) & (z > 0.0)).astype(np.float32)
    c = fp.seam(c, x - 0.006, front, 0.34, 0.16)
    c = fp.stitch_line(c, x + 0.018, y, front * (y > 0.83), NAVY_LIGHT * 1.3, 0.6)
    pocket = y - (0.955 - 0.085 * smooth(0.2, 1.35, th))
    c = fp.seam(c, pocket, ((th > 0.15) & (th < 1.45) & (y > 0.84)).astype(np.float32), 0.34, 0.2)
    back = ((y > 0.78) & (y < 0.945) & (z < 0.0)).astype(np.float32)
    c = fp.seam(c, x, back, 0.3, 0.1)

    return fp.seam(c, rect(np.abs(x) - 0.080, y - 0.866, 0.046, 0.034, 0.008), back, 0.3, 0.2)


def scarf(t):
    c = fp.cloth(t, SCARF, SCARF_DEEP, SCARF_LIGHT, 41, 0.22, 0.28)
    c = mix(c, SCARF_LIGHT, band(t.d - 0.007, 0.0012) * 0.5 * (t.name == "scarf_drape"))
    speck = smooth(0.80, 0.90, vnoise(t.P, 105, 43))

    c = mix(c, rgb(120, 134, 160), speck * 0.3)

    if t.name == "scarf_drape":
        c = c * 0.78

    return mix(c, SCARF_LIGHT * 1.2, np.clip(gauss(t.d, 0.004) * 0.45, 0, 1))


def bandana(t):
    c = fp.cloth(t, SCARF * 1.06, SCARF_DEEP, SCARF_LIGHT, 47, 0.24, 0.3)
    x, y = t.x, t.y
    u = np.mod((x + y * 0.62) / 0.021, 1.0) - 0.5
    v = np.mod((y - x * 0.62) / 0.021, 1.0) - 0.5
    diamond = np.abs(u) + np.abs(v)
    mark = (1 - smooth(0.11, 0.17, diamond))
    c = mix(c, rgb(130, 142, 168), mark * 0.4)
    ring = band(diamond - 0.44, 0.035, 0.02)
    c = mix(c, SCARF_DEEP * 0.8, ring * 0.25)
    c = mix(c, rgb(140, 152, 176), band(y - 1.566 - 2.2 * x * x, 0.0018, 0.001) * 0.5)

    for off in (1.604, 1.632):
        fold = y - off + 0.35 * np.abs(x) - 0.006 * np.sin(x * 90)
        c = c * (1 - 0.22 * gauss(fold, 0.0032))[:, None]
        c = c * (1 + 0.16 * gauss(fold - 0.0065, 0.004))[:, None]

    return c


def facewrap(t):
    c = fp.cloth(t, MASK * 0.86, MASK * 0.62, MASK * 1.3, 51, 0.14, 0.18)

    for off, tilt in ((1.672, 0.42), (1.704, -0.36)):
        fold = t.y - off - tilt * t.x
        c = c * (1 - 0.28 * gauss(fold, 0.003))[:, None]
        c = mix(c, SCARF * 0.9, gauss(fold - 0.006, 0.0038) * 0.4)

    return c


def balaclava(t):
    c = op.knit(t, rgb(32, 32, 44), 61, 0.0075, 0.14)

    return bevel(t, c, 0.4, 0.003, 0.2, rgb(110, 108, 130))


def cap(t):
    x, y, z = t.x, t.y, t.z
    c = fp.cloth(t, CAP, CAP * 0.7, CAP * 1.45, 71, 0.13, 0.2)
    h = np.arctan2(x, z - 0.012)
    seam = (np.mod(h / (math.tau / 6) + 0.5, 1.0) - 0.5) * math.tau / 6 * np.maximum(np.hypot(x, z - 0.012), 0.02)
    top = (y > 1.748).astype(np.float32)
    c = fp.seam(c, seam, top, 0.3, 0.3)
    c = fp.stitch_line(c, np.abs(seam) - 0.006, y + x, top, rgb(150, 142, 150), 0.55)

    return fp.seam(c, y - 1.748, np.ones(t.n, np.float32), 0.25, 0.22)


def cap_patch(t):
    return fp.gear(rgb(70, 60, 54), P["edge"], 0.004)(t)


def brim(t):
    c = fp.cloth(t, CAP * 0.9, CAP * 0.65, CAP * 1.4, 73, 0.1, 0.2)
    c = mix(c, rgb(130, 120, 128), np.clip(gauss(t.d, 0.0045) * 0.6, 0, 1))

    for off in (0.012, 0.024):
        c = fp.stitch_line(c, t.d - off, t.along, 1.0, rgb(150, 142, 150), 0.5)

    under = smooth(-0.2, -0.6, t.N[:, 1])

    return mix(c, c * 0.6, under)


def sleeve_patch(t):
    return fp.gear(rgb(60, 48, 46), P["edge"], 0.0055)(t)


RULES = (
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", shirt),
    ("scarf", scarf),
    ("facewrap", facewrap),
    ("bandana", bandana),
    ("knot", bandana),
    ("tail", bandana),
    ("headmask", balaclava),
    ("head", balaclava),
    ("cap_button", cap),
    ("cap_patch", cap_patch),
    ("cap_strap", fp.strap(rgb(150, 118, 78), rgb(210, 180, 130))),
    ("cap", cap),
    ("brim", brim),
    ("cuffrib", lambda t: fp.rib_cuff(t, rgb(104, 34, 40), RED_LIGHT)),
    ("sleevepatch", sleeve_patch),
) + fp.common(P)

group = op.mask_groups(
    uniform=("body_low_torso", "body_low_arm", "body_low_collar", "cuffrib", "scarf", "bandana", "knot", "tail", "cap", "brim"),
    gear=fp.GEAR,
    hands=fp.HANDS,
)

HAND_COLORS = {
    "UNIFORM": RED,
    "UNIFORM_DEEP": RED_DEEP,
    "UNIFORM_FADE": RED_LIGHT,
    "UNIFORM_LIGHT": rgb(182, 84, 70),
    "SEAM": rgb(172, 80, 68),
    "GLOVE": P["glove"],
    "SUEDE": P["palm"],
    "LEGWEB": P["strap"],
    "BUCKLE": P["buckle_edge"],
    "THREAD": P["edge"],
}

op.run("ace", RULES, group, HAND_COLORS, {"sleeve": fp.sleeve_hands(RED, RED_DEEP, RED_LIGHT)}, style={"cloth": ("body_low",), "flat": ("bootlace",), "bright": ("bootlace",)})
