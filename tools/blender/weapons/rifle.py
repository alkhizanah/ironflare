import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "kit"))

import dfkit as k
from mathutils import Vector

OUT = os.environ.get("OUT", "/tmp/dfkit")
NAME = os.environ.get("NAME", "Own_Liner")

metal = k.c("gun_metal")
metal_dark = k.c("gun_metal_dark")
tan = k.c("gun_tan")
tan_dark = k.c("gun_tan_dark")
poly = k.c("gun_polymer")
steel = k.c("gun_steel")

BORE = 0.018

k.reset()
k.set_mid(True)
parts = []


def along_x(ob):
    k.rotate(ob, 90, "Y")

    return ob


def tube(name, x0, x1, r, color, z=BORE, y=0.0, sides=12, rot=0.0):
    p = k.prism(name, sides, r, x1 - x0, (0, 0, 0), color, rotate=rot)
    along_x(p)
    k.move(p, x0, y, z)

    return p


def side(name, outline, width, color, bevel=0.004, y=0.0):
    ob = k.sweep(name, outline, width, (0, y, 0), color)
    k.chamfer(ob, bevel, segments=2)

    return ob


def block(name, size, at, color, bevel=0.0):
    ob = k.box(name, size, at, color)

    if bevel > 0:
        k.chamfer(ob, bevel, segments=2)

    return ob


stock = side("stock", [(0.0, -0.074), (0.012, -0.078), (0.05, -0.07), (0.1, -0.046), (0.16, -0.026), (0.175, -0.008), (0.175, 0.03), (0.09, 0.034), (0.03, 0.04), (0.0, 0.04)], 0.04, tan, 0.005)
parts.append(stock)
parts.append(side("stock_web", [(0.03, -0.052), (0.09, -0.036), (0.09, 0.016), (0.03, 0.02)], 0.043, poly, 0.002))
parts.append(side("cheek", [(0.02, 0.04), (0.12, 0.034), (0.11, 0.046), (0.03, 0.05)], 0.034, tan_dark, 0.003))
parts.append(side("buttpad", [(-0.012, -0.076), (0.004, -0.08), (0.004, 0.05), (-0.012, 0.048)], 0.042, poly, 0.003))
parts.append(tube("buffer", 0.17, 0.25, 0.016, metal_dark))
parts.append(block("castle_nut", (0.012, 0.038, 0.036), (0.246, 0, BORE - 0.018), metal_dark, 0.003))

lower = side("lower", [(0.245, 0.0), (0.49, 0.0), (0.49, -0.03), (0.47, -0.046), (0.462, -0.064), (0.392, -0.064), (0.386, -0.04), (0.3, -0.036), (0.265, -0.03), (0.245, -0.018)], 0.036, metal, 0.004)
parts.append(lower)
parts.append(side("magwell_flare", [(0.388, -0.054), (0.466, -0.054), (0.464, -0.068), (0.39, -0.068)], 0.04, metal, 0.003))
parts.append(block("selector", (0.014, 0.042, 0.008), (0.305, 0, -0.022), metal_dark, 0.002))
parts.append(block("mag_release", (0.012, 0.04, 0.012), (0.395, 0, -0.03), metal_dark, 0.002))

upper = block("upper", (0.25, 0.034, 0.038), (0.372, 0, 0.0), metal, 0.004)
parts.append(upper)
parts.append(block("port", (0.07, 0.036, 0.016), (0.355, -0.001, 0.008), metal_dark))
parts.append(block("port_door", (0.072, 0.004, 0.017), (0.355, -0.0185, 0.0075), metal, 0.001))
parts.append(tube("assist", 0.405, 0.43, 0.009, metal_dark, z=0.026, y=-0.02, sides=10))
parts.append(block("charging", (0.03, 0.03, 0.01), (0.262, 0, 0.036), metal_dark, 0.003))
parts.append(block("charging_latch", (0.012, 0.046, 0.008), (0.27, 0, 0.037), metal_dark, 0.002))

RAIL0, RAIL1, RAIL_Z = 0.252, 0.8, 0.038
parts.append(block("rail", (RAIL1 - RAIL0, 0.022, 0.007), ((RAIL0 + RAIL1) / 2, 0, RAIL_Z), metal_dark, 0.0015))
x = RAIL0 + 0.006

while x < RAIL1 - 0.004:
    parts.append(block(f"rib{x:.3f}", (0.0055, 0.024, 0.004), (x, 0, RAIL_Z + 0.007), metal_dark))
    x += 0.0105

grip = side("grip", [(0.296, -0.034), (0.338, -0.034), (0.336, -0.05), (0.31, -0.13), (0.302, -0.138), (0.276, -0.136), (0.271, -0.126), (0.29, -0.05)], 0.032, tan, 0.006)
parts.append(grip)
parts.append(side("grip_texture", [(0.3, -0.058), (0.325, -0.058), (0.302, -0.122), (0.282, -0.122)], 0.0345, tan_dark, 0.002))
parts.append(k._bar("guard_bottom", Vector((0.338, 0, -0.06)), Vector((0.392, 0, -0.058)), 0.004, metal, sides=6))
parts.append(k._bar("guard_back", Vector((0.338, 0, -0.06)), Vector((0.336, 0, -0.035)), 0.004, metal, sides=6))
parts.append(side("trigger", [(0.352, -0.034), (0.358, -0.034), (0.36, -0.05), (0.354, -0.054), (0.35, -0.048)], 0.006, metal_dark, 0.0))

mag = side("mag", [(0.396, -0.062), (0.458, -0.062), (0.466, -0.1), (0.484, -0.145), (0.512, -0.19), (0.462, -0.212), (0.438, -0.17), (0.418, -0.12), (0.402, -0.08)], 0.026, poly, 0.004)
parts.append(mag)
parts.append(side("mag_plate", [(0.458, -0.208), (0.516, -0.184), (0.522, -0.196), (0.464, -0.222)], 0.031, poly, 0.003))

for i, (ax, az) in enumerate([(0.41, -0.09), (0.424, -0.125), (0.442, -0.16)]):
    parts.append(block(f"mag_rib{i}", (0.034, 0.028, 0.004), (ax + 0.02, 0, az), metal_dark))

HG0, HG1, HG_R = 0.496, 0.8, 0.026
hand = tube("handguard", HG0, HG1, HG_R, tan, z=BORE, sides=8, rot=22.5)
k.chamfer(hand, 0.003, segments=2)
parts.append(hand)
parts.append(tube("hg_ring", HG0 - 0.006, HG0 + 0.012, HG_R + 0.002, metal_dark, z=BORE, sides=8, rot=22.5))
parts.append(tube("hg_cap", HG1 - 0.004, HG1 + 0.008, HG_R - 0.002, metal_dark, z=BORE, sides=8, rot=22.5))

for sy in (-1, 1):
    for i in range(4):
        sx = 0.545 + i * 0.062
        parts.append(block(f"slot{sy}_{i}", (0.036, 0.006, 0.011), (sx, sy * (HG_R - 0.002), BORE - 0.006), metal_dark, 0.002))

for i in range(3):
    parts.append(block(f"slot_b{i}", (0.036, 0.012, 0.004), (0.56 + i * 0.07, 0, BORE - HG_R - 0.001), metal_dark))

parts.append(tube("barrel", HG1, 0.935, 0.0085, steel, sides=10))
parts.append(block("gas_block", (0.022, 0.024, 0.026), (0.812, 0, BORE - 0.012), metal_dark, 0.003))
parts.append(tube("brake", 0.925, 0.982, 0.0125, metal_dark, sides=8, rot=22.5))

for i in range(3):
    parts.append(block(f"brake_port{i}", (0.008, 0.028, 0.006), (0.94 + i * 0.013, 0, BORE + 0.004), poly))

parts.append(side("front_sight", [(0.765, 0.045), (0.792, 0.045), (0.788, 0.072), (0.782, 0.076), (0.772, 0.076)], 0.02, metal_dark, 0.002))
parts.append(side("rear_sight", [(0.265, 0.045), (0.3, 0.045), (0.296, 0.07), (0.272, 0.07)], 0.024, metal_dark, 0.002))
parts.append(block("rear_aperture", (0.006, 0.012, 0.012), (0.284, 0, 0.068), poly))
parts.append(tube("sling_loop", 0.21, 0.228, 0.006, metal_dark, z=-0.012, y=0.0, sides=6))

ob = k.finish(NAME, parts, budget=6000, ground=False, center=False)
print("STATS", k.stats(ob))
k.export(ob, os.path.join(OUT, NAME + ".glb"))
k.VIEWS["left"] = (0, 1, 0.05)
k.VIEWS["fp"] = (-0.55, 0.75, 0.35)
print("SHEET", k.preview([ob], os.path.join(OUT, NAME + "_sheet.png"), views=("elevation", "left", "fp", "three_quarter"), res=720))
