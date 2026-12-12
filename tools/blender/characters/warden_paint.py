import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
import rwm_paint as p
import swat_hands
import swat_paint as sp

CLOTH = op.rgb(48, 46, 50)
CLOTH_COOL = op.rgb(30, 30, 35)
CLOTH_WARM = op.rgb(86, 79, 79)
VEST = op.rgb(38, 33, 31)
POUCH = op.rgb(76, 65, 52)
FLAP = op.rgb(90, 78, 62)
STRAP = op.rgb(72, 58, 43)
BELT = op.rgb(72, 57, 41)
BUCKLE = op.rgb(104, 94, 80)
EDGE = op.rgb(140, 124, 104)
BUCKLE_EDGE = op.rgb(188, 172, 148)
ARMOUR = op.rgb(60, 56, 55)
ARMOUR_EDGE = op.rgb(134, 124, 112)
THREAD = op.rgb(158, 142, 118)
HELMET = op.rgb(90, 80, 66)
HELMET_DEEP = op.rgb(55, 48, 43)
HELMET_LIGHT = op.rgb(126, 112, 92)
PAD = op.rgb(78, 70, 63)
PAD_EDGE = op.rgb(150, 134, 114)
ORANGE = op.rgb(230, 146, 32)
ORANGE_DEEP = op.rgb(160, 88, 28)
ORANGE_LIGHT = op.rgb(255, 202, 106)
METAL = op.rgb(122, 114, 102)
METAL_LIGHT = op.rgb(222, 208, 186)
HOSE = op.rgb(36, 33, 34)
HOSE_LIGHT = op.rgb(134, 122, 114)
MASK = op.rgb(54, 48, 45)
BOOT = op.rgb(72, 55, 43)
BOOT_DEEP = op.rgb(48, 37, 31)
BOOT_EDGE = op.rgb(158, 130, 104)
SOLE = op.rgb(42, 34, 31)
WELT = op.rgb(98, 76, 56)
LACE = op.rgb(136, 112, 84)
DUST = op.rgb(120, 100, 78)
GLOVE = op.rgb(50, 45, 49)
PALM = op.rgb(86, 68, 53)
FRONT = (0.0, 0.0, 1.0)


def jacket(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    tm = (~arm).astype(np.float32)
    c = fp.cloth(t, CLOTH, CLOTH_COOL, CLOTH_WARM, 1, 0.16, 0.2, op.rgb(104, 90, 76))
    panel = op.rect(ax - 0.43, op.wrap_angle(ath - 0.1) * 0.08, 0.1, 0.075, 0.03)
    dark = fp.cloth(t, VEST * 1.25, VEST * 0.85, VEST * 2.0, 3, 0.12, 0.18)
    c = op.mix(c, dark, (1 - op.smooth(-0.0008, 0.0008, panel)) * am)
    c = p.seam(t, c, panel, am, THREAD)
    shoulder = op.smooth(0.0, 0.004, 0.285 - ax) * (ax > 0.19) * am
    c = op.mix(c, dark, shoulder)
    c = p.seam(t, c, ax - 0.286, am, THREAD, 0.7)
    c = p.seam(t, c, ax - 0.4, am * (np.abs(op.wrap_angle(ath - 1.6)) < 1.2), THREAD, 0.5)
    c = fp.seam(c, op.wrap_angle(ath + 1.75) * 0.085, am * (ax < 0.66), 0.3, 0.18)
    c = fp.seam(c, op.wrap_angle(ath - 1.5) * 0.085, am * (ax < 0.4), 0.3, 0.18)
    c = p.seam(t, c, ax * 0.55 - (y - 1.33), tm * (y > 1.3), THREAD, 0.5)
    c = fp.seam(c, ax - 0.13, tm * (y < 1.1), 0.3, 0.16)
    c = op.line(c, x, tm * (z > 0.0) * (y > 1.4), 0.5, 0.3, 0.0028)

    return fp.seam(c, ax - 0.64, am, 0.45, 0.26)


def collar(t):
    c = fp.cloth(t, VEST * 1.15, VEST * 0.8, VEST * 2.0, 9)

    return p.seam(t, c, t.y - 1.498, np.ones(t.n, np.float32), THREAD, 0.5)


def trousers(t):
    x, y = t.x, t.y
    arm, leg, torso, th, ath = op.regions(t)
    one = np.ones(t.n, np.float32)
    c = fp.cloth(t, CLOTH, CLOTH_COOL, CLOTH_WARM, 11, 0.16, 0.22, op.rgb(112, 94, 74))
    c = p.seam(t, c, op.wrap_angle(th - 1.72) * 0.095, (y < 0.9).astype(np.float32), THREAD, 0.6)
    knee = op.rect(th * 0.084, y - 0.51, 0.11, 0.115, 0.04)
    front = (np.abs(th) < 1.9).astype(np.float32)
    dark = fp.cloth(t, VEST * 1.2, VEST * 0.85, VEST * 1.9, 13, 0.12, 0.18)
    c = op.mix(c, dark, (1 - op.smooth(-0.001, 0.001, knee)) * front)
    c = p.seam(t, c, knee, (np.abs(th) < 2.0).astype(np.float32), THREAD, 0.7)
    c = p.seam(t, c, y - (0.935 - 0.08 * op.smooth(0.2, 1.35, th)), ((th > 0.15) & (th < 1.45) & (y > 0.82)).astype(np.float32), THREAD, 0.6)
    c = fp.seam(c, x, ((y > 0.8) & (y < 0.96)).astype(np.float32), 0.3, 0.16)
    cargo = op.rect(op.wrap_angle(th - 1.25) * 0.095, y - 0.585, 0.045, 0.045, 0.012)
    c = p.seam(t, c, cargo, one * (y < 0.66), THREAD, 0.6)

    return fp.seam(c, y - 0.382 - 0.016 * np.sin(th * 2), one, 0.36, 0.22)


def vest(t):
    c = fp.gear(VEST, EDGE, 0.012)(t)
    x, y = t.x, t.y
    front = (np.abs(t.FN[:, 2]) > 0.4).astype(np.float32)

    for at in (1.082, 1.236, 1.39):
        c = p.seam(t, c, y - at, front, THREAD, 0.65)

    return p.seam(t, c, np.abs(x) - 0.1 - 0.1 * np.clip(y - 1.3, 0, 1), front * (y > 1.3), THREAD, 0.65)


def cummer(t):
    c = fp.gear(VEST * 1.12, EDGE, 0.01)(t)
    radial = np.stack((t.x, np.zeros(t.n, np.float32), t.z), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-5)[:, None]

    return op.molle(t, c, np.arctan2(t.x, t.z) * 0.19, 1.087, 1.225, ((t.FN * radial).sum(1) > 0.35).astype(np.float32))


def magtall(t):
    c = fp.gear(POUCH * (0.92 + 0.14 * (op.stable(t.name) % 3) / 2), EDGE)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)
    c *= (0.84 + 0.26 * op.smooth(-hv, hv * 0.8, w))[:, None]
    side = 1 if t.name[-1] in "13" else -1
    rib = op.rect(u - 0.006 * side, w - 0.004, 0.0095, hv * 0.55, 0.006)
    c = op.mix(c, np.clip(c * 1.3, 0, 1), (1 - op.smooth(-0.0008, 0.0008, rib)) * face)

    return op.line(c, rib, face, 0.55, 0.55, 0.0019)


def pauldron(t):
    c = fp.plastic(ARMOUR, ARMOUR_EDGE, 0.18, 0.5)(t)
    ax = np.abs(t.x)
    one = np.ones(t.n, np.float32)
    c = p.seam(t, c, ax - 0.2, one, THREAD, 0.55)
    c = p.seam(t, c, t.z + 0.064, one * (t.FN[:, 1] > 0.2), THREAD, 0.4)

    for px in (0.175, 0.285):
        r = np.hypot(ax - px, t.z + 0.1)
        c = c * (1 - 0.55 * (1 - op.smooth(0.0045, 0.0065, r)))[:, None]
        c = op.mix(c, BUCKLE_EDGE, (1 - op.smooth(0.0022, 0.0036, r)) * 0.8)

    return c


def orange(t):
    return p.painted(t, ORANGE, ORANGE_DEEP, ORANGE_LIGHT, op.stable(t.name), 0.55)


def band_orange(t):
    c = fp.strap(STRAP, EDGE)(t)
    mid = (1 - op.smooth(0.0125, 0.0145, np.abs(np.abs(t.x) - 0.53)))
    paint = p.painted(t, ORANGE, ORANGE_DEEP, ORANGE_LIGHT, 31, 0.6)
    c = op.mix(c, paint, mid)

    return op.line(c, np.abs(np.abs(t.x) - 0.53) - 0.016, np.ones(t.n, np.float32), 0.5, 0.3, 0.0018)


def guard(t):
    c = fp.plastic(ARMOUR * 0.96, ARMOUR_EDGE, 0.18, 0.5)(t)
    ax = np.abs(t.x)
    one = np.ones(t.n, np.float32)

    for at in (0.505, 0.62):
        c = op.line(c, ax - at, one, 0.5, 0.45, 0.0022)

    return c


def belt(t):
    c = fp.strap(BELT, EDGE)(t)
    v = t.y - 1.0
    c = c * (1 + 0.15 * op.band(v, 0.014) - 0.32 * op.band(np.abs(v) - 0.018, 0.0022))[:, None]
    h = np.arctan2(t.x, t.z) * 0.19

    return c * (1 - 0.3 * op.band((np.mod(h / 0.055, 1.0) - 0.5) * 0.055, 0.0026))[:, None]


def buckle(t):
    c = fp.plastic(BUCKLE, BUCKLE_EDGE, 0.35, 0.35)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT if t.name.startswith(("beltbuckle", "shclip")) else None)
    d = op.rect(np.abs(u) - hu * 0.5, w, hu * 0.17, hv * 0.46, 0.003)

    return c * (1 - 0.58 * (1 - op.smooth(-0.0004, 0.0004, d)) * face)[:, None]


def groin(t):
    c = fp.gear(POUCH * 0.82, EDGE)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)
    d = op.rect(u, w + 0.004, hu * 0.64, hv * 0.62, 0.018)

    return p.seam(t, c, d, face, THREAD, 0.9)


def device(t):
    c = p.rubber(t, op.rgb(52, 53, 58), EDGE, 91, 0.35, 0.8)
    u, w, face, hu, hv = op.frame_of(t, (0.67, 0.0, 0.74))
    r = np.hypot(u, w - 0.006)
    c = c * (1 - 0.6 * (1 - op.smooth(0.01, 0.012, r)) * face)[:, None]
    c = op.mix(c, METAL_LIGHT, op.band(r - 0.0135, 0.0013) * face * 0.7)
    dot = np.hypot(u - 0.006, w + 0.02)

    return op.mix(c, ORANGE, (1 - op.smooth(0.003, 0.0042, dot)) * face)


def hose(t):
    return p.rubber(t, HOSE, HOSE_LIGHT, op.stable(t.name), 0.36, 0.55)


def hosecap(t):
    return p.metal(t, METAL * 0.7, METAL_LIGHT, op.stable(t.name))


def strapband(t):
    c = fp.strap(STRAP, EDGE)(t)
    y = t.y
    mid = np.where(y > 0.71, 0.767, 0.673)

    return c * (1 + 0.16 * op.band(y - mid, 0.01) - 0.3 * op.band(np.abs(y - mid) - 0.013, 0.002))[:, None]


def holster(t):
    c = fp.leather(op.rgb(72, 62, 56), EDGE)(t)
    u, w, face, hu, hv = op.frame_of(t, (-1.0, 0.0, 0.0))
    d = op.rect(u, w, hu * 0.66, hv * 0.76, 0.012)

    return p.seam(t, c, d, face * (hv > 0.03), THREAD, 0.7)


def kneebase(t):
    c = fp.gear(VEST * 1.05, EDGE, 0.009)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)

    return p.seam(t, c, op.rect(u, w, hu * 0.82, hv * 0.86, 0.03), face, THREAD, 0.8)


def pack(t):
    c = fp.gear(VEST * 1.25, EDGE)(t)
    u, w, face, hu, hv = op.frame_of(t, (0.0, 0.0, -1.0))
    d = op.rect(u, w, hu * 0.74, hv * 0.76, 0.02)

    return p.seam(t, c, d, face, THREAD)


def tank(t):
    c = p.metal(t, op.rgb(50, 50, 52), op.rgb(140, 134, 124), op.stable(t.name))
    ring = 1 - op.smooth(0.01, 0.012, np.abs(t.y - 1.345))
    c = op.mix(c, p.painted(t, ORANGE, ORANGE_DEEP, ORANGE_LIGHT, 33, 0.6), ring)

    return op.line(c, np.abs(t.y - 1.345) - 0.014, np.ones(t.n, np.float32), 0.5, 0.35, 0.0018)


def helmet(t):
    x, y, z = t.x, t.y, t.z
    c = fp.cloth(t, HELMET, HELMET_DEEP, HELMET_LIGHT, 41, 0.1, 0.2)
    low = op.smooth(1.752, 1.732, y + 0.2 * np.clip(z, -0.2, 0.2))
    c = op.mix(c, fp.cloth(t, HELMET_DEEP, CLOTH_COOL, HELMET, 43, 0.1, 0.2), low)
    one = np.ones(t.n, np.float32)
    c = p.seam(t, c, np.abs(x) - 0.052 + 0.1 * np.clip(y - 1.78, 0, 0.1), (y > 1.735).astype(np.float32), THREAD, 0.7)
    c = p.seam(t, c, y - 1.743 + 0.2 * np.clip(z, -0.2, 0.2), one, THREAD, 0.6)
    c = op.line(c, x, (y > 1.76).astype(np.float32), 0.35, 0.34, 0.0024)

    return p.edge(t, c, PAD_EDGE, 0.55, 0.0036)


def hoodback(t):
    c = fp.cloth(t, HELMET_DEEP * 0.92, CLOTH_COOL, HELMET, 47, 0.12, 0.2)
    one = np.ones(t.n, np.float32)
    c = p.seam(t, c, t.x, one, THREAD, 0.5)

    return p.seam(t, c, t.y - 1.628, one, THREAD, 0.5)


def eartab(t):
    c = p.metal(t, op.rgb(100, 96, 90), METAL_LIGHT, op.stable(t.name))
    u, w, face, hu, hv = op.frame_of(t, (np.sign(t.mid[0]), 0.0, 0.0))

    return op.line(c, op.rect(u, w, hu * 0.56, hv * 0.62, 0.012), face, 0.55, 0.4, 0.002)


def balaclava(t):
    c = op.tone(t, op.rgb(22, 22, 25), 51, 0.6)

    return c * (1 + (op.vnoise(t.P, 340, 52) - 0.5) * 0.12)[:, None]


def facepiece(t):
    c = p.rubber(t, MASK, op.rgb(150, 140, 126), 55, 0.3, 0.55)
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    front = (z > 0.04).astype(np.float32)
    c = op.line(c, y - 1.632 + 0.3 * ax, front, 0.5, 0.4, 0.0022)

    return c


def snout(t):
    c = p.rubber(t, MASK * 1.3, op.rgb(168, 156, 138), 57, 0.4, 0.85)

    return c


def brace(t):
    c = p.metal(t, op.rgb(118, 112, 102), op.rgb(196, 188, 172), op.stable(t.name), 0.2)

    return c


def valve(t):
    c = p.rubber(t, op.rgb(30, 30, 33), op.rgb(120, 116, 110), 59, 0.35, 0.8)

    return c


def canister(t):
    c = p.metal(t, op.rgb(78, 74, 70), METAL_LIGHT, op.stable(t.name))

    return c


def canring(t):
    return p.painted(t, ORANGE * 0.94, ORANGE_DEEP * 0.9, ORANGE_LIGHT, op.stable(t.name), 0.7)


def canface(t):
    side = 1.0 if t.name.endswith("L") else -1.0
    axis = np.array((side * 0.72, -0.31, 0.62), np.float32)
    axis /= np.linalg.norm(axis)
    origin = np.array((side * 0.05, 1.572, 0.108), np.float32)
    rel = t.P - origin
    h = rel @ axis
    q = rel - h[:, None] * axis
    r = np.linalg.norm(q, axis=1)
    across = np.cross((0.0, 1.0, 0.0), axis)
    across /= np.linalg.norm(across)
    up = np.cross(axis, across).astype(np.float32)
    v = q @ up
    c = p.metal(t, METAL * 0.62, METAL_LIGHT * 0.8, op.stable(t.name))
    face = op.smooth(0.55, 0.8, t.FN @ axis)
    inner = (1 - op.smooth(0.026, 0.029, r)) * face
    c = op.mix(c, c * 0.5, inner)
    slats = op.band(np.mod(v / 0.0105, 1.0) - 0.5, 0.16, 0.05)
    c = op.mix(c, METAL * 0.95, slats * inner * 0.7)

    return c * (1 - 0.4 * op.band(r - 0.032, 0.0022) * face)[:, None]


def visor(t):
    c = op.lens(t, op.rgb(5, 6, 8), op.rgb(18, 21, 26), op.rgb(88, 96, 106), 1.636, 1.732, ((-0.052, 0.01, 0.6), (-0.026, 0.0034, 0.45), (0.07, 0.004, 0.16)))
    d = op.rect(t.x + 0.048 - (t.y - 1.708) * 0.7, t.y - 1.706, 0.017, 0.0065, 0.0055)

    return op.mix(c, op.rgb(214, 222, 228), (1 - op.smooth(-0.001, 0.0022, d)) * (t.z > 0.08) * 0.85)


def gframe(t):
    return p.rubber(t, op.rgb(62, 57, 50), op.rgb(180, 168, 148), 61, 0.4, 0.85)


boot = fp.boot(BOOT, BOOT_DEEP, BOOT_EDGE, LACE)
magpouch = fp.pouch(POUCH * 0.92, EDGE, FRONT)
magflap = fp.flap(FLAP, EDGE)
pouch = fp.pouch(POUCH * 0.96, EDGE)
legbox = fp.pouch(POUCH * 0.94, EDGE, (1.0, 0.0, 0.0))
armour = fp.plastic(ARMOUR, ARMOUR_EDGE, 0.18, 0.45)
knee = fp.knee_cap(PAD, PAD_EDGE, DUST)
web = fp.strap(STRAP, EDGE)
glove = fp.glove(GLOVE, PALM, EDGE)

RULES = (
    ("body_low_collar", collar),
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", jacket),
    ("vest_", vest),
    ("cummer", cummer),
    ("magtall", magtall),
    ("magcap", magflap),
    ("magtab", buckle),
    ("magpouch", magpouch),
    ("magflap", magflap),
    ("chestbar", fp.gear(FLAP, EDGE, 0.006)),
    ("device", device),
    ("shstrap", fp.gear(STRAP, EDGE, 0.009)),
    ("shclip", buckle),
    ("bighose", hose),
    ("feedhose", hose),
    ("tankhose", hose),
    ("hosecap", hosecap),
    ("shinhose", hose),
    ("kneeport", armour),
    ("tkeeper", fp.strap(STRAP * 1.14, EDGE)),
    ("beltbuckle", buckle),
    ("beltloop", fp.strap(BELT * 0.82, EDGE)),
    ("*_flap", magflap),
    ("*_tab", buckle),
    ("beltp", pouch),
    ("belt", belt),
    ("groin", groin),
    ("tstrap", strapband),
    ("tclip", buckle),
    ("holster", holster),
    ("legorange", orange),
    ("legbox", legbox),
    ("hanger", web),
    ("kneebase", kneebase),
    ("kneecap", knee),
    ("pauldron", pauldron),
    ("armplate", armour),
    ("shorange", orange),
    ("bandR_low", web),
    ("bandR", band_orange),
    ("armmark", orange),
    ("guard", guard),
    ("wrist", fp.strap(STRAP * 0.9, EDGE)),
    ("elbow", fp.plastic(PAD * 0.9, PAD_EDGE, 0.18, 0.5)),
    ("pack", pack),
    ("tank", tank),
    ("bootlace", fp.strap(LACE, BOOT_EDGE)),
    ("bootcollar", fp.gear(BOOT_DEEP, BOOT_EDGE, 0.007)),
    ("boottongue", fp.leather(BOOT_DEEP, BOOT_EDGE)),
    ("bstrap", fp.strap(STRAP, EDGE)),
    ("bclip", buckle),
    ("boot", boot),
    ("shaft", boot),
    ("sole", fp.sole(SOLE, BOOT_EDGE, WELT)),
    ("headmask", facepiece),
    ("head", balaclava),
    ("helmet", helmet),
    ("hoodback", hoodback),
    ("eartab", eartab),
    ("visor", visor),
    ("gframe", gframe),
    ("snout", snout),
    ("brace", brace),
    ("valve", valve),
    ("canister", canister),
    ("canring", canring),
    ("canface", canface),
    ("knuckle", armour),
    ("gtab", fp.plastic(BUCKLE, BUCKLE_EDGE)),
    ("gcuff", fp.gear(GLOVE * 1.05, EDGE, 0.007)),
    ("finger", glove),
    ("thumb", glove),
    ("thenar", glove),
    ("palm", glove),
    ("lod2_mitt", glove),
)

GROUPS = op.mask_groups(
    ("body_low", "helmet", "hoodback"),
    ("vest_", "cummer", "mag", "chestbar", "device", "shstrap", "belt", "groin", "tstrap", "tclip", "tkeeper", "shclip", "holster", "legbox", "hanger", "knee", "pauldron", "armplate", "guardL", "guardR", "wrist", "elbow", "pack"),
    ("palm", "finger", "thumb", "thenar", "knuckle", "gtab", "lod2_mitt", "gcuff", "boot", "sole", "shaft", "bstrap", "bclip"),
)


def sleeve(t):
    c = swat_hands.sleeve(t)
    c = p.vm_band(t, c, 0.34, 0.038, STRAP, STRAP * 0.6)
    c = p.vm_band(t, c, 0.34, 0.017, ORANGE, ORANGE_DEEP, 67)
    c = p.vm_band(t, c, 0.085, 0.022, STRAP, STRAP * 0.6, 69)

    return p.vm_plate(t, c, 0.17, 0.034, -0.04, 0.04, ARMOUR, ARMOUR_EDGE)


def hand_pad(t):
    c = sp.hardshell(t, op.rgb(62, 62, 66), METAL_LIGHT, 67, 0.3, 0.45, 0.35)

    for at in (0.27, 0.5, 0.73):
        c = c * (1 - 0.5 * op.gauss(t.s - at * t.h, 0.0016))[:, None]

    return c


HAND_COLORS = {
    "UNIFORM": CLOTH,
    "UNIFORM_DEEP": CLOTH_COOL * 0.9,
    "UNIFORM_FADE": CLOTH_WARM * 0.9,
    "UNIFORM_LIGHT": CLOTH_WARM,
    "SEAM": THREAD,
    "GLOVE": GLOVE,
    "SUEDE": PALM,
    "LEGWEB": STRAP,
    "BUCKLE": METAL,
    "THREAD": THREAD * 0.8,
}

if __name__ == "__main__":
    shiny = ("visor", "canring", "legorange", "shorange", "armmark", "brace", "bootlace")
    op.run("warden", RULES, GROUPS, HAND_COLORS, {"sleeve": sleeve, "pad": hand_pad}, lift_parts=("head", "helm", "hoodback", "eartab", "visor", "gframe", "snout", "brace", "valve", "canister", "canring", "canface"), lift=0.019, style={"cloth": ("body_low_leg", "body_low_pelvis", "body_low_arm", "helmet", "hoodback"), "flat": ("visor", "bootlace"), "bright": shiny, "warm": (1.04, 1.0, 0.95), "cool": (0.93, 0.94, 1.08)})
