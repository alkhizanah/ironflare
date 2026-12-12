import os
import sys

import numpy as np
from PIL import Image

import icons
import sdf
from sdf import coverage

STROKE = 2.0
HALO_WIDTH = 0.65
HALO_ALPHA = 0.45
WHITE = 245
SHADE = 12
PRESSED = 22
ACROSS = 8


def strokes(name):
    r = getattr(icons, "L_" + name)()
    # Drawing these glyphs larger should not make their strokes wider.
    h = STROKE / 2 * {"rocket_up": 0.56, "skid": 0.65}.get(name, 1)
    ink = np.full((sdf.N, sdf.N), 1e3)

    for key, d in r.items():
        if key in ("m", "s"):
            ink = np.minimum(ink, d - h)
        elif key in ("f", "o", "fs", "os"):
            ink = np.minimum(ink, np.abs(d) - h)
        else:
            ink = np.minimum(ink, d)

    return ink


def cell(name, pressed):
    ink = strokes("rocket_up")[::-1, ::-1] if name == "rocket_down" else strokes(name)
    body = coverage(ink)

    if pressed:
        return np.full_like(body, PRESSED), body

    halo = HALO_ALPHA * coverage(ink - HALO_WIDTH)
    alpha = body + halo * (1 - body)
    gray = np.where(alpha > 0, (WHITE * body + SHADE * halo * (1 - body)) / np.maximum(alpha, 1e-6), 0)
    return gray, alpha


def main(target):
    rows = (len(icons.NAMES) + ACROSS - 1) // ACROSS
    sheet = np.zeros((sdf.N * rows * 2, sdf.N * ACROSS, 2))

    for i, name in enumerate(icons.NAMES):
        for pressed in (False, True):
            gray, alpha = cell(name, pressed)
            y = (i // ACROSS + (rows if pressed else 0)) * sdf.N
            x = (i % ACROSS) * sdf.N
            sheet[y:y + sdf.N, x:x + sdf.N, 0] = gray
            sheet[y:y + sdf.N, x:x + sdf.N, 1] = alpha * 255

    Image.fromarray(np.round(sheet).astype(np.uint8), "LA").save(target, optimize=True)
    print(target, os.path.getsize(target))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "..", "src", "client", "assets", "touch", "icons.png"))
