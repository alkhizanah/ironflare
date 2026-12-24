import io
import json
import os
import struct
import sys
from pathlib import Path

import numba
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

from huemask import raw, read

SKELETON = Path(__file__).resolve().parents[4] / "src/client/assets/characters/soldier.glb"
NAMES = "mint_cyclist olive_sentinel desert_outlaw blue_summit echo havoc abyss tundra thorn dune".split()
GRID = np.array([(i, j, 6 - i - j) for i in range(7) for j in range(7 - i)]) / 6.0


class Rig:
    def __init__(self):
        doc, blob = read(str(SKELETON))
        skin = doc["skins"][0]
        names = [doc["nodes"][i]["name"] for i in skin["joints"]]
        inverse = raw(doc, blob, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
        self.col = {n: i for i, n in enumerate(names)}
        self.head = np.linalg.inv(inverse)[:, :3, 3]


class Char:

    def __init__(s, path, fit=None):
        d, b = read(path)
        s.path = path
        p = d['meshes'][0]['primitives'][0]
        at = p['attributes']
        s.P, s.N, s.U = (raw(d, b, at[k]).astype(float) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0'))
        s.J = raw(d, b, at['JOINTS_0']).astype(int)
        s.W = raw(d, b, at['WEIGHTS_0']).astype(float)
        s.W /= s.W.sum(1, keepdims=True)
        s.T = raw(d, b, p['indices']).astype(int).reshape(-1, 3)
        s.names = [d['nodes'][i]['name'] for i in d['skins'][0]['joints']]
        s.img = None
        for im in d.get('images', []):
            v = d['bufferViews'][im['bufferView']]
            o = v.get('byteOffset', 0)
            s.img = Image.open(io.BytesIO(bytes(b[o:o + v['byteLength']]))).convert('RGB')
        s.F = np.fromfile(fit, '<f4').reshape(-1, 3, 4).astype(float) if fit else None


def weld(P, T):
    Q, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True)
    inv = inv.ravel()
    t = inv[T]
    E = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, [2, 0]])), 1)
    E = np.unique(E[E[:, 0] != E[:, 1]], axis=0)
    return (Q, inv, t, E)


def normals(Q, t):
    n = np.cross(Q[t[:, 1]] - Q[t[:, 0]], Q[t[:, 2]] - Q[t[:, 0]])
    o = np.zeros_like(Q)
    [np.add.at(o, t[:, k], n) for k in range(3)]
    return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-12)


def cut(n, E, cap, want):
    K = 10000
    s, e = (n, n + 1)
    w = np.clip(want * K, -100000000.0, 100000000.0).astype(np.int64)
    a = np.flatnonzero(w > 0)
    b = np.flatnonzero(w < 0)
    c = np.maximum(cap * K, 1).astype(np.int64)
    I = np.r_[E[:, 0], E[:, 1], np.full(len(a), s), b]
    J = np.r_[E[:, 1], E[:, 0], a, np.full(len(b), e)]
    C = np.r_[c, c, w[a], -w[b]]
    g = coo_matrix((C, (I, J)), (n + 2, n + 2)).tocsr().astype(np.int32)
    f = maximum_flow(g, s, e).flow
    r = g - f
    r.data[r.data < 0] = 0
    r.eliminate_zeros()
    o = breadth_first_order(r, s, return_predecessors=False)
    m = np.zeros(n + 2, bool)
    m[o] = True
    return m[:n]


def seg(P, a, b):
    t = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * (b - a), axis=1)


def crease(Q, N, E):
    d = Q[E[:, 1]] - Q[E[:, 0]]
    L = np.maximum(np.linalg.norm(d, axis=1), 1e-05)
    d /= L[:, None]
    c = np.einsum('ij,ij->i', N[E[:, 1]] - N[E[:, 0]], d)
    return (L, np.clip(-c, 0, 2))


def loops(edges):
    nxt = {}
    for a, b in edges:
        nxt.setdefault(a, []).append(b)
    out = []
    while nxt:
        s = next(iter(nxt))
        path = [s]
        at = {s: 0}
        while True:
            c = path[-1]
            if c not in nxt:
                return None
            n = nxt[c].pop()
            if not nxt[c]:
                del nxt[c]
            if n in at:
                k = at[n]
                out.append(path[k:])
                for q in path[k + 1:]:
                    at.pop(q)
                path = path[:k + 1]
                if len(path) == 1:
                    break
            else:
                at[n] = len(path)
                path.append(n)
    return out

@numba.njit
def judge(I, D, cnt, U, im):
    h, w = (im.shape[0], im.shape[1])
    off = np.full(len(I), 9.0)
    who = np.zeros((len(I), 3), np.int64)
    for t in range(len(I)):
        for a in range(cnt[I[t, 0]]):
            for b in range(cnt[I[t, 1]]):
                for c in range(cnt[I[t, 2]]):
                    v = (D[I[t, 0], a], D[I[t, 1], b], D[I[t, 2], c])
                    s = 0.0
                    e = np.zeros((3, 3))
                    for k in range(3):
                        px = im[min(int(U[v[k], 1] % 1 * h), h - 1), min(int(U[v[k], 0] % 1 * w), w - 1)]
                        for q in range(3):
                            e[k, q] = px[q]
                    for g in range(len(GRID)):
                        x = 0.0
                        y = 0.0
                        for k in range(3):
                            x += GRID[g, k] * U[v[k], 0]
                            y += GRID[g, k] * U[v[k], 1]
                        px = im[min(int(y % 1 * h), h - 1), min(int(x % 1 * w), w - 1)]
                        m = 0.0
                        for q in range(3):
                            m += abs(px[q] - GRID[g, 0] * e[0, q] - GRID[g, 1] * e[1, q] - GRID[g, 2] * e[2, q])
                        m /= 765.0
                        s += m + (0.5 if m > 0.12 else 0.0)
                        if s / len(GRID) >= off[t]:
                            break
                    s /= len(GRID)
                    if s < off[t]:
                        off[t] = s
                        who[t, 0] = v[0]
                        who[t, 1] = v[1]
                        who[t, 2] = v[2]
    return (off, who)


def fill(loop, Q, pos, lab, vert, U, im):
    m = len(loop)
    if m < 3:
        return ([], 0.0)
    X = pos[np.array(loop)]
    G = lab[np.array(loop)]
    d = np.linalg.norm(X[:, None] - X[None], axis=2) * (1 + 4 * (G[:, None] != G[None]))
    I = np.array([(i, k, j) for i in range(m) for k in range(i + 1, m) for j in range(k + 1, m)])
    n = max((len(vert[q]) for q in loop))
    D = np.array([np.resize(vert[q], n) for q in loop])
    cnt = np.array([len(vert[q]) for q in loop])
    off, who = judge(I, D, cnt, U, im)
    size = np.linalg.norm(np.cross(X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]]), axis=1) / 2
    cost = np.full((m, m, m), 1000.0)
    cost[I[:, 0], I[:, 1], I[:, 2]] = off * (size * 900 + 0.4) + d[I[:, 0], I[:, 1]] + d[I[:, 1], I[:, 2]] + d[I[:, 0], I[:, 2]]
    ref = {tuple(x): y for x, y in zip(I.tolist(), who.tolist())}
    best = np.zeros((m, m))
    pick = np.zeros((m, m), int)
    for w in range(2, m):
        for i in range(m - w):
            j = i + w
            k = np.arange(i + 1, j)
            c = best[i, k] + best[k, j] + cost[i, k, j]
            q = c.argmin()
            best[i, j] = c[q]
            pick[i, j] = k[q]
    key = {tuple(x): q for q, x in enumerate(I.tolist())}
    used = []
    out = []
    st = [(0, m - 1)]
    while st:
        i, j = st.pop()
        if j - i < 2:
            continue
        k = pick[i, j]
        used.append((i, k, j))
        out.append(ref[i, k, j])
        st += [(i, k), (k, j)]
    return (out, sum((off[key[q]] * size[key[q]] for q in used)) / max(sum((size[key[q]] for q in used)), 1e-09))


def unweb(T, inv, Q, U, lab, skip, top, s, img):
    im = np.asarray(img.resize((1024, 1024), Image.BOX)).astype(float)
    t = inv[T]
    g = lab[t]
    mix = g.any(1) & ~g.all(1) & (Q[t][:, :, 1].min(1) < top - 0.015) & (Q[t][:, :, 1].max(1) < top + 0.06) & ~skip[t].any(1) & (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    ids = np.flatnonzero(mix)
    out = T.copy()
    if not len(ids):
        return (out, 0, 0)
    vert = {}
    for i, q in enumerate(inv):
        vert.setdefault(q, []).append(i)
    vert = {k: np.array(v) for k, v in vert.items()}
    pos = Q.copy()
    pos[:, 0] += np.where(lab, (top - Q[:, 1]).clip(0) * 1.2 * s, 0)
    share = {}
    for f in ids:
        for k in range(3):
            share.setdefault(frozenset((t[f, k], t[f, (k + 1) % 3])), []).append(f)
    par = {f: f for f in ids}

    def root(f):
        while par[f] != f:
            f = par[f]
        return f
    for v in share.values():
        for f in v[1:]:
            par[root(f)] = root(v[0])
    groups = {}
    for f in ids:
        groups.setdefault(root(f), []).append(f)
    done = 0
    bad = 0
    for fs in groups.values():
        E = [(t[f, k], t[f, (k + 1) % 3]) for f in fs for k in range(3)]
        S = set(E)
        B = [e for e in E if (e[1], e[0]) not in S]
        lp = loops(B)
        if lp is None:
            bad += len(fs)
            continue
        new = []
        for l in lp:
            new += fill(l, Q, pos, lab, vert, U, im)[0]
        if len(new) > len(fs):
            bad += len(fs)
            continue
        for f in fs:
            out[f] = vert[t[f, 0]][0]
        for f, tri in zip(fs, new):
            out[f] = tri
        done += len(fs)
    return (out, done, bad)

rig = Rig()
HD, C = rig.head, rig.col


def sm(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.linalg.norm(v)


def turn(a, b):
    a, b = (unit(a), unit(b))
    v = np.cross(a, b)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + a @ b)


def pure(m):
    u, _, v = np.linalg.svd(m[:3, :3])
    return u @ v

CFG = {n: dict(arm=0.092, S=0.235, lift=1.445, out=1.0, elbow=0.4, hem=0, drape='') for n in NAMES}

CFG['blue_summit'].update(arm=0.12, S=0.235)

CFG['echo'].update(arm=0.12)

CFG['mint_cyclist'].update(arm=0.11)

CFG['desert_outlaw'].update(hem=0.64)

CFG['tundra'].update(hem=0.67)

CFG['dune'].update(hem=0.5, drape='.L')

CFG['thorn'].update(drape='.R')


def stretch(R, a, b, c, d, g=1.0):
    R = turn(R @ (b - a), d - c) @ R
    w = unit(b - a)
    G = np.eye(3) * g + np.outer(w, w) * (np.linalg.norm(d - c) / np.linalg.norm(b - a) - g)
    m = np.zeros((3, 4))
    m[:, :3] = R @ G
    m[:, 3] = c - m[:, :3] @ a
    return m


def tint(a, n, Q, inv):
    im = np.asarray(a.img.resize((1024, 1024))).astype(float)
    u = np.clip((a.U % 1 * 1024).astype(int), 0, 1023)
    c = im[u[:, 1], u[:, 0]]
    o = np.zeros((len(Q), 3))
    np.add.at(o, inv, c)
    R, G, B = (o / np.bincount(inv)[:, None]).T
    if n == 'havoc':
        return (R > 75) & (G / np.maximum(R, 1) > 0.76)
    if n == 'tundra':
        return (R > 60) & ((R - B) / np.maximum(R, 1) > 0.33)
    if n == 'olive_sentinel':
        return (R / np.maximum(G, 1) > 1.08) & (R > 50)
    return np.zeros(len(Q), bool)


def part(a, n, Q, inv, E, cap):
    c = CFG[n]
    full = lambda b: np.vstack((a.F[C[b]], [0, 0, 0, 1]))
    back = lambda b, x: (np.linalg.inv(full(b)) @ np.r_[HD[C[x]], 1])[:3]
    x, y, z = Q.T
    o = {}
    strange = tint(a, n, Q, inv)
    for tg, s in (('.L', 1), ('.R', -1)):
        S0 = back('DEF-upper_arm' + tg, 'DEF-upper_arm' + tg)
        f = full('DEF-forearm' + tg)
        h = full('DEF-hand' + tg)
        e0 = back('DEF-forearm' + tg, 'DEF-forearm' + tg)
        way = unit(back('DEF-forearm' + tg, 'DEF-hand' + tg) - e0)
        u = np.linspace(0.1, 0.4, 3000)
        p = e0 + way * u[:, None]
        w0 = p[np.linalg.norm(np.c_[p, np.ones(len(p))] @ (f - h)[:3].T, axis=1).argmin()]
        tip = w0 + way * 0.2
        dd = np.minimum(np.minimum(seg(Q, S0, e0), seg(Q, e0, w0)), seg(Q, w0, tip))
        xs = x * s
        want = (c['arm'] - dd) * 0.35
        want = np.where((dd < 0.045) | (seg(Q, w0, tip) < 0.06) & (y < w0[1] - 0.05), 50, want)
        want = np.where(strange & (y > 0.8) & (y < 1.2) & (seg(Q, w0, tip) > 0.05), -0.05, want)
        ahead = (z > 0.115) & (xs < 0.27) & (y > 1.13) & (tg == c['drape'])
        want = np.where(ahead, -50, want)
        want = np.where((xs < 0.13) | (y < 0.62), -50, want)
        o[tg] = (cut(len(Q), E, cap, want), S0, e0, w0, f)
    return o

PIT = 1.33


def solve(a, n):
    c = CFG[n]
    Q, inv, t, E = weld(a.P, a.T)
    N = normals(Q, t)
    L, cr = crease(Q, N, E)
    nq = len(Q)
    got = part(a, n, Q, inv, E, L * np.exp(-1.6 * cr))
    for tg, s in (('.L', 1), ('.R', -1)):
        lab = got[tg][0]
        loose = ~lab & (Q[:, 1] > 0.9) & (Q[:, 1] < 1.5) & (Q[:, 0] * s > 0.12) if tg == c['drape'] else np.zeros(nq, bool)
        a.T, k, b = unweb(a.T, inv, Q, a.U, lab, loose, PIT, s, a.img)
        print(n, tg, 'web tris rebuilt', k, 'left', b)
    t = inv[a.T]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    E = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, [2, 0]])), 1)
    E = np.unique(E, axis=0)
    N = normals(Q, t)
    L, cr = crease(Q, N, E)
    F = a.F.copy()
    full = lambda b: np.vstack((a.F[C[b]], [0, 0, 0, 1]))
    back = lambda b, x: (np.linalg.inv(full(b)) @ np.r_[HD[C[x]], 1])[:3]
    D = np.zeros((len(a.P), 53))
    np.add.at(D, (np.arange(len(a.P))[:, None], a.J), a.W)
    d = np.zeros((nq, 53))
    d[inv] = D
    g = lambda v: coo_matrix((np.r_[v, v], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (nq, nq)).tocsr()
    pull = g(1 / np.maximum(L, 0.002))
    deg = np.maximum(np.asarray(pull.sum(1)).ravel(), 1e-06)
    step = diags(1 / deg) @ pull
    lap = diags(deg) - pull

    def harm(one, zero):
        fx = one | zero
        v = one.astype(float)
        fr = np.flatnonzero(~fx)
        kn = np.flatnonzero(fx)
        v[fr] = spsolve((lap[fr][:, fr] + diags(np.full(len(fr), 1e-09))).tocsc(), -(lap[fr][:, kn] @ v[kn]))
        return np.clip(v, 0, 1)
    x, y, z = Q.T
    cap = L * np.exp(-1.6 * cr)
    W = np.zeros((nq, 53))
    arm = {}
    F[C['DEF-shoulder.L']] = F[C['DEF-shoulder.R']] = np.eye(4)[:3]
    for tg, s in (('.L', 1), ('.R', -1)):
        lab, S0, e0, w0, f = got[tg]
        xs = x * s
        S = np.array([c['S'] * s, c['lift'], S0[2]])
        goal = (f @ np.r_[w0, 1])[:3]
        bs, be = (HD[C['DEF-upper_arm' + tg]], HD[C['DEF-forearm' + tg]])
        k = np.linalg.norm(be - bs) / (np.linalg.norm(be - bs) + np.linalg.norm(goal - be))
        ln = unit(w0 - S)
        ring = Q[lab & (np.abs((Q - S) @ ln - k * np.linalg.norm(w0 - S)) < 0.025)]
        e = (ring.min(0) + ring.max(0)) / 2
        e += ln * (k * np.linalg.norm(w0 - S) - (e - S) @ ln)
        R = pure(a.F[C['DEF-upper_arm' + tg]])
        R = turn(R @ (e - S), be - bs) @ R
        off = R @ (S - bs) * c['out']
        ax = unit(be - bs)
        off -= ax * (off @ ax)
        r1 = max(1, np.linalg.norm(be - bs) / np.linalg.norm(e - S)) ** 0.6
        F[C['DEF-upper_arm' + tg]] = stretch(R, S, e, bs + off, be + off * c['elbow'], r1)
        R = pure(a.F[C['DEF-forearm' + tg]])
        F[C['DEF-forearm' + tg]] = stretch(R, e, w0, be + off * c['elbow'], goal, r1)
        r1, r2 = (np.linalg.norm(be - bs) / np.linalg.norm(e - S), np.linalg.norm(goal - be) / np.linalg.norm(w0 - e))
        print(n, tg, 'stretch', round(r1, 3), round(r2, 3), 'off', off.round(3), 'elbow', (e - e0).round(3))
        nn = unit(unit(e - S) + np.array([s * 0.9, 0, 0]))
        uu = (Q - S) @ nn
        one = lab & ((y < PIT - 0.1) | (uu > 0.075))
        zero = ~lab & ((y < PIT - 0.11) | (uu < -0.04) | (xs < 0.185))
        far = ~lab & (uu > 0.075) & (y > PIT)
        A = sm(harm(one | far, zero))
        loose = np.zeros(nq, bool)
        if tg == c['drape']:
            loose = ~lab & (y > 0.9) & (y < 1.5) & (xs > 0.12)
            ride = d[:, [i for q, i in C.items() if q.endswith(tg) and any((v in q for v in ('upper_arm', 'forearm', 'hand', 'f_', 'thumb')))]].sum(1)
            A = np.where(loose, sm(ride), A) if n == 'thorn' else np.where(loose, np.maximum(sm((uu + 0.045) / 0.12) * sm((xs - 0.215) / 0.05) * np.where(xs < 0.28, 1 - sm((z - S0[2] - 0.045) / 0.04), 1), 0), A)
            zone = np.flatnonzero((n != 'thorn') & (y > 1.1) & (y < 1.55) & (xs > 0.08))
            K = np.exp(-((Q[zone][:, None] - Q[zone][None]) ** 2).sum(2) / (2 * 0.022 ** 2))
            A[zone] = K @ A[zone] / K.sum(1)
        fold = unit(unit(e - S) + unit(w0 - e))
        t1 = sm(((Q - e) @ fold + 0.055) / 0.11)
        t2 = sm(((Q - w0) @ unit(w0 - e) + 0.028) / 0.056) * t1
        t1 = np.where(loose, 0.3 * t1, t1)
        t2 = np.where(loose, 0, t2)
        grp = [C['DEF-hand' + tg]] + [i for q, i in C.items() if q.endswith(tg) and ('f_' in q or 'thumb' in q)]
        H_ = d[:, grp]
        hs = H_.sum(1, keepdims=True)
        own = hs[:, 0] > 0.02
        near = cKDTree(Q[own]).query(Q)[1]
        H_ = H_ / np.maximum(hs, 1e-09)
        H_ = np.where(own[:, None], H_, H_[np.flatnonzero(own)[near]])
        arm[tg] = (A, lab)
        W[:, C['DEF-upper_arm' + tg]] = A * (1 - t1)
        W[:, C['DEF-forearm' + tg]] = A * (t1 - t2)
        W[:, grp] += H_ * (A * t2)[:, None]
    rest = np.clip(1 - arm['.L'][0] - arm['.R'][0], 0, 1)
    B = np.zeros((nq, 53))
    head = d[:, C['DEF-head']] / np.maximum(d[:, [C[b] for b in C if 'arm' not in b and 'hand' not in b and ('f_' not in b) and ('thumb' not in b)]].sum(1), 1e-06)
    head = sm((head - 0.15) / 0.7)
    js = [('DEF-hips', None), ('DEF-spine.001', 1.051, 0.07), ('DEF-spine.002', 1.174, 0.07), ('DEF-spine.003', 1.315, 0.08), ('DEF-neck', 1.49, 0.05)]
    up = np.ones(nq)
    prev = 'DEF-hips'
    for b in js[1:]:
        q = sm((y - b[1] + b[2]) / (2 * b[2]))
        B[:, C[prev]] = up * (1 - q)
        up = up * q
        prev = b[0]
    B[:, C[prev]] = up
    for tg, s in (('.L', 1), ('.R', -1)):
        k = sm((x * s - 0.1) / 0.12) * sm((y - 1.34) / 0.09) * 0.7
        m = B * k[:, None]
        m[:, :C['DEF-hips'] + 1] = 0
        B -= m
        B[:, C['DEF-shoulder' + tg]] += m.sum(1)
    hipy = 0.932
    leg = sm((hipy + 0.03 - y) / 0.17)
    side = None
    coat = np.zeros(nq, bool)
    crotch = 0.8
    wide = np.interp(y, [c['hem'] - 0.03, c['hem'] + 0.05], [0.012, 0.15]) if c['hem'] else np.interp(y, [crotch - 0.06, crotch + 0.08], [0.012, 0.06])
    lf = sm(x / (2 * wide) + 0.5)
    for tg, s, sh in (('.L', 1, lf), ('.R', -1, 1 - lf)):
        T0 = back('DEF-thigh' + tg, 'DEF-thigh' + tg)
        A0 = back('DEF-foot' + tg, 'DEF-foot' + tg)
        K0 = back('DEF-shin' + tg, 'DEF-shin' + tg)
        ht, hk, ha = (HD[C['DEF-' + b + tg]] for b in ('thigh', 'shin', 'foot'))
        T = T0 + (T0 - A0) * ((hipy - T0[1]) / (T0 - A0)[1])
        o = np.array([T[0] - ht[0], 0, 0])
        K = T + (A0 - T) * ((ht - hk)[1] / (ht - ha)[1])
        K[2] = K0[2]
        F[C['DEF-thigh' + tg]] = stretch(pure(a.F[C['DEF-thigh' + tg]]), T, K, ht + o, hk + o * 0.6)
        F[C['DEF-shin' + tg]] = stretch(pure(a.F[C['DEF-shin' + tg]]), K, A0, hk + o * 0.6, ha)
        l = leg * sh
        k = sm((K[1] + 0.065 - y) / 0.13)
        k = np.where(coat, k * 0.35, k)
        an = sm((0.105 + 0.035 - y) / 0.06)
        to = back('DEF-toe' + tg, 'DEF-toe' + tg)
        tt = sm((z - to[2] + 0.02) / 0.05) * 0.7
        for b, v in (('thigh', l * (1 - k)), ('shin', l * k * (1 - an)), ('foot', l * k * an * (1 - tt)), ('toe', l * k * an * tt)):
            B[:, C['DEF-' + b + tg]] += v
        if tg == '.L':
            print(n, 'thigh off', o.round(3), 'T', T.round(3), 'K', K.round(3))
    B[:, :7] *= (1 - leg)[:, None]
    B = B * (1 - head)[:, None]
    B[:, C['DEF-head']] += head
    B /= np.maximum(B.sum(1, keepdims=True), 1e-09)
    W += B * rest[:, None]
    W /= W.sum(1, keepdims=True)
    if n == 'neon_vanguard':
        W = plates(a, Q, inv, E, W)
    labs = np.stack([got[k][0] for k in ('.L', '.R')], 1)
    slack = np.stack([~labs[:, i] & (y > 0.9) & (y < 1.5) & (x * q > 0.12) & (tg == c['drape']) for i, (tg, q) in enumerate((('.L', 1), ('.R', -1)))], 1)
    return (Q, inv, t, E, W, F, labs, slack)


def plates(a, Q, inv, E, W):
    im = np.asarray(a.img.resize((1024, 1024))).astype(float)
    u = np.clip((a.U % 1 * 1024).astype(int), 0, 1023)
    c = im[u[:, 1], u[:, 0]]
    o = np.zeros((len(Q), 3))
    np.add.at(o, inv, c)
    o /= np.bincount(inv)[:, None]
    pale = (o.mean(1) > 105) & (o.max(1) - o.min(1) < 55) & (Q[:, 1] < 0.95) & (Q[:, 1] > 0.35)
    k = pale[E].all(1)
    from_ = coo_matrix((np.ones(k.sum()), (E[k, 0], E[k, 1])), (len(Q),) * 2)
    _, g = connected_components(from_, False)
    W = W.copy()
    cnt = np.bincount(g)
    tree = cKDTree(Q)
    for q in np.flatnonzero(cnt >= 25):
        at = np.flatnonzero(g == q)
        mean = W[at].mean(0)
        mean = np.eye(53)[C['DEF-thigh.L' if Q[at, 0].mean() > 0 else 'DEF-thigh.R']] if Q[at, 1].mean() > 0.7 else mean
        far, _ = cKDTree(Q[at]).query(Q)
        m = sm(1 - far / 0.028) * (np.sign(Q[:, 0]) == np.sign(Q[at, 0].mean()))
        print('plate', len(at), Q[at].mean(0).round(2), [(list(C)[list(C.values()).index(j)], round(mean[j], 2)) for j in np.argsort(-mean)[:3]])
        W = W * (1 - m[:, None]) + mean * m[:, None]
    return W


def pack(W):
    o = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, o, 1)
    w[w < 0.004] = 0
    return (o, w / w.sum(1, keepdims=True))

SUF = ('', '.lod1', '.lod2', '.lod3', '.phone', '.phone.lod1', '.phone.lod2', '.phone.lod3')


def spread(Q, t, W, labs, slack):
    N = normals(Q, t)
    m = labs[t]
    ok = (m.all(1) | ~m.any(1)).all(1)
    t = t[ok]
    B = np.array([(1 / 3, 1 / 3, 1 / 3), (0.5, 0.5, 0), (0, 0.5, 0.5), (0.5, 0, 0.5), (0.7, 0.15, 0.15), (0.15, 0.7, 0.15), (0.15, 0.15, 0.7)])
    at = lambda v: np.einsum('sb,tbd->tsd', B, v[t]).reshape(-1, v.shape[1])
    use = np.unique(t)
    X = np.r_[Q[use], at(Q)]
    M = np.r_[N[use], at(N)]
    M /= np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-09)
    i = np.r_[use, np.repeat(t[:, 0], len(B))]
    return (cKDTree(X), X, M, np.r_[W[use], at(W)], labs[i], slack[np.r_[use, np.repeat(t[:, 0], len(B))]])


def move(sp, P, N):
    tree, X, M, W, L, K = sp
    d, i = tree.query(P, k=24)
    c = d + 0.012 * (1 - np.einsum('vd,vkd->vk', N, M[i]))
    b = c.argmin(1)
    r = np.arange(len(P))
    pick = i[r, b]
    lab = L[pick]
    same = (L[i] == lab[:, None]).all(2)
    w = same * np.exp(-(c - c[r, b][:, None]) / 0.0035)
    out = np.einsum('vk,vkj->vj', w, W[i])
    return (out / out.sum(1, keepdims=True), lab, K[pick])


def put(d, b, k, v):
    a = d['accessors'][k]
    w = d['bufferViews'][a['bufferView']]
    ty = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
    if a.get('normalized'):
        top = np.iinfo(ty).max
        v = np.floor(v * top + 0.5)
        v[:, 0] += top - v.sum(1)
    v = np.ascontiguousarray(v.astype(ty))
    assert len(v) == a['count'] or v.size == a['count']
    v = v.reshape(a['count'], -1)
    size = v.dtype.itemsize * v.shape[1]
    step = w.get('byteStride', size)
    at = w.get('byteOffset', 0) + a.get('byteOffset', 0)
    for i, row in enumerate(v):
        b[at + i * step:at + i * step + size] = row.tobytes()


def main():
    base, inp, out = sys.argv[1:4]
    who = sys.argv[4].split(',') if len(sys.argv) > 4 else NAMES
    os.makedirs(out, exist_ok=True)
    for n in who:
        a = Char(f'{base}/{n}.glb', f'{base}/{n}.fit')
        img = Char(f'{inp}/{n}.glb').img
        small = Char(f'{inp}/{n}.phone.glb').img
        Q, inv, t, E, W, F, labs, slack = solve(a, n)
        sp = spread(Q, t, W, labs, slack)
        F.astype('<f4').tofile(f'{out}/{n}.fit')
        for x in SUF:
            c = Char(f'{inp}/{n}{x}.glb')
            o = Char(f'{base}/{n}{x}.glb')
            c.T = o.T if c.P.shape == o.P.shape and (c.P == o.P).all() and (c.U == o.U).all() else c.T
            if x == '':
                w, T = (W[inv], a.T)
                k = miss = 0
            else:
                q, iv, tt, ee = weld(c.P, c.T)
                w, lb, sl = move(sp, q, normals(q, tt))
                T = c.T
                k = miss = 0
                for i, s in enumerate((1, -1)):
                    T, g, bad = unweb(T, iv, q, c.U, lb[:, i], sl[:, i], PIT, s, small if 'phone' in x else img)
                    k += g
                    miss += bad
                w = w[iv]
            raw_ = open(f'{inp}/{n}{x}.glb', 'rb').read()
            size = struct.unpack('<I', raw_[12:16])[0]
            d = json.loads(raw_[20:20 + size])
            b = bytearray(raw_[28 + size:])
            p = d['meshes'][0]['primitives'][0]
            pos = raw(d, b, p['attributes']['POSITION'])
            assert x or np.array_equal(pos, a.P.astype('<f4')), f'{n}: close-up positions differ from {base}'
            J, V = pack(w)
            put(d, b, p['attributes']['JOINTS_0'], J)
            put(d, b, p['attributes']['WEIGHTS_0'], V)
            put(d, b, p['indices'], T.reshape(-1, 1))
            open(f'{out}/{n}{x}.glb', 'wb').write(raw_[:28 + size] + bytes(b))
            print(n + x, len(T), 'tris', len(c.P), 'verts, rebuilt', k, 'left', miss)


if __name__ == "__main__":
    main()
