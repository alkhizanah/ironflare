import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import charkit as ck
from charkit import CANVAS, DETAIL, FABRIC, GLASS, METAL, PAINT

OUT = os.environ.get("OUT", os.path.expanduser("~/.cache/df-patches/characters"))
ONLY = [n for n in os.environ.get("ONLY", "").split(",") if n]
SIDES = (("L", 1), ("R", -1))


def torso(ch, cloth, w=1.0, d=1.0, shoulder=None):
    ch.box("DEF-hips", (0.34 * w, 0.22 * d, 0.2), (0, 0.02, 0.86), cloth, FABRIC, 0.03, (1.0, 0.95))
    ch.box("DEF-spine.001", (0.32 * w, 0.2 * d, 0.14), (0, 0.02, 1.04), cloth, FABRIC, 0.03)
    ch.box("DEF-spine.002", (0.36 * w, 0.22 * d, 0.16), (0, 0.01, 1.17), cloth, FABRIC, 0.03)
    ch.box("DEF-spine.003", (0.42 * w, 0.24 * d, 0.17), (0, 0.0, 1.31), cloth, FABRIC, 0.035, (0.92, 0.9))

    for side, sx in SIDES:
        ch.box(f"DEF-shoulder.{side}", (0.13 * w, 0.17 * d, 0.1), (sx * 0.2 * w, 0.0, 1.38), shoulder or cloth, FABRIC, 0.025)


def arms(ch, cloth, cuff, glove, r=1.0, glove_r=1.0):
    for side, sx in SIDES:
        ch.limb(f"DEF-upper_arm.{side}", 0.068 * r, 0.06 * r, cloth, FABRIC, pad0=0.03)
        ch.limb(f"DEF-forearm.{side}", 0.06 * r, 0.052 * r, cloth, FABRIC, pad0=0.02)
        ch.band(f"DEF-forearm.{side}", 0.86, 0.055 * r + 0.006, 0.05, cuff, FABRIC)
        ch.band(f"DEF-forearm.{side}", 0.99, 0.057 * glove_r, 0.07, glove, DETAIL)
        ch.box(f"DEF-hand.{side}", (0.13, 0.11 * glove_r, 0.048 * glove_r), (sx * 0.81, 0.07, 1.415), glove, DETAIL, 0.015)
        ch.box(f"DEF-hand.{side}", (0.06, 0.04, 0.035 * glove_r), (sx * 0.8, 0.0, 1.405), glove, DETAIL, 0.01)


def legs(ch, cloth, boot, sole, r=1.0, boot_r=1.0, boot_h=0.24):
    for side, sx in SIDES:
        ch.limb(f"DEF-thigh.{side}", 0.098 * r, 0.082 * r, cloth, FABRIC, pad0=0.02)
        ch.limb(f"DEF-shin.{side}", 0.076 * r, 0.066 * r, cloth, FABRIC, pad0=0.03)
        rb = 0.075 * boot_r
        ch.lathe(f"DEF-shin.{side}", [(0, 0), (rb, 0), (rb + 0.003, boot_h - 0.04), (rb - 0.003, boot_h), (0, boot_h)], (sx * 0.09, 0.03, 0.06), boot, DETAIL, 10)
        ch.box(f"DEF-foot.{side}", (0.13 * boot_r, 0.34, 0.11), (sx * 0.09, -0.09, 0.0), boot, DETAIL, 0.03, (0.96, 0.85))
        ch.box(f"DEF-foot.{side}", (0.14 * boot_r, 0.36, 0.03), (sx * 0.09, -0.09, 0.0), sole, DETAIL, 0.008)


def hood(ch, color, layer=DETAIL):
    ch.lathe("DEF-head", [(0, 0), (0.098, 0), (0.112, 0.06), (0.114, 0.13), (0.1, 0.17), (0, 0.18)], (0, -0.005, 1.605), color, layer, 12)


def pouch(ch, bone, size, at, body, flap, layer=CANVAS):
    ch.box(bone, size, at, body, layer, 0.012)
    ch.box(bone, (size[0] + 0.004, size[1] + 0.004, 0.022), (at[0], at[1], at[2] + size[2] - 0.012), flap, layer, 0.005)


def scout(ch):
    tunic, tunic_dark, trouser = "#b9a37a", "#9a845f", "#8a7858"
    wrap, wrap_dark, stripe = "#d5c6a0", "#b49f78", "#7c5c3f"
    gear, gear_dark, boot, sole, glove = "#6b5338", "#4f3d2a", "#8a7352", "#3a3128", "#5e4a35"
    torso(ch, tunic, 1.04, 1.05)
    ch.box("DEF-hips", (0.36, 0.035, 0.27), (0, -0.118, 0.69), tunic, FABRIC, 0.012, (0.96, 1.0))
    ch.box("DEF-hips", (0.37, 0.04, 0.03), (0, -0.12, 0.685), tunic_dark, FABRIC, 0.006)
    ch.box("DEF-hips", (0.36, 0.035, 0.29), (0, 0.158, 0.67), tunic, FABRIC, 0.012, (0.96, 1.0))
    ch.box("DEF-hips", (0.37, 0.04, 0.03), (0, 0.16, 0.665), tunic_dark, FABRIC, 0.006)

    for sx in (1, -1):
        ch.box("DEF-hips", (0.03, 0.2, 0.2), (sx * 0.207, 0.02, 0.75), tunic_dark, FABRIC, 0.008)

    ch.box("DEF-hips", (0.385, 0.27, 0.07), (0, 0.02, 0.93), wrap_dark, CANVAS, 0.015)
    ch.box("DEF-hips", (0.39, 0.275, 0.025), (0, 0.02, 0.95), gear, CANVAS, 0.006)
    ch.box("DEF-spine.003", (0.5, 0.31, 0.065), (0, 0.0, 1.415), wrap, CANVAS, 0.02, (0.82, 0.85))
    ch.box("DEF-spine.003", (0.2, 0.035, 0.17), (0, -0.152, 1.25), wrap, CANVAS, 0.01, (1.6, 1.0))
    ch.box("DEF-spine.003", (0.21, 0.03, 0.025), (0, -0.155, 1.27), stripe, CANVAS, 0.004, (1.5, 1.0))
    p0, p1 = (0.19, -0.135, 1.45), (-0.17, -0.14, 0.97)
    ch.strap("DEF-spine.002", p0, p1, 0.06, 0.022, gear)
    ch.strap("DEF-spine.002", (0.19, 0.15, 1.45), (-0.17, 0.16, 0.97), 0.06, 0.022, gear)
    ang = math.degrees(math.atan2(p1[0] - p0[0], p0[2] - p1[2]))

    for t in (0.3, 0.48, 0.66):
        p = [p0[i] + (p1[i] - p0[i]) * t for i in range(3)]
        ob = ch.box("DEF-spine.002", (0.055, 0.04, 0.07), (p[0], p[1] - 0.02, p[2] - 0.035), gear_dark, CANVAS, 0.01)
        ch.tilt(ob, ang, "Y", p)

    ch.box("DEF-hips", (0.07, 0.2, 0.18), (0.235, 0.03, 0.74), gear, CANVAS, 0.02)
    ch.box("DEF-hips", (0.075, 0.205, 0.07), (0.237, 0.03, 0.86), gear_dark, CANVAS, 0.01)
    ch.box("DEF-spine.003", (0.28, 0.12, 0.25), (0, 0.19, 1.0), gear, CANVAS, 0.025, (0.95, 0.9))
    ch.bar("DEF-spine.003", (-0.19, 0.2, 1.33), (0.19, 0.2, 1.33), 0.07, wrap_dark, CANVAS, 8)

    for x in (-0.11, 0.11):
        ch.bar("DEF-spine.003", (x - 0.02, 0.2, 1.33), (x + 0.02, 0.2, 1.33), 0.075, gear_dark, CANVAS, 8)

    arms(ch, tunic, wrap_dark, glove, 1.12)

    for side, sx in SIDES:
        ch.band(f"DEF-upper_arm.{side}", 0.2, 0.079, 0.06, tunic_dark)

    legs(ch, trouser, boot, sole, 1.06)

    for side, sx in SIDES:
        ch.band(f"DEF-shin.{side}", 0.5, 0.074, 0.05, wrap_dark, CANVAS)
        ch.band(f"DEF-shin.{side}", 0.62, 0.072, 0.05, wrap_dark, CANVAS)
        ch.box(f"DEF-thigh.{side}", (0.04, 0.12, 0.14), (sx * 0.19, -0.01, 0.6), tunic_dark, FABRIC, 0.012)

    ch.lathe("DEF-head", [(0, 0), (0.1, 0), (0.118, 0.05), (0.124, 0.12), (0.114, 0.18), (0.075, 0.215), (0, 0.226)], (0, 0.0, 1.6), wrap, CANVAS, 12, (1.0, 1.08))

    for z, deg, col, r in ((1.645, 9, wrap_dark, 0.126), (1.762, -10, stripe, 0.128), (1.785, 6, wrap_dark, 0.119)):
        ob = ch.lathe("DEF-head", [(r, 0), (r + 0.005, 0.02), (r, 0.04)], (0, 0, z), col, CANVAS, 12, (1.0, 1.08))
        ch.tilt(ob, deg, "X", (0, 0, z + 0.02))

    ch.box("DEF-head", (0.21, 0.045, 0.085), (0, -0.115, 1.605), wrap_dark, CANVAS, 0.012, (1.05, 1.0))
    ch.box("DEF-head", (0.2, 0.05, 0.048), (0, -0.12, 1.703), "#2c2621", DETAIL, 0.012)
    ch.box("DEF-head", (0.175, 0.02, 0.03), (0, -0.142, 1.712), "#5b4831", GLASS, 0.005)
    ch.box("DEF-head", (0.075, 0.05, 0.075), (0, 0.128, 1.71), wrap_dark, CANVAS, 0.015)
    ob = ch.box("DEF-head", (0.05, 0.028, 0.1), (0.025, 0.142, 1.61), wrap_dark, CANVAS, 0.008)
    ch.tilt(ob, -12, "Y", (0.025, 0.142, 1.71))


def arctic(ch):
    parka, parka_dark, camo = "#dcdfda", "#b7bdb9", "#a3aba8"
    trouser, gear, gear_dark = "#cdd1cb", "#67727a", "#444c52"
    mask, mitt, boot, cuff, sole = "#3a4045", "#4f575d", "#4a5056", "#e3e4df", "#26282a"
    torso(ch, parka, 1.14, 1.2, parka)
    ch.lathe("DEF-hips", [(0, 0), (0.2, 0), (0.212, 0.05), (0.198, 0.27), (0, 0.27)], (0, 0.02, 0.72), parka, FABRIC, 14, (1.0, 0.82))
    ch.lathe("DEF-hips", [(0, 0), (0.214, 0), (0.214, 0.035), (0, 0.035)], (0, 0.02, 0.715), parka_dark, FABRIC, 14, (1.0, 0.82))

    for bone, z in (("DEF-spine.001", 1.08), ("DEF-spine.002", 1.18), ("DEF-spine.002", 1.27), ("DEF-spine.003", 1.37)):
        ch.box(bone, (0.468, 0.29, 0.024), (0, 0.0, z), parka_dark, FABRIC, 0.006)

    ch.lathe("DEF-spine.003", [(0, 0), (0.148, 0), (0.16, 0.03), (0.152, 0.075), (0, 0.075)], (0, 0.0, 1.415), parka_dark, FABRIC, 12, (1.0, 0.92))
    ch.box("DEF-spine.002", (0.025, 0.012, 0.42), (0, -0.172, 1.04), gear_dark, DETAIL, 0.0)

    for x, z, w, h in ((0.12, 1.12, 0.11, 0.07), (-0.08, 1.3, 0.13, 0.06), (0.06, 0.82, 0.12, 0.05)):
        ch.box("DEF-spine.002" if z > 1.0 else "DEF-hips", (w, 0.006, h), (x, -0.17 if z > 1.0 else -0.168, z), camo, FABRIC, 0.0)

    for x, z in ((0.1, 1.26), (-0.12, 1.06)):
        ch.box("DEF-spine.002", (0.12, 0.006, 0.07), (x, 0.172, z), camo, FABRIC, 0.0)

    for sx in (1, -1):
        pouch(ch, "DEF-spine.002", (0.1, 0.05, 0.1), (sx * 0.11, -0.19, 1.08), parka_dark, parka_dark, FABRIC)

    ch.box("DEF-hips", (0.42, 0.3, 0.045), (0, 0.02, 0.95), gear, CANVAS, 0.01)
    ch.box("DEF-spine.003", (0.32, 0.16, 0.36), (0, 0.25, 1.02), gear, CANVAS, 0.03, (0.94, 0.9))
    ch.box("DEF-spine.003", (0.31, 0.155, 0.06), (0, 0.25, 1.36), gear_dark, CANVAS, 0.015)
    ch.bar("DEF-spine.003", (-0.2, 0.27, 0.98), (0.2, 0.27, 0.98), 0.065, camo, CANVAS, 8)

    for x in (-0.1, 0.1):
        ch.box("DEF-spine.003", (0.035, 0.17, 0.4), (x, 0.252, 0.99), gear_dark, CANVAS, 0.0)

    arms(ch, parka, parka_dark, mitt, 1.32, 1.22)

    for side, sx in SIDES:
        ch.band(f"DEF-upper_arm.{side}", 0.55, 0.085, 0.022, parka_dark)
        ch.band(f"DEF-forearm.{side}", 0.4, 0.076, 0.022, parka_dark)
        ch.box(f"DEF-upper_arm.{side}", (0.09, 0.008, 0.06), (sx * 0.33, -0.022, 1.41), camo, FABRIC, 0.0)

    legs(ch, trouser, boot, sole, 1.14, 1.15, 0.27)

    for side, sx in SIDES:
        ch.band(f"DEF-shin.{side}", 0.66, 0.092, 0.05, cuff, FABRIC)
        ch.box(f"DEF-shin.{side}", (0.12, 0.05, 0.13), (sx * 0.09, -0.08, 0.46), parka_dark, FABRIC, 0.015)
        ch.box(f"DEF-thigh.{side}", (0.04, 0.14, 0.15), (sx * 0.2, -0.01, 0.6), parka_dark, FABRIC, 0.012)

    ch.lathe("DEF-head", [(0, 0), (0.11, 0), (0.128, 0.05), (0.134, 0.13), (0.122, 0.2), (0.075, 0.24), (0, 0.25)], (0, 0.005, 1.6), parka, FABRIC, 12, (1.0, 1.05))
    ch.box("DEF-head", (0.2, 0.06, 0.1), (0, -0.112, 1.6), mask, DETAIL, 0.015, (1.0, 0.9))
    ch.shell("DEF-head", 0.125, 1.67, 1.745, -64, 64, "#262a2e", DETAIL, 0.022, 10, (0, 0.005), 1.08)
    ch.shell("DEF-head", 0.148, 1.678, 1.737, -52, 52, "#c27c2e", GLASS, 0.008, 10, (0, 0.005), 1.08)
    ch.lathe("DEF-head", [(0.136, 0), (0.136, 0.03)], (0, 0.005, 1.692), gear_dark, CANVAS, 12, (1.0, 1.06))
    ch.box("DEF-head", (0.22, 0.09, 0.03), (0, -0.105, 1.79), parka_dark, FABRIC, 0.01, (0.9, 0.8))

    for sx in (1, -1):
        ch.box("DEF-head", (0.04, 0.11, 0.11), (sx * 0.13, 0.01, 1.6), parka_dark, FABRIC, 0.015)


def swat(ch):
    suit, suit_dark, armour, armour_mid = "#2f3644", "#252b36", "#1f2329", "#2c3139"
    helmet, frame, steel, plate, glove, boot, sole, pad = "#272c33", "#15181c", "#585e65", "#7c838a", "#1c1e21", "#1b1c1e", "#101112", "#2b2f34"
    torso(ch, suit, 1.0, 1.0)
    ch.box("DEF-spine.002", (0.4, 0.075, 0.4), (0, -0.15, 1.04), armour, CANVAS, 0.02, (0.94, 1.0))
    ch.box("DEF-spine.002", (0.4, 0.075, 0.42), (0, 0.15, 1.04), armour, CANVAS, 0.02, (0.94, 1.0))

    for sx in (1, -1):
        ch.box("DEF-spine.002", (0.05, 0.25, 0.2), (sx * 0.2, 0.0, 1.04), armour_mid, CANVAS, 0.012)
        ch.box("DEF-spine.003", (0.08, 0.34, 0.04), (sx * 0.12, 0.0, 1.44), armour, CANVAS, 0.01)

    for x in (-0.12, 0.0, 0.12):
        pouch(ch, "DEF-spine.002", (0.1, 0.065, 0.12), (x, -0.215, 1.02), armour_mid, armour)

    ch.box("DEF-spine.002", (0.22, 0.05, 0.1), (0, -0.205, 1.2), armour_mid, CANVAS, 0.012)
    ch.box("DEF-spine.002", (0.13, 0.012, 0.055), (0, -0.233, 1.22), plate, DETAIL, 0.0)
    ch.box("DEF-spine.003", (0.05, 0.045, 0.13), (0.155, -0.17, 1.3), armour_mid, CANVAS, 0.01)
    ch.bar("DEF-spine.003", (0.165, -0.17, 1.43), (0.165, -0.17, 1.47), 0.007, frame, METAL, 4)
    ch.box("DEF-spine.002", (0.26, 0.05, 0.24), (0, 0.2, 1.06), armour_mid, CANVAS, 0.02)
    ch.box("DEF-hips", (0.15, 0.04, 0.17), (0, -0.13, 0.76), armour, CANVAS, 0.01, (1.4, 1.0))
    ch.box("DEF-hips", (0.38, 0.27, 0.05), (0, 0.02, 0.94), armour, CANVAS, 0.012)
    pouch(ch, "DEF-hips", (0.07, 0.1, 0.12), (0.21, 0.02, 0.83), armour_mid, armour)

    for side, sx in SIDES:
        ch.box(f"DEF-shoulder.{side}", (0.15, 0.2, 0.075), (sx * 0.27, 0.0, 1.46), armour, PAINT, 0.02, (0.72, 0.82))
        ch.box(f"DEF-shoulder.{side}", (0.13, 0.19, 0.06), (sx * 0.33, 0.0, 1.41), armour_mid, PAINT, 0.015, (0.8, 0.9))

    arms(ch, suit, suit_dark, glove, 1.06)

    for side, sx in SIDES:
        ch.band(f"DEF-forearm.{side}", 0.08, 0.072, 0.08, pad, PAINT)

    legs(ch, suit, boot, sole, 1.04, 1.04, 0.26)

    for side, sx in SIDES:
        ch.box(f"DEF-shin.{side}", (0.12, 0.07, 0.13), (sx * 0.09, -0.085, 0.45), pad, PAINT, 0.025)
        ch.band(f"DEF-shin.{side}", 0.18, 0.081, 0.025, armour)
        ch.box(f"DEF-thigh.{side}", (0.04, 0.12, 0.14), (sx * 0.19, -0.01, 0.6), suit_dark, FABRIC, 0.012)

    ch.box("DEF-thigh.R", (0.06, 0.12, 0.18), (-0.2, -0.01, 0.62), armour, CANVAS, 0.015)
    ch.box("DEF-thigh.R", (0.065, 0.06, 0.06), (-0.2, 0.01, 0.78), armour_mid, CANVAS, 0.01)
    hood(ch, suit_dark)
    ch.lathe("DEF-head", [(0, 0), (0.152, 0), (0.16, 0.03), (0.155, 0.08), (0.13, 0.13), (0.08, 0.16), (0, 0.168)], (0, 0.012, 1.735), helmet, PAINT, 14, (1.0, 1.08))
    ch.lathe("DEF-head", [(0.161, 0), (0.161, 0.022)], (0, 0.012, 1.733), frame, PAINT, 14, (1.0, 1.08))
    ch.shell("DEF-head", 0.15, 1.6, 1.775, -66, 66, "#2e4256", GLASS, 0.012, 12, (0, 0.012), 1.08)
    ch.shell("DEF-head", 0.163, 1.765, 1.79, -70, 70, frame, PAINT, 0.012, 12, (0, 0.012), 1.08)

    for sx in (1, -1):
        ch.box("DEF-head", (0.02, 0.11, 0.032), (sx * 0.16, 0.01, 1.765), frame, METAL, 0.0)
        ch.bar("DEF-head", (sx * 0.15, -0.045, 1.775), (sx * 0.172, -0.045, 1.775), 0.016, steel, METAL, 8)

    ch.box("DEF-head", (0.07, 0.03, 0.045), (0, -0.172, 1.82), frame, METAL, 0.008)


def ranger(ch):
    shirt, shirt_dark, trouser, trouser_dark = "#4e5b39", "#3d4a2d", "#5a5236", "#463f29"
    hat, hat_band, mask, gear = "#6a6941", "#4a4a2c", "#323a28", "#3f4630"
    canvas, canvas_dark, boot, sole, glove, steel = "#6d5b3d", "#54462f", "#3c3329", "#1f1b17", "#3a3428", "#4e5450"
    torso(ch, shirt, 0.98, 0.98)

    for sx in (1, -1):
        pouch(ch, "DEF-spine.003", (0.1, 0.03, 0.1), (sx * 0.1, -0.125, 1.33), shirt_dark, shirt_dark, FABRIC)
        ch.strap("DEF-spine.003", (sx * 0.11, -0.128, 1.48), (sx * 0.13, -0.128, 1.14), 0.05, 0.02, canvas_dark)
        ch.strap("DEF-spine.003", (sx * 0.11, 0.128, 1.48), (sx * 0.12, 0.13, 1.3), 0.05, 0.02, canvas_dark)

    ch.box("DEF-spine.002", (0.36, 0.05, 0.12), (0, -0.14, 1.06), gear, CANVAS, 0.015)

    for x in (-0.135, -0.045, 0.045, 0.135):
        pouch(ch, "DEF-spine.002", (0.08, 0.05, 0.1), (x, -0.18, 1.05), gear, canvas_dark)

    ch.box("DEF-hips", (0.38, 0.26, 0.05), (0, 0.02, 0.94), canvas_dark, CANVAS, 0.012)
    ch.box("DEF-hips", (0.06, 0.02, 0.05), (0, -0.115, 0.94), steel, METAL, 0.0)
    ch.lathe("DEF-hips", [(0, 0), (0.045, 0), (0.048, 0.11), (0.03, 0.14), (0.02, 0.16), (0, 0.16)], (0.23, 0.07, 0.78), steel, PAINT, 10)
    ch.box("DEF-hips", (0.105, 0.105, 0.09), (0.23, 0.07, 0.77), gear, CANVAS, 0.015)
    ob = ch.box("DEF-hips", (0.035, 0.07, 0.44), (-0.215, 0.06, 0.52), canvas_dark, CANVAS, 0.01, (1.0, 0.6))
    ch.tilt(ob, -6, "Y", (-0.215, 0.06, 0.96))
    ob = ch.bar("DEF-hips", (-0.215, 0.06, 0.95), (-0.215, 0.06, 1.07), 0.017, "#4a3626", DETAIL, 6)
    ch.tilt(ob, -6, "Y", (-0.215, 0.06, 0.96))
    ch.box("DEF-spine.003", (0.34, 0.22, 0.44), (0, 0.24, 0.98), canvas, CANVAS, 0.03, (0.92, 0.9))
    ch.box("DEF-spine.003", (0.32, 0.21, 0.07), (0, 0.24, 1.4), canvas_dark, CANVAS, 0.02, (0.95, 0.95))

    for sx in (1, -1):
        ch.box("DEF-spine.003", (0.07, 0.15, 0.22), (sx * 0.2, 0.25, 1.0), canvas_dark, CANVAS, 0.015)

    for x in (-0.08, 0.08):
        ch.box("DEF-spine.003", (0.03, 0.226, 0.42), (x, 0.24, 0.99), gear, CANVAS, 0.0)

    ch.bar("DEF-spine.003", (-0.21, 0.27, 0.93), (0.21, 0.27, 0.93), 0.072, gear, CANVAS, 8)
    arms(ch, shirt, shirt_dark, glove, 1.04)

    for side, sx in SIDES:
        ch.box(f"DEF-upper_arm.{side}", (0.08, 0.012, 0.07), (sx * 0.33, -0.065, 1.405), shirt_dark, FABRIC, 0.0)

    legs(ch, trouser, boot, sole, 1.04, 1.0, 0.26)

    for side, sx in SIDES:
        pouch(ch, f"DEF-thigh.{side}", (0.045, 0.14, 0.15), (sx * 0.19, -0.01, 0.58), trouser_dark, trouser_dark, FABRIC)
        ch.band(f"DEF-shin.{side}", 0.66, 0.078, 0.06, canvas_dark, CANVAS)

    hood(ch, mask)
    ch.box("DEF-head", (0.215, 0.05, 0.1), (0, -0.103, 1.605), shirt_dark, CANVAS, 0.015, (1.02, 1.0))
    ch.box("DEF-head", (0.19, 0.03, 0.04), (0, -0.112, 1.705), "#20251c", DETAIL, 0.008)
    ch.lathe("DEF-head", [(0, 0), (0.125, 0), (0.129, 0.06), (0.12, 0.11), (0.06, 0.13), (0, 0.132)], (0, 0.0, 1.75), hat, CANVAS, 14, (1.0, 1.05))
    ch.lathe("DEF-head", [(0.131, 0), (0.131, 0.026)], (0, 0.0, 1.76), hat_band, CANVAS, 14, (1.0, 1.05))
    ch.lathe("DEF-head", [(0, 0.012), (0.17, 0.004), (0.275, -0.035), (0.272, -0.022), (0.17, 0.018), (0, 0.026)], (0, 0.0, 1.745), hat, CANVAS, 16, (1.0, 1.04))


def pilot(ch):
    suit, suit_dark, gsuit, gsuit_dark = "#5a6976", "#485562", "#6a6951", "#55543e"
    harness, buckle, vest, helmet, helmet_dark = "#2d3136", "#8b9197", "#5d6048", "#d2d1c9", "#a5a59d"
    mask, glove, boot, sole, board = "#2b2e32", "#2a2b2d", "#1f1f20", "#121212", "#bdb49a"
    torso(ch, suit, 0.95, 0.95)
    ch.box("DEF-spine.002", (0.39, 0.25, 0.27), (0, 0.005, 1.05), vest, CANVAS, 0.025)

    for sx in (1, -1):
        pouch(ch, "DEF-spine.002", (0.09, 0.04, 0.09), (sx * 0.1, -0.135, 1.1), vest, gsuit_dark)
        ch.strap("DEF-spine.003", (sx * 0.1, -0.13, 1.48), (sx * 0.09, -0.135, 0.98), 0.045, 0.02, harness)
        ch.strap("DEF-spine.003", (sx * 0.1, 0.13, 1.48), (sx * 0.09, 0.135, 0.98), 0.045, 0.02, harness)

    ch.box("DEF-spine.003", (0.02, 0.012, 0.16), (0, -0.115, 1.32), suit_dark, DETAIL, 0.0)
    ch.box("DEF-spine.002", (0.07, 0.03, 0.05), (0, -0.142, 1.22), buckle, METAL, 0.008)
    ch.box("DEF-spine.003", (0.08, 0.012, 0.05), (-0.1, -0.12, 1.36), "#8b9298", DETAIL, 0.0)
    ch.box("DEF-hips", (0.36, 0.25, 0.15), (0, 0.02, 0.83), gsuit, CANVAS, 0.025)
    ch.bar("DEF-hips", (0.17, -0.02, 0.88), (0.24, -0.06, 0.82), 0.016, gsuit_dark, DETAIL, 6)
    arms(ch, suit, suit_dark, glove, 0.98)
    ch.box("DEF-upper_arm.L", (0.05, 0.012, 0.09), (0.3, -0.06, 1.38), suit_dark, FABRIC, 0.0)
    ch.bar("DEF-upper_arm.L", (0.29, -0.068, 1.46), (0.29, -0.068, 1.49), 0.005, buckle, METAL, 4)
    legs(ch, suit, boot, sole, 0.96, 1.0, 0.25)

    for side, sx in SIDES:
        ch.limb(f"DEF-thigh.{side}", 0.104, 0.088, gsuit, CANVAS, pad0=-0.03, pad1=-0.02)
        ch.box(f"DEF-thigh.{side}", (0.012, 0.02, 0.32), (sx * 0.195, -0.0, 0.58), gsuit_dark, DETAIL, 0.0)
        ch.band(f"DEF-shin.{side}", 0.3, 0.079, 0.26, gsuit, CANVAS)
        ch.band(f"DEF-thigh.{side}", 0.1, 0.108, 0.035, harness, CANVAS)

    ch.box("DEF-thigh.R", (0.11, 0.02, 0.17), (-0.09, -0.118, 0.56), board, CANVAS, 0.0)
    ch.band("DEF-thigh.R", 0.72, 0.096, 0.025, harness, CANVAS)
    ch.lathe("DEF-head", [(0, 0), (0.12, 0), (0.148, 0.04), (0.158, 0.12), (0.153, 0.2), (0.128, 0.265), (0.08, 0.305), (0, 0.316)], (0, 0.012, 1.6), helmet, PAINT, 14, (1.0, 1.1))
    ch.lathe("DEF-head", [(0.121, 0), (0.135, 0.01), (0.135, 0.02)], (0, 0.012, 1.597), helmet_dark, PAINT, 14, (1.0, 1.1))
    ch.shell("DEF-head", 0.152, 1.69, 1.81, -68, 68, "#3a301a", GLASS, 0.012, 12, (0, 0.012), 1.1)
    ch.shell("DEF-head", 0.157, 1.805, 1.845, -72, 72, helmet_dark, PAINT, 0.014, 12, (0, 0.012), 1.1)
    ch.shell("DEF-head", 0.15, 1.6, 1.69, -58, 58, mask, DETAIL, 0.02, 10, (0, 0.012), 1.1)
    ch.bar("DEF-head", (0.1, -0.13, 1.63), (0.15, -0.07, 1.6), 0.016, mask, DETAIL, 6)

    for sx in (1, -1):
        ch.box("DEF-head", (0.03, 0.1, 0.1), (sx * 0.158, 0.015, 1.65), helmet_dark, PAINT, 0.012)


def engineer(ch):
    cover, cover_dark, reflect = "#c0652e", "#9c5127", "#c9ccc6"
    hat, resp, visor, belt, belt_dark = "#d4a92c", "#2f3235", "#6d878f", "#6b5436", "#4f3d28"
    tool, glove, boot, toe, sole, knee, bag = "#8a9096", "#a8895c", "#5a4232", "#70757b", "#24201c", "#2a2b2c", "#44505a"
    torso(ch, cover, 1.02, 1.02)
    ch.box("DEF-spine.002", (0.375, 0.235, 0.032), (0, 0.01, 1.2), reflect, FABRIC, 0.006)
    ch.box("DEF-spine.001", (0.335, 0.215, 0.03), (0, 0.02, 1.09), reflect, FABRIC, 0.006)
    pouch(ch, "DEF-spine.003", (0.1, 0.03, 0.1), (0.1, -0.128, 1.3), cover_dark, cover_dark, FABRIC)
    ch.bar("DEF-spine.003", (0.08, -0.13, 1.36), (0.08, -0.13, 1.43), 0.007, "#2a2a2a", DETAIL, 4)
    ch.box("DEF-spine.003", (0.28, 0.21, 0.035), (0, 0.0, 1.445), cover_dark, FABRIC, 0.01)
    ch.box("DEF-spine.002", (0.02, 0.012, 0.38), (0, -0.124, 1.06), cover_dark, DETAIL, 0.0)
    ch.box("DEF-hips", (0.39, 0.27, 0.07), (0, 0.02, 0.92), belt, CANVAS, 0.015)
    ch.box("DEF-hips", (0.07, 0.02, 0.05), (0, -0.12, 0.93), tool, METAL, 0.006)

    for sx in (1, -1):
        pouch(ch, "DEF-hips", (0.08, 0.15, 0.16), (sx * 0.21, -0.02, 0.78), belt_dark, belt)

    ch.bar("DEF-hips", (0.225, -0.06, 0.88), (0.235, -0.065, 1.03), 0.012, tool, METAL, 6)
    ch.box("DEF-hips", (0.045, 0.02, 0.04), (0.237, -0.067, 1.02), tool, METAL, 0.0)
    ch.bar("DEF-hips", (-0.2, -0.04, 0.9), (-0.205, -0.045, 1.0), 0.01, "#b8392b", DETAIL, 6)
    ch.bar("DEF-hips", (-0.17, 0.15, 0.68), (-0.17, 0.15, 0.93), 0.014, "#7a5233", DETAIL, 6)
    ch.box("DEF-hips", (0.04, 0.1, 0.035), (-0.17, 0.15, 0.665), tool, METAL, 0.006)
    ch.box("DEF-hips", (0.06, 0.035, 0.06), (0.08, -0.15, 0.85), "#d4a92c", PAINT, 0.01)
    ch.box("DEF-spine.003", (0.3, 0.16, 0.34), (0, 0.22, 1.04), bag, CANVAS, 0.03, (0.95, 0.92))
    ch.box("DEF-spine.003", (0.302, 0.165, 0.03), (0, 0.22, 1.25), belt_dark, CANVAS, 0.006)
    ch.bar("DEF-spine.003", (-0.08, 0.22, 1.4), (0.08, 0.22, 1.4), 0.014, "#2a2a2a", DETAIL, 6)
    ob = ch.lathe("DEF-spine.003", [(0.075, 0), (0.105, 0), (0.105, 0.03), (0.075, 0.03)], (0, 0, 0), "#2a2a2a", DETAIL, 12)
    ch.tilt(ob, -90, "X", (0, 0, 0))
    ck.k.move(ob, 0.0, 0.3, 1.1)
    arms(ch, cover, cover_dark, glove, 1.06, 1.08)

    for side, sx in SIDES:
        ch.band(f"DEF-upper_arm.{side}", 0.58, 0.069, 0.03, reflect)
        ch.band(f"DEF-forearm.{side}", 0.5, 0.062, 0.03, reflect)

    legs(ch, cover, boot, sole, 1.04, 1.04, 0.24)

    for side, sx in SIDES:
        ch.band(f"DEF-shin.{side}", 0.42, 0.076, 0.03, reflect)
        ch.box(f"DEF-shin.{side}", (0.12, 0.06, 0.13), (sx * 0.09, -0.08, 0.45), knee, DETAIL, 0.025)
        ch.box(f"DEF-foot.{side}", (0.135, 0.1, 0.07), (sx * 0.09, -0.225, 0.02), toe, METAL, 0.02, (0.9, 0.8))
        pouch(ch, f"DEF-thigh.{side}", (0.04, 0.12, 0.14), (sx * 0.19, -0.01, 0.6), cover_dark, cover_dark, FABRIC)

    hood(ch, "#3a3d40")
    ch.shell("DEF-head", 0.112, 1.6, 1.765, -62, 62, resp, DETAIL, 0.022, 10, (0, -0.005), 1.06)
    ch.shell("DEF-head", 0.136, 1.68, 1.745, -46, 46, visor, GLASS, 0.008, 10, (0, -0.005), 1.06)
    ch.bar("DEF-head", (-0.08, -0.105, 1.64), (-0.14, -0.155, 1.645), 0.042, "#5a5f52", PAINT, 10)
    ch.bar("DEF-head", (-0.14, -0.155, 1.645), (-0.15, -0.163, 1.646), 0.046, resp, DETAIL, 10)
    ch.lathe("DEF-head", [(0, 0), (0.135, 0), (0.14, 0.04), (0.13, 0.1), (0.09, 0.15), (0, 0.165)], (0, 0.0, 1.755), hat, PAINT, 14, (1.0, 1.12))
    ch.lathe("DEF-head", [(0, 0), (0.168, 0), (0.17, 0.016), (0, 0.016)], (0, 0.0, 1.745), hat, PAINT, 14, (1.0, 1.12))
    ch.box("DEF-head", (0.2, 0.09, 0.016), (0, -0.17, 1.745), hat, PAINT, 0.0, (1.0, 0.8))
    ch.lathe("DEF-head", [(0, 0), (0.147, 0), (0.152, 0.04), (0.142, 0.1), (0.1, 0.153), (0, 0.172)], (0, 0.0, 1.755), hat, PAINT, 14, (0.16, 1.14))


def clamp(v, lo=0.0, hi=1.0):
    return min(hi, max(lo, v))


def mix(a, b, t):
    ra, rb = ck.rgb(a), ck.rgb(b)

    return "#" + "".join(f"{round((ra[i] * (1 - t) + rb[i] * t) * 255):02x}" for i in range(3))


def angle(p, cx=0.0, cy=0.0, sy=1.0):
    return math.degrees(math.atan2(p[0] - cx, -(p[1] - cy) / sy))


def folds(base, shade, k=4.0):
    def f(p):
        return mix(base, shade, (math.cos(math.radians(angle(p, 0, 0.02)) * k) * 0.5 + 0.5) ** 2 * 0.8)

    return f


def checker(a0, a1, na, z0, z1, nz, c1, c2, top=None, crown=None):
    def f(p):
        if top is not None and p[2] > top:
            return crown

        i = math.floor(((angle(p) - a0) % 360) / ((a1 - a0) / na))
        j = math.floor((p[2] - z0) / ((z1 - z0) / nz))

        return c1 if (i + j) % 2 else c2

    return f


def stripes(cols, na, a0=-180.0, a1=180.0, cy=0.02):
    def f(p):
        i = math.floor(((angle(p, 0, cy) - a0) % 360) / ((a1 - a0) / na))

        return cols[i % len(cols)]

    return f


def robe_weights(top=0.9, bottom=0.6):
    def w(p):
        x, y, z = p
        share = clamp((x + 0.07) / 0.14)
        h = clamp((z - bottom) / (top - bottom))
        s = clamp((0.5 - z) / 0.35) * 0.55
        out = {"DEF-hips": h}

        for side, sh in (("L", share), ("R", 1 - share)):
            out[f"DEF-thigh.{side}"] = (1 - h) * (1 - s) * sh
            out[f"DEF-shin.{side}"] = (1 - h) * s * sh

        return out

    return w


def robe(ch, color, hem=0.13, top=0.98, rb=0.25, rt=0.205, na=16, nz=6, sy=0.82, layer=FABRIC):
    ob = ch.grid("DEF-hips", rb, rt, hem, top, -180, 180, na, nz, color, layer, 0.01, (0, 0.02), sy)

    return ch.weigh(ob, robe_weights())


def face_cover(ch, cloth, r=0.124, z1=1.695, strip="#262320", lens="#3d3a33"):
    ch.shell("DEF-head", r, 1.6, z1, -84, 84, cloth, CANVAS, 0.014, 12)
    ch.box("DEF-head", (0.205, 0.05, 0.046), (0, -0.122, 1.698), strip, DETAIL, 0.012)

    if lens:
        ch.box("DEF-head", (0.18, 0.02, 0.03), (0, -0.144, 1.706), lens, GLASS, 0.005)


def shoulder_cloth(ch, color, tails=True, low=1.32, rb=0.25):
    ch.grid("DEF-spine.003", rb, 0.17, low, 1.49, 52, 308, 12, 3, color, CANVAS, 0.012)

    if tails:
        for a0, a1 in ((36, 52), (-52, -36)):
            ch.grid("DEF-spine.003", 0.215, 0.17, 1.16, 1.49, a0, a1, 1, 5, color, CANVAS, 0.012)


def sandal_feet(ch, sock, strap, sole):
    for side, sx in SIDES:
        ch.box(f"DEF-foot.{side}", (0.15, 0.37, 0.035), (sx * 0.09, -0.09, 0.0), sole, DETAIL, 0.008)
        ch.box(f"DEF-foot.{side}", (0.142, 0.13, 0.065), (sx * 0.09, -0.17, 0.02), strap, DETAIL, 0.015, (0.85, 0.7))
        ch.box(f"DEF-foot.{side}", (0.14, 0.05, 0.05), (sx * 0.09, 0.05, 0.03), strap, DETAIL, 0.01)


def belt_pouches(ch, belt, pouch_col, flap, z=0.94):
    ch.box("DEF-hips", (0.39, 0.28, 0.045), (0, 0.02, z), belt, CANVAS, 0.01)
    ch.box("DEF-hips", (0.06, 0.02, 0.045), (0, -0.126, z), "#8d8a80", METAL, 0.006)

    for sx in (1, -1):
        pouch(ch, "DEF-hips", (0.06, 0.1, 0.1), (sx * 0.22, 0.02, z - 0.1), pouch_col, flap)


def slim_rig(ch, tan, tan_dark):
    ch.box("DEF-spine.002", (0.3, 0.045, 0.1), (0, -0.135, 1.07), tan, CANVAS, 0.012)

    for x in (-0.09, 0.0, 0.09):
        pouch(ch, "DEF-spine.002", (0.075, 0.045, 0.09), (x, -0.17, 1.06), tan, tan_dark)

    for sx in (1, -1):
        ch.strap("DEF-spine.003", (sx * 0.1, -0.126, 1.48), (sx * 0.11, -0.13, 1.16), 0.04, 0.016, tan_dark)
        ch.strap("DEF-spine.003", (sx * 0.1, 0.126, 1.48), (sx * 0.11, 0.13, 1.16), 0.04, 0.016, tan_dark)


HEAD = [(0.0, 0.07), (0.03, 0.105), (0.08, 0.12), (0.14, 0.122), (0.19, 0.11), (0.22, 0.085), (0.245, 0.04), (0.25, 0.0)]


def hr(z):
    z -= 1.6

    if z <= 0:
        return HEAD[0][1]

    for (z0, r0), (z1, r1) in zip(HEAD, HEAD[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)

    return 0.0


def head_base(ch, color, layer=CANVAS):
    ch.lathe("DEF-head", [(0, 0)] + [(r, z) for z, r in HEAD], (0, 0.0, 1.6), color, layer, 24 if ch.high else 14)


def skin_head(skin, other, zmax=1.79, hair=None, hair_z=None):
    def f(p):
        if hair and hair_z and abs(angle(p)) > 70 and hair_z - 0.06 < p[2] < hair_z + 0.01:
            return hair

        if abs(angle(p)) < 70 and p[2] < zmax:
            return skin

        return other(p) if callable(other) else other

    return f


def beard_rows(length, width, na, nz, a0=-100.0, a1=100.0):
    rows = []

    for j in range(nz + 1):
        v = j / nz
        row = []

        for i in range(na + 1):
            a = a0 + (a1 - a0) * i / na
            ar = math.radians(a)
            front = max(0.0, math.cos(ar)) ** 3
            side = (abs(a) / 100.0)
            zb = 1.565 - length * front + 0.08 * side ** 1.5
            zt = 1.672 + 0.075 * side ** 3
            z = zb + (zt - zb) * v ** (0.7 if length > 0.1 else 1.0)
            th = (0.012 + 0.03 * max(0.0, math.cos(ar)) ** 2 * (1 - v) ** 1.2) * width
            rr = hr(z) + th
            hx, hy = math.sin(ar) * rr * width, -math.cos(ar) * rr * 1.05
            depth = max(0.0, 1.6 - z)
            m = min(1.0, depth / 0.07)
            taper = 1 - 0.4 * min(1.0, depth / 0.3)
            px = math.sin(ar) * (0.11 + th) * taper * width
            py = -0.07 - 0.03 * min(1.0, depth / 0.3) - math.cos(ar) * (0.04 + th) * taper
            row.append((hx + (px - hx) * m, hy + (py - hy) * m, z))

        rows.append(row)

    return rows


def beard_color(hair, light, centre=None, step=6.0):
    mid = mix(hair, light, 0.4)

    def f(p):
        a = angle(p)
        i = math.floor((a + 180) / step)
        j = math.floor(p[2] / 0.018)
        edge = p[2] > 1.668 + 0.075 * (abs(a) / 100.0) ** 3 - 0.012 or abs(a) > 88
        k = (i * 7 + j * 3) % 5

        if centre and abs(a) < 14 and k != 0:
            return centre

        return light if edge or k == 0 else mid if k == 2 else hair

    return f


def beard(ch, hair, light, length=0.0, width=1.0, centre=None):
    hi = ch.high
    col = beard_color(hair, light, centre, 4.0 if hi else 9.0)
    na, nz = (40, 12) if hi else (16, 4 if length < 0.1 else 6)
    ob = ch.surf("DEF-head", beard_rows(length, width, na, nz), col, DETAIL, 0.0, False, False, True)
    ch.nogap.add(id(ob))
    rows = []

    for z_off, dr in ((0.013, 0.012), (0.0, 0.03), (-0.011, 0.015)):
        row = []

        for i in range(11 if not hi else 21):
            a = -46 + 92 * i / (10 if not hi else 20)
            ar = math.radians(a)
            z = 1.655 + z_off - 0.022 * (abs(a) / 46) ** 2
            rr = hr(z) + dr + 0.012 * max(0.0, math.cos(ar)) ** 2
            row.append((math.sin(ar) * rr, -math.cos(ar) * rr * 1.05, z))

        rows.append(row)

    rows.reverse()
    ob = ch.surf("DEF-head", rows, beard_color(hair, mix(hair, light, 0.6), None, 5.0), DETAIL)
    ch.nogap.add(id(ob))

    if hi:
        for n in range(30):
            a = -90 + n * 6.2
            ar = math.radians(a)
            z0 = 1.6 - length * max(0.0, math.cos(ar)) ** 3 * 0.7
            p0 = (math.sin(ar) * 0.125 * width, -math.cos(ar) * 0.13 - (0.03 if z0 < 1.58 else 0.0), z0 + 0.04)
            p1 = (p0[0] * 0.95, p0[1] - 0.012, z0 - 0.025 - 0.04 * length)
            ob = k_bar(ch, p0, p1, 0.012, (hair, light, mix(hair, light, 0.5))[n % 3])
            ch.nogap.add(id(ob))


def k_bar(ch, p0, p1, r, color):
    ob = ck.k.prism("DEF-head", 5, r, 1.0, (0, 0, 0), 0, radius_top=r * 0.35)
    d = ck.Vector(p1) - ck.Vector(p0)
    ob.data.transform(ck.Matrix.Scale(d.length, 4, ck.Vector((0, 0, 1))))
    q = ck.Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    ob.data.transform(ck.Matrix.Translation(ck.Vector(p0)) @ q)

    return ch.on("DEF-head", ob, color, DETAIL)


def glasses(ch):
    frame, lens, sheen = "#17181a", "#23282d", "#56616b"
    hi = ch.high
    rows = []

    for z, dr in ((1.737, 0.007), (1.700, 0.007)):
        row = []

        for i in range(13 if not hi else 25):
            a = math.radians(-74 + 148 * i / (12 if not hi else 24))
            rr = hr(z) + dr + 0.004 * math.cos(a)
            row.append((math.sin(a) * rr, -math.cos(a) * rr * 1.02, z))

        rows.append(row)

    rows.reverse()

    def lenses(p):
        a = abs(angle(p))

        if hi and p[2] > 1.729:
            return sheen if 10 < a < 40 else frame

        return frame if a < 4 or a > 62 or p[2] > 1.735 or p[2] < 1.702 else lens

    ch.surf("DEF-head", rows, lenses, GLASS, 0.006)

    for sx in (1, -1):
        ch.bar("DEF-head", (sx * 0.105, -0.07, 1.728), (sx * 0.125, 0.03, 1.732), 0.004, frame, DETAIL, 4)


def bearded_face(ch, skin, headwear, hair, light, length=0.0, width=1.0, centre=None, zmax=1.79, temple=None):
    head_base(ch, skin_head(skin, headwear, zmax, temple, zmax if temple else None))
    beard(ch, hair, light, length, width, centre)
    glasses(ch)


def cloth_rows(profile, a0, a1, na, ripple=0.0, k=9):
    rows = []

    for z, rx, ry, cy in profile:
        row = []

        for i in range(na + 1):
            a = math.radians(a0 + (a1 - a0) * i / na)
            w = 1 + ripple * math.cos(a * k)
            row.append((math.sin(a) * rx * w, cy - math.cos(a) * ry * w, z))

        rows.append(row)

    return rows


def shemagh(ch, cloth, red=None):
    hi = ch.high
    black, black2 = "#19191a", "#2e2e31"

    if red:
        head_chk = lambda p: red if (math.floor((angle(p) + 180) / (6 if hi else 12)) + math.floor(p[2] / (0.022 if hi else 0.04))) % 2 else cloth
    else:
        head_chk = folds(cloth, "#d8d2c6", 7.0)

    na = 36 if hi else 16
    crown = [(1.735, 0.134, 0.146, 0.0, 0.05), (1.785, 0.135, 0.148, 0.0, 0.07), (1.83, 0.122, 0.134, 0.004, 0.08), (1.862, 0.088, 0.1, 0.008, 0.1), (1.878, 0.04, 0.05, 0.012, 0.08)]
    ch.surf("DEF-head", ch.ring_rows(crown, na), head_chk, CANVAS, 0.0, True, True, False)
    drape = [(1.575, 0.182, 0.17, 0.012, 1.0), (1.63, 0.167, 0.161, 0.01, 0.8), (1.69, 0.15, 0.152, 0.006, 0.5), (1.745, 0.13, 0.142, 0.0, 0.15), (1.785, 0.122, 0.134, 0.002, 0.0)]
    rows = []

    for z, rx, ry, cy, flare in drape:
        row = []

        for i in range(na + 1):
            a = math.radians(40 + 280 * i / na)
            edge = max(0.0, 1 - min(abs(math.degrees(a) - 40), abs(math.degrees(a) - 320)) / 30)
            back = max(0.0, -math.cos(a))
            w = (1 + (0.03 if hi else 0.0) * math.cos(a * 9)) * (1 + 0.14 * flare * edge + 0.1 * flare * back)
            row.append((math.sin(a) * rx * w, cy - math.cos(a) * ry * w, z - 0.045 * flare * back))

        rows.append(row)

    ob = ch.surf("DEF-head", rows, head_chk, CANVAS, 0.014)
    ch.nogap.add(id(ob))

    if hi:
        twist = lambda p: black if (math.floor((angle(p) + 180) / 6) + math.floor(p[2] / 0.004)) % 2 else black2
    else:
        twist = black

    for z, R in ((1.79, 0.142), (1.807, 0.136)):
        ch.torus("DEF-head", R, 0.0065, z, twist, DETAIL, 40 if hi else 20, 6 if hi else 4, 1.08, (0, 0.002))

    for sx in (1, -1):
        ch.bar("DEF-head", (sx * 0.015, 0.142, 1.795), (sx * 0.028, 0.168, 1.665), 0.005, black, DETAIL, 4)
        ch.lathe("DEF-head", [(0, 0), (0.013, 0.004), (0.009, 0.038), (0, 0.042)], (sx * 0.029, 0.169, 1.625), black, DETAIL, 6)


def shemagh_panels(ch, cloth, red=None):
    hi = ch.high

    if red:
        chk = lambda p: red if (math.floor((angle(p) + 180) / (6 if hi else 12)) + math.floor(p[2] / (0.022 if hi else 0.04))) % 2 else cloth
    else:
        chk = folds(cloth, "#d8d2c6", 7.0)

    na = 30 if hi else 12
    cape = [(1.3, 0.232, 0.15, 0.01), (1.4, 0.236, 0.146, 0.01), (1.47, 0.212, 0.132, 0.01), (1.52, 0.15, 0.104, 0.01)]
    ch.surf("DEF-spine.003", cloth_rows(cape, 58, 302, na, 0.025 if hi else 0.0, 11), chk, CANVAS, 0.012)

    for sx in (1, -1):
        a0, a1 = (18, 56) if sx > 0 else (-56, -18)
        panel = [(1.05, 0.2, 0.15, 0.01), (1.2, 0.215, 0.155, 0.01), (1.34, 0.232, 0.158, 0.01), (1.45, 0.215, 0.148, 0.01), (1.528, 0.16, 0.118, 0.01)]
        ch.surf("DEF-spine.003", cloth_rows(panel, a0, a1, 6 if hi else 3, 0.02 if hi else 0.0, 13), chk, CANVAS, 0.012)

        if hi:
            for n in range(9):
                a = math.radians(a0 + (a1 - a0) * (n + 0.5) / 9)
                ch.bar("DEF-spine.003", (math.sin(a) * 0.2, 0.01 - math.cos(a) * 0.15, 1.055), (math.sin(a) * 0.2, 0.01 - math.cos(a) * 0.151, 1.035), 0.0025, (red or cloth) if n % 2 else cloth, CANVAS, 4)


TORSO = [(0.86, 0.172, 0.118), (0.98, 0.17, 0.115), (1.08, 0.172, 0.116), (1.2, 0.19, 0.12), (1.32, 0.208, 0.124), (1.42, 0.214, 0.12), (1.472, 0.19, 0.105), (1.5, 0.12, 0.078)]


def torso_weights(p):
    z = p[2]
    marks = [("DEF-hips", 0.9), ("DEF-spine.001", 1.06), ("DEF-spine.002", 1.22), ("DEF-spine.003", 1.38)]

    if z <= marks[0][1]:
        return {marks[0][0]: 1.0}

    for (b0, z0), (b1, z1) in zip(marks, marks[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)

            return {b0: 1 - t, b1: t}

    return {marks[-1][0]: 1.0}


def torso_loft(ch, color, w=1.0, d=1.0):
    na = 24 if ch.high else 14
    prof = [(z, rx * w, ry * d, 0.01 - 0.012 * max(0.0, 1 - abs(z - 1.3) / 0.15), 0.0) for z, rx, ry in TORSO]
    ob = ch.surf("DEF-spine.002", ch.ring_rows(prof, na), color, FABRIC, 0.0, True, True, True)
    ch.weigh(ob, torso_weights)

    for side, sx in SIDES:
        ch.lathe(f"DEF-shoulder.{side}", [(0, 0), (0.07, 0), (0.075, 0.05), (0.06, 0.09), (0, 0.1)], (sx * 0.2 * w, 0.0, 1.36), color, FABRIC, 10)


def thobe_body(ch):
    white, fold, deep = "#eeeae2", "#d6d0c5", "#c9c2b5"
    hi = ch.high
    torso_loft(ch, folds(white, fold, 5.0), 1.04, 1.06)
    ch.weigh(ch.grid("DEF-hips", 0.27, 0.185, 0.035, 0.96, -180, 180, 40 if hi else 16, 16 if hi else 7, folds(white, fold, 5.0), FABRIC, 0.01, (0, 0.01), 0.7, 0.0, (0.012, 11, 0.75) if hi else (0.008, 4, 0.6)), robe_weights())
    ch.shell("DEF-spine.003", 0.072, 1.48, 1.53, -180, 180, white, FABRIC, 0.012, 24 if hi else 12)

    if hi:
        ch.shell("DEF-spine.003", 0.0745, 1.48, 1.487, -180, 180, deep, FABRIC, 0.01, 24)

        for x in (-0.13, -0.06, 0.06, 0.13):
            ch.bar("DEF-spine.002", (x, -0.124, 1.36), (x * 1.15, -0.118, 0.99), 0.008, fold, FABRIC, 6)
            ch.bar("DEF-spine.002", (x, 0.14, 1.4), (x * 1.15, 0.13, 0.99), 0.008, fold, FABRIC, 6)

        for z in (1.33, 1.37, 1.41, 1.45):
            ob = ch.lathe("DEF-spine.003", [(0, 0), (0.008, 0), (0.007, 0.004), (0, 0.005)], (0, 0, 0), deep, DETAIL, 8)
            ch.tilt(ob, 90, "X", (0, 0, 0))
            ck.k.move(ob, 0, -0.131, z)

    ch.box("DEF-spine.003", (0.03, 0.02, 0.17), (0, -0.122, 1.3), fold, FABRIC, 0.006)

    for side, sx in SIDES:
        ch.limb(f"DEF-upper_arm.{side}", 0.08, 0.084, white, FABRIC, sides=12 if hi else 10, pad0=0.03, bevel=0.0)
        ch.limb(f"DEF-forearm.{side}", 0.084, 0.104, folds(white, fold, 3.0), FABRIC, sides=12 if hi else 10, pad0=0.02, pad1=-0.03, bevel=0.0)
        ch.band(f"DEF-forearm.{side}", 0.9, 0.106, 0.03, fold, FABRIC, sides=12 if hi else 10)
        hands(ch, side, sx, "#b98a66", hi)

        if hi:
            for t in (0.05, 0.13):
                ch.band(f"DEF-forearm.{side}", t, 0.089, 0.016, fold, FABRIC, sides=12)

            ch.band(f"DEF-upper_arm.{side}", 0.93, 0.09, 0.016, fold, FABRIC, sides=12)
            ch.band(f"DEF-forearm.{side}", 0.86, 0.104, 0.005, deep, FABRIC, sides=12)

    for side, sx in SIDES:
        ch.limb(f"DEF-thigh.{side}", 0.09, 0.075, white, FABRIC, sides=10, pad0=0.02)
        ch.limb(f"DEF-shin.{side}", 0.07, 0.06, white, FABRIC, sides=10, pad0=0.03)
        shoe(ch, side, sx, "#2a2522", "#151312")


def shoe(ch, side, sx, leather, sole):
    ob = ch.lathe(f"DEF-foot.{side}", [(0, 0), (0.035, 0.005), (0.055, 0.04), (0.058, 0.14), (0.052, 0.23), (0.035, 0.29), (0, 0.305)], (0, 0, 0), leather, DETAIL, 10)
    ck.k.lpm.scale(ob, 0.95, 0.6, 1.0)
    ch.tilt(ob, 90, "X", (0, 0, 0))
    ck.k.move(ob, sx * 0.09, 0.075, 0.048)
    ch.box(f"DEF-foot.{side}", (0.11, 0.3, 0.018), (sx * 0.09, -0.08, 0.0), sole, DETAIL, 0.006, (1.0, 1.0))


def hands(ch, side, sx, skin, hi=False):
    ch.band(f"DEF-forearm.{side}", 0.99, 0.05, 0.06, skin, DETAIL, sides=10)
    ob = ch.lathe(f"DEF-hand.{side}", [(0, 0), (0.028, 0.008), (0.044, 0.04), (0.046, 0.09), (0.038, 0.14), (0.02, 0.165), (0, 0.172)], (0, 0, 0), skin, DETAIL, 10)
    ck.k.lpm.scale(ob, 0.52, 1.0, 1.0)
    ch.tilt(ob, 90 * sx, "Y", (0, 0, 0))
    ck.k.move(ob, sx * 0.745, 0.068, 1.43)
    ch.on(f"DEF-hand.{side}", k_bar(ch, (sx * 0.775, 0.022, 1.418), (sx * 0.845, -0.018, 1.398), 0.017, skin), skin, DETAIL)
    ch.parts.pop(-2)

    if hi:
        for n in range(4):
            ch.box(f"DEF-hand.{side}", (0.022, 0.02, 0.01), (sx * 0.864, 0.032 + n * 0.025, 1.458), mix(skin, "#000000", 0.1), DETAIL, 0.004)


def thobe(ch):
    thobe_body(ch)
    bearded_face(ch, "#b98a66", "#ece8e0", "#1c1613", "#4a3a2e", 0.06, 1.02)
    shemagh(ch, "#ece8e0", "#b2342c")
    shemagh_panels(ch, "#ece8e0", "#b2342c")


def thobe_white(ch):
    thobe_body(ch)
    bearded_face(ch, "#a97c5a", "#eeeae3", "#9a968f", "#cfccc6", 0.26, 1.06, "#e4e1dc")
    shemagh(ch, "#eeeae3")
    shemagh_panels(ch, "#eeeae3")


def casual(ch):
    tee, tee_dark, jeans, jeans_dark, skin = "#7f8285", "#6a6d70", "#3d5878", "#30475f", "#c79a78"
    torso_loft(ch, folds(tee, tee_dark, 3.0), 1.02, 1.04)
    ch.weigh(ch.grid("DEF-hips", 0.18, 0.176, 0.8, 0.98, -180, 180, 14, 2, tee, FABRIC, 0.008, (0, 0.01), 0.68), torso_weights)
    ch.shell("DEF-spine.003", 0.075, 1.49, 1.505, -180, 180, tee_dark, FABRIC, 0.01, 12)
    ch.box("DEF-hips", (0.36, 0.25, 0.04), (0, 0.02, 0.78), "#2a2420", CANVAS, 0.01)

    for side, sx in SIDES:
        ch.limb(f"DEF-upper_arm.{side}", 0.074, 0.07, tee, FABRIC, pad0=0.03, pad1=-0.12)
        ch.band(f"DEF-upper_arm.{side}", 0.55, 0.072, 0.02, tee_dark)
        ch.limb(f"DEF-upper_arm.{side}", 0.052, 0.05, skin, DETAIL, pad0=-0.12)
        ch.limb(f"DEF-forearm.{side}", 0.05, 0.042, skin, DETAIL, pad0=0.02)
        hands(ch, side, sx, skin, ch.high)

    legs(ch, folds(jeans, jeans_dark, 3.0), "#252220", "#141210", 1.02, 1.04, 0.12)

    for side, sx in SIDES:
        ch.band(f"DEF-shin.{side}", 0.86, 0.07, 0.03, jeans_dark)
        ch.box(f"DEF-thigh.{side}", (0.012, 0.1, 0.012), (sx * 0.12, -0.08, 0.86), jeans_dark, FABRIC, 0.0)

    bearded_face(ch, skin, skin, "#9e9b96", "#d6d3ce", 0.27, 1.08, "#e6e3de", 2.0)


def waistcoat(ch, color, button="#9a8f78"):
    for sx in (1, -1):
        ch.box("DEF-spine.002", (0.16, 0.03, 0.42), (sx * 0.105, -0.127, 1.05), color, FABRIC, 0.01, (0.95, 0.9))

    ch.box("DEF-spine.002", (0.42, 0.03, 0.42), (0, 0.13, 1.05), color, FABRIC, 0.01, (0.95, 0.9))

    for sx in (1, -1):
        ch.box("DEF-spine.003", (0.035, 0.27, 0.43), (sx * 0.205, 0.0, 1.05), color, FABRIC, 0.008, (1.0, 0.92))
        ch.box("DEF-spine.003", (0.11, 0.27, 0.03), (sx * 0.16, 0.0, 1.455), color, FABRIC, 0.008)

    for z in (1.12, 1.2, 1.28):
        ch.box("DEF-spine.002", (0.014, 0.01, 0.014), (0.03, -0.144, z), button, DETAIL, 0.0)


def afghan(ch):
    kam, kam_dark, shal = "#7b7c63", "#67684f", "#8a8a71"
    vest, belt, wool, wool_dark, scarf = "#36372f", "#5a4530", "#a59a84", "#8c8170", "#8f8670"
    torso(ch, kam, 1.03, 1.05)
    robe(ch, folds(kam, kam_dark), hem=0.42, rb=0.24)
    legs(ch, shal, "#3e2f24", "#1f1914", 1.22, 1.0, 0.24)

    for side, sx in SIDES:
        ch.band(f"DEF-shin.{side}", 0.78, 0.095, 0.06, mix(shal, kam_dark, 0.4))

    waistcoat(ch, vest)
    bands = ["#6e5a44", "#6e5a44", "#cdbb9a", "#8a3b2c", "#cdbb9a"]

    for i, (z, h) in enumerate(((1.42, 0.06), (1.33, 0.09), (1.27, 0.06), (1.22, 0.05), (1.15, 0.07), (1.03, 0.12))):
        col = bands[i % len(bands)]
        ch.box("DEF-spine.003", (0.17, 0.035, h), (0.13, -0.15, z), col, CANVAS, 0.006)
        ch.box("DEF-spine.003", (0.19, 0.035, h + 0.02), (0.13, 0.155, z - 0.06), col, CANVAS, 0.006)

    ch.box("DEF-shoulder.L", (0.2, 0.34, 0.04), (0.2, 0.0, 1.45), "#6e5a44", CANVAS, 0.012)
    belt_pouches(ch, belt, "#7a6a4c", "#5f523a")
    arms(ch, kam, kam_dark, "#4a3d2f", 1.14)
    bearded_face(ch, "#c49a78", scarf, "#2a1e17", "#5a4434", 1.4, 1.05)
    ch.lathe("DEF-head", [(0, 0), (0.132, 0), (0.15, 0.018), (0.154, 0.045), (0.14, 0.064), (0.124, 0.07), (0.126, 0.1), (0.118, 0.114), (0, 0.12)], (0, 0.0, 1.725), wool, CANVAS, 16)
    ch.lathe("DEF-head", [(0.15, 0), (0.158, 0.026), (0.15, 0.05)], (0, 0.0, 1.732), wool_dark, CANVAS, 16)


def pakistani(ch):
    kam, kam_dark, shal = "#c2ad86", "#a8946f", "#cbb894"
    vest, belt, scarf, kufi = "#2e3440", "#5a4530", "#b5ab98", "#efece6"
    torso(ch, kam, 1.03, 1.05)
    robe(ch, folds(kam, kam_dark), hem=0.45, rb=0.235)
    legs(ch, shal, "#2b2b2e", "#2b2b2e", 1.2, 1.0, 0.14)

    for side, sx in SIDES:
        ch.band(f"DEF-shin.{side}", 0.82, 0.093, 0.06, mix(shal, kam_dark, 0.4))

    sandal_feet(ch, "#2b2b2e", "#6b4a30", "#2a1e16")
    waistcoat(ch, vest, "#b8b0a0")
    belt_pouches(ch, belt, "#9c865f", "#7d6a4a")
    arms(ch, kam, kam_dark, "#4a3d2f", 1.12)
    bearded_face(ch, "#a87a58", scarf, "#141110", "#3b3029", 0.8, 1.0)
    ob = ch.lathe("DEF-head", [(0.126, 0), (0.131, 0.022), (0.126, 0.044)], (0, 0, 1.738), mix(scarf, "#8f8572", 0.4), CANVAS, 14)
    ch.tilt(ob, -4, "X", (0, 0, 1.76))

    ch.lathe("DEF-head", [(0, 0), (0.121, 0), (0.123, 0.045), (0.105, 0.078), (0.06, 0.092), (0, 0.095)], (0, 0.0, 1.745), kufi, FABRIC, 14)


def moroccan(ch):
    brown, dark, cream = "#6f5640", "#5b4533", "#d6c7aa"
    cols = [brown, brown, cream, dark, dark, cream]
    torso(ch, brown, 1.05, 1.06)
    ch.grid("DEF-spine.002", 0.232, 0.225, 0.98, 1.47, -180, 180, 18, 2, stripes(cols, 18, cy=0.0), FABRIC, 0.01, (0, 0.0), 0.6)
    robe(ch, stripes(cols, 18), hem=0.12, rb=0.255, na=18)
    legs(ch, "#bcae90", "#c9a04c", "#3a2c1c", 1.0, 1.04, 0.1)

    for side, sx in SIDES:
        ch.box(f"DEF-foot.{side}", (0.1, 0.08, 0.05), (sx * 0.09, -0.27, 0.0), "#c9a04c", DETAIL, 0.012, (0.6, 0.5))

    belt_pouches(ch, "#4f3b2a", "#8a7350", "#6c5a3e")
    arms(ch, brown, cream, "#4a3d2f", 1.2)
    head_base(ch, stripes(cols, 14, cy=0.0))
    face_cover(ch, cream)
    ch.grid("DEF-head", 0.152, 0.11, 1.6, 1.84, 50, 310, 12, 3, stripes(cols, 12, 50, 310, 0.0), CANVAS, 0.014)
    ob = ch.lathe("DEF-head", [(0, 0), (0.075, 0), (0.03, 0.08), (0, 0.14)], (0, 0.07, 1.79), brown, CANVAS, 8)
    ch.tilt(ob, -62, "X", (0, 0.06, 1.79))
    ch.grid("DEF-head", 0.13, 0.12, 1.6, 1.86, -50, 50, 6, 1, dark, CANVAS, 0.012, (0, 0.0), 1.0)


def omani(ch):
    blue, blue_dark, cloth = "#aec3cf", "#94aab7", "#d8cbb2"
    sash = ["#7a3a36", "#b89a5e", "#4d6352", "#b89a5e"]
    torso(ch, blue, 1.02, 1.04)
    robe(ch, folds(blue, blue_dark))
    ch.bar("DEF-spine.003", (0.02, -0.126, 1.46), (0.03, -0.136, 1.3), 0.007, cloth, DETAIL, 5)
    ch.lathe("DEF-spine.003", [(0, 0), (0.014, 0), (0.02, 0.025), (0.008, 0.05), (0, 0.05)], (0.03, -0.138, 1.25), cloth, DETAIL, 8)
    ch.grid("DEF-hips", 0.218, 0.212, 0.88, 0.98, -180, 180, 16, 2, checker(-180, 180, 16, 0.88, 0.98, 2, sash[0], sash[1]), CANVAS, 0.012, (0, 0.02), 0.84)

    for sx in (1, -1):
        pouch(ch, "DEF-hips", (0.06, 0.1, 0.1), (sx * 0.225, 0.02, 0.78), "#b9a27a", "#9c865f")

    slim_rig(ch, "#b9a27a", "#9c865f")
    arms(ch, blue, blue_dark, "#7d6a50", 1.12)
    legs(ch, mix(blue, "#ffffff", 0.3), "#5a4232", "#241b14", 1.0, 1.04, 0.22)
    bearded_face(ch, "#9c6e4e", "#efe9dc", "#1e1a18", "#6b625a", 0.5, 0.98, False)
    emb = ["#efe9dc", "#c9a14a", "#efe9dc", "#5b7f9a", "#efe9dc", "#8a3b34"]

    def kumma(p):
        i = math.floor(((angle(p) + 180) % 360) / 20)
        j = math.floor((p[2] - 1.742) / 0.035)

        return emb[(i + j * 3) % len(emb)] if j >= 1 else "#efe9dc"

    ch.grid("DEF-head", 0.127, 0.124, 1.742, 1.812, -180, 180, 18, 2, kumma, CANVAS, 0.008)
    ch.lathe("DEF-head", [(0, 0), (0.13, 0), (0.12, 0.012), (0, 0.016)], (0, 0, 1.808), "#efe9dc", CANVAS, 18)


def sudanese(ch):
    white, fold, shawl = "#ece8df", "#d6d0c4", "#d9ccb4"
    torso(ch, white, 1.06, 1.06)
    robe(ch, folds(white, fold), rb=0.27, rt=0.21)
    shoulder_cloth(ch, folds(shawl, "#c4b69c", 5.0), True, 1.3, 0.26)
    belt_pouches(ch, "#5e4632", "#b9a27a", "#9c865f")
    arms(ch, white, fold, "#7d6a50", 1.2)
    legs(ch, white, "#8a6a48", "#3a2c1c", 1.0, 1.06, 0.22)
    bearded_face(ch, "#5e3e2c", white, "#d9d4cc", "#8f8a84", 0.9, 1.04)

    for z, deg, r in ((1.735, -8, 0.15), (1.775, 7, 0.158), (1.815, -5, 0.15), (1.85, 4, 0.13)):
        ob = ch.lathe("DEF-head", [(r - 0.01, 0), (r, 0.02), (r - 0.004, 0.042), (r - 0.016, 0.05)], (0, 0, z), folds(white, "#cfc8ba", 5.0), CANVAS, 16)
        ch.tilt(ob, deg, "X", (0, 0, z + 0.025))

    ch.lathe("DEF-head", [(0, 0), (0.13, 0), (0.1, 0.05), (0, 0.065)], (0, 0, 1.86), white, CANVAS, 16)


def ninja(ch):
    coal, coal_dark, coal_light, sash = "#36363c", "#2b2b30", "#43434a", "#27272c"
    bind, bind_dark = "#6d645a", "#575047"
    torso(ch, coal, 1.04, 1.05)
    robe(ch, folds(coal, coal_dark, 4.0), hem=0.74, rb=0.235, nz=3)
    ch.strap("DEF-spine.003", (0.17, -0.128, 1.48), (-0.12, -0.135, 1.0), 0.07, 0.014, coal_light, FABRIC)
    ch.grid("DEF-hips", 0.222, 0.216, 0.88, 1.0, -180, 180, 16, 1, sash, CANVAS, 0.012, (0, 0.02), 0.84)

    for x, ln in ((-0.04, 0.34), (0.03, 0.28)):
        ob = ch.grid("DEF-hips", 0.212, 0.2, 0.92 - ln, 0.92, -13 + x * 200, 3 + x * 200, 1, 4, sash, CANVAS, 0.012, (0, 0.02), 0.95)
        ch.weigh(ob, robe_weights(0.92, 0.75))

    for side, sx in SIDES:
        ch.limb(f"DEF-upper_arm.{side}", 0.074, 0.098, folds(coal, coal_dark, 3.0), FABRIC, pad0=0.03, pad1=0.03)
        ch.limb(f"DEF-forearm.{side}", 0.058, 0.05, coal_dark, FABRIC, pad0=0.0)

        for t in (0.25, 0.45, 0.65, 0.85):
            ch.band(f"DEF-forearm.{side}", t, 0.06, 0.04, bind if t != 0.45 else bind_dark, CANVAS)

        ch.band(f"DEF-forearm.{side}", 0.99, 0.055, 0.07, coal_dark, DETAIL)
        ch.box(f"DEF-hand.{side}", (0.13, 0.11, 0.048), (sx * 0.81, 0.07, 1.415), coal_dark, DETAIL, 0.015)
        ch.box(f"DEF-hand.{side}", (0.06, 0.04, 0.035), (sx * 0.8, 0.0, 1.405), coal_dark, DETAIL, 0.01)

    legs(ch, folds(coal, coal_dark, 3.0), "#2a2a2f", "#18181b", 1.38, 1.0, 0.2)

    for side, sx in SIDES:
        for t, col in ((0.56, bind), (0.68, bind_dark), (0.8, bind)):
            ch.band(f"DEF-shin.{side}", t, 0.078, 0.045, col, CANVAS)

        ch.box(f"DEF-foot.{side}", (0.01, 0.1, 0.09), (sx * 0.055, -0.2, 0.012), "#151517", DETAIL, 0.0)

    head_base(ch, coal)
    face_cover(ch, coal_light, strip="#141416", lens=None)
    ch.grid("DEF-head", 0.148, 0.112, 1.6, 1.85, 42, 318, 12, 3, folds(coal, coal_dark, 3.0), CANVAS, 0.014)
    ch.lathe("DEF-head", [(0, 0), (0.115, 0), (0.09, 0.04), (0, 0.06)], (0, 0.01, 1.83), coal, CANVAS, 12)
    ch.grid("DEF-head", 0.13, 0.125, 1.745, 1.81, -50, 50, 6, 1, coal_light, CANVAS, 0.012)


CHARS = {"scout": scout, "arctic": arctic, "swat": swat, "ranger": ranger, "pilot": pilot, "engineer": engineer, "thobe": thobe, "thobe_white": thobe_white, "afghan": afghan, "pakistani": pakistani, "moroccan": moroccan, "omani": omani, "sudanese": sudanese, "ninja": ninja, "casual": casual}

if __name__ == "__main__":
    for i, (name, build) in enumerate(CHARS.items()):
        if ONLY and name not in ONLY:
            continue

        ch = ck.Char(name, seed=i + 3)
        build(ch)
        ch.finish(os.path.join(OUT, name + ".glb"))
