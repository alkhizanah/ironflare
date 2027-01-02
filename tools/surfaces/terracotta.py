import sys

import numpy as np
from PIL import Image

LUMA = np.array([.3, .59, .11])
MEAN = np.array([.6, .4784, .4353])


def blur(x, radius):
    span = np.arange(-3 * radius, 3 * radius + 1)
    weight = np.exp(-(span / radius) ** 2 / 2)
    weight /= weight.sum()

    for axis in (0, 1):
        x = sum(w * np.roll(x, int(s), axis) for s, w in zip(span, weight))

    return x


def terracotta(a):
    ink = np.clip((a[..., 2] - a[..., 0] * .80) / .08, 0, 1)
    ink = np.clip(blur(ink, 1) * 1.6, 0, 1)
    soft = np.stack([blur(a[..., k], 5) for k in range(3)], -1)
    light = np.maximum(a @ LUMA, (soft @ LUMA) * .74 * ink)
    rel = 1 + (light / light.mean() - 1) * .92
    t = np.clip((blur(rel, 9) - 1) / .42, 0, 1)
    t = (t * t * (3 - 2 * t))[..., None]
    hue = (1 - t) * np.array([1.13, .925, .79]) + t * np.array([1.10, 1.02, .92])

    return MEAN * hue * rel[..., None] * 1.06


if __name__ == '__main__':
    source = np.asarray(Image.open(sys.argv[1]).convert('RGB'), 'f4') / 255
    Image.fromarray((np.clip(terracotta(source), 0, 1) * 255 + .5).astype('u1')).save(sys.argv[2], quality=86, optimize=True)
