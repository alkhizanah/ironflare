"""Thick eave snow, brown bargeboards and purlin ends for the Alpine roofs.

python3 tools/blender/alpinekit/eaves.py SOURCE_FOLDER OUTPUT_FOLDER [NAME ...]

SOURCE_FOLDER holds the models as build.py and propao.sh leave them; running it on its own output grows the snow twice.
"""
import json, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[3]
P = R / 'src/client/assets/props'
TY = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32}


class M:

    def __init__(s, path):
        d = Path(path).read_bytes()
        n = struct.unpack_from('<I', d, 12)[0]
        s.doc = json.loads(d[20:20 + n])
        b = d[28 + n:]

        def rd(i):
            a = s.doc['accessors'][i]
            v = s.doc['bufferViews'][a['bufferView']]
            t = TY[a['componentType']]
            k = {'VEC3': 3, 'VEC4': 4, 'VEC2': 2, 'SCALAR': 1}[a['type']]
            st = v.get('byteStride', 0) or k * t().nbytes
            o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
            raw = np.frombuffer(b, np.uint8, offset=o)[:st * (a['count'] - 1) + k * t().nbytes]
            idx = np.arange(a['count'])[:, None] * st + np.arange(k * t().nbytes)[None]

            return raw[idx].copy().view(t).reshape(-1, k)

        p, = s.doc['meshes'][0]['primitives']
        A = p['attributes']
        s.pos, s.nrm, s.col, s.uv = (rd(A[k]) for k in ('POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0'))
        s.tri = rd(p['indices']).reshape(-1, 3).astype(int)
        s.k = s.doc['nodes'][0]['scale'][0]
        s.pt = s.pos.astype(float) * s.k
        ao = Path(str(path)[:-4] + '.ao')
        s.ao = np.frombuffer(ao.read_bytes(), np.uint8).copy() if ao.exists() else None

    def save(s, path):
        doc = json.loads(json.dumps(s.doc))
        n = len(s.pt)
        k = max(s.k, np.abs(s.pt).max() / 32767) if np.abs(s.pt).max() / s.k > 32767 else s.k
        doc['nodes'][0]['scale'] = [k] * 3
        q = np.rint(s.pt / k).astype(np.int16)
        parts = [np.hstack([q, np.zeros((n, 1), np.int16)]).tobytes(), np.hstack([s.nrm.astype(np.int8), np.zeros((n, 1), np.int8)]).tobytes(), s.col.astype(np.uint8).tobytes(), s.tri.astype(np.uint16).tobytes(), s.uv.astype(np.uint16).tobytes()]
        o = 0
        b = b''

        for v, x in zip(doc['bufferViews'], parts):
            v['byteOffset'] = len(b)
            v['byteLength'] = len(x)
            b += x + b'\x00' * (-len(x) % 4)

        doc['buffers'][0]['byteLength'] = len(b)

        for i, c in zip(range(5), (n, n, n, s.tri.size, n)):
            doc['accessors'][i]['count'] = int(c)

        doc['accessors'][0]['min'] = q.min(0).tolist()
        doc['accessors'][0]['max'] = q.max(0).tolist()
        j = json.dumps(doc, separators=(',', ':')).encode()
        j += b' ' * (-len(j) % 4)
        Path(path).write_bytes(struct.pack('<III', 1179937895, 2, 28 + len(j) + len(b)) + struct.pack('<II', len(j), 1313821514) + j + struct.pack('<II', len(b), 5130562) + b)

        if s.ao is not None:
            Path(str(path)[:-4] + '.ao').write_bytes(s.ao.tobytes())


def basis(d):
    d = np.asarray(d, float)
    d /= np.linalg.norm(d)
    u = np.array([0, 1, 0.0]) if abs(d[1]) < 0.98 else np.array([0, 0, 1.0])
    r = np.cross(u, d)
    r /= np.linalg.norm(r)

    return (r, np.cross(d, r), d)


def items(m, d, W=800, box=None, cull=True):
    r, u, f = basis(d)
    x, y, z = (m.pt @ r, m.pt @ u, m.pt @ f)

    if box is None:
        box = (x.min(), x.max(), y.min(), y.max())

    s = (W - 4) / max(box[1] - box[0], box[3] - box[2])
    px = (x - box[0]) * s + 2
    py = (box[3] - y) * s + 2
    H = int((box[3] - box[2]) * s) + 4
    Wd = int((box[1] - box[0]) * s) + 4
    Z = np.full((H, Wd), -1000000000.0)
    I = np.full((H, Wd), -1)
    T = m.tri
    a, b, c = T.T
    ar = (px[b] - px[a]) * (py[c] - py[a]) - (px[c] - px[a]) * (py[b] - py[a])

    for t in np.nonzero(ar < -1e-06 if cull else np.abs(ar) > 1e-06)[0]:
        i = T[t]
        X = px[i]
        Y = py[i]
        x0 = max(int(np.floor(X.min() - 0.5)), 0)
        x1 = min(int(np.ceil(X.max() + 0.5)), Wd)
        y0 = max(int(np.floor(Y.min() - 0.5)), 0)
        y1 = min(int(np.ceil(Y.max() + 0.5)), H)

        if x1 <= x0 or y1 <= y0:
            continue

        gx = np.arange(x0, x1) + 0.5
        gy = (np.arange(y0, y1) + 0.5)[:, None]
        A = ar[t]
        w1 = ((gx - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (gy - Y[0])) / A
        w2 = ((X[1] - X[0]) * (gy - Y[0]) - (gx - X[0]) * (Y[1] - Y[0])) / A
        w0 = 1 - w1 - w2
        zz = w0 * z[i[0]] + w1 * z[i[1]] + w2 * z[i[2]]
        q = Z[y0:y1, x0:x1]
        k = (w0 >= -1e-06) & (w1 >= -1e-06) & (w2 >= -1e-06) & (zz > q)

        if k.any():
            q[k] = zz[k]
            I[y0:y1, x0:x1][k] = t

    return (I, Z, (px, py, ar))


def visible(m, W=900, n=260, floor=-0.42):
    N = len(m.pt)
    b = 30
    q = type('Q', (), {})()
    q.pt = np.vstack([m.pt, [[-b, floor, -b], [b, floor, -b], [b, floor, b], [-b, floor, b]]])
    q.tri = np.vstack([m.tri, [[N, N + 1, N + 2], [N, N + 2, N + 3], [N, N + 2, N + 1], [N, N + 3, N + 2]]])
    hit = np.zeros(len(q.tri), bool)
    g = (1 + 5 ** 0.5) / 2

    for k in range(n):
        y = 1 - (k + 0.5) / n * 1.5
        a = 2 * np.pi * k / g
        h = np.sqrt(1 - y * y)
        d = (h * np.cos(a), y, h * np.sin(a))
        r, u, f = basis(d)
        x, z = (m.pt @ r, m.pt @ u)
        I, _, _ = items(q, d, W, (x.min(), x.max(), z.min(), z.max()))
        hit[np.unique(I[I >= 0])] = True

    return hit[:len(m.tri)]


def one(n):
    m = M(P / 'alpine' / (n + '.glb'))
    v = visible(m)

    return (n, len(m.tri), int(v.sum()))


def gable(hl, hr, el, er, ridge, y0, y1, th, snow, want, ax=0, purlin=0, reach=1.0):
    return [dict(ax=ax, s=s, E=(h, e), R=(0, ridge), a=(-y1, -y0), th=th, snow=snow, want=want, purlin=purlin, reach=reach) for s, h, e in ((-1, hl, el), (1, hr, er))]

ROOF = {'chalet': gable(6.72, 6.72, 6.5, 6.5, 9.1, -5.3, 5.3, 0.22, 0.42, 0.46, purlin=1, reach=0.95), 'refuge': gable(3.86, 3.86, 2.9, 2.9, 4.98, -3.56, 3.56, 0.2, 0.3, 0.4, purlin=1, reach=0.6), 'barn': gable(3.86, 3.86, 3.36, 3.36, 5.14, -5.12, 5.12, 0.18, 0.24, 0.36), 'base': gable(7.42, 7.42, 2.86, 2.86, 6.34, -4.38, 4.38, 0.22, 0.4, 0.46), 'top': gable(3.95, 3.95, 10.98, 10.98, 12.72, -2.78, 5.16, 0.18, 0.34, 0.4), 'logcabin': gable(3.56, 3.56, 2.88, 2.88, 6.4, -4.15, 4.15, 0.18, 0.2, 0.32, purlin=1, reach=0.6), 'starthut': gable(1.14, 1.14, 2.86, 2.86, 3.6, -0.72, 1.76, 0.14, 0.3, 0.32), 'cabin': [dict(ax=2, s=-1, c=-1.25, E=(3.75, 3.08), R=(0, 6.48), a=(-5.0, 5.0), th=0.18, snow=0.28, want=0.38, purlin=1, reach=0.6), dict(ax=2, s=1, c=-1.25, E=(3.05, 3.62), R=(0, 6.48), a=(-5.0, 5.0), th=0.18, snow=0.28, want=0.38, purlin=1, reach=0.6, hold=1), dict(ax=2, s=1, c=0, E=(4.62, 3.34), R=(1.6, 3.9), a=(-5.0, 5.0), th=0.14, snow=0.22, want=0.32, purlin=0, reach=0, shed=1)]}


def snowy(m):
    uv = m.uv / 65535 * 1024

    return (uv[:, 0] >= 255) & (uv[:, 0] <= 641) & (uv[:, 1] >= 383) & (uv[:, 1] <= 577)


def sheets(m, sn, least=1.6):
    key = np.rint(m.pt / 0.004).astype(int)
    _, g = np.unique(key, axis=0, return_inverse=True)
    g = g.ravel()
    t = m.tri[sn[m.tri].all(1)]
    p = np.arange(g.max() + 1)

    while True:
        q = p.copy()
        lo = p[g[t]].min(1)

        for j in range(3):
            np.minimum.at(q, g[t[:, j]], lo)

        q = q[q]

        if (q == p).all():
            break

        p = q

    e = m.pt
    ar = np.linalg.norm(np.cross(e[t[:, 1]] - e[t[:, 0]], e[t[:, 2]] - e[t[:, 0]]), axis=1) / 2
    tot = np.bincount(p[g[t[:, 0]]], ar, minlength=len(p))
    big = tot > max(least, tot.max() * 0.16)

    return sn & big[p[g]]


def frame(r):
    c = r.get('c', 0)
    E = np.array([r['E'][0] * r['s'] + c, r['E'][1]], float)
    R = np.array([r['R'][0] * r['s'] + c, r['R'][1]], float)
    u = R - E
    L = np.linalg.norm(u)
    u /= L
    n = np.array([-u[1], u[0]])
    n *= np.sign(n[1])

    return (E, u, n, L)


def local(m, r):
    E, u, n, L = frame(r)
    q = m.pt[:, [r['ax'], 1]] - E

    return (q @ u, q @ n, m.pt[:, 2 - r['ax']], L)


def grow(m):
    sn = sheets(m, snowy(m))
    new = m.pt.copy()
    done = np.zeros(len(m.pt), bool)

    for r in ROOF[m.name]:
        d, h, a = local(m, r)[:3]
        E, u, n, L = frame(r)
        lo, hi = r['a']
        t = r['snow']
        k = sn & (h > -0.02) & (h < t * 2.1 + 0.15) & (d > -0.1) & (d < L + 0.6) & ((m.pt[:, r['ax']] - r.get('c', 0)) * r['s'] > -0.03) & (a > lo - 0.12) & (a < hi + 0.12)

        if not k.any():
            continue

        foot = k & (h < 0.03 + t * 0.3)
        rim = foot & (d < L * 0.32) & (a > lo + 0.0) & (a < hi)
        o = np.argsort(a[rim])
        S = np.interp(a, a[rim][o], d[rim][o]) if rim.any() else np.zeros(len(a))
        low = np.array([d[rim & (np.abs(a - x) < 0.8)].min() if (rim & (np.abs(a - x) < 0.8)).any() else 0 for x in a[k]])
        S = np.minimum(S, 1000000000.0)
        S[k] = np.minimum(S[k], low + 0.12)
        w = np.clip(1 - (d - S) / 1.5, 0, 1)
        w = w * w * (3 - 2 * w)
        wob = 0.035 * np.sin(a * 2.1 + r['s']) + 0.02 * np.sin(a * 5.3)
        D = d - (0 if r.get('hold') else 1) * (S + 0.13 + wob) * w
        side = foot & ((a < lo + 0.13) | (a > hi - 0.13))
        front = foot & (d < S + 0.25)
        G = np.minimum(a - lo, hi - a)
        e = np.clip(1 - (G - 0.07) / 1.5, 0, 1)
        e = e * e * (3 - 2 * e)
        g2 = G - 0.17 * e
        g2 = np.where(foot & (G < 0.13) & ~((np.abs(m.pt[:, r['ax']] - r.get('c', 0)) < 0.25) & (not r.get('shed'))), -0.12, np.where(k & ~foot, np.maximum(g2, -0.02), g2))
        aa = np.where(a - lo < hi - a, lo + g2, hi - g2)
        K = r['want'] / t
        H = np.where(foot, np.where(front & (not r.get('hold')), -0.05, 0.035), 0.03 + (h - 0.03) * K)
        H = np.where(~foot & (D < 0.45), np.minimum(H, 0.03 + r['want'] * (0.8 + 0.3 * np.clip(D, 0, 0.45))), H)
        ridge = (np.abs(m.pt[:, r['ax']] - r.get('c', 0)) < 0.07) & (not r.get('shed'))
        P2 = E + D[:, None] * u + H[:, None] * n
        ry = r['R'][1]
        mv = k & ~done
        new[mv, 1] = np.where(ridge[mv], ry + 0.03 + (m.pt[mv, 1] - ry - 0.03) * K, P2[mv, 1])
        new[mv, r['ax']] = np.where(ridge[mv], m.pt[mv, r['ax']], P2[mv, 0])
        new[mv, 2 - r['ax']] = aa[mv]
        done |= mv

    m.pt = new

    return done


def smooth(m, k):
    t = m.tri[k[m.tri].all(1)]
    e = m.pt
    N = np.cross(e[t[:, 1]] - e[t[:, 0]], e[t[:, 2]] - e[t[:, 0]])
    key = np.rint(m.pt / 0.012).astype(int)
    _, g = np.unique(key, axis=0, return_inverse=True)
    g = g.ravel()
    U = N / np.maximum(np.linalg.norm(N, axis=1), 1e-09)[:, None]
    ar = np.where(U[:, 1:2] > 0.55, np.linalg.norm(N, axis=1)[:, None] * 3, np.minimum(np.linalg.norm(N, axis=1), 1.2)[:, None])
    acc = np.zeros((g.max() + 1, 3))

    for j in range(3):
        np.add.at(acc, g[t[:, j]], U * ar)

    v = np.unique(t)
    q = acc[g[v]]
    q /= np.maximum(np.linalg.norm(q, axis=1), 1e-09)[:, None]
    m.nrm[v] = np.rint(q * 127)


def wood(m):
    uv = m.uv / 65535 * 1024

    return (uv[:, 1] >= 767) & (uv[:, 1] <= 1024) & (m.col[:, 0].astype(int) > m.col[:, 2] + 12)


def dark(m):
    w = ~snowy(m)

    for r in ROOF[m.name]:
        d, h, a, L = local(m, r)
        lo, hi = r['a']
        edge = ((a < lo + 0.06) | (a > hi - 0.06) | (d < 0.14) & (not r.get('hold'))) & (h > -0.55) & (h < 0.12) & (d > -0.25) & (d < L + 0.3) & ((m.pt[:, r['ax']] - r.get('c', 0)) * r['s'] > -0.1)
        k = w & edge & ~getattr(m, 'dk', np.zeros(len(w), bool))
        c = m.col[k, :3].astype(float)
        g = c @ [0.3, 0.59, 0.11]
        m.col[k, :3] = np.clip((c * 0.45 + g[:, None] * np.array([1.03, 1.0, 0.95]) * 0.55) * 0.4, 0, 255)
        m.dk = getattr(m, 'dk', np.zeros(len(w), bool)) | k


def purlins(m, spots):
    tone = m.col[m.dk]
    tone = np.median(tone[:, :3], 0) if m.dk.any() else np.array([90, 72, 56.0])
    pts = []
    nr = []
    co = []
    uv = []
    tr = []

    for r in ROOF[m.name]:
        if not r['purlin']:
            continue

        E, u, n, L = frame(r)
        lo, hi = r['a']

        for f in spots:
            if f == 1 and r['s'] < 0:
                continue

            c = E + u * (L * f) + n * (-r['th'] - 0.1)

            if f == 1:
                c = np.array([r.get('c', 0), r['R'][1] - r['th'] / abs(n[1]) - 0.12])

            for edge, o in ((lo, -1), (hi, 1)):
                y0 = edge + o * 0.16
                y1 = edge - o * r['reach']
                b = 0.1
                s1 = u * b
                s2 = n * b * 1.1

                if f == 1:
                    s1 = np.array([b, 0])
                    s2 = np.array([0, b * 1.1])

                cs = [c - s1 - s2, c + s1 - s2, c + s1 + s2, c - s1 + s2]

                def P3(q, z):
                    v = np.zeros(3)
                    v[r['ax']] = q[0]
                    v[1] = q[1]
                    v[2 - r['ax']] = z

                    return v

                cen = P3(c, (y0 + y1) / 2)
                row = len(pts) % 5

                for (i, j), shade in (((0, 1), 0.62), ((1, 2), 0.9), ((3, 0), 0.9)):
                    quad = [P3(cs[i], y0), P3(cs[j], y0), P3(cs[j], y1), P3(cs[i], y1)]
                    uvq = [(8, 772 + 32 * row), (8, 796 + 32 * row), (300, 796 + 32 * row), (300, 772 + 32 * row)]
                    add(quad, uvq, tone * shade, cen, pts, nr, co, uv, tr)

                add([P3(q, y0) for q in cs], [(p[0], p[1]) for p in ENDUV], np.minimum(tone * 2.6, 255), cen, pts, nr, co, uv, tr)

    return (pts, nr, co, uv, tr)


def add(q, uvq, c, cen, pts, nr, co, uv, tr):
    n = np.cross(q[1] - q[0], q[2] - q[0])
    n /= np.linalg.norm(n)
    o = [0, 1, 2, 3]

    if n @ (np.mean(q, 0) - cen) < 0:
        n = -n
        o = [0, 3, 2, 1]

    b = len(pts)

    for i in range(4):
        pts.append(q[i])
        nr.append(n * 127)
        co.append(c)
        uv.append(uvq[i])

    tr += [[b + o[0], b + o[1], b + o[2]], [b + o[0], b + o[2], b + o[3]]]


def drop(m, kill):
    m.tri = m.tri[~kill]
    u, inv = np.unique(m.tri, return_inverse=True)
    m.tri = inv.reshape(-1, 3)

    for f in ('pt', 'nrm', 'col', 'uv'):
        setattr(m, f, getattr(m, f)[u])

    if getattr(m, 'dk', None) is not None:
        m.dk = m.dk[u]

    if m.ao is not None:
        m.ao = np.concatenate([m.ao[:1], m.ao[1:][u]])


def run(name, lod, source, out, vis=None):
    m = M(source / f'{name}{lod}.glb')
    m.name = name
    n0 = len(m.tri)
    b0 = (m.pt.min(0), m.pt.max(0))
    k = grow(m)
    smooth(m, k)
    dark(m)
    spots = () if lod == '.lod2' else (0.12, 0.55, 1) if lod else (0.08, 0.42, 0.75, 1)

    if spots and any((r['purlin'] for r in ROOF[name])):
        x = purlins(m, spots)
        need = len(x[4])
        hid = np.nonzero(~vis)[0] if vis is not None else np.array([], int)

        if len(hid) >= need:
            e = m.pt[m.tri].mean(1)[:, 1]
            kill = np.zeros(len(m.tri), bool)
            kill[hid[np.argsort(e[hid])][:need]] = True
            drop(m, kill)
            b = len(m.pt)
            m.pt = np.vstack([m.pt, x[0]])
            m.nrm = np.vstack([m.nrm, np.rint(x[1])])
            cc = np.full((len(x[2]), m.col.shape[1]), 255.0)
            cc[:, :3] = x[2]
            m.col = np.vstack([m.col, cc])
            m.uv = np.vstack([m.uv, np.rint(np.array(x[3]) / 1024 * 65535)])
            m.tri = np.vstack([m.tri, np.array(x[4]) + b])

            if m.ao is not None:
                m.ao = np.concatenate([m.ao, np.full(len(x[0]), int(np.median(m.ao[1:]) * 0.72), np.uint8)])
        else:
            print(name, lod, 'no room for purlins', len(hid), need)

    assert len(m.tri) <= n0

    m.save(Path(out) / f'{name}{lod}.glb')
    print(name, lod, n0, len(m.tri), 'moved', k.sum(), (m.pt.min(0) - b0[0]).round(2), (m.pt.max(0) - b0[1]).round(2))

ENDUV = [(392, 8), (504, 8), (504, 104), (392, 104)]


if __name__ == '__main__':
    source, out = (Path(sys.argv[1]), Path(sys.argv[2]))
    out.mkdir(parents=True, exist_ok=True)

    for name in sys.argv[3:] or ROOF:
        for lod in ('', '.lod1', '.lod2'):
            seen = visible(M(source / f'{name}{lod}.glb')) if lod != '.lod2' and ROOF[name][0]['purlin'] else None
            run(name, lod, source, out, seen)
