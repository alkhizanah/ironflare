import sys

import numpy as np
from PIL import Image

from terracotta import LUMA, blur

MEAN = np.array([.29, .246, .186])


def cloud(size, cells, seed):
    grid = np.random.default_rng(seed).random((cells, cells))
    at = np.arange(size) * cells / size
    low = np.floor(at).astype(int)
    part = at - low
    part = part * part * (3 - 2 * part)
    rows = grid[low % cells] * (1 - part)[:, None] + grid[(low + 1) % cells] * part[:, None]

    return rows[:, low % cells] * (1 - part) + rows[:, (low + 1) % cells] * part


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def woodrock(a):
    light = a @ LUMA
    rel = light / light.mean()
    wide = blur(rel, 12)
    fine = rel / np.maximum(wide, .2)
    tone = wide ** .55 * fine ** .8
    tone = np.minimum(tone, 1.32 + (tone - 1.32) * .35)
    size = len(a)
    broad = .6 * cloud(size, 5, 3) + .4 * cloud(size, 13, 5)
    small = .5 * cloud(size, 41, 7) + .5 * cloud(size, 97, 9)
    tan = step(.42, .68, broad)[..., None]
    hue = (1 - tan) * np.array([.985, 1.0, 1.0]) + tan * np.array([1.05, 1.0, .9])
    crease = step(.96, .62, wide)[..., None]
    hue = hue * (1 - crease) + np.array([1.04, .99, .84]) * crease
    out = MEAN * hue * tone[..., None]
    moss = (step(.52, .7, .55 * small + .45 * (1 - broad)) * step(1.12, .8, wide) * .6)[..., None]
    lichen = (step(.62, .74, small) * step(.9, 1.15, rel) * .22)[..., None]
    out = out * (1 - moss) + np.array([.205, .222, .112]) * tone[..., None] * moss
    out = out * (1 - lichen) + np.array([.40, .365, .27]) * lichen

    return out


if __name__ == '__main__':
    source = np.asarray(Image.open(sys.argv[1]).convert('RGB'), 'f4') / 255
    made = np.clip(woodrock(source), 0, 1)
    print('mean', made.mean((0, 1)).round(4))
    Image.fromarray((made * 255 + .5).astype('u1')).save(sys.argv[2], quality=86, optimize=True)
