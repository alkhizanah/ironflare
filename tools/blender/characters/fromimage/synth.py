import numpy as np
import numba as nb
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import cg
from scipy.spatial import cKDTree

SCALE = 760
REACH = 3
SIDE = 2 * REACH + 1


def frame(P, N):
    pull = -P * (1, 0, 1)
    pull /= np.maximum(np.linalg.norm(pull, axis=1, keepdims=True), 1e-6)
    up = np.array((0.0, 1.0, 0.0)) + 0.25 * pull
    up -= (up * N).sum(1, keepdims=True) * N
    up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6)

    return np.cross(up, N).astype(np.float32), up.astype(np.float32)


def thin(p, n, step):
    cell = np.floor(p / step).astype(np.int64) + 4096
    side = ((n > 0) * (1, 2, 4)).sum(1)
    main = np.abs(n).argmax(1)
    key = ((cell[:, 0] * 8192 + cell[:, 1]) * 8192 + cell[:, 2]) * 8 + main * 2 + (side >> main & 1)
    _, first = np.unique(key, return_index=True)

    return first


def patches(P, N, X, Y, rows, tree, step):
    ids = np.empty((len(rows), SIDE * SIDE), np.int32)
    off = np.empty((len(rows), SIDE * SIDE, 2), np.float32)

    def walk(at, spot, axis, sign):
        d = (X if axis == 0 else Y)[at] * step * sign
        goal = spot + d
        _, j = tree.query(np.c_[goal, N[at] * 0.012], workers=6)
        lift = ((goal - P[j]) * N[j]).sum(1, keepdims=True)

        return j, goal - lift * N[j]

    def note(at, spot, a, b):
        k = (b + REACH) * SIDE + a + REACH
        ids[:, k] = at
        rest = P[at] - spot
        off[:, k, 0] = (a * step + (rest * X[at]).sum(1)) * SCALE
        off[:, k, 1] = -(b * step + (rest * Y[at]).sum(1)) * SCALE

    note(rows, P[rows], 0, 0)

    for b_sign in (1, -1):
        at, spot = rows, P[rows]

        for b in range(REACH + 1):
            if b:
                at, spot = walk(at, spot, 1, b_sign)
                note(at, spot, 0, b * b_sign)
            elif b_sign < 0:
                continue

            for a_sign in (1, -1):
                q, r = at, spot

                for a in range(1, REACH + 1):
                    q, r = walk(q, r, 0, a_sign)
                    note(q, r, a * a_sign, b * b_sign)

    return ids, off


@nb.njit(cache=True, fastmath=True)
def price(i, x, y, ids, off, color, trust, pic, good, soft, guide, home, best, lam, q, slot, fixed, zone, kind, odds):
    h, w = good.shape
    cx, cy = int(x), int(y)

    if cx < 0 or cy < 0 or cx >= w or cy >= h or good[cy, cx] & zone[i] == 0:
        return 1e9

    d0 = soft[cy, cx, 0] - guide[i, 0]
    d1 = soft[cy, cx, 1] - guide[i, 1]
    d2 = soft[cy, cx, 2] - guide[i, 2]
    dl = (d0 + d1 + d2) / 3
    dy = max(abs(y - home[i, 1]) - home[i, 2], 0.0) / home[i, 3]
    dx = min(abs(x - home[i, 0]) / 250.0, 1.0)
    base = lam[0] * ((d0 - dl) ** 2 + (d1 - dl) ** 2 + (d2 - dl) ** 2) + lam[1] * dl * dl + dy * dy * 0.05 + lam[2] * dx + home[i, 5] * soft[cy, cx, 3]

    base += lam[4] * (1.0 - odds[i, kind[cy, cx]])
    c = ids.shape[1] // 2

    for k in (c - 1, c + 1, c - SIDE, c + SIDE, c - 3, c + 3, c - 3 * SIDE, c + 3 * SIDE):
        j = ids[i, k]
        s = slot[j]

        if s >= 0:
            ex, ey = q[s, 0] - off[i, k, 0] - x, q[s, 1] - off[i, k, 1] - y
        else:
            ex, ey = fixed[j, 0] - off[i, k, 0] - x, fixed[j, 1] - off[i, k, 1] - y

        base += lam[3] * home[i, 4] * min((ex * ex + ey * ey) / 9.0, 1.0)

    if base >= best:
        return 1e9

    total = 0.0
    mass = 0.0

    for k in range(ids.shape[1]):
        j = ids[i, k]
        px, py = int(x + off[i, k, 0]), int(y + off[i, k, 1])
        t = trust[j]
        mass += t

        if px < 0 or py < 0 or px >= w or py >= h or good[py, px] & zone[i] == 0:
            total += t * 0.12
            continue

        e0 = pic[py, px, 0] - color[j, 0]
        e1 = pic[py, px, 1] - color[j, 1]
        e2 = pic[py, px, 2] - color[j, 2]
        total += t * (e0 * e0 + e1 * e1 + e2 * e2)

    return base + total / mass


@nb.njit(cache=True, parallel=True, fastmath=True)
def search(q, cost, ids, off, slot, fixed, color, trust, pic, good, soft, guide, home, lam, jump, wide, seed, zone, kind, odds):
    n = len(ids)
    new, out = q.copy(), cost.copy()
    c = ids.shape[1] // 2
    side = SIDE

    for i in nb.prange(n):
        np.random.seed(seed + i)
        x, y = q[i, 0], q[i, 1]
        b = price(i, x, y, ids, off, color, trust, pic, good, soft, guide, home, 1e9, lam, q, slot, fixed, zone, kind, odds)

        for k in (c - jump, c + jump, c - jump * side, c + jump * side, c - jump * side - jump, c + jump * side + jump):
            j = ids[i, k]
            s = slot[j]

            if s >= 0:
                ox, oy = q[s, 0], q[s, 1]
            else:
                ox, oy = fixed[j, 0], fixed[j, 1]

            tx, ty = ox - off[i, k, 0], oy - off[i, k, 1]
            v = price(i, tx, ty, ids, off, color, trust, pic, good, soft, guide, home, b, lam, q, slot, fixed, zone, kind, odds)

            if v < b:
                b, x, y = v, tx, ty

        r = wide

        while r > 1.5:
            tx = x + (np.random.random() * 2 - 1) * r
            ty = y + (np.random.random() * 2 - 1) * min(r, home[i, 2] + 2 * home[i, 3])
            v = price(i, tx, ty, ids, off, color, trust, pic, good, soft, guide, home, b, lam, q, slot, fixed, zone, kind, odds)

            if v < b:
                b, x, y = v, tx, ty

            r *= 0.4

        new[i, 0], new[i, 1], out[i] = x, y, b

    return new, out


@nb.njit(cache=True, parallel=True, fastmath=True)
def vote(q, cost, ids, off, slot, fixed, pic, good, inner, zone):
    n = len(ids)
    out = np.zeros((n, 3), np.float32)
    h, w = good.shape

    for i in nb.prange(n):
        mass = 0.0

        for k in range(ids.shape[1]):
            a, b = k % SIDE - REACH, k // SIDE - REACH

            if max(abs(a), abs(b)) > inner:
                continue

            j = ids[i, k]
            s = slot[j]

            if s >= 0:
                x, y, e = q[s, 0] - off[i, k, 0], q[s, 1] - off[i, k, 1], cost[s]
            else:
                x, y, e = fixed[j, 0] - off[i, k, 0], fixed[j, 1] - off[i, k, 1], 0.02

            px, py = int(x), int(y)

            if px < 0 or py < 0 or px >= w or py >= h or good[py, px] & zone[i] == 0:
                continue

            g = np.exp(-(a * a + b * b) / 4.0) / (e + 0.004)
            mass += g
            out[i, 0] += g * pic[py, px, 0]
            out[i, 1] += g * pic[py, px, 1]
            out[i, 2] += g * pic[py, px, 2]

        if mass > 0:
            out[i] /= mass
        else:
            out[i, 0] = -1

    return out


def origin(P, N, known):
    k = 9
    tree = cKDTree(np.c_[P, N * 0.02])
    d, j = tree.query(tree.data, k=k, workers=6)
    a = np.repeat(np.arange(len(P)), k - 1)
    b = j[:, 1:].ravel()
    L = np.linalg.norm((P[a] - P[b]) * (1, 4, 1), axis=1) + 0.01 * np.linalg.norm(N[a] - N[b], axis=1) + 1e-5
    g = coo_matrix((L, (a, b)), (len(P), len(P))).tocsr()
    g = g.maximum(g.T)
    d, _, o = dijkstra(g, indices=np.flatnonzero(known), min_only=True, return_predecessors=True)
    lost = (o < 0) & ~known
    own = np.arange(len(P))
    o = np.where(known, own, o)

    if lost.any():
        near = np.flatnonzero(known)
        _, m = cKDTree(np.c_[P[near] * (1, 3, 1), N[near] * 0.03]).query(np.c_[P[lost] * (1, 3, 1), N[lost] * 0.03], workers=6)
        o[lost] = near[m]

    return o


def level_tint(P, ids, off, rows, slot, F, q, pic, good, zone):
    c = ids.shape[1] // 2
    shade = np.log(np.maximum(pic, 0.03))
    h, w = good.shape

    def read(at, z):
        y, x = at[:, 1].astype(int), at[:, 0].astype(int)
        ok = (x >= 0) & (y >= 0) & (x < w) & (y < h)
        y, x = np.clip(y, 0, h - 1), np.clip(x, 0, w - 1)

        return shade[y, x], ok & (good[y, x] & z > 0)

    here, fine = read(q, zone)
    n = len(rows)
    A, B, D, V = [], [], [], []

    for k in (c - 1, c + 1, c - SIDE, c + SIDE, c - 2, c + 2, c - 2 * SIDE, c + 2 * SIDE):
        j = ids[:, k]
        s = slot[j]
        there = np.where(s[:, None] >= 0, q[np.maximum(s, 0)], F[j])
        a, ok = read(there, np.where(s >= 0, zone[np.maximum(s, 0)], 255).astype(np.uint8))
        ok |= s < 0
        b, ok2 = read(q + off[:, k], zone)
        d = a - b
        far = np.abs(d).max(1)
        use = ok & ok2 & fine & (j != rows) & (far < 0.4)
        A.append(np.flatnonzero(use))
        B.append(np.where(s >= 0, s, -1)[use])
        D.append(d[use])
        V.append(np.exp(-((far[use] / 0.22) ** 2)))

    a, b, d, v = np.concatenate(A), np.concatenate(B), np.concatenate(D), np.concatenate(V)
    free = b >= 0
    M = coo_matrix((np.r_[v, v[free], -v[free], -v[free]], (np.r_[a, b[free], a[free], b[free]], np.r_[a, b[free], b[free], a[free]])), (n, n)).tocsr()
    M = M + diags(np.full(n, 0.002))
    R = np.zeros((n, 3))
    np.add.at(R, a, d * v[:, None])
    np.add.at(R, b[free], -d[free] * v[free, None])
    pre = diags(1 / M.diagonal())
    out = np.zeros((len(P), 3), np.float32)
    got = np.stack([cg(M, R[:, k], rtol=1e-3, maxiter=600, M=pre)[0] for k in range(3)], 1)
    out[rows] = np.clip(got, -0.4, 0.4)
    print("evened out", round(float(np.abs(out[rows]).mean()), 3), flush=True)

    return out


def belong(P, N, known, label, count, tall=4):
    k = 25
    tree = cKDTree(np.c_[P, N * 0.02])
    _, j = tree.query(tree.data, k=k, workers=6)
    a = np.repeat(np.arange(len(P)), k - 1)
    b = j[:, 1:].ravel()
    d = P[a] - P[b]
    run = np.stack((N[:, 2], np.zeros(len(N)), -N[:, 0]), 1)
    run = np.where(np.abs(N[:, 1:2]) < 0.4, run, np.stack((np.zeros(len(N)), N[:, 2], -N[:, 1]), 1))
    run /= np.maximum(np.linalg.norm(run, axis=1, keepdims=True), 1e-6)
    ahead = (d * run[a]).sum(1) ** 2
    v = 1 / (ahead + tall**2 * np.maximum((d**2).sum(1) - ahead, 0) + (0.01 * np.linalg.norm(N[a] - N[b], axis=1)) ** 2 + 1e-6)
    g = coo_matrix((v, (a, b)), (len(P), len(P))).tocsr()
    g = g.maximum(g.T)
    M = diags(np.asarray(g.sum(1)).ravel() * 1.00001) - g
    odds = np.eye(count, dtype=np.float32)[label]
    rows, base = np.flatnonzero(~known), np.flatnonzero(known)
    A, R = M[rows][:, rows].tocsr(), -M[rows][:, base]
    pre = diags(1 / A.diagonal())

    for c in range(count):
        odds[rows, c] = np.clip(cg(A, R @ odds[base, c], rtol=1e-4, maxiter=800, M=pre)[0], 0, 1)

    return odds / np.maximum(odds.max(1, keepdims=True), 1e-6)


def fill(p, n, spot, known, blur, good, soft, rule, kind, steps=(14, 7, 3.6, 2.4), lam=(8.0, 3.0, 0.01, 0.004, 0.06), rounds=(24, 12, 6, 3), wides=(300.0, 80.0, 16.0, 6.0)):
    prev = None
    keep = None

    for level, step in enumerate(steps):
        size = step / SCALE
        pick = thin(p, n, size)
        P, N, K, F = p[pick].astype(np.float32), n[pick].astype(np.float32), known[pick], spot[pick].astype(np.float32)
        X, Y = frame(P, N)
        tree = cKDTree(np.c_[P, N * 0.012])
        rows = np.flatnonzero(~K)
        slot = np.full(len(P), -1, np.int32)
        slot[rows] = np.arange(len(rows), dtype=np.int32)
        pic = blur[level]

        if prev is None:
            o = origin(P, N, K)
            home = F[o].copy()
            home[:, 1] = SCALE * 1.95 - P[:, 1] * SCALE
            q = F[o[rows]].copy()
            q[:, 0] += np.random.default_rng(3).normal(0, 12, len(rows))
            from_known = F[o]
        else:
            tr, oldP, oldX, oldY, oldF, oldK, oldq, oldslot, oldhome, oldfrom = prev
            _, m = tr.query(np.c_[P, N * 0.012], workers=6)
            from_known = oldfrom[m]
            home = oldhome[m].copy()
            home[:, 1] = SCALE * 1.95 - P[:, 1] * SCALE
            r = m[rows]
            d = P[rows] - oldP[r]
            base = np.where(oldslot[r][:, None] >= 0, oldq[np.maximum(oldslot[r], 0)], oldF[r])
            q = base + np.stack(((d * oldX[r]).sum(1), -(d * oldY[r]).sum(1)), 1) * SCALE
            q = q.astype(np.float32)

        iy = np.clip(from_known[:, 1], 0, good.shape[0] - 1).astype(int)
        ix = np.clip(from_known[:, 0], 0, good.shape[1] - 1).astype(int)
        guide = soft[iy, ix, :3].astype(np.float32)
        if level < 2:
            gy, gx = np.clip(F[:, 1], 0, good.shape[0] - 1).astype(int), np.clip(F[:, 0], 0, good.shape[1] - 1).astype(int)
            odds = belong(P, N, K, kind[gy, gx], int(kind.max()) + 1)
            rough = (cKDTree(np.c_[P, N * 0.012]), odds)
        else:
            d, m = rough[0].query(np.c_[P, N * 0.012], k=6, workers=6)
            w = np.exp(-((d / 0.007) ** 2)) + 1e-9
            odds = (rough[1][m] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
            odds /= odds.max(1, keepdims=True)

        plain, odds = odds, np.clip((odds - 0.5) * 3 - 0.5, 0, 1).astype(np.float32)
        zone, extra = rule(P, N, from_known)
        full = np.c_[home[:, :2], extra].astype(np.float32)[rows]
        zone = zone[rows].astype(np.uint8)
        ids, off = patches(P, N, X, Y, rows, tree, size)
        gy, gx = np.clip(F[:, 1], 0, good.shape[0] - 1).astype(int), np.clip(F[:, 0], 0, good.shape[1] - 1).astype(int)
        color = np.where(K[:, None], pic[gy, gx], guide).astype(np.float32)
        trust = np.where(K, 1.0, 0.35 if prev is None else 0.7).astype(np.float32)
        cost = np.full(len(rows), 1e9, np.float32)
        L = np.array(lam, np.float32)

        if prev is not None:
            v = vote(q.astype(np.float32), np.full(len(rows), 0.02, np.float32), ids, off, slot, F, pic, good, 1, zone)
            color[rows] = np.where(v[:, :1] >= 0, v, color[rows])

        for r in range(rounds[level]):
            for k, jump in enumerate((1, 2, 3)):
                q, cost = search(q.astype(np.float32), cost, ids, off, slot, F, color, trust, pic, good, soft, guide[rows], full, L, jump, wides[level], r * 977 + k * 31, zone, kind, odds[rows])

            v = vote(q, cost, ids, off, slot, F, pic, good, 2 if r < rounds[level] - 2 else 1, zone)
            color[rows] = np.where(v[:, :1] >= 0, v, color[rows])
            trust[rows] = min(0.35 + 0.1 * r, 0.8)

        print("level", step, "points", len(P), "open", len(rows), "cost", round(float(np.median(cost)), 4), round(float(np.quantile(cost, 0.95)), 4), flush=True)
        prev = (tree, P, X, Y, F, K, q, slot, home, from_known)

        keep = keep if level != 2 else (P, N, level_tint(P, ids, off, rows, slot, F, q, blur[1], good, zone))

    tree, P, X, Y, F, K, q, slot, _, _ = prev
    at = F.copy()
    at[slot >= 0] = q[slot[slot >= 0]]
    Q, M, tint = keep
    d, j = cKDTree(np.c_[Q, M * 0.012]).query(np.c_[P, N * 0.012], k=6, workers=6)
    w = np.exp(-((d / 0.005) ** 2)) + 1e-9
    tint = (tint[j] * w[..., None]).sum(1) / w.sum(1, keepdims=True)

    return P, N, X, Y, at, slot >= 0, tree, tint.astype(np.float32), plain.astype(np.float32)
