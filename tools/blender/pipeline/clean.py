import numpy as np

import joints


def spikes(S, H):
    hit = np.zeros(len(S), bool)
    top = S[:, 2].max()
    z = top - 0.003

    while z > top - 0.15 * H:
        bs = joints.blobs(S, z, 0.004)

        if len(bs) < 2:
            break

        main = max(bs, key=lambda b: b["n"])

        for b in bs:
            if b is not main and b["size"] < 0.02 * H:
                lo, hi = b["lo"] - 0.004, b["hi"] + 0.004
                sel = (np.abs(S[:, 2] - z) < 0.006) & (S[:, 0] >= lo[0]) & (S[:, 0] <= hi[0]) & (S[:, 1] >= lo[1]) & (S[:, 1] <= hi[1])
                hit |= sel

        z -= 0.004

    return hit


def apron(S, H):
    hit = np.zeros(len(S), bool)

    for z in np.arange(0.22 * H, 0.6 * H, 0.004):
        for b in joints.blobs(S, z, 0.003):
            ext = b["hi"] - b["lo"]

            if ext.min() < 0.045 * H and ext.max() > 0.15 * H and abs(b["c"][0]) < 0.1 * H and b["c"][1] > 0.05 * H:
                lo, hi = b["lo"] - 0.004, b["hi"] + 0.004
                hit |= (np.abs(S[:, 2] - z) < 0.004) & (S[:, 0] >= lo[0]) & (S[:, 0] <= hi[0]) & (S[:, 1] >= lo[1]) & (S[:, 1] <= hi[1])

    return hit


def mark(S, H, kinds):
    hit = np.zeros(len(S), bool)
    counts = {}

    for k in kinds:
        h = {"spikes": spikes, "apron": apron}[k](S, H)
        counts[k] = int(h.sum())
        hit |= h

    return hit, counts
