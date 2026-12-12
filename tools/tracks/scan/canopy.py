import sys

import numpy as np
from PIL import Image

sys.path.insert(0, __import__("os").path.dirname(__file__))
import grid

size = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
metres = float(sys.argv[3]) if len(sys.argv) > 3 else 40.0
rng = np.random.default_rng(11)
px = size / metres
height = np.full((size, size), -1.0, np.float32)
rgb = np.zeros((size, size, 3), np.float32)
leaf = grid.gauss(rng.random((size, size)).astype(np.float32), 1.2)
leaf = (leaf - leaf.mean()) / (leaf.std() + 1e-6)
species = [((44, 56, 40), 0.5), ((62, 70, 48), 0.25), ((98, 90, 74), 0.25)]
light = np.array([-0.45, 0.8, -0.4])
light /= np.linalg.norm(light)
count = int(metres * metres / 7.5)

for _ in range(count):
    cx = rng.random() * size
    cy = rng.random() * size
    kind = rng.choice(3, p=[s[1] for s in species])
    r = (rng.uniform(1.4, 2.6) if kind < 2 else rng.uniform(2.0, 3.4)) * px
    top = rng.uniform(14, 24)
    base = np.array(species[kind][0], np.float32) * rng.uniform(0.85, 1.15)
    rr = int(r) + 2

    for ox in (-size, 0, size):
        for oy in (-size, 0, size):
            x0 = int(cx + ox) - rr
            y0 = int(cy + oy) - rr
            x1 = x0 + 2 * rr
            y1 = y0 + 2 * rr

            if x1 < 0 or y1 < 0 or x0 >= size or y0 >= size:
                continue

            xs = np.arange(max(0, x0), min(size, x1))
            ys = np.arange(max(0, y0), min(size, y1))

            if len(xs) == 0 or len(ys) == 0:
                continue

            X, Y = np.meshgrid(xs, ys)
            dx = (X - cx - ox) / r
            dy = (Y - cy - oy) / r
            d2 = (dx * dx + dy * dy) * (1 + 0.5 * leaf[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1])
            ins = d2 < 1
            dome = np.sqrt(np.clip(1 - d2, 0, 1))
            pointed = dome if kind == 2 else dome ** 0.6
            h = top - 6 + 6 * pointed
            sub = height[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
            win = ins & (h > sub)

            if not win.any():
                continue

            nz = np.maximum(pointed, 0.15)
            nrm = np.stack([dx, nz * 1.3, dy], -1)
            nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
            lit = np.clip(nrm @ light, 0, 1)
            shade = 0.6 + 0.5 * lit
            col = base[None, None] * shade[..., None] * (1 + 0.12 * leaf[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1, None])
            sub[win] = h[win]
            rgb[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1][win] = col[win]

gap = height < 0
ground = np.array([44, 46, 30], np.float32) * (1 + 0.15 * leaf[..., None])
rgb[gap] = ground[gap] * 0.6
occl = grid.gauss((height < 0).astype(np.float32), 3)
rgb *= (1 - 0.35 * occl)[..., None]
Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(sys.argv[1])
