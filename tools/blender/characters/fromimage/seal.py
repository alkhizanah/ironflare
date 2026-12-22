import os
import sys

import numpy as np
import trimesh
from scipy import ndimage as nd
from skimage import measure

STEP = 0.002
PAD = 12


def solid(P, I, size):
    T = P[I]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    lo = np.ceil(T[:, :, :2].min(1)).astype(int)
    span = np.floor(T[:, :, :2].max(1)).astype(int) - lo + 1
    change = np.zeros(size, np.int16)

    for a in range(span[:, 0].max()):
        for b in range(span[:, 1].max()):
            k = np.flatnonzero((span[:, 0] > a) & (span[:, 1] > b) & (np.abs(n[:, 2]) > 1e-12))
            x, y = (lo[k, 0] + a), (lo[k, 1] + b)
            inside = np.ones(len(k), bool)
            side = np.sign(n[k, 2])

            for i in range(3):
                p, q = T[k, i, :2], T[k, (i + 1) % 3, :2]
                swap = (p[:, 0] > q[:, 0]) | ((p[:, 0] == q[:, 0]) & (p[:, 1] > q[:, 1]))
                u, v = np.where(swap[:, None], q, p), np.where(swap[:, None], p, q)
                e = (v[:, 0] - u[:, 0]) * (y - u[:, 1]) - (v[:, 1] - u[:, 1]) * (x - u[:, 0])
                e = np.where(swap, -e, e) * side
                inside &= (e > 0) | ((e == 0) & (swap == (side > 0)))

            k, x, y = k[inside], x[inside], y[inside]
            z = T[k, 0, 2] - (n[k, 0] * (x - T[k, 0, 0]) + n[k, 1] * (y - T[k, 0, 1])) / n[k, 2]
            np.add.at(change, (x, y, np.clip(np.ceil(z).astype(int), 0, size[2] - 1)), np.where(n[k, 2] < 0, 1, -1).astype(np.int16))

    return np.cumsum(change, 2, dtype=np.int16) > 0


def closed(mask, r):
    grown = nd.distance_transform_edt(~mask) <= r

    return (nd.distance_transform_edt(grown) > r) | mask


def carve(full, reach):
    a, b = (int(PAD + (full.shape[1] - 2 * PAD) * v) for v in (0.42, 0.645))
    band = full[:, a:b]
    label, count = nd.label(band)
    side = np.array([np.nonzero(label.any((1, 2)))[0].min()] if count else [0])
    arm = label == np.bincount(label[side[0] : side[0] + 10].ravel())[1:].argmax() + 1
    twin = arm[::-1]
    gap = nd.distance_transform_edt(~twin) * STEP
    drop = band & (gap > 0.014) & (gap < reach)
    print("carved litres", round(float(drop.sum()) * STEP**3 * 1000, 2), "arm width m", round(float(np.ptp(np.nonzero(arm.any((1, 2)))[0])) * STEP, 3))
    band &= ~drop


def main():
    src, out, head, radius = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
    m = trimesh.load(src, process=False)
    P, I = np.asarray(m.vertices, np.float64), np.asarray(m.faces)
    I = I[:, ::-1] if m.volume < 0 else I
    scale = np.ptp(P[:, 1]) / 1.9
    unit = STEP * scale
    base = P.min(0) - PAD * unit
    Q = (P - base) / unit + 1e-4
    size = tuple((np.ceil(Q.max(0)).astype(int) + PAD).tolist())
    full = solid(Q, I, size)
    before = int(full.sum())
    top = int(size[1] - PAD - (size[1] - 2 * PAD) * head)
    crown = full[:, top - 30 :]
    sealed = closed(crown, radius / STEP)
    sealed[:, :30] = crown[:, :30]
    full[:, top - 30 :] = sealed

    if len(sys.argv) > 5:
        low, high, half, r = (float(v) for v in sys.argv[5:9])
        a, b = (int(PAD + (size[1] - 2 * PAD) * v) for v in (low, high))
        mid, wide = size[0] // 2, int(half / STEP)
        part = np.s_[mid - wide : mid + wide, a:b]
        full[part] |= closed(full[part], r / STEP)

    full = nd.binary_fill_holes(full)

    if os.environ.get("CARVE"):
        carve(full, float(os.environ["CARVE"]))

    field = nd.gaussian_filter(full.astype(np.float32), 0.9)
    V, F, _, _ = measure.marching_cubes(field, 0.5)
    m = trimesh.Trimesh(V * unit + base, F[:, ::-1], process=False)
    parts = trimesh.graph.connected_components(m.edges, nodes=np.arange(len(V)))
    keep = np.zeros(len(V), bool)

    for part in parts:
        keep[part] = len(part) > 600

    m.update_faces(keep[m.faces].all(1))
    m.remove_unreferenced_vertices()
    m.faces = m.faces[:, ::-1] if m.volume < 0 else m.faces
    print("solid litres", round(before * STEP**3 * 1000, 1), "to", round(float(full.sum()) * STEP**3 * 1000, 1), "faces", len(m.faces), "pieces", sum(len(p) > 600 for p in parts))
    m.export(out)


main()
