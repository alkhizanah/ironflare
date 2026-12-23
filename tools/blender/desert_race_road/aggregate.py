"""Paint frontier_chipseal.r8, the 2 m tile of asphalt stones on the circuit.

    python3 aggregate.py <output.r8>

Small stones carry the near road. Weaker clusters survive in the first mips so
the surface still reads as asphalt at mid distance without shimmering.
"""
import sys

import numpy as np

from sandstone import spectrum

SHAPE = (256, 256)


def aggregate(seed=17):
    rng = np.random.default_rng(seed)
    stones = np.full(SHAPE, 9.0)
    tone = np.zeros(SHAPE)
    y, x = np.indices(SHAPE)

    for _ in range(17000):
        cy, cx = rng.uniform(0, 256, 2)
        radius = rng.uniform(0.55, 1.25)
        shade = rng.normal(0, 1)
        rows = np.arange(int(cy) - 2, int(cy) + 4) % 256
        columns = np.arange(int(cx) - 2, int(cx) + 4) % 256
        dy = (y[np.ix_(rows, columns)] - cy + 128) % 256 - 128
        dx = (x[np.ix_(rows, columns)] - cx + 128) % 256 - 128
        d = np.hypot(dx, dy) / radius
        patch = np.ix_(rows, columns)
        near = d < stones[patch]
        stones[patch] = np.where(near, d, stones[patch])
        tone[patch] = np.where(near, shade, tone[patch])

    face = np.clip(1.15 - stones, -0.55, 0.6)
    level = face * 27 + tone * np.clip(1.2 - stones, 0, 1) * 13
    level += spectrum(seed + 1, 16, 70, 1, 0.6, SHAPE) * 2.6 + spectrum(seed + 2, 5, 20, 1, 0.6, SHAPE) * 1.7
    level -= level.mean()

    return np.uint8(np.clip(127 + level * 15.5 / level.std(), 0, 255))


if __name__ == "__main__":
    sheet = aggregate()
    sheet.tofile(sys.argv[1])
    print(sys.argv[1], sheet.mean().round(2), sheet.std().round(2))
