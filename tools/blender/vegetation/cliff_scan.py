"""Paint the grey cliff sheet of the jet island.

    python3 tools/blender/vegetation/cliff_scan.py src/client/assets/textures/cliff.r8

Everything is procedural. The sheet wraps on both axes, rows run up the wall.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from forest_crag import gradient, joints, noise
from forest_rock import smooth, soft

OUT = 512


def paint():
    warp = [
        7 * noise(k, 45) + 2.35 * noise(k + 1, 12) + 0.73 * noise(k + 2, 3.6) + 0.39 * noise(k + 3, 1)
        for k in (211, 221)
    ]
    mass, shade, seam = joints(173, 60, 190, 62, warp)
    chip, tint, fault = joints(174, 420, 66, 20, warp)
    split = smooth(-0.9, 0.9, noise(230, 39) + 0.35 * noise(231, 8))
    height = 46 * mass + 17 * split * chip + noise(240, 6) * 0.9 + 0.4 * noise(241, 2)
    du, dv = gradient(height, 1.06)
    du = 0.9 * np.tanh(du / 0.9)
    dv = 0.9 * np.tanh(dv / 0.9)
    light = (0.58 + 0.86 * du - 0.42 * dv) / np.sqrt(1 + du * du + dv * dv)
    ledge = smooth(0.1, 0.8, du) * smooth(-1.2, 0, dv)
    joint = (1 - smooth(0.0, 0.074, seam)) * smooth(-0.6, 0.7, noise(293, 18))
    deep = np.maximum(joint, split * (1 - smooth(0.005, 0.09, fault)) * 0.7)
    sky = 0.36 + 0.64 * smooth(-12, 3, height - soft(height, 14))
    shadow = np.zeros_like(height)

    for step in (2, 4, 7, 11, 16, 24):
        upper = np.roll(height, (round(-0.4 * step), step), axis=(0, 1))
        shadow = np.maximum(shadow, (upper - height) / step)

    hidden = smooth(0.36, 1.45, soft(shadow, 1.5))
    level = (0.5 + 0.7 * light + ledge * 0.3) * (1 - 0.6 * deep) * sky ** 0.4 * (1 - 0.55 * hidden)
    level *= np.clip(1 + 0.16 * shade + 0.09 * tint + 0.10 * noise(243, 18), 0.5, 1.6)
    level *= np.clip(1 + 0.06 * noise(250, 1.1) + 0.05 * noise(251, 2.6), 0.6, 1.4)
    level = np.maximum(level / level.mean(), 0.12) ** 0.72
    level /= np.maximum(soft(level, 30), 0.2) ** 0.6
    near = soft(level, 9) / level.mean()
    level *= (np.maximum(near, 0.8) / near) ** 0.9
    level *= 0.49 / level.mean()

    return np.rot90(np.clip(level, 0, 1), 1)[:, ::-1][::-1]


def main(out):
    sheet = Image.fromarray(np.uint8(paint() * 255 + 0.5)).resize((OUT, OUT), Image.BOX)
    Path(out).write_bytes(sheet.tobytes())

    return sheet


if __name__ == "__main__":
    main(sys.argv[1])
