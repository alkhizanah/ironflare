import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import opaint as op
import opfacet_paint as fp
import rwm_paint as p
import swat_hands
import swat_paint as sp

NAVY = op.rgb(42, 45, 50)
NAVY_DEEP = op.rgb(24, 26, 31)
NAVY_LIGHT = op.rgb(67, 72, 80)
CAPE = op.rgb(24, 26, 30)
CAPE_DEEP = op.rgb(11, 12, 15)
CAPE_LIGHT = op.rgb(44, 48, 55)
STITCH = op.rgb(148, 148, 144)
VEST = op.rgb(55, 49, 41)
POUCH = op.rgb(75, 65, 52)
FLAP = op.rgb(87, 76, 61)
STRAP = op.rgb(60, 53, 43)
BELT = op.rgb(48, 42, 34)
BUCKLE = op.rgb(54, 53, 47)
BUCKLE_EDGE = op.rgb(128, 125, 113)
EDGE = op.rgb(118, 113, 97)
THREAD = op.rgb(128, 122, 104)
GEAR = op.rgb(48, 45, 40)
PAD = op.rgb(58, 53, 45)
PAD_EDGE = op.rgb(112, 105, 92)
BOOT = op.rgb(53, 45, 39)
BOOT_DEEP = op.rgb(34, 30, 26)
BOOT_EDGE = op.rgb(100, 90, 78)
SOLE = op.rgb(32, 29, 25)
WELT = op.rgb(64, 56, 45)
LACE = op.rgb(74, 68, 58)
DUST = op.rgb(92, 86, 76)
GLOVE = op.rgb(48, 46, 43)
PALM = op.rgb(62, 55, 46)
FRONT = (0.0, 0.0, 1.0)


def stitched(t, c, d, mask, along, strength=0.8):
    c = op.line(c, d, mask, 0.45, 0.26, 0.0024)

    return op.mix(c, STITCH, op.band(d + 0.0074, 0.0017, 0.0008) * op.dashes(along, 0.0125) * mask * min(strength * 1.15, 1.0))


def rim(t, c, inset=0.0095, strength=0.75, limit=2e-4):
    mask = (t.area > limit).astype(np.float32)
    c = c * (1 - 0.2 * op.band(t.d - inset + 0.0045, 0.0026) * mask)[:, None]
    c = op.mix(c, STITCH, op.band(t.d - inset, 0.0018, 0.0008) * op.dashes(t.along, 0.0125) * mask * min(strength * 1.15, 1.0))

    return op.mix(c, STITCH, op.band(t.d - inset - 0.0072, 0.0009, 0.0007) * op.dashes(t.along + 0.006, 0.0125) * mask * strength * 0.45)


def wear(t, c, seed, amount=0.35):
    scuff = op.smooth(0.6, 0.8, op.fbm(t.P, 34, seed, 2))
    c = op.mix(c, NAVY_LIGHT * 1.15, scuff * op.gauss(t.d, 0.012) * amount)
    speck = op.smooth(0.8, 0.92, op.vnoise(t.P, 190, seed + 1))

    return op.mix(c, DUST, speck * amount * 0.5)


def jacket(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    arm, leg, torso, th, ath = op.regions(t)
    am = arm.astype(np.float32)
    tm = (~arm).astype(np.float32)
    c = fp.cloth(t, NAVY, NAVY_DEEP, NAVY_LIGHT, 1, 0.1, 0.2, DUST)
    patch = op.rect(ax - 0.455, op.wrap_angle(ath + 0.1) * 0.08, 0.07, 0.062, 0.025)
    c = op.mix(c, fp.cloth(t, NAVY_DEEP * 1.2, NAVY_DEEP * 0.8, NAVY, 3, 0.12, 0.18), (1 - op.smooth(-0.0008, 0.0008, patch)) * am)
    c = stitched(t, c, patch, am, x + z, 0.55)
    c = stitched(t, c, op.wrap_angle(ath + 1.75) * 0.085, am * (ax < 0.56), ax, 0.6)
    c = stitched(t, c, op.wrap_angle(ath - 1.5) * 0.085, am * (ax < 0.56), ax, 0.85)
    c = stitched(t, c, ax - 0.405 - 0.03 * np.sin(ath), am * (ax < 0.56), ath * 0.08, 0.7)
    c = stitched(t, c, ax - 0.532, am, ath * 0.08, 0.85)
    c = wear(t, c, 5, 0.22)
    c = fp.seam(c, ax - 0.13, tm * (y < 1.1), 0.3, 0.18)

    return op.line(c, x, tm * (z > 0.0), 0.42, 0.26, 0.0026)


def collar(t):
    return fp.cloth(t, NAVY_DEEP * 1.1, NAVY_DEEP * 0.7, NAVY, 9, 0.1, 0.18)


def trousers(t):
    x, y = t.x, t.y
    arm, leg, torso, th, ath = op.regions(t)
    one = np.ones(t.n, np.float32)
    c = fp.cloth(t, NAVY * 0.96, NAVY_DEEP, NAVY_LIGHT, 11, 0.12, 0.24, DUST)
    c = stitched(t, c, op.wrap_angle(th - 1.72) * 0.095, (y < 0.9).astype(np.float32), y, 0.65)
    c = wear(t, c, 15, 0.28)
    c = fp.seam(c, y - (0.935 - 0.08 * op.smooth(0.2, 1.35, th)), ((th > 0.15) & (th < 1.45) & (y > 0.82)).astype(np.float32), 0.34, 0.2)
    c = fp.seam(c, x, ((y > 0.8) & (y < 0.96)).astype(np.float32), 0.3, 0.16)

    return fp.seam(c, y - 0.382 - 0.016 * np.sin(th * 2), one, 0.34, 0.22)


def navy_panel(seed, color=None, deep=None, light=None, inset=0.0095, stitch=0.75):
    def paint(t):
        c = fp.cloth(t, NAVY if color is None else color, NAVY_DEEP if deep is None else deep, NAVY_LIGHT if light is None else light, seed, 0.07, 0.2)
        c = wear(t, rim(t, c, inset, stitch), seed + 3, 0.32)

        return op.mix(c, NAVY_LIGHT, np.clip(op.gauss(t.d, 0.0032) * 0.42, 0, 1))

    return paint


def hood(t):
    x, y, z = t.x, t.y, t.z
    ax = np.abs(x)
    c = fp.cloth(t, NAVY * 1.04, NAVY_DEEP, NAVY_LIGHT, 41, 0.1, 0.34)
    one = np.ones(t.n, np.float32)
    c = stitched(t, c, ax - 0.012, (y > 1.735).astype(np.float32) * (z < 0.13), z + y, 0.75)
    edge_depth = np.interp(y, (1.51, 1.555, 1.625, 1.705, 1.765, 1.83), (0.094, 0.106, 0.12, 0.136, 0.154, 0.174))
    c = stitched(t, c, z - edge_depth + 0.017, (z > 0.04).astype(np.float32), x + y, 0.8)
    crown = op.smooth(1.70, 1.80, y + 0.2 * z)
    c = op.mix(c, NAVY_LIGHT, crown * np.clip(t.FN[:, 1], 0, 1) * 0.3)
    side = (ax > 0.08).astype(np.float32)
    c = fp.seam(c, y - 1.70 - 0.25 * (z + 0.02), side * (z < 0.08), 0.26, 0.2)

    for at, tilt, strength in ((1.632, 0.3, 0.26), (1.762, -0.16, 0.2)):
        d = y - at - tilt * (z + 0.02)
        c = c * (1 + (op.gauss(d - 0.009, 0.008) - op.gauss(d, 0.006)) * strength * (z < 0.06))[:, None]

    c = op.mix(c, NAVY_LIGHT * 1.2, np.clip(op.gauss(t.d, 0.0045) * 0.42, 0, 1))
    centre = np.array((0.0, 1.675, 0.0), np.float32)
    rel = t.P - centre
    facing = (t.FN * rel).sum(1) / np.maximum(np.linalg.norm(rel, axis=1), 1e-5)

    return op.mix(c, c * 0.1, op.smooth(0.12, -0.16, facing))


def cowl(t):
    k = int(t.name[-1])
    tone_by = (0.8, 0.94, 1.08)[k]
    c = fp.cloth(t, NAVY * tone_by, NAVY_DEEP * tone_by, NAVY_LIGHT * tone_by, 45 + k, 0.13, 0.28)
    one = np.ones(t.n, np.float32)
    h = np.arctan2(t.x, t.z)
    rise = t.y - (1.492, 1.532, 1.568)[k] + (0.026, 0.032, 0.034)[k] * np.clip(np.cos(h), 0, 1) ** 2 - (0.012, 0.014, 0.012)[k] * np.sin(h + (0.0, 2.1, 4.3)[k])
    c = stitched(t, c, rise - 0.014, one, t.x + t.z, 0.7)
    c = c * (1 - 0.34 * op.gauss(rise + 0.026, 0.008))[:, None]

    for tilt, strength in ((0.16, 0.22), (-0.12, 0.16)):
        d = rise + 0.004 - tilt * t.x
        c = c * (1 + (op.gauss(d - 0.008, 0.005) - op.gauss(d, 0.004)) * strength)[:, None]

    return c


def drape(t):
    c = navy_panel(47, NAVY * 1.06)(t)
    x, y = t.x, t.y
    front = (t.FN[:, 2] > 0.25).astype(np.float32)
    c = stitched(t, c, y - 1.43 - 0.55 * x, front, x, 0.8)
    d = y - 1.40 + 0.5 * x

    return c * (1 + (op.gauss(d - 0.01, 0.008) * 0.2 - op.gauss(d, 0.006) * 0.3) * front)[:, None]


def cape(t):
    x, y = t.x, t.y
    c = fp.cloth(t, CAPE, CAPE_DEEP, CAPE_LIGHT, 51, 0.09, 0.2, DUST)
    ax = np.abs(x)
    one = np.ones(t.n, np.float32)

    for pos, w in ((0.055, 0.016), (0.17, 0.02)):
        d = ax - pos - 0.03 * np.clip(1.2 - y, 0, 0.8)
        c = c * (1 - 0.3 * op.gauss(d, w * 0.6) * (y < 1.2))[:, None]
        c = c * (1 + 0.2 * op.gauss(d - w, w * 0.7) * (y < 1.2))[:, None]

    half = np.interp(y, (0.5, 0.72, 1.0, 1.27, 1.475), (0.318, 0.286, 0.244, 0.254, 0.17))
    c = stitched(t, c, half - ax - 0.016, one, y, 0.6)
    low = op.smooth(0.72, 0.5, y)
    frayed = low * op.smooth(0.45, 0.75, op.fbm(t.P, 62, 53, 2))
    c = op.mix(c, CAPE_LIGHT * 1.15, frayed * 0.5)
    strands = low * op.smooth(0.55, 0.85, op.vnoise(t.P, (210, 26, 210), 57))
    c = op.mix(c, CAPE_DEEP * 0.6, strands * 0.7)
    tear = op.smooth(0.74, 0.84, op.fbm(t.P * np.array((1.0, 0.35, 1.0), np.float32), 24, 59, 2)) * op.smooth(0.9, 0.6, y)

    return wear(t, op.mix(c, CAPE_DEEP * 0.45, tear * 0.8), 55, 0.4)


def carrier(t):
    c = fp.gear(VEST, EDGE, 0.012, 21)(t)
    front = t.name.endswith("front")
    sign = 1.0 if front else -1.0
    face = (t.FN[:, 2] * sign > 0.35).astype(np.float32)

    if front:
        c = op.molle(t, c, t.x, 1.322, 1.396, face * (np.abs(t.x) < 0.09), 0.037, 0.022)

    for at in (1.096, 1.232):
        c = p.seam(t, c, t.y - at, face, THREAD, 0.6)

    return c


def cummer(t):
    c = fp.gear(VEST * 0.92, EDGE, 0.01, 23)(t)
    radial = np.stack((t.x, np.zeros(t.n, np.float32), t.z), 1)
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-5)[:, None]

    return op.molle(t, c, np.arctan2(t.x, t.z) * 0.19, 1.096, 1.238, ((t.FN * radial).sum(1) > 0.35).astype(np.float32), 0.04, 0.023)


def admin(t):
    c = fp.gear(VEST * 1.18, EDGE, 0.008, 27)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)

    return p.seam(t, c, op.rect(u, w, hu * 0.84, hv * 0.72, 0.01), face, THREAD, 0.7)


def snapdisc(t):
    c = p.metal(t, op.rgb(136, 132, 124), op.rgb(228, 220, 204), 31)
    r = np.hypot(t.x + 0.05, t.y - 1.279)

    return c * (1 - 0.45 * op.band(r - 0.0074, 0.0016))[:, None]


def belt(t):
    c = fp.strap(BELT, EDGE)(t)
    v = t.y - 1.006
    c = c * (1 + 0.15 * op.band(v, 0.014) - 0.32 * op.band(np.abs(v) - 0.018, 0.0022))[:, None]
    h = np.arctan2(t.x, t.z) * 0.19

    return c * (1 - 0.3 * op.band((np.mod(h / 0.055, 1.0) - 0.5) * 0.055, 0.0026))[:, None]


def buckle(t):
    c = fp.plastic(BUCKLE, BUCKLE_EDGE, 0.3, 0.4)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT if t.name.startswith(("shclip", "beltbuckle", "tclip")) else None)
    d = op.rect(np.abs(u) - hu * 0.5, w, hu * 0.17, hv * 0.46, 0.003)

    return c * (1 - 0.55 * (1 - op.smooth(-0.0004, 0.0004, d)) * face)[:, None]


def strapband(t):
    c = fp.strap(GEAR * 1.16, EDGE)(t)
    mid = np.where(t.y > 0.70, 0.743, 0.657)

    return c * (1 + 0.16 * op.band(t.y - mid, 0.008) - 0.3 * op.band(np.abs(t.y - mid) - 0.011, 0.002))[:, None]


def holster(t):
    c = fp.leather(GEAR * 1.05, EDGE)(t)
    u, w, face, hu, hv = op.frame_of(t, (1.0, 0.0, 0.0))
    d = op.rect(u, w, hu * 0.66, hv * 0.76, 0.012)

    return p.seam(t, c, d, face * (hv > 0.03), THREAD, 0.7)


def platform(t):
    c = fp.gear(GEAR * 0.92, EDGE, 0.01)(t)
    u, w, face, hu, hv = op.frame_of(t, (np.sign(t.mid[0]), 0.0, 0.0))

    return op.molle(t, c, u, t.lo[1] + 0.012, t.hi[1] - 0.012, face, 0.04, 0.023)


def kneebase(t):
    c = fp.gear(GEAR * 0.86, EDGE, 0.009)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)

    return p.seam(t, c, op.rect(u, w, hu * 0.82, hv * 0.86, 0.03), face, THREAD, 0.8)


def kneecap(t):
    c = fp.knee_cap(PAD, PAD_EDGE, DUST)(t)
    u = t.x - t.mid[0]
    w = t.y - t.mid[1]
    face = (t.FN[:, 2] > 0.5).astype(np.float32)
    d = op.rect(u, w + 0.008, 0.032, 0.04, 0.01)
    c = op.line(c, d, face, 0.45, 0.42, 0.0019)

    for su in (-1, 1):
        for sw in (-1, 1):
            r = np.hypot(u - su * 0.033, w - sw * 0.046)
            c = c * (1 - 0.5 * op.gauss(r - 0.0058, 0.002) * face)[:, None]
            c = op.mix(c, PAD_EDGE, (1 - op.smooth(0.0032, 0.0046, r)) * face * 0.8)

    return c


def kneeplate(t):
    c = fp.plastic(PAD * 1.08, PAD_EDGE, 0.18, 0.5)(t)
    u, w, face, hu, hv = op.frame_of(t, FRONT)

    return op.line(c, w, face * (np.abs(u) < hu * 0.6), 0.45, 0.4, 0.0022)


def bracer(t):
    c = fp.leather(GEAR * 0.78, EDGE * 0.7)(t)
    ax = np.abs(t.x)
    one = np.ones(t.n, np.float32)

    for at in (0.56, 0.602, 0.652):
        c = p.seam(t, c, ax - at, one, THREAD, 0.6)

    return c


def patch(t):
    c = fp.gear(VEST * 0.96, EDGE, 0.0048, 33)(t)
    c *= (1 + (op.vnoise(t.P, 520, 35) - 0.5) * 0.22)[:, None]

    return c


def patch_frame(t):
    c = fp.gear(GEAR * 0.9, EDGE, 0.003, 35)(t)

    return rim(t, c, 0.0052, 1.0, 0.0)


def balaclava(t):
    c = op.tone(t, op.rgb(10, 10, 13), 61, 0.6)

    return c * (1 + (op.vnoise(t.P, 340, 62) - 0.5) * 0.14)[:, None]


def facemask(t):
    c = fp.facets(t, t.fill(op.rgb(11, 11, 14)), 63, 0.06, 0.08, 0.01)

    return c * (1 + (op.vnoise(t.P, 380, 64) - 0.5) * 0.06)[:, None]


boot = fp.boot(BOOT, BOOT_DEEP, BOOT_EDGE, LACE)
pouch = fp.pouch(POUCH * 0.92, EDGE)
legpouch = fp.pouch(GEAR * 1.14, EDGE)
magpouch = fp.pouch(POUCH, EDGE, FRONT)
flap = fp.flap(FLAP, EDGE)
web = fp.strap(STRAP, EDGE)
glove = fp.glove(GLOVE, PALM, EDGE)

RULES = (
    ("body_low_collar", collar),
    ("body_low_leg", trousers),
    ("body_low_pelvis", trousers),
    ("body_low", jacket),
    ("tabard", navy_panel(71, NAVY * 1.02)),
    ("coatside", navy_panel(73, NAVY * 0.92)),
    ("cape", cape),
    ("cowl", cowl),
    ("drape", drape),
    ("yoke", navy_panel(75, NAVY * 0.9, stitch=0.6)),
    ("mantlelip", navy_panel(81, NAVY * 0.8, inset=0.006, stitch=0.8)),
    ("mantletop", navy_panel(77, NAVY * 0.96, inset=0.011, stitch=0.85)),
    ("mantle", navy_panel(79, NAVY * 0.86, inset=0.011, stitch=0.8)),
    ("patchframe", patch_frame),
    ("shoulderpatch", patch),
    ("hood", hood),
    ("carrier", carrier),
    ("cummer", cummer),
    ("magtab", buckle),
    ("magstrap", fp.strap(STRAP * 1.12, EDGE)),
    ("magtop", fp.plastic(op.rgb(36, 35, 32), BUCKLE_EDGE, 0.2, 0.5)),
    ("magband", fp.strap(STRAP * 0.92, EDGE)),
    ("magpouch", magpouch),
    ("magflap", fp.flap(FLAP, EDGE)),
    ("adminflap", flap),
    ("admin", admin),
    ("snappatch", patch),
    ("snapdisc", snapdisc),
    ("sidecord", fp.plastic(op.rgb(52, 48, 44), BUCKLE_EDGE)),
    ("shstrap", fp.gear(VEST * 1.12, EDGE, 0.009)),
    ("shclip", buckle),
    ("shkeeper", web),
    ("beltbuckle", buckle),
    ("droppouchA_flap", fp.flap(GEAR * 1.3, EDGE)),
    ("droppouchA_tab", buckle),
    ("droppouchB_flap", fp.flap(GEAR * 1.26, EDGE)),
    ("*_flap", flap),
    ("*_tab", buckle),
    ("beltp", fp.pouch(POUCH * 0.86, EDGE)),
    ("belt", belt),
    ("sidemag", pouch),
    ("tstrap", strapband),
    ("tclip", buckle),
    ("drop_plate", platform),
    ("dropstrap", fp.strap(STRAP * 1.14, EDGE)),
    ("droppouch", legpouch),
    ("holster_butt", fp.plastic(op.rgb(44, 40, 38), BUCKLE_EDGE)),
    ("holster_plate", platform),
    ("holster_flap", fp.flap(GEAR * 1.24, EDGE)),
    ("holster", holster),
    ("hanger", web),
    ("kneebase", kneebase),
    ("kneecap", kneecap),
    ("kneeplate", kneeplate),
    ("kneepanel", kneeplate),
    ("kstrap", fp.strap(GEAR, EDGE)),
    ("kclip", buckle),
    ("bracerplate", fp.gear(GEAR * 0.9, EDGE * 0.75, 0.006)),
    ("bracerpatch", patch),
    ("wriststrap", fp.strap(STRAP, EDGE)),
    ("bracer", bracer),
    ("elbow", fp.plastic(GEAR * 0.85, PAD_EDGE * 0.7, 0.1, 0.35)),
    ("bootlace", fp.strap(LACE, BOOT_EDGE)),
    ("bootcollar", fp.gear(BOOT_DEEP, BOOT_EDGE, 0.007)),
    ("boottongue", fp.leather(BOOT_DEEP, BOOT_EDGE)),
    ("bstrap", fp.strap(BOOT_DEEP * 1.15, BOOT_EDGE)),
    ("bclip", buckle),
    ("bheel", fp.leather(BOOT_DEEP, BOOT_EDGE)),
    ("boot", boot),
    ("shaft", boot),
    ("sole", fp.sole(SOLE, BOOT_EDGE, WELT)),
    ("headmask", facemask),
    ("head", balaclava),
    ("knuckle", fp.plastic(GEAR, BUCKLE_EDGE, 0.25, 0.4)),
    ("gtab", fp.plastic(BUCKLE, BUCKLE_EDGE)),
    ("gcuff", fp.gear(GLOVE * 0.92, EDGE, 0.007)),
    ("finger", glove),
    ("thumb", glove),
    ("thenar", glove),
    ("palm", glove),
    ("lod2_mitt", glove),
)

GROUPS = op.mask_groups(
    ("body_low", "tabard", "coatside", "cape", "cowl", "drape", "yoke", "mantle", "hood"),
    ("carrier", "cummer", "mag", "admin", "snappatch", "shstrap", "shclip", "shkeeper", "belt", "sidemag", "tstrap", "tclip", "drop", "holster", "hanger", "knee", "kstrap", "kclip", "bracer", "patchframe", "wriststrap", "elbow", "shoulderpatch"),
    ("palm", "finger", "thumb", "thenar", "knuckle", "gtab", "lod2_mitt", "gcuff", "boot", "sole", "shaft", "bstrap", "bclip", "bheel"),
)


def sleeve(t):
    c = swat_hands.sleeve(t)
    c = p.vm_band(t, c, 0.14, 0.085, GEAR * 1.02, GEAR * 0.7)
    c = p.vm_band(t, c, 0.052, 0.02, STRAP, STRAP * 0.65, 69)

    return p.vm_plate(t, c, 0.15, 0.052, 0.05, 0.032, GEAR * 1.18, EDGE, 71)


def hand_pad(t):
    c = sp.hardshell(t, GEAR, BUCKLE_EDGE, 67, 0.3, 0.4, 0.35)

    for at in (0.27, 0.5, 0.73):
        c = c * (1 - 0.5 * op.gauss(t.s - at * t.h, 0.0016))[:, None]

    return c


HAND_COLORS = {
    "UNIFORM": NAVY,
    "UNIFORM_DEEP": NAVY_DEEP,
    "UNIFORM_FADE": NAVY_LIGHT * 0.9,
    "UNIFORM_LIGHT": NAVY_LIGHT,
    "SEAM": STITCH,
    "GLOVE": GLOVE,
    "SUEDE": PALM,
    "LEGWEB": STRAP,
    "BUCKLE": BUCKLE_EDGE,
    "THREAD": THREAD * 0.9,
}

if __name__ == "__main__":
    op.run("moss", RULES, GROUPS, HAND_COLORS, {"sleeve": sleeve, "pad": hand_pad}, lift_parts=("head", "hood"), lift=0.006, style={"cloth": ("body_low", "hood", "cape", "tabard", "coatside", "cowl", "drape", "yoke", "mantle"), "flat": ("bootlace",), "bright": ("bootlace",), "warm": (1.02, 1.0, 0.97), "cool": (1.0, 1.0, 1.0)})
