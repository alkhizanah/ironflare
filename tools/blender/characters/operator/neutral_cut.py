import os
import sys

import numpy as np
from PIL import Image, ImageFilter

S = sys.argv[1]
names = sys.argv[2].split(",")
maps = sys.argv[3].split(",")
bg = (27, 34, 52)


def largest(m):
    h, w = m.shape
    lab = np.zeros(m.shape, np.int32)
    best, best_n, k = 0, 0, 0

    for y, x in zip(*np.nonzero(m)):
        if lab[y, x]:
            continue

        k += 1
        stack, n = [(y, x)], 0
        lab[y, x] = k

        while stack:
            cy, cx = stack.pop()
            n += 1

            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = k
                    stack.append((ny, nx))

        if n > best_n:
            best, best_n = k, n

    return lab == best
out = []

for m in maps:
    for n in names:
        a = np.asarray(Image.open(f"{S}/{m}_{n}_a.png").convert("RGB"), np.int16)
        e = np.asarray(Image.open(f"{S}/{m}_{n}_e.png").convert("RGB"), np.int16)
        d = np.abs(a - e).max(2) > 10
        mask = Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
        mk = np.asarray(mask) > 127
        band = np.zeros_like(mk)
        band[:, 960 - 330 : 960 + 330] = True
        mk = mk & band
        mk = np.asarray(Image.fromarray((mk * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 127
        mk = largest(mk)
        ys, xs = np.nonzero(mk)
        y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
        comp = np.where(mk[..., None], a, np.array(bg, np.int16)).astype(np.uint8)
        im = Image.fromarray(comp).crop((x0 - 20, y0 - 20, x1 + 20, y1 + 20))
        im.save(f"{S}/{m}_{n}_cut.png")
        Image.fromarray((mk * 255).astype(np.uint8)).crop((x0 - 20, y0 - 20, x1 + 20, y1 + 20)).save(f"{S}/{m}_{n}_mask.png")
        print(m, n, im.size)
