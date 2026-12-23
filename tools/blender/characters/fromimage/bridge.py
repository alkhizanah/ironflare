import cv2
import numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import cg
from scipy.spatial import cKDTree

SCALE = 760


def smooth(t):
    t = np.clip(t, 0, 1)

    return t * t * (3 - 2 * t)


def read(img, at):
    h, w = img.shape[:2]
    y, x = np.clip(at[:, 1], 0, h - 1).astype(int), np.clip(at[:, 0], 0, w - 1).astype(int)

    return img[y, x]


def links(P, N, k, tall, turn):
    tree = cKDTree(np.c_[P, N * 0.012])
    _, j = tree.query(tree.data, k=k, workers=6)
    a, b = np.repeat(np.arange(len(P)), k - 1), j[:, 1:].ravel()
    d = P[a] - P[b]

    return a, b, np.sqrt(d[:, 0] ** 2 + d[:, 2] ** 2 + (tall * d[:, 1]) ** 2 + (turn * np.linalg.norm(N[a] - N[b], axis=1)) ** 2) + 1e-5, tree


def sheet(v, a, b, n):
    g = coo_matrix((v, (a, b)), (n, n)).tocsr()

    return g.maximum(g.T)


def tidy(P, N, made, label, count):
    tree = cKDTree(np.c_[P, N * 0.012])
    _, j = tree.query(tree.data, k=20, workers=6)
    near = np.unique(j[made])
    first = np.eye(count, dtype=np.float32)[label]
    x = first.copy()

    for _ in range(25):
        x[near] = np.where(made[near, None], x[j[near]].mean(1), first[near])

    return np.where(made, x.argmax(1), label)


def level(P, N, at, made, label, kind, show):
    a, b, L, _ = links(P, N, 9, 2.5, 0.01)
    n = len(P)
    g = sheet(np.where(label[a] == label[b], 1 / L**2, 1e-3 / L**2), a, b, n)
    even = nd.maximum_filter(kind, 5) == nd.minimum_filter(kind, 5)
    fixed = ~made & read(even, at) & (read(kind, at) == label)
    pic = np.log(np.maximum(cv2.GaussianBlur(show, (0, 0), 2.0), 5))
    M = diags(np.asarray(g.sum(1)).ravel() * 1.000001) - g
    rows, base = np.flatnonzero(~fixed), np.flatnonzero(fixed)
    A, R = M[rows][:, rows].tocsr(), -M[rows][:, base]
    pre = diags(1 / A.diagonal())
    out = read(pic, at).astype(np.float64)

    for c in range(3):
        out[rows, c] = cg(A, R @ out[base, c], rtol=1e-4, maxiter=1500, M=pre)[0]

    return out.astype(np.float32)


def round_body(P, N, at, made, show, kind, label, middle, spans=np.arange(-12, 13, 2), slips=np.arange(-14, 15)):
    n = len(P)
    a, b, L, tree = links(P, N, 9, 6, 0.004)
    g = sheet(L, a, b, n)
    ends = []

    for side in (at[:, 0] < middle, at[:, 0] >= middle):
        d, _, o = dijkstra(g, indices=np.flatnonzero(~made & side), min_only=True, return_predecessors=True, limit=0.35)
        ok = o >= 0
        o = np.where(ok, o, 0)
        spot = at[o] + np.c_[np.zeros(n), (P[o, 1] - P[:, 1]) * SCALE]
        ends.append((np.where(ok, d, 9), ok & (np.abs(P[o, 1] - P[:, 1]) < 0.03), spot.astype(np.float32)))

    log = np.log(np.maximum(show, 5)).astype(np.float32)
    fine = cv2.GaussianBlur(log, (0, 0), sigmaX=3.5, sigmaY=0.9) - cv2.GaussianBlur(log, (0, 0), sigmaX=5, sigmaY=9)
    (df, kf, sf), (db, kb, sb) = ends
    f = np.stack([read(fine, sf + (0, s)) for s in spans], 1)
    far = {s: read(fine, sb + (0, s)) for s in range(int(spans[0] + slips[0]), int(spans[-1] + slips[-1]) + 1)}
    best, slip = np.full(n, -1.0), np.zeros(n)

    for s in slips:
        r = np.stack([far[int(q + s)] for q in spans], 1)
        c = 2 * (f * r).sum((1, 2)) / ((f**2).sum((1, 2)) + (r**2).sum((1, 2)) + 0.02) - abs(s) * 0.007
        hit = c > best
        best[hit], slip[hit] = c[hit], s

    even = nd.maximum_filter(kind, (13, 5)) == nd.minimum_filter(kind, (13, 5))
    same = read(even, sf) & read(even, sb) & (read(kind, sf) == label) & (read(kind, sb) == label)
    best = np.where(kf & kb & made & same, best, 0)
    _, j = tree.query(tree.data, k=24, workers=6)

    for _ in range(3):
        w = np.maximum(best[j], 0) ** 2 + 1e-4
        slip = (slip[j] * w).sum(1) / w.sum(1)
        best = best[j].mean(1)

    t = smooth(df / np.maximum(df + db, 1e-6))
    x = read(fine, sf + np.c_[np.zeros(n), t * slip]) * (1 - t)[:, None]
    x += read(fine, sb + np.c_[np.zeros(n), -(1 - t) * slip]) * t[:, None]

    return x.astype(np.float32), smooth((best - 0.45) / 0.25).astype(np.float32)
