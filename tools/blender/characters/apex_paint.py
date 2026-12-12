import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
from opaint import band, bevel, fbm, gauss, mix, rect, rgb, smooth, stable, tone, vnoise

YELLOW = rgb(130, 116, 44)
YELLOW_DEEP = rgb(84, 72, 28)
YELLOW_LIGHT = rgb(168, 152, 70)
GRAPHITE = rgb(60, 57, 66)
GRAPHITE_DEEP = rgb(34, 32, 40)
GRAPHITE_LIGHT = rgb(94, 89, 100)

P = {
    "vest": rgb(46, 44, 50),
    "pouch": rgb(60, 56, 60),
    "flap": rgb(68, 64, 68),
    "strap": rgb(52, 48, 54),
    "edge": rgb(122, 116, 116),
    "pack": rgb(56, 52, 58),
    "belt": rgb(40, 37, 42),
    "belt_pouch": rgb(58, 54, 60),
    "metal": rgb(96, 92, 96),
    "metal_edge": rgb(184, 180, 180),
    "buckle": rgb(40, 38, 42),
    "buckle_edge": rgb(126, 120, 124),
    "legweb": rgb(44, 41, 46),
    "holster": rgb(46, 42, 46),
    "holster_edge": rgb(120, 112, 112),
    "knee": rgb(70, 66, 76),
    "knee_edge": rgb(146, 138, 148),
    "knee_plate": rgb(80, 75, 86),
    "knee_soft": rgb(36, 34, 40),
    "dust": rgb(104, 96, 86),
    "knuckle": rgb(58, 54, 60),
    "patch": YELLOW,
    "glove": rgb(36, 35, 41),
    "palm": rgb(52, 49, 54),
    "boot": rgb(58, 54, 62),
    "boot_deep": rgb(36, 33, 40),
    "boot_edge": rgb(128, 120, 126),
    "lace": rgb(34, 32, 36),
    "sole": rgb(36, 33, 36),
    "welt": rgb(124, 108, 40),
}


def yellow(t, seed=21, jitter=0.15):
    return fp.cloth(t, YELLOW, YELLOW_DEEP, YELLOW_LIGHT, seed, jitter, 0.18)


def graphite(t, seed=23, jitter=0.15):
    return fp.cloth(t, GRAPHITE, GRAPHITE_DEEP, GRAPHITE_LIGHT, seed, jitter, 0.2)


def inside(d):
    return 1 - smooth(-0.001, 0.001, d)


def paint_panel(c, color, d, ones, dark=0.34):
    c = mix(c, color, inside(d))

    return fp.seam(c, d, ones, dark, 0.14)


def chest_edge(y):
    return np.interp(y, (1.125, 1.170, 1.250, 1.360, 1.475), (0.050, 0.096, 0.146, 0.190, 0.205)).astype(np.float32)


def jacket_body(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    ones = np.ones(t.n, np.float32)
    g = graphite(t)
    gold = yellow(t, 21, 0.1)
    front = z > 0.03
    chest = np.maximum.reduce([0.013 - ax, ax - chest_edge(y), 1.128 - y])
    shoulder = np.maximum(1.405 - y + 0.0 * ax, 0.105 - ax)
    back = np.maximum.reduce([np.interp(y, (1.16, 1.28, 1.46), (0.108, 0.094, 0.062)).astype(np.float32) - ax, ax - 0.178, 1.160 - y, y - 1.455])
    low = np.maximum.reduce([ax - 0.135, 1.126 - y, y - 1.168])
    c = paint_panel(g, gold, np.where(front, chest, np.where(z < -0.02, np.minimum(back, low), 1.0)), ones)
    c = paint_panel(c, gold, shoulder, ones)
    c = fp.seam(c, x, ((z < -0.02) & (y < 1.40)).astype(np.float32), 0.26, 0.14)

    return fp.stitch_line(c, y - 1.128, x + z, ones, GRAPHITE_LIGHT * 1.5, 0.5)


def torso_cloth(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    ones = np.ones(t.n, np.float32)

    if t.name.startswith("body_low_arm"):
        g = fp.sleeve_cloth(t, GRAPHITE, GRAPHITE_DEEP, GRAPHITE_LIGHT, 23)
        gold = fp.sleeve_cloth(t, YELLOW, YELLOW_DEEP, YELLOW_LIGHT, 21)
        top = np.cos(ath - 0.35)
        c = paint_panel(g, gold, np.maximum.reduce([0.128 - ax, ax - 0.300, -0.20 - top]), ones)
        c = paint_panel(c, gold, np.maximum(0.356 - ax, ax - 0.458), ones)
        c = fp.seam(c, ax - 0.205, ones, 0.34, 0.2)

        return fp.seam(c, op.wrap_angle(ath + 1.75) * 0.085, (ax < 0.655).astype(np.float32), 0.22, 0.1)

    return graphite(t, 25)


def trousers(t):
    x, y, z = t.x, t.y, t.z
    arm, leg, torso, th, ath = op.regions(t)
    ones = np.ones(t.n, np.float32)
    c = fp.cloth(t, GRAPHITE, GRAPHITE_DEEP, GRAPHITE_LIGHT, 31, 0.14, 0.2, rgb(92, 84, 70))
    gold = fp.cloth(t, YELLOW, YELLOW_DEEP, YELLOW_LIGHT, 33, 0.1, 0.18, rgb(110, 92, 60))
    centre = np.interp(y, (0.60, 0.74, 0.93), (0.42, 0.72, 1.12)).astype(np.float32)
    half = np.interp(y, (0.60, 0.66, 0.80, 0.93), (0.012, 0.048, 0.078, 0.070)).astype(np.float32)
    panel = np.maximum.reduce([np.abs(op.wrap_angle(th - centre)) * 0.105 - half, 0.600 - y, y - 0.930])
    c = paint_panel(c, gold, np.where(y < 0.94, panel, 1.0), ones)
    front = ((y > 0.8) & (y < 0.945) & (z > 0.0)).astype(np.float32)
    c = fp.seam(c, x - 0.006, front, 0.34, 0.16)
    back = ((y > 0.78) & (y < 0.945) & (z < 0.0)).astype(np.float32)
    c = fp.seam(c, x, back, 0.3, 0.1)

    return fp.seam(c, y - 0.865, (y > 0.84).astype(np.float32) * (z < 0.0), 0.3, 0.2)


def jcollar(t):
    c = yellow(t, 35, 0.12)
    c = fp.seam(c, t.y - 1.478, np.ones(t.n, np.float32), 0.35, 0.24)
    c = mix(c, graphite(t, 36), smooth(1.468, 1.462, t.y))

    return fp.stitch_line(c, t.y - 1.522, t.x + t.z, 1.0, YELLOW_LIGHT * 1.2, 0.6)


def chest_plate(t):
    c = yellow(t, 41, 0.08)
    c = fp.stitch_line(c, t.d - 0.008, t.along, 1.0, YELLOW_LIGHT * 1.25, 0.65)
    c = mix(c, YELLOW_LIGHT * 1.2, np.clip(gauss(t.d, 0.003) * 0.5, 0, 1))
    sx = 1.0 if t.name.endswith("L") else -1.0
    d = rect(t.x - sx * 0.090, t.y - 1.352, 0.022, 0.012, 0.004)
    c = mix(c, tone(t, rgb(168, 156, 110), 43), inside(d) * 0.7 * (t.name.endswith("R")))

    return c


def strap_paint(t):
    c = fp.strap(rgb(54, 49, 52), P["edge"])(t)

    return mix(c, rgb(176, 170, 166), band(t.d - 0.012, 0.0014) * op.dashes(t.along, 0.016) * 0.55)


def zip_tape(t):
    c = tone(t, rgb(24, 23, 28), 55, 0.6)
    teeth = band(np.mod(t.y / 0.0068, 1.0) * 0.0068 - 0.0034, 0.0018)

    return mix(c, P["metal_edge"] * 0.8, teeth * 0.7)


def hem(t):
    c = fp.gear(GRAPHITE * 0.9, P["edge"], 0.008)(t)

    return c * (1 - 0.3 * band(np.mod((t.x + t.z) / 0.014, 1.0) * 0.014 - 0.007, 0.002))[:, None]


def shoulder(t):
    c = yellow(t, 45, 0.08)
    c = mix(c, YELLOW_LIGHT * 1.15, np.clip(gauss(t.d - 0.0105, 0.0028) * 0.55, 0, 1))
    c = fp.seam(c, t.d - 0.0085, np.ones(t.n, np.float32), 0.45, 0.1)

    return mix(c, graphite(t, 46), smooth(0.0085, 0.0065, t.d))


def shoulder_badge(t):
    c = fp.plastic(rgb(48, 44, 52), P["edge"], 0.2, 0.35)(t)

    return fp.stitch_line(c, t.d - 0.0055, t.along, 1.0, rgb(150, 136, 70), 0.7)


def arm_band(t):
    c = yellow(t, 49, 0.12)
    c = fp.seam(c, np.abs(t.x) - 0.383, np.ones(t.n, np.float32), 0.4, 0.2)

    return mix(c, YELLOW_LIGHT * 1.15, np.clip(gauss(t.d, 0.003) * 0.5, 0, 1))


def forearm(t):
    c = fp.plastic(rgb(38, 35, 42), rgb(94, 88, 98), 0.25, 0.4)(t)
    ax = np.abs(t.x)

    return mix(c, tone(t, YELLOW, 51, 0.6), band(ax - 0.506, 0.006, 0.0014) * 0.9)


def forerib(t):
    return fp.plastic(rgb(52, 47, 56), rgb(108, 100, 112), 0.3, 0.35)(t)


def helmet(t):
    c = tone(t, rgb(56, 53, 58), 57, 0.7)
    c = fp.facets(t, c, 57, 0.05, 0.12, 0.03)
    c = mix(c, rgb(120, 114, 118), np.clip(gauss(t.d, 0.0026) * 0.14, 0, 1))
    scuff = smooth(0.66, 0.82, fbm(t.P, 40, 60, 2))
    c = mix(c, rgb(110, 102, 92), scuff * 0.22)
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    ones = np.ones(t.n, np.float32)
    wing = np.maximum.reduce([np.abs(ax - 0.062 + 0.35 * (y - 1.825)) - 0.011, 1.792 - y, y - 1.845])
    c = paint_panel(c, tone(t, YELLOW * 0.8, 59, 0.8), wing, ones, 0.3)
    c = fp.seam(c, x, ((z < 0.02) & (y > 1.78)).astype(np.float32), 0.3, 0.24)

    return fp.seam(c, y - 1.722 - 0.012 * np.clip(z / 0.14, 0, 1), ones, 0.3, 0.2)


def cup(t):
    c = fp.plastic(rgb(54, 50, 58), rgb(128, 120, 126), 0.3, 0.35)(t)
    r = np.hypot(t.y - 1.668, t.z - 0.016)
    face = (np.abs(t.FN[:, 0]) > 0.6).astype(np.float32)
    c = fp.seam(c, r - 0.034, face, 0.36, 0.28)

    return mix(c, tone(t, YELLOW, 55), band(r - 0.043, 0.0038, 0.001) * face * 0.9)


def cup_ring(t):
    c = fp.plastic(rgb(82, 76, 86), rgb(170, 162, 170), 0.35, 0.3)(t)
    r = np.hypot(t.y - 1.668, t.z - 0.016)
    face = (np.abs(t.FN[:, 0]) > 0.6).astype(np.float32)
    c = c * (1 - 0.5 * band(r - 0.013, 0.0026) * face)[:, None]

    return mix(c, tone(t, YELLOW, 57), inside(r - 0.007) * face)


def visor(t):
    x, y = t.x, t.y
    f = np.clip((y - 1.650) / 0.066, 0, 1)
    c = mix(t.fill(rgb(9, 10, 15)), rgb(32, 36, 50), smooth(0.1, 0.8, f))
    xs = (-0.100, -0.084, -0.056, -0.032, -0.008, 0.016, 0.038, 0.058, 0.082, 0.100)
    lower = np.interp(x, xs, (1.704, 1.688, 1.702, 1.690, 1.692, 1.693, 1.689, 1.701, 1.687, 1.703)).astype(np.float32)
    glass = mix(t.fill(rgb(112, 116, 136)), rgb(180, 182, 198), smooth(0.0, 0.020, y - lower))
    side = np.interp(x, (-0.09, -0.045, 0.005, 0.045, 0.09), (0.9, 1.0, 0.8, 0.92, 0.78)).astype(np.float32)
    shape = smooth(-0.0012, 0.0012, y - lower) * (1 - smooth(0.078, 0.094, np.abs(x))) * (t.z > 0.04)
    c = mix(c, glass, shape * side)
    skew = x * 0.9 + (y - 1.676) * 1.1

    for pos, w, alpha in ((-0.070, 0.006, 0.16), (0.082, 0.004, 0.10)):
        c = mix(c, rgb(150, 160, 186), (1 - smooth(w * 0.55, w, np.abs(skew - pos))) * alpha)

    return mix(c, c * 0.6, smooth(0.095, 0.13, np.abs(x)))


def visor_frame(t):
    return fp.plastic(rgb(34, 32, 38), rgb(110, 104, 112), 0.35, 0.25)(t)


def faceguard(t):
    c = fp.plastic(rgb(60, 57, 64), rgb(134, 126, 134), 0.22, 0.4)(t)
    x, y = t.x, t.y
    ax = np.abs(x)
    front = (t.z > 0.06).astype(np.float32)
    c = fp.seam(c, y - 1.638 + 0.26 * np.maximum(ax - 0.01, 0), front, 0.36, 0.28)
    c = fp.seam(c, ax - 0.036 - (1.64 - y) * 0.35, front * (y < 1.635), 0.34, 0.24)
    slots = band(np.mod(y / 0.0105, 1.0) * 0.0105 - 0.0052, 0.002) * front * (ax < 0.022) * (y < 1.595)

    return c * (1 - 0.55 * slots)[:, None]


def vent(t):
    c = fp.plastic(rgb(38, 35, 40), rgb(116, 108, 116), 0.3, 0.25)(t)

    return c * (1 - 0.55 * band(np.mod(t.y / 0.0085, 1.0) * 0.0085 - 0.0042, 0.0017))[:, None]


def balaclava(t):
    c = op.knit(t, rgb(30, 28, 34), 61, 0.0075, 0.14)

    return bevel(t, c, 0.4, 0.003, 0.2, rgb(108, 100, 112))


def boot_apex(t):
    base = fp.boot(P["boot"], P["boot_deep"], P["boot_edge"], P["lace"])(t)
    y, z = t.y, t.z
    side = np.sign(t.mid[0])
    u = t.x - side * 0.103

    if t.name.startswith("toecap"):
        return fp.boot(rgb(100, 95, 98), rgb(80, 76, 80), rgb(160, 154, 156), P["lace"])(t)

    if t.name.startswith("shaft"):
        base = mix(base, tone(t, YELLOW, 63), band(y - 0.215 - 0.35 * (z + 0.0), 0.011, 0.0015) * (np.abs(u) > 0.04) * 0.92)

    if t.name.startswith("heelcup"):
        base = mix(base, tone(t, YELLOW, 65), band(y - 0.122, 0.007, 0.0015) * 0.9)

    return base


def yellow_pouch(t):
    return fp.pouch(rgb(118, 102, 40), rgb(176, 160, 96))(t)


def yellow_flap(t):
    return fp.flap(rgb(126, 110, 44), rgb(182, 166, 100))(t)


RULES = (
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", torso_cloth),
    ("jacket", jacket_body),
    ("jcollar", jcollar),
    ("jhem", hem),
    ("chestplate", chest_plate),
    ("zip_pull", fp.plastic(P["metal"], P["metal_edge"], 0.4, 0.3)),
    ("zip", zip_tape),
    ("strap_chin", fp.strap(rgb(44, 41, 46), P["edge"])),
    ("strapback", strap_paint),
    ("sbuckle", fp.plastic(P["metal"], P["metal_edge"], 0.4, 0.35)),
    ("sclip", fp.plastic(P["buckle"], P["buckle_edge"])),
    ("spouch_flap", fp.flap(P["flap"], P["edge"])),
    ("spouch", fp.pouch(P["pouch"], P["edge"])),
    ("shcup", shoulder),
    ("shbadge", shoulder_badge),
    ("armband", arm_band),
    ("wristcuff", fp.strap(rgb(46, 43, 48), P["edge"])),
    ("elbow", fp.plastic(rgb(56, 52, 60), P["edge"], 0.25, 0.45)),
    ("forearm", forearm),
    ("forerib", forerib),
    ("beltpouch0_flap", yellow_flap),
    ("beltpouch0_tab", fp.strap(P["strap"], P["edge"])),
    ("beltpouch0_snap", fp.plastic(P["metal"], P["metal_edge"], 0.45, 0.3)),
    ("beltpouch0", yellow_pouch),
    ("helmetbrim", lambda t: fp.plastic(rgb(40, 37, 42), rgb(136, 130, 134), 0.25, 0.4)(t)),
    ("helmet", helmet),
    ("cupring", cup_ring),
    ("cup", cup),
    ("rail", fp.plastic(rgb(40, 37, 42), P["edge"])),
    ("visor", visor),
    ("gog_strap", fp.strap(rgb(40, 38, 44), P["edge"])),
    ("gog_", visor_frame),
    ("faceguard", faceguard),
    ("guardvent", vent),
    ("headmask", balaclava),
    ("head", balaclava),
    ("strap", strap_paint),
    ("boottongue", fp.leather(P["boot_deep"], P["boot_edge"])),
    ("bootlace", fp.strap(P["lace"], P["boot_edge"])),
    ("bootcollar", fp.gear(P["boot_deep"], P["boot_edge"], 0.007)),
    ("boot", boot_apex),
    ("shaft", boot_apex),
    ("toecap", boot_apex),
    ("heelcup", boot_apex),
) + fp.common(P)

group = op.mask_groups(
    uniform=("body_low_torso", "body_low_arm", "body_low_collar", "jacket", "jcollar", "chestplate", "armband", "helmet", "beltpouch0"),
    gear=fp.GEAR + ("strap", "jhem", "shcup", "shbadge", "elbow", "forearm", "forerib", "spouch"),
    hands=fp.HANDS,
)

HAND_COLORS = {
    "UNIFORM": GRAPHITE,
    "UNIFORM_DEEP": GRAPHITE_DEEP,
    "UNIFORM_FADE": GRAPHITE_LIGHT,
    "UNIFORM_LIGHT": rgb(100, 96, 108),
    "SEAM": rgb(112, 106, 116),
    "GLOVE": P["glove"],
    "SUEDE": P["palm"],
    "LEGWEB": P["strap"],
    "BUCKLE": P["buckle_edge"],
    "THREAD": rgb(150, 136, 70),
}


def apex_sleeve():
    base = fp.sleeve_hands(GRAPHITE, GRAPHITE_DEEP, GRAPHITE_LIGHT)

    def paint(t):
        c = base(t)
        lum = c @ np.array((0.3, 0.59, 0.11), np.float32)
        gold = np.clip(YELLOW * (lum / max(float(GRAPHITE @ np.array((0.3, 0.59, 0.11), np.float32)), 0.05))[:, None], 0, 1).astype(np.float32)
        ring = band(t.s - 0.47 * t.h, 0.060 * t.h, 0.004)
        c = mix(c, gold, ring)
        stripe = band(np.abs(t.c) - 0.27 * t.w, 0.05 * t.w, 0.002) * (t.s > 0.10 * t.h) * (t.s < 0.36 * t.h)
        c = mix(c, gold, stripe)
        guard = (np.abs(t.c) < 0.17 * t.w) * (t.s > 0.09 * t.h) * (t.s < 0.34 * t.h)
        c = mix(c, c * 1.35, guard.astype(np.float32) * 0.6)

        return c * (1 - 0.35 * band(t.s - 0.537 * t.h, 0.004 * t.h, 0.002))[:, None]

    return paint


op.run("apex", RULES, group, HAND_COLORS, {"sleeve": apex_sleeve()}, style={"cloth": ("body_low", "jacket", "jcollar", "chestplate"), "flat": ("visor", "bootlace"), "bright": ("visor", "bootlace")})
