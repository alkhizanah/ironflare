import sys

import numpy as np
from PIL import Image


def seamless(a):
    h, w = a.shape[:2]
    rolled = np.roll(np.roll(a, h // 2, 0), w // 2, 1)
    y = np.abs(np.linspace(-1, 1, h))[:, None]
    x = np.abs(np.linspace(-1, 1, w))[None, :]
    edge = np.clip(np.maximum(x, y) * 1.6 - 0.6, 0, 1)[..., None]

    return (a * (1 - edge) + rolled * edge).astype(np.uint8)


ortho = np.load(sys.argv[1], mmap_mode="r")
x0, z0, size, px = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
c = int((x0 + 232) / 0.05)
r = int((z0 + 172) / 0.05)
w = int(size / 0.05)
img = Image.fromarray(np.array(ortho[r:r + w, c:c + w, :3])).resize((px, px), Image.LANCZOS)
Image.fromarray(seamless(np.asarray(img).astype(np.float32))).save(sys.argv[6])
