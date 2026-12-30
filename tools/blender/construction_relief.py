"""Bake Construction HD hard-surface parts into their authored UV charts.

Pass three directories in order: input, output, and original generator UVs.
Input is the Construction kit after the atlas pass on 30 Dec 2026.
For the last directory extract genset.hd*.glb from 8da270e4 under
src/client/assets/props/construction. Requires NumPy and Pillow.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, JpegImagePlugin

NAMES = ["drums", "fence", "genset", "lamp", "mixer", "scaffold", "silo", "skip", "tplate", "vault"]


def ramp(x):
    a = np.clip(x, 0, 1)
    return a * a * (3 - 2 * a)


def repeat(t, step):
    return t - step * np.rint(t / step)


def block(x, y, w, h, bevel=0.38, radius=0.8):
    """Bevel an extruded rounded rectangle (half dimensions)."""
    a = np.abs(x) - w + radius
    b = np.abs(y) - h + radius
    d = np.minimum(np.maximum(a, b), 0) + np.hypot(np.maximum(a, 0), np.maximum(b, 0))
    return ramp((radius - d) / bevel)


def bolt(x, y, radius=1):
    """Turned washer, chamfered hex nut, stud end and a recessed socket."""
    x, y = np.abs(x) / radius, np.abs(y) / radius
    r = np.hypot(x, y)
    hexagon = np.maximum(x, 0.5 * x + 0.8660254 * y)
    return radius * (
        0.23 * ramp((1.32 - r) / 0.22)
        + 0.48 * ramp((0.86 - hexagon) / 0.19)
        + 0.19 * ramp((0.56 - r) / 0.12)
        - 0.52 * ramp((0.31 - hexagon) / 0.09)
    )


def weld(x, y):
    """Overlapping curved fillet beads down a seam."""
    face = np.maximum(0, 1 - x * x)
    return (0.21 + 0.13 * np.cos(5.8 * y - 3.0 * face)) * face


def bake(name, stamp):
    # Coordinates use a common 288-unit atlas, with V increasing downwards.
    if name == "drums":
        for u in (0, 144):
            for v in (0, 67):

                def shell(x, y):
                    hoop = np.minimum(abs(y - 23.4), abs(y - 44.0))
                    return (
                        0.27 * block(hoop, y - 34, 1.55, 24, 0.56, 0.26)
                        - 0.16 * ramp((0.51 - abs(hoop - 1.94)) / 0.37)
                        + weld((x - 71) * 2, y)
                    )

                stamp(u + 1, v + 1, u + 143, v + 65, shell)
        for u in (18.5, 55.7, 92.8, 130):

            def lid(x, y):
                r = np.hypot(x - 17, y - 17)
                return (
                    0.4 * ramp((1.12 - abs(r - 13.1)) / 0.64)
                    - 0.21 * ramp((0.8 - abs(r - 10.9)) / 0.47)
                    + bolt(x - 5.5, y - 17, 1.85)
                    + bolt(x - 28.8, y - 17, 1.32)
                )

            stamp(u - 17, 139, u + 17, 173, lid)
    elif name == "fence":
        # Anti-slip pads on the long moulded ballast feet.
        for u in (241, 261):

            def sole(x, y):
                stripe = repeat(y - 0.42 * abs(x - 9), 6.6)
                ribs = block(stripe, x - 9, 1.1, 7.1, 0.58, 0.8) * block(x - 9, y - 59, 8, 58)
                return 0.48 * ribs * (1 - block(x - 9, repeat(y - 20, 77), 3.2, 10))

            stamp(u, 13, u + 18, 133, sole)
        stamp(
            218.8,
            13,
            236.8,
            55,
            lambda x, y: 0.44 * ramp((1.5 - abs(np.hypot(x - 9, repeat(y - 11, 22)) - 6.4)) / 0.72),
        )
        for u in (30.7, 41.0, 98.1, 116.8):
            stamp(u - 2.0, 61, u + 2.0, 282, lambda x, y: bolt(x - 2, repeat(y - 15, 26.76), 1.21))
        for v in (146, 226):
            stamp(
                197,
                v,
                238,
                v + 53,
                lambda x, y: 0.73 * block(repeat(y + 0.50 * abs(x - 20.5), 7), x - 20.5, 1.66, 17.8, 0.85, 1.4),
            )
    elif name == "genset":
        # Correct the stale five-blade tangent maps under the new punched screens.
        for l, t, r, b, n in (
            (9, 168, 37, 196, 7),
            (109, 164, 141, 198, 8),
            (9, 213, 37, 240, 7),
            (51, 212, 82, 244, 8),
        ):

            def vent(x, y, n=n, r=r, l=l, t=t, b=b):
                dx = repeat(x * 8 * n / (r - l) - 4, 8)
                dy = repeat(y * 8 * n / (b - t) - 4, 8)
                return -0.64 * block(dx, dy, 3.2, 3.2, 0.95, 0.65)

            stamp(l, t, r, b, vent, True)
        for u in (48, 79, 86, 117):
            v = 163 if u in (48, 79) else 211

            def door(x, y):
                return (
                    -0.32 * block(x - 14, y - 19, 11.4, 16.3, 0.61, 1.95)
                    + 0.26 * block(x - 14, y - 19, 10.5, 15.4, 0.42, 1.44)
                    + bolt(abs(x - 14) - 11.9, abs(y - 19) - 16, 1.05)
                )

            stamp(u, v, u + 28, v + 38, door)
        # Actual door leaves overlay the low recesses in the shell.
        for left, top in ((4, 13), (156, 200)):

            def recess(x, y):
                rim = block(x - 19.5, y - 13.5, 16.8, 9.8, 0.46, 2.1)
                rim -= block(x - 19.5, y - 13.5, 15.7, 8.7, 0.56, 1.55)
                slots = block(repeat(x - 19.5, 2.5), y - 14, 0.56, 5.3, 0.36, 0.5)
                return (
                    -0.43 * rim
                    + 0.31 * slots * block(x - 19.5, y - 14, 9, 6.9)
                    + bolt(abs(x - 19.5) - 13, abs(y - 13.5) - 6.2, 0.77)
                )

            stamp(left, top, left + 39, top + 27, recess)
        # The instrument panel occupies the top third of the right door.
        stamp(
            158,
            230,
            178,
            255,
            lambda x, y: (
                -0.32 * block(x - 10, y - 12.5, 8.8, 9, 0.54, 1.6)
                + 0.28 * block(x - 10, y - 12.5, 7.95, 8.15, 0.58, 1.4)
                + 0.29
                * block(repeat(x - 10, 2.45), y - 12.5, 0.58, 5.3, 0.37, 0.51)
                * block(x - 10, y - 12.5, 6.5, 6)
                + bolt(x - 3.5, abs(y - 12.5) - 6.28, 0.73)
            ),
        )
        stamp(9, 79, 104, 116, lambda x, y: bolt(repeat(x - 4.5, 21.4), abs(y - 18.5) - 15, 1.35))
    elif name == "lamp":
        for u in (72.5, 133.5):

            def glass(x, y):
                r = np.hypot(repeat(x - 2, 4), repeat(y - 2.35, 4.7))
                return 0.72 * ramp((2 - r) / 1.55) - 0.32 * ramp((0.48 - abs(r - 1.74)) / 0.21)

            stamp(u, 33, u + 20, 51.8, glass, True)
        stamp(
            153,
            72,
            220,
            118,
            lambda x, y: (
                bolt(abs(x - 33.5) - 14, abs(y - 23) - 14, 1.95)
                + 0.29 * block(x - 33.5, y - 23, 16.7, 16.7, 0.68, 1.6)
            ),
        )
        for l, t, r, b in ((10, 148, 38, 173), (89, 148, 112, 173), (57, 194, 80, 219)):
            stamp(
                l,
                t,
                r,
                b,
                lambda x, y, r=r, l=l: (
                    0.39 * block(repeat(y - 3, 3.05), x - (r - l) / 2, 0.98, (r - l) / 2, 0.47, 0.6)
                ),
            )
    elif name == "mixer":
        stamp(
            2,
            126,
            194,
            148,
            lambda x, y: (
                weld((y - 3) * 1.2, x) + weld((y - 19) * 1.2, x) + bolt(repeat(x - 8, 16), y - 6, 1.05)
            ),
        )
        stamp(2, 209, 214, 239, lambda x, y: weld(y - 27, x) + 0.2 * block(y - 24, x, 1.24, 220))
        stamp(3, 3, 55, 55, lambda x, y: 0.42 * ramp((1 - abs(np.hypot(x - 26, y - 26) - 23)) / 0.62))
        stamp(
            218, 26, 237, 47, lambda x, y: 0.46 * block(repeat(y - 2.4, 3.18), x - 9.5, 0.86, 7.15, 0.5, 0.75)
        )
        stamp(
            2,
            87,
            112,
            107,
            lambda x, y: 0.41 * block(repeat(x + 0.45 * abs(y - 10), 4), y - 10, 1.23, 9, 0.47, 0.81),
        )
    elif name == "scaffold":
        stamp(3, 73, 284, 84, lambda x, y: bolt(repeat(x - 6.6, 69.2), abs(y - 5.5) - 2.5, 0.82))
        for v in (176, 193, 213, 231):
            stamp(2, v, 235, v + 12, lambda x, y: bolt(abs(x - 116.5) - 108, abs(y - 6) - 3, 1.1))
        for v in (27, 92, 111, 153):
            stamp(
                2,
                v,
                242,
                v + 12,
                lambda x, y: (
                    0.31 * block(abs(x - 120) - 111, y, 1.28, 20, 0.48) + weld((abs(x - 120) - 108.5) * 1.7, y)
                ),
            )
        stamp(
            2,
            269,
            228,
            285,
            lambda x, y: 0.28 * block(repeat(x - 7, 48), y, 1.52, 20) + bolt(repeat(x - 7, 48), y - 8, 1.3),
        )
    elif name == "silo":
        for u, v, flip in ((46, 57, 0), (143, 23, 0), (155, 79, 1), (213, 97, 1), (168, 193, 1), (226, 193, 1)):

            def shell(x, y, flip=flip):
                if flip:
                    x, y = y, x
                side = repeat(x - 11.8, 23.52)
                return (
                    0.23 * block(side, y, 0.64, 56, 0.35, 0.2)
                    + bolt(side - 1.48, repeat(y - 4, 10.48), 0.65)
                    + weld((y - 3) * 1.56, x)
                    + weld((y - 48) * 1.56, x)
                )

            stamp(u, v, u + (51 if flip else 94), v + (94 if flip else 51), shell)
    elif name == "skip":
        for u in (3, 77):
            stamp(
                u,
                20,
                u + 70,
                65,
                lambda x, y: (
                    -0.67 * block(x - 35, y - 22, 30, 17, 1.45, 4.6)
                    + 0.56 * block(x - 35, y - 22, 27, 14, 1.3, 3.75)
                ),
            )
        for u, v in ((17, 120.5), (140.5, 120.5), (167.9, 146.5), (167.9, 271.2)):
            stamp(
                u - 8,
                v - 8,
                u + 8,
                v + 8,
                lambda x, y: 0.49 * ramp((1.65 - abs(np.hypot(x - 8, y - 8) - 6.12)) / 0.84),
            )
        stamp(32, 104, 126, 145, lambda x, y: weld((abs(x - 47) - 4.35) * 1.45, y))
    elif name == "tplate":
        # A second staggered line of lozenges between the sparse cast ribs.
        def tread(x, y):
            j = np.rint((y - 15.2) / 28.1)
            k = np.rint((x - 16.8) / 29.12)
            a = x - 16.8 - 29.12 * k
            b = (y - 15.2 - 28.1 * j) * (1 - 2 * ((j + k) % 2))
            return 0.82 * block(a * 0.856 - b * 0.516, a * 0.516 + b * 0.856, 6.35, 1.28, 0.89, 1.24)

        stamp(17, 17, 195, 103, tread)
        for x in (9, 205):
            for y in (8, 112):
                stamp(x - 6, y - 6, x + 6, y + 6, lambda a, b: bolt(a - 6, b - 6, 3.8))
    elif name == "vault":
        for u in (6, 114):

            def door(x, y):
                return (
                    -0.71 * block(x - 49, y - 27, 42.5, 13.3, 1.1, 3.75)
                    + 0.54 * block(x - 49, y - 27, 40.5, 11.3, 0.78, 2.7)
                    + bolt(abs(x - 49) - 45.9, abs(y - 24) - 19.5, 1.32)
                    + 0.39
                    * block(x - 49, repeat(y - 27, 6.1), 32, 1.05, 0.48, 0.95)
                    * block(x - 49, y - 27, 34, 9)
                )

            stamp(u, 129, u + 98, 176, door)
        stamp(
            158,
            214,
            270,
            278,
            lambda x, y: (
                0.22 * block(repeat(x - 17, 38), y - 19, 13.9, 15.9, 1.2, 3)
                + bolt(repeat(x - 17, 38), y - 52, 1.42)
            ),
        )
        for u in (2, 207):
            stamp(
                u,
                26,
                u + 62,
                80,
                lambda x, y: (
                    0.35 * block(x - 19, y - 27, 7.1, 15.4, 0.72, 2.8)
                    - 0.62 * block(x - 19, y - 27, 5, 13.75, 0.72, 1.68)
                    + bolt(x - 19, abs(y - 27) - 17, 1.18)
                ),
            )


# Chamfer radius in half-texels. Avoid wide edge bakes on shared wrapping
# charts where a shell edge would turn into a stripe on another surface.
FILLETS = {
    "box_blue": 2.55,
    "box_red": 2.55,
    "box_green": 2.55,
    "blocks": 2.4,
    "core": 2.8,
    "precast": 2.3,
    "cabins": 2.2,
    "hoarding": 2,
    "formwork": 2,
    "framebay": 2,
    "frame": 2,
    "pedbar": 2,
    "pilewall": 2.25,
    "lights": 2,
    "timber": 1.85,
    "spool": 2,
    "wrap": 1.85,
    "tower": 2,
    "tower2": 2,
    "ibc": 1.85,
}
EXTRA = list(FILLETS) + ["cone", "pallet", "pipes", "rebar", "scafstack"]


def construction(name, stamp):
    def plate(x, y, w, h):
        return (
            0.3 * block(x, y, w, h, 0.52, 1.6)
            - 0.25 * block(x, y, w - 1, h - 1, 0.48, 1.2)
            + bolt(abs(x) - w + 2.4, abs(y) - h + 2.4, 0.84)
        )

    if name.startswith("box_"):
        # Side and roof trapezoidal corrugations. Keep lock bars and the
        # locations of the existing cargo numbers clear of new impressions.
        def ribs(x, y):
            crest = repeat(x - 5.4, 17.54)
            seam = block(crest, y, 3.1, 103, 1.54, 1.68)
            return (
                0.61 * seam
                - 0.16 * block(crest, y, 1.33, 103, 0.53, 0.71)
                + 0.76 * bolt(crest, abs(y - 46.5) - 42, 1.12)
            )

        stamp(8, 8, 248, 101, ribs)
        stamp(9, 114, 247, 174, lambda x, y: 0.32 * block(repeat(x - 4.5, 17.51), y, 2.9, 68, 1.75))
        stamp(8, 186, 94, 280, lambda x, y: 0.36 * block(repeat(x - 6, 17.61), y, 2.55, 99, 1.16))
        for u in (113, 160):
            for v in (191, 217, 247):
                stamp(
                    u,
                    v,
                    u + 38,
                    v + 23,
                    lambda x, y: (
                        -0.31 * block(x - 19, y - 11, 16, 9, 0.85, 1.55)
                        + 0.26 * block(x - 19, y - 11, 14.5, 7.5, 0.77, 1.14)
                    ),
                )
    elif name == "blocks":
        for u in (54, 104, 157, 199):
            for v in (55, 92, 130):
                stamp(u - 17, v, u + 17, v + 25, lambda x, y: 0.14 * block(x - 17, y - 13, 15, 10, 0.84, 2.4))
    elif name == "cabins":
        for u, v, w, h in ((3, 136, 203, 69), (5, 92, 124, 23), (152, 92, 127, 23)):
            stamp(
                u,
                v,
                u + w,
                v + h,
                lambda x, y, h=h: (
                    0.16 * block(repeat(x - 7, 8.78), y, 0.75, 88, 0.56)
                    + bolt(repeat(x - 7, 26.34), abs(y - h / 2) - h / 2 + 3, 0.66)
                ),
            )
        stamp(66, 35, 98, 111, lambda x, y: plate(x - 16, y - 52, 13, 18))
    elif name == "cone":
        stamp(2, 62, 94, 83, lambda x, y: 0.44 * block(repeat(x - 0.56 * y, 5), y - 10, 1.56, 8, 0.83))
        stamp(201, 3, 275, 93, lambda x, y: 0.54 * block(np.hypot(x - 36, y - 46) - 32, x, 1.84, 80, 1.25))
    elif name == "core":
        # Recesses left by the plywood form ties, with a chamfered lip.
        for u in (8, 44, 80, 116, 171, 207, 243, 279):
            for v in (26, 87, 145, 205):
                stamp(
                    u - 4,
                    v - 4,
                    u + 4,
                    v + 4,
                    lambda x, y: -0.43 * ramp((2.17 - np.hypot(x - 4, y - 4)) / 0.97),
                )
        for u in (35, 71, 107, 149, 190, 226, 262):
            stamp(u - 1, 3, u + 1, 227, lambda x, y: -0.16 * block(x - 1, y, 0.65, 230, 0.38, 0.28))
    elif name == "formwork":
        for v in (214, 248):
            for u in (0, 48, 96, 144, 192, 240):
                stamp(u + 2, v, u + 45, v + 34, lambda x, y: plate(x - 21.5, y - 17, 18, 14))
    elif name in ("frame", "framebay", "pilewall"):
        bands = {
            "frame": [(97, 62, 224, 111), (96, 128, 275, 166), (1, 188, 285, 218)],
            "framebay": [(3, 119, 139, 166), (146, 119, 284, 154), (1, 203, 138, 224)],
            "pilewall": [(5, 25, 127, 172), (135, 25, 256, 172)],
        }
        for u, v, r, b in bands[name]:
            stamp(
                u,
                v,
                r,
                b,
                lambda x, y, w=r - u, h=b - v: (
                    0.68 * bolt(abs(x - w / 2) - w / 2 + 4.2, repeat(y - 4, 8.1), 1.05)
                    + weld((abs(x - w / 2) - w / 2 + 8) * 1.85, y)
                ),
            )
    elif name == "hoarding":
        for v in (10, 151):
            stamp(
                4,
                v,
                227,
                v + 120,
                lambda x, y: (
                    bolt(abs(repeat(x - 54, 56)) - 4, abs(y - 59) - 46, 1.25)
                    - 0.14 * block(repeat(x - 54, 56), y, 0.58, 121, 0.33, 0.18)
                ),
            )
    elif name == "ibc":
        # Reinforced moulded shoulders behind the cage.
        for u in (0, 143):
            stamp(
                u + 1,
                14,
                u + 141,
                118,
                lambda x, y: (
                    0.39 * block(abs(x - 70) - 44, y, 1.75, 105, 0.86)
                    + 0.29 * block(abs(x - 70) - 18, y, 1.3, 105, 0.82)
                    + 0.24 * block(abs(y - 52) - 39, x, 1, 142, 0.8)
                ),
            )
        stamp(207, 225, 239, 255, lambda x, y: 0.55 * block(np.hypot(x - 16, y - 15) - 10, x, 1.2, 32, 0.56))
    elif name == "lights":
        stamp(4, 111, 86, 156, lambda x, y: plate(x - 41, y - 23, 29, 19))
        stamp(
            176,
            139,
            247,
            179,
            lambda x, y: (
                plate(x - 35.5, y - 20, 30, 16)
                + 0.45 * block(repeat(y - 20, 4), x - 35, 1.37, 18, 0.71) * block(y - 20, x, 10, 75)
            ),
        )
        for v in (113, 141, 168):
            stamp(
                141,
                v - 12,
                166,
                v + 12,
                lambda x, y: 0.29 * block(np.hypot(x - 12.5, y - 12) - 9, x, 1.25, 27, 0.65),
            )
    elif name == "pallet":
        stamp(
            149,
            5,
            282,
            139,
            lambda x, y: (
                0.2 * block(abs(x - 66.5) - 54, y, 0.94, 138, 0.64)
                - 0.24 * block(repeat(y - 18, 34), x, 0.65, 138, 0.44, 0.28)
            ),
        )
        stamp(3, 5, 136, 137, lambda x, y: bolt(abs(x - 66) - 58, abs(y - 66) - 58, 1.25))
    elif name == "pedbar":
        for u in (2, 50):
            stamp(
                u,
                45,
                u + 45,
                280,
                lambda x, y: (
                    bolt(abs(x - 22) - 17.6, abs(y - 115) - 101, 1.76)
                    + 0.27 * block(abs(x - 22) - 20, y, 1.04, 245, 0.6)
                ),
            )
    elif name == "pipes":
        for u in (2, 62):
            stamp(
                u,
                9,
                u + 56,
                91,
                lambda x, y: (
                    0.31 * block(abs(x - 28) - 24, y, 1.65, 85, 0.72)
                    - 0.1 * block(abs(x - 28) - 21.5, y, 0.8, 85, 0.56)
                ),
            )
        # Collar on the exposed socket ends. Their atlas runs across U.
        for u in (2, 32, 62, 92, 122, 152):
            stamp(u, 91, u + 27, 126, lambda x, y: 0.21 * block(abs(x - 13.5) - 10, y, 0.84, 38, 0.51))
    elif name == "precast":
        for u in (43, 96):
            stamp(
                u,
                11,
                u + 44,
                233,
                lambda x, y: (
                    -0.21 * block(x - 22, abs(y - 109) - 79, 3.2, 5, 1.13, 2.63)
                    + 0.18 * block(abs(x - 22) - 19.6, y, 1.65, 230, 0.95)
                ),
            )
    elif name == "rebar":
        stamp(
            2,
            1,
            286,
            116,
            lambda x, y: 0.22 * block(repeat(x + 0.78 * abs(repeat(y, 12.38)), 6.36), y, 1.1, 120, 0.62, 0.66),
        )
    elif name == "scafstack":
        for v in (1, 59):
            stamp(
                2,
                v,
                285,
                v + 54,
                lambda x, y: (
                    0.31 * block(abs(x - 141) - 135, y, 1.67, 60, 0.86) + weld((abs(x - 141) - 132) * 1.48, y)
                ),
            )
    elif name == "spool":
        for u, v in ((175, 145), (210, 138), (235, 164), (225, 200), (190, 208), (164, 181)):
            stamp(u - 6, v - 6, u + 6, v + 6, lambda x, y: bolt(x - 6, y - 6, 3.86))
        stamp(2, 78, 92, 121, lambda x, y: 0.17 * block(repeat(x + y, 4.66), y, 1.48, 50, 0.76))
    elif name == "timber":
        for u in (44, 135):
            stamp(
                u,
                136,
                u + 8,
                280,
                lambda x, y: (
                    0.27 * block(abs(x - 4) - 1.73, y, 0.59, 148, 0.45, 0.38)
                    + 0.34 * block(x - 4, repeat(y - 8, 35), 3.52, 3.52, 0.56, 0.65)
                ),
            )
    elif name in ("tower", "tower2"):
        # Saw-cut contraction joints on the exposed slab charts.
        # The two towers use different concrete chart origins and scales.
        x0, x1 = (2, 222) if name == "tower" else (2, 271)
        for u in range(x0, x1, 66):
            stamp(
                u,
                153,
                min(x1, u + 66),
                205,
                lambda x, y: (
                    -0.16 * block(repeat(x - 16.5, 33), y, 0.39, 56, 0.29, 0.14)
                    - 0.14 * block(repeat(y - 12.5, 26), x, 0.41, 69, 0.31, 0.16)
                ),
            )
        x, y, w, h = (121, 250, 109, 30) if name == "tower" else (2, 234, 135, 38)
        stamp(
            x,
            y,
            x + w,
            y + h,
            lambda x, y: (
                -0.18 * block(repeat(y - 3, 6.1), x, 0.53, 148, 0.41, 0.23)
                - 0.14 * block(repeat(x - 8 * np.floor((y + 3.1) / 6.1), 16), y, 0.56, 40, 0.41, 0.26)
            ),
        )
        u, v, r, b = (4, 48, 53, 137) if name == "tower" else (5, 126, 226, 150)
        stamp(u, v, r, b, lambda x, y: bolt(repeat(x - 6, 17), abs(y - (b - v) / 2) - (b - v) / 2 + 3, 0.84))
    elif name == "wrap":
        stamp(3, 180, 227, 193, lambda x, y: 0.21 * block(abs(y - 6) - 4.1, x, 0.76, 228, 0.56))
        stamp(215, 24, 279, 54, lambda x, y: bolt(abs(x - 32) - 25, abs(y - 15) - 9, 1.3))
    else:
        raise ValueError(name)


def bevel(doc, data, maps, radius):
    """Recover convex dihedral edges across split normals and UV seams.
    Project both chart edges and round the virtual fillet at twice the
    native resolution. No silhouette, collision or source normal changes.
    """
    from PIL import ImageDraw, ImageFilter

    def stream(key):
        a = doc["accessors"][key]
        view = doc["bufferViews"][a["bufferView"]]
        dtype = {5126: "<f4", 5123: "<u2"}[a["componentType"]]
        dim = {"VEC3": 3, "VEC2": 2, "SCALAR": 1}[a["type"]]
        stride = view.get("byteStride", np.dtype(dtype).itemsize * dim)
        return np.ndarray(
            (a["count"], dim),
            dtype=dtype,
            buffer=data,
            offset=view.get("byteOffset", 0) + a.get("byteOffset", 0),
            strides=(stride, np.dtype(dtype).itemsize),
        )

    size = maps[0].width
    bitmap = Image.new("L", (2 * size, 2 * size))
    draw = ImageDraw.Draw(bitmap)
    count = 0
    for part in doc["meshes"][0]["primitives"]:
        coord = stream(part["attributes"]["POSITION"])
        uv = stream(part["attributes"]["TEXCOORD_0"])
        tri = stream(part["indices"]).reshape(-1, 3)
        pos = coord[tri]
        normals = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
        _, ids = np.unique(np.round(coord, 5), axis=0, return_inverse=True)
        edges = np.stack((tri, np.roll(tri, -1, axis=1)), axis=2).reshape(-1, 2)
        match = np.sort(ids[edges], axis=1)
        keys = match[:, 0] * len(coord) + match[:, 1]
        order = np.argsort(keys, kind="stable")
        pairs = np.flatnonzero(np.diff(keys[order]) == 0)
        a, b = order[pairs], order[pairs + 1]
        normal = normals[a // 3]
        cosine = (normal * normals[b // 3]).sum(1)
        delta = pos[b // 3, (b + 2) % 3] - coord[edges[a, 0]]
        convex = (normal * delta).sum(1) < -1e-5
        valid = convex & (cosine > -0.57) & (cosine < 0.55)
        lines = uv[edges[np.r_[a[valid], b[valid]]]] * (size * 2)
        lines = lines[np.linalg.norm(lines[:, 0] - lines[:, 1], axis=1) > 18]
        for line in np.rint(lines).astype(int).reshape(-1, 4).tolist():
            draw.line(line, fill=255, width=2)
        count += len(lines)
    if not count:
        return
    blur = bitmap.filter(ImageFilter.GaussianBlur(radius))
    height = np.asarray(blur, dtype="f") * (-0.0044 * radius)
    # A rounded rebate tapers to the original flat at the fillet radius.
    y, x = np.gradient(height)
    for idx, d in enumerate((-x, -y)):
        component = maps[1].getchannel(idx)
        add = d.reshape(size, 2, size, 2).mean(axis=(1, 3)) * 92
        corrected = np.rint(np.clip(np.asarray(component) + add, 0, 255)).astype("u1")
        channels = list(maps[1].split())
        channels[idx] = Image.fromarray(corrected)
        maps[1].paste(Image.merge("RGB", channels))
    print("bevel edges", count, end=" ")


def emboss(name, maps):
    """Tessellate each chart patch as a displaced grid. Each cell has two
    triangles sharing a diagonal. Integrate the area-weighted normals of both
    triangles, then box-filter to the original texture footprint. Only new
    relief contributes extra edge occlusion, preserving the asset's own AO.
    """
    size = maps[0].width
    assert all(m.size == (size, size) and m.mode == "RGB" for m in maps)
    scale = size / 288
    ss = 3
    count = 0

    def stamp(left, top, right, bottom, surface, replace=False):
        nonlocal count
        box = tuple(round(q * scale) for q in (left, top, right, bottom))
        assert 0 <= box[0] < box[2] <= size and 0 <= box[1] < box[3] <= size, (name, box)
        w, h = box[2] - box[0], box[3] - box[1]
        density = ss * scale
        x = np.arange(w * ss + 1, dtype="f") / density
        y = np.arange(h * ss + 1, dtype="f")[:, None] / density
        z = surface(x, y).astype("f")
        edge = np.minimum(np.minimum(x, x[-1] - x), np.minimum(y, y[-1] - y))
        assert z.shape == edge.shape and np.isfinite(z).all(), (name, box, z.shape)
        z *= ramp(edge / 0.77)
        count += 2 * ss * ss * w * h
        # Both face cross products in the UV plane share unit Z.
        ax = (z[:, 1:] - z[:, :-1]) * density
        ay = (z[1:] - z[:-1]) * density
        slope = np.stack([ax[:-1] + ax[1:], ay[:, :-1] + ay[:, 1:]], axis=-1) * -0.5
        slope = np.clip(slope, -1.45, 1.45)
        down = slope.reshape(h, ss, w, ss, 2).mean(axis=(1, 3))
        depth = z[:-1, :-1].reshape(h, ss, w, ss).mean(axis=(1, 3))
        shadow = np.zeros_like(depth)
        for span in (0.52, 1.38, 2.55):
            shift = max(1, round(scale * span))
            for axis in (0, 1):
                for sign in (-1, 1):
                    gap = np.roll(depth, shift * sign, axis) - depth
                    shadow += np.clip(gap / span, 0, 1)
        # Curvature picks out rubbed edges on raised hardware.
        convex = depth - sum(np.roll(depth, sign, axis) for axis in (0, 1) for sign in (-2, 2)) * 0.25
        wear = np.clip(convex * 1.14, -0.23, 0.27)
        shade = np.clip(1 - shadow * 0.155 + wear + np.minimum(depth, 0) * 0.21, 0.38, 1.28)
        rgb, n = [np.asarray(m.crop(box), dtype="f") for m in maps]
        rgb = rgb * shade[:, :, None] + np.maximum(wear, 0)[:, :, None] * 93
        n = n / 127.5 - 1
        if replace:
            n[:, :, :2] *= 1 - ramp(edge[:-1, :-1].reshape(h, ss, w, ss).mean((1, 3)) / 1.2)[:, :, None]
        n[:, :, :2] += down * 0.87
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 0.001)
        for dest, data in zip(maps, (rgb, (n + 1) * 127.5)):
            dest.paste(Image.fromarray(np.rint(np.clip(data, 0, 255)).astype("u1")), box)

    if name in EXTRA:
        construction(name, stamp)
    else:
        bake(name, stamp)
    assert count > 0, name
    return count


def restore_vent_uv(src, output, original):
    """Recover the individual vent blade islands from the pre-projection mesh.
    Only UV bytes change. The earlier planar projection cut across the blades.
    """

    def view(blob, semantic):
        size = struct.unpack_from("<I", blob, 12)[0]
        doc = json.loads(blob[20 : 20 + size])
        tri = doc["meshes"][0]["primitives"][0]
        idx = tri["attributes"][semantic] if semantic else tri["indices"]
        a = doc["accessors"][idx]
        v = doc["bufferViews"][a["bufferView"]]
        assert not v.get("byteStride") and not a.get("byteOffset")
        start = size + 28 + v["byteOffset"]
        return memoryview(blob)[start : start + v["byteLength"]]

    old = original.read_bytes()
    new = bytearray(src.read_bytes())
    for semantic in ("POSITION", "NORMAL", None):
        assert view(old, semantic) == view(new, semantic)
    view(new, "TEXCOORD_0")[:] = view(old, "TEXCOORD_0")
    output.write_bytes(new)


def process(src, dest):
    raw = src.read_bytes()
    length = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + length])
    bin_data = raw[28 + length :]
    views = doc["bufferViews"]
    images = [view["bufferView"] for view in doc["images"]]
    assert len(images) == 2 and images == [len(views) - 2, len(views) - 1]
    material = doc["materials"][0]
    assert material["normalTexture"]["index"] == 1
    maps = []
    for index in images:
        v = views[index]
        start = v["byteOffset"]
        im = Image.open(io.BytesIO(bin_data[start : start + v["byteLength"]]))
        assert im.format == "JPEG"
        maps.append(im)
    name = src.name.split(".")[0]
    if name in FILLETS:
        bevel(doc, bin_data, maps, FILLETS[name])
    tris = emboss(name, maps)
    data = bytearray(bin_data[: views[images[0]]["byteOffset"]])
    for im, index in zip(maps, images):
        encoded = io.BytesIO()
        im.save(
            encoded,
            "JPEG",
            qtables=im.quantization,
            subsampling=JpegImagePlugin.get_sampling(im),
            optimize=True,
        )
        image = encoded.getvalue()
        views[index].update(byteOffset=len(data), byteLength=len(image))
        data.extend(image)
        data.extend(bytes(-len(data) % 4))
    doc["buffers"][0]["byteLength"] = len(data)
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    out = (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(data), len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
    # Texture changes must never shift an accessor or its source geometry.
    assert data[: views[images[0]]["byteOffset"]] == bin_data[: views[images[0]]["byteOffset"]]
    assert len(out) == struct.unpack_from("<I", out, 8)[0]
    for image_index in images:
        v = views[image_index]
        at = v["byteOffset"]
        with Image.open(io.BytesIO(data[at : at + v["byteLength"]])) as check:
            assert check.size == maps[0].size
            check.verify()
    dest.write_bytes(out)
    print(name, tris, len(out) - len(raw), flush=True)


if __name__ == "__main__":
    inp, out, original = map(Path, sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    assert inp.resolve() != out.resolve()
    for item in sys.argv[4:] or NAMES + EXTRA:
        file = item + ".hd.glb"
        process(inp / file, out / file)
        if item == "genset":
            restore_vent_uv(out / file, out / file, original / file)
            for lod in sorted(inp.glob("genset.hd.lod*.glb")):
                restore_vent_uv(lod, out / lod.name, original / lod.name)
