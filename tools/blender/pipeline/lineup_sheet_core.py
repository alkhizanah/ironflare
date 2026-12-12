import numpy as np


def centres(im, count):
    a = np.asarray(im, np.float32)
    h = a.shape[0]
    band = a[int(h * 0.62) : int(h * 0.8)]
    sand = np.median(band.reshape(-1, 3), 0)
    hit = (np.abs(band - sand).max(2) > 45).sum(0) > 3
    cols = np.flatnonzero(hit)

    if len(cols) == 0:
        return [im.width * (i + 0.5) / count for i in range(count)]

    groups = np.split(cols, np.flatnonzero(np.diff(cols) > 12) + 1)
    groups = sorted(groups, key=len, reverse=True)[:count]
    found = sorted(float(g.mean()) for g in groups)

    if len(found) != count:
        return [im.width * (i + 0.5) / count for i in range(count)]

    return found
