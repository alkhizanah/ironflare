import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
import rwm_paint as p
import swat_hands
import swat_paint as sp

CLOTH = op.rgb(108, 94, 74)
CLOTH_DEEP = op.rgb(97, 84, 67)
CLOTH_LIGHT = op.rgb(124, 110, 89)
TROUSER = op.rgb(98, 84, 66)
TROUSER_DEEP = op.rgb(82, 71, 57)
VEST = op.rgb(82, 70, 48)
POUCH = op.rgb(74, 59, 39)
FLAP = op.rgb(92, 76, 52)
STRAP = op.rgb(62, 50, 36)
BELT = op.rgb(68, 53, 37)
BUCKLE = op.rgb(74, 62, 48)
BUCKLE_EDGE = op.rgb(176, 156, 124)
EDGE = op.rgb(150, 130, 100)
CLOTH_EDGE = op.rgb(170, 156, 128)
THREAD = op.rgb(158, 140, 108)
HELMET = op.rgb(124, 108, 82)
HELMET_EDGE = op.rgb(180, 164, 134)
PAD = op.rgb(108, 94, 72)
PAD_EDGE = op.rgb(172, 154, 122)
CUP = op.rgb(92, 80, 62)
GUN = op.rgb(52, 50, 48)
GUN_LIGHT = op.rgb(156, 150, 140)
BOOT = op.rgb(90, 72, 52)
BOOT_DEEP = op.rgb(60, 48, 37)
BOOT_EDGE = op.rgb(154, 132, 104)
SOLE = op.rgb(52, 42, 33)
WELT = op.rgb(108, 88, 64)
LACE = op.rgb(130, 110, 82)
DUST = op.rgb(126, 108, 84)
GLOVE = op.rgb(80, 66, 47)
PALM = op.rgb(60, 51, 41)
KNUCKLE = op.rgb(62, 58, 50)
FACE = op.rgb(38, 33, 33)
FRONT = (0.0, 0.0, 1.0)


def calm(t, c, color, amount):
    return op.mix(c, fp.facets(t, t.fill(color), 5, 0.05, 0.16, 0.02), amount)


def jacket(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    tm = (~arm).astype(np.float32)
    c = calm(t, fp.cloth(t, CLOTH, CLOTH_DEEP, CLOTH_LIGHT, 1, 0.07, 0.17, DUST), CLOTH, 0.4)
    patch = op.rect(ax - 0.44, op.wrap_angle(ath + 0.1) * 0.08, 0.075, 0.062, 0.025)
    reinforced = fp.cloth(t, VEST * 1.08, CLOTH_DEEP, CLOTH, 3, 0.1, 0.18)
    c = op.mix(c, reinforced, (1 - op.smooth(-0.0008, 0.0008, patch)) * am)
    c = p.seam(t, c, patch, am, THREAD)
    c = p.seam(t, c, ax - 0.208, am, THREAD, 0.7)
    c = fp.seam(c, op.wrap_angle(ath + 1.75) * 0.085, am * (ax < 0.66), 0.28, 0.16)
    c = p.seam(t, c, op.wrap_angle(ath - 1.5) * 0.085, am * (ax < 0.62), THREAD, 0.45)
    c = p.seam(t, c, ax - 0.6, am, THREAD, 0.5)
    c = p.seam(t, c, ax * 0.55 - (y - 1.33), tm * (y > 1.3), THREAD, 0.5)
    c = fp.seam(c, ax - 0.13, tm * (y < 1.1), 0.28, 0.16)
    c = op.line(c, x, tm * (z > 0.0) * (y > 1.4), 0.42, 0.26, 0.0026)

    return fp.seam(c, ax - 0.636, am, 0.4, 0.24)


def collar(t):
    c = fp.cloth(t, CLOTH * 0.96, CLOTH_DEEP, CLOTH_LIGHT, 9, 0.1, 0.18)
    c = p.seam(t, c, t.y - 1.522, np.ones(t.n, np.float32), THREAD, 0.6)

    return fp.seam(c, t.x, (t.z > 0).astype(np.float32), 0.45, 0.25, 0.0024)


def trousers(t):
    x, y = t.x, t.y
    arm, leg, torso, th, ath = op.regions(t)
    one = np.ones(t.n, np.float32)
    c = calm(t, fp.cloth(t, TROUSER, TROUSER_DEEP, CLOTH_LIGHT * 0.94, 11, 0.08, 0.21, DUST), TROUSER, 0.3)
    c = p.seam(t, c, op.wrap_angle(th - 1.72) * 0.095, (y < 0.9).astype(np.float32), THREAD, 0.55)
    knee = op.rect(th * 0.084, y - 0.51, 0.11, 0.115, 0.04)
    front = (np.abs(th) < 1.9).astype(np.float32)
    dark = fp.cloth(t, STRAP * 1.05, STRAP * 0.7, TROUSER, 13, 0.1, 0.18)
    c = op.mix(c, dark, (1 - op.smooth(-0.001, 0.001, knee)) * front)
    c = p.seam(t, c, knee, (np.abs(th) < 2.0).astype(np.float32), THREAD, 0.65)
    c = p.seam(t, c, y - (0.935 - 0.08 * op.smooth(0.2, 1.35, th)), ((th > 0.15) & (th < 1.45) & (y > 0.82)).astype(np.float32), THREAD, 0.6)
    c = fp.seam(c, x, ((y > 0.8) & (y < 0.96)).astype(np.float32), 0.3, 0.16)
    cargo = op.rect(op.wrap_angle(th - 1.2) * 0.095, y - 0.585, 0.048, 0.048, 0.012)
    c = p.seam(t, c, cargo, one * (y < 0.66), THREAD, 0.6)
    c = op.line(c, y - 0.61, ((cargo < 0) & (y < 0.66)).astype(np.float32), 0.35, 0.3, 0.002)

    return fp.seam(c, y - 0.382 - 0.016 * np.sin(th * 2), one, 0.32, 0.2)


def molle(t, c, h, y0, y1, face):
    return op.molle(t, c, h, y0, y1, face, 0.04, 0.023)


def carrier(t):
    c = fp.gear(VEST, EDGE, 0.012, 21)(t)
    front = t.name.endswith("front")
    sign = 1.0 if front else -1.0
    face = (t.FN[:, 2] * sign > 0.35).astype(np.float32)
    u = t.x * sign

    if front:
        c = molle(t, c, u, 1.215, 1.258, face)
    else:
        c = molle(t, c, u, 1.09, 1.4, face * (np.abs(u) > 0.1))

    return p.seam(t, c, t.y - 1.088, face, THREAD, 0.6)


def cummer(t):
    c = fp.gear(VEST * 0.94, EDGE, 0.01, 23)(t)
    radial = np.stack((t.x, np.zeros(t.n, np.float32), t.z), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-5)[:, None]

    return molle(t, c, np.arctan2(t.x, t.z) * 0.19, 1.092, 1.238, ((t.FN * radial).sum(1) > 0.35).astype(np.float32))


def platepocket(t):
    c = fp.gear(VEST * 1.1, EDGE, 0.008, 27)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)

    return p.seam(t, c, op.rect(u, w, hu * 0.84, hv * 0.76, 0.012), face, THREAD, 0.7)


def plainpatch(t):
    c = fp.gear(op.rgb(92, 84, 60), EDGE, 0.0045, 29)(t)
    c *= (1 + (op.vnoise(t.P, 520, 31) - 0.5) * 0.2)[:, None]

    return c


def dangler(t):
    c = fp.gear(POUCH * 1.06, EDGE, 0.01, 33)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)
    c *= (0.86 + 0.24 * op.smooth(-hv, hv, w))[:, None]
    d = op.rect(u, w + 0.012, hu * 0.7, hv * 0.62, 0.025)
    c = p.seam(t, c, d, face, THREAD, 0.85)
    zip_d = w + 0.022
    c = op.line(c, zip_d, face * (np.abs(u) < hu * 0.6), 0.55, 0.3, 0.0026)
    c = op.mix(c, GUN_LIGHT, op.band(zip_d - 0.004, 0.0014) * op.dashes(u, 0.0055) * face * (np.abs(u) < hu * 0.56) * 0.7)
    tab = op.rect(u + hu * 0.5, w + 0.036, 0.0055, 0.014, 0.002)

    return op.mix(c, GUN, (1 - op.smooth(-0.0006, 0.0006, tab)) * face)


def belt(t):
    c = fp.strap(BELT, EDGE)(t)
    v = t.y - 1.005
    c = c * (1 + 0.15 * op.band(v, 0.014) - 0.32 * op.band(np.abs(v) - 0.018, 0.0022))[:, None]
    h = np.arctan2(t.x, t.z) * 0.19

    return c * (1 - 0.3 * op.band((np.mod(h / 0.055, 1.0) - 0.5) * 0.055, 0.0026))[:, None]


def buckle(t):
    c = fp.plastic(BUCKLE, BUCKLE_EDGE, 0.3, 0.4)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT if t.name.startswith("shclip") else None)
    d = op.rect(np.abs(u) - hu * 0.5, w, hu * 0.17, hv * 0.46, 0.003)

    return c * (1 - 0.55 * (1 - op.smooth(-0.0004, 0.0004, d)) * face)[:, None]


def strapband(t):
    c = fp.strap(STRAP * 1.1, EDGE)(t)
    y = t.y
    mid = np.where(y > 0.73, 0.773, 0.686)

    return c * (1 + 0.16 * op.band(y - mid, 0.009) - 0.3 * op.band(np.abs(y - mid) - 0.012, 0.002))[:, None]


def holster(t):
    c = fp.leather(op.rgb(104, 82, 55), EDGE)(t)
    u, w, face, hu, hv = op.frame_of(t, (1.0, 0.0, 0.0))
    d = op.rect(u, w, hu * 0.66, hv * 0.76, 0.012)

    return p.seam(t, c, d, face * (hv > 0.03), THREAD, 0.7)


def platform(t):
    c = fp.gear(STRAP * 1.14, EDGE, 0.01)(t)
    u, w, face, hu, hv = op.frame_of(t, (np.sign(t.mid[0]), 0.0, 0.0))

    return molle(t, c, u, t.lo[1] + 0.012, t.hi[1] - 0.012, face)


def velcro(t):
    c = fp.gear(TROUSER * 0.9, EDGE, 0.0055, 37)(t)
    c *= (1 + (op.vnoise(t.P, 480, 39) - 0.5) * 0.34)[:, None]

    return c


def kneebase(t):
    c = fp.gear(STRAP * 1.05, EDGE, 0.009)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)

    return p.seam(t, c, op.rect(u, w, hu * 0.82, hv * 0.86, 0.03), face, THREAD, 0.8)


def kneecap(t):
    c = fp.knee_cap(PAD, PAD_EDGE, DUST)(t)
    u = t.x - t.mid[0]
    w = t.y - t.mid[1]
    face = (t.FN[:, 2] > 0.3).astype(np.float32)

    for at in (0.046, 0.056):
        c = c * (1 - 0.55 * op.band(w - at, 0.0026) * (np.abs(u) < 0.024) * face)[:, None]

    return c


def kneeplate(t):
    c = fp.plastic(PAD * 0.86, PAD_EDGE, 0.15, 0.5)(t)
    u = t.x - t.mid[0]
    w = t.y - t.mid[1]
    face = (t.FN[:, 2] > 0.5).astype(np.float32)
    d = op.rect(u, w, 0.019, 0.019, 0.003)
    c = op.line(c, d, face, 0.45, 0.4, 0.0017)
    c *= (1 + (op.vnoise(t.P, 460, 41) - 0.5) * 0.24 * (d < 0) * face)[:, None]

    for k in (1.0, -1.0):
        c = c * (1 - 0.4 * op.band((u + k * w) * 0.707, 0.0014) * (d < 0) * face)[:, None]

    return c


def sleevepocket(t):
    c = fp.gear(CLOTH * 0.98, CLOTH_EDGE, 0.009, 43)(t)
    ax = np.abs(t.x)

    return op.line(c, ax - 0.236, np.ones(t.n, np.float32), 0.42, 0.32, 0.0022)


def helmet(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    c = fp.plastic(HELMET, HELMET_EDGE, 0.2, 0.4)(t)
    c *= (0.88 + 0.22 * op.smooth(1.70, 1.84, y))[:, None]
    rim = 1.724 + 0.008 * np.clip(z / 0.15, 0, 1) - 0.056 * np.clip(-z / 0.14, 0, 1) ** 1.2
    over = y - rim
    trim = (1 - op.smooth(0.008, 0.0105, over)) * (t.FN[:, 1] > -0.5)
    c = op.mix(c, c * 0.56, trim)
    c = op.line(c, over - 0.012, np.ones(t.n, np.float32), 0.28, 0.26, 0.0017)
    top = ((y > 1.775) & (t.FN[:, 1] > 0.35)).astype(np.float32)
    loop = op.rect(ax - 0.07, z + 0.012, 0.026, 0.056, 0.01)
    rough = (op.vnoise(t.P, 520, 47) - 0.5)
    c = op.mix(c, HELMET * 0.82 * (1 + rough * 0.5)[:, None], (1 - op.smooth(-0.001, 0.001, loop)) * top)
    c = p.seam(t, c, loop, top, THREAD, 0.5)
    back = op.rect(x, z + 0.092, 0.04, 0.022, 0.008)
    c = op.mix(c, HELMET * 0.8 * (1 + rough * 0.5)[:, None], (1 - op.smooth(-0.001, 0.001, back)) * top)

    for vx, vz, hu, hw in ((0.03, 0.074, 0.007, 0.018), (0.1, -0.056, 0.007, 0.018)):
        slot = op.rect(ax - vx, z - vz, hu, hw, 0.006)
        c = op.mix(c, HELMET_EDGE, op.band(slot - 0.0026, 0.0018) * top * 0.8)
        c = op.mix(c, op.rgb(34, 28, 24), (1 - op.smooth(-0.0008, 0.0008, slot)) * top)

    for bx, by, bz in ((0.044, 1.748, 0.135), (0.112, 1.772, 0.068), (0.092, 1.748, -0.092)):
        r = np.linalg.norm(np.stack((ax - bx, y - by, z - bz), 1), axis=1)
        c = c * (1 - 0.45 * op.gauss(r - 0.0095, 0.003))[:, None]
        c = op.mix(c, GUN, 1 - op.smooth(0.0052, 0.0072, r))

    return c


def rail(t):
    c = fp.plastic(op.rgb(84, 70, 52), HELMET_EDGE, 0.2, 0.45)(t)

    return c * (1 - 0.45 * op.band(np.mod(t.z / 0.019, 1.0) * 0.019 - 0.0095, 0.0026) * (np.abs(t.FN[:, 0]) > 0.6))[:, None]


def cup(t):
    c = fp.plastic(CUP, HELMET_EDGE, 0.22, 0.45)(t)
    r = np.hypot((t.y - 1.662) * 0.86, t.z - 0.012)
    side = (np.abs(t.FN[:, 0]) > 0.6).astype(np.float32)
    c = op.line(c, r - 0.03, side, 0.45, 0.35, 0.0022)
    button = np.hypot(t.y - 1.644, t.z - 0.022)

    return op.mix(c, GUN, (1 - op.smooth(0.0065, 0.0085, button)) * side)


def nv_axis(name):
    x, depth, z, yaw = {"A": (0.029, 0.104, 1.846, 9), "B": (-0.029, 0.104, 1.846, -9), "C": (0.07, 0.074, 1.816, 36), "D": (-0.07, 0.074, 1.816, -36)}[name[2]]
    yaw = np.radians(yaw)
    axis = np.array((np.sin(yaw) * np.cos(0.36), np.sin(0.36), np.cos(yaw) * np.cos(0.36)), np.float32)

    return np.array((x, z, depth), np.float32), axis


def nvtube(t):
    c = p.metal(t, GUN, GUN_LIGHT, op.stable(t.name))
    base, axis = nv_axis(t.name)
    h = (t.P - base) @ axis

    for at in (0.014, 0.043, 0.066):
        c = op.line(c, h - at, np.ones(t.n, np.float32), 0.5, 0.45, 0.0018)

    return c


def nvlens(t):
    base, axis = nv_axis(t.name)
    rel = t.P - base
    h = rel @ axis
    q = rel - h[:, None] * axis
    r = np.linalg.norm(q, axis=1)
    c = op.mix(t.fill(op.rgb(9, 11, 13)), op.rgb(22, 32, 34), op.smooth(0.016, 0.005, r))
    c = op.mix(c, p.metal(t, GUN, GUN_LIGHT, 53), op.smooth(0.0165, 0.018, r))
    glint = np.linalg.norm(q - np.array((-0.006, 0.007, 0.0), np.float32), axis=1)

    return op.mix(c, op.rgb(106, 128, 128), (1 - op.smooth(0.0014, 0.0036, glint)) * 0.6)


def gun(t):
    return p.metal(t, GUN, GUN_LIGHT, op.stable(t.name))


def balaclava(t):
    c = op.tone(t, op.rgb(34, 29, 28), 51, 0.6)

    return c * (1 + (op.vnoise(t.P, 340, 52) - 0.5) * 0.14)[:, None]


def faceshield(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    c = fp.facets(t, t.fill(FACE), 55, 0.12, 0.34, 0.02)
    f = np.clip((y - 1.58) / 0.145, 0, 1)
    c *= (0.72 + 0.44 * op.smooth(0.0, 0.85, f))[:, None]
    skew = x * 0.9 + (y - 1.665) * 1.2

    for pos, width, a in ((-0.056, 0.014, 0.16), (-0.024, 0.0042, 0.2), (0.07, 0.006, 0.08)):
        c = op.mix(c, op.rgb(142, 122, 112), (1 - op.smooth(width * 0.5, width, np.abs(skew - pos))) * a)

    chevron = y - 1.668 + 0.42 * np.minimum(ax, 0.07)
    front = (z > 0.05).astype(np.float32)
    c = op.line(c, chevron, front * (ax < 0.07), 0.3, 0.4, 0.0022)

    return p.edge(t, c, op.rgb(138, 118, 108), 0.35, 0.003)


def hoodback(t):
    c = fp.cloth(t, STRAP * 0.95, STRAP * 0.6, CLOTH * 0.9, 47, 0.12, 0.2)
    one = np.ones(t.n, np.float32)

    return p.seam(t, c, t.x, one, THREAD, 0.5)


def pack(t):
    c = fp.gear(VEST * 0.98, EDGE, 0.012, 61)(t)
    u, w, face, hu, hv = op.frame_of(t, (0.0, 0.0, -1.0))
    c *= (0.86 + 0.24 * op.smooth(-hv, hv, w))[:, None]

    return p.seam(t, c, op.rect(u, w, hu * 0.74, hv * 0.76, 0.02), face, THREAD, 0.7)


def armband(t):
    c = fp.strap(STRAP * 1.12, EDGE)(t)
    ax = np.abs(t.x)

    return op.line(c, ax - 0.657, np.ones(t.n, np.float32), 0.42, 0.32, 0.0024)


boot = fp.boot(BOOT, BOOT_DEEP, BOOT_EDGE, LACE)
pouch = fp.pouch(POUCH, EDGE)
magpouch = fp.pouch(POUCH * 1.04, EDGE, FRONT)
flap = fp.flap(FLAP, EDGE)
web = fp.strap(STRAP, EDGE)
glove = fp.glove(GLOVE, PALM, EDGE)

RULES = (
    ("body_low_collar", collar),
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", jacket),
    ("carrier", carrier),
    ("cummer", cummer),
    ("magtab", buckle),
    ("magpouch", magpouch),
    ("magflap", fp.flap(FLAP, EDGE)),
    ("platepocket", platepocket),
    ("plainpatch", plainpatch),
    ("topbar", web),
    ("carabiner_loop", web),
    ("carabiner", gun),
    ("shstrap", fp.gear(VEST * 1.08, EDGE, 0.009)),
    ("shloop", web),
    ("shclip", buckle),
    ("molle", fp.strap(VEST * 1.14, EDGE)),
    ("radioback", fp.pouch(STRAP * 1.1, EDGE, (0.0, 0.0, -1.0))),
    ("radio_cap", gun),
    ("radio", fp.plastic(op.rgb(72, 64, 52), BUCKLE_EDGE)),
    ("antenna", gun),
    ("beltp", fp.pouch(POUCH * 0.92, EDGE)),
    ("dangler_flap", flap),
    ("dangler", dangler),
    ("*_flap", flap),
    ("*_tab", buckle),
    ("belt", belt),
    ("utility", pouch),
    ("sidemag", pouch),
    ("tstrap", strapband),
    ("tkeeper", fp.strap(STRAP * 1.3, EDGE)),
    ("tclip", buckle),
    ("drop_plate", platform),
    ("droppouch", pouch),
    ("droptop", flap),
    ("dropclip", buckle),
    ("holster_plate", platform),
    ("holster_clip", buckle),
    ("holster_flap", flap),
    ("holster", holster),
    ("hanger", web),
    ("velcro", velcro),
    ("kneebase", kneebase),
    ("kneecap", kneecap),
    ("kneeplate", kneeplate),
    ("kstrap", web),
    ("sleevepocket", sleevepocket),
    ("armpatch", plainpatch),
    ("wrist", armband),
    ("elbow", fp.plastic(PAD * 0.92, PAD_EDGE, 0.16, 0.5)),
    ("shcap", fp.gear(VEST * 1.05, EDGE, 0.007)),
    ("packweb", web),
    ("pack", pack),
    ("grab", web),
    ("bootlace", fp.strap(LACE, BOOT_EDGE)),
    ("bootcollar", fp.gear(BOOT_DEEP, BOOT_EDGE, 0.007)),
    ("boottongue", fp.leather(BOOT_DEEP, BOOT_EDGE)),
    ("bheel", fp.leather(BOOT_DEEP, BOOT_EDGE)),
    ("boot", boot),
    ("shaft", boot),
    ("sole", fp.sole(SOLE, BOOT_EDGE, WELT)),
    ("headmask", faceshield),
    ("head", balaclava),
    ("hoodback", hoodback),
    ("helmet", helmet),
    ("railclip", gun),
    ("rail", rail),
    ("cupyoke", rail),
    ("cup", cup),
    ("chinstrap", fp.strap(STRAP * 1.06, EDGE)),
    ("chincup", fp.gear(STRAP * 1.06, EDGE, 0.005)),
    ("micboom", gun),
    ("mic", gun),
    ("shroud", gun),
    ("nvarm", gun),
    ("nvwing", gun),
    ("nvpod", gun),
    ("*_tube", nvtube),
    ("*_lens", nvlens),
    ("rearpouch", fp.gear(HELMET * 0.82, HELMET_EDGE, 0.007)),
    ("knuckle", fp.plastic(KNUCKLE, BUCKLE_EDGE, 0.3, 0.4)),
    ("gtab", fp.plastic(KNUCKLE * 1.1, BUCKLE_EDGE)),
    ("gcuff", fp.gear(GLOVE * 0.92, EDGE, 0.007)),
    ("finger", glove),
    ("thumb", glove),
    ("thenar", glove),
    ("palm", glove),
    ("lod2_mitt", glove),
)

GROUPS = op.mask_groups(
    ("body_low", "sleevepocket", "hoodback", "velcro", "helmet", "rearpouch"),
    ("carrier", "cummer", "mag", "platepocket", "topbar", "carabiner_loop", "shstrap", "shloop", "shclip", "molle", "radio", "belt", "dangler", "utility", "sidemag", "tstrap", "tkeeper", "tclip", "drop", "holster", "hanger", "knee", "kstrap", "wrist", "elbow", "shcap", "pack", "grab"),
    ("palm", "finger", "thumb", "thenar", "knuckle", "gtab", "lod2_mitt", "gcuff", "boot", "sole", "shaft", "bheel"),
)


def sleeve(t):
    c = swat_hands.sleeve(t)
    c = p.vm_band(t, c, 0.085, 0.024, STRAP * 1.1, STRAP * 0.7)
    c = p.vm_band(t, c, 0.36, 0.012, STRAP, STRAP * 0.6, 69)

    return p.vm_plate(t, c, 0.21, 0.05, 0.1, 0.03, VEST * 1.08, EDGE, 71)


def hand_pad(t):
    c = sp.hardshell(t, KNUCKLE, GUN_LIGHT, 67, 0.3, 0.45, 0.35)

    for at in (0.27, 0.5, 0.73):
        c = c * (1 - 0.5 * op.gauss(t.s - at * t.h, 0.0016))[:, None]

    return c


HAND_COLORS = {
    "UNIFORM": CLOTH,
    "UNIFORM_DEEP": CLOTH_DEEP,
    "UNIFORM_FADE": CLOTH_LIGHT * 0.94,
    "UNIFORM_LIGHT": CLOTH_LIGHT,
    "SEAM": THREAD,
    "GLOVE": GLOVE,
    "SUEDE": PALM,
    "LEGWEB": STRAP,
    "BUCKLE": BUCKLE_EDGE,
    "THREAD": THREAD * 0.9,
}

if __name__ == "__main__":
    lifted = ("head", "helm", "hoodback", "rail", "cup", "chinstrap", "chincup", "mic", "shroud", "nv", "rearpouch")
    op.run("relay", RULES, GROUPS, HAND_COLORS, {"sleeve": sleeve, "pad": hand_pad}, lift_parts=lifted, lift=0.014, style={"cloth": ("body_low",), "flat": ("headmask", "bootlace"), "bright": ("headmask", "bootlace")})
