"""Paint leaf clusters onto the far cards of the Forest Camp trees; the near models are only read.

python3 tools/blender/vegetation/leaf_cards.py OUTPUT_FOLDER [NAME ...]
"""
import io, json, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
P = Path(__file__).resolve().parents[3] / 'src/client/assets/props'
TY = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32}
F = P / 'forest'


def load(path):
    d = Path(path).read_bytes()
    n = struct.unpack_from('<I', d, 12)[0]
    J = json.loads(d[20:20 + n])
    b = d[28 + n:]
    T = {**TY, 5126: np.float32}

    def rd(i):
        a = J['accessors'][i]
        v = J['bufferViews'][a['bufferView']]
        t = T[a['componentType']]
        k = {'VEC3': 3, 'VEC4': 4, 'VEC2': 2, 'SCALAR': 1}[a['type']]
        w = k * np.dtype(t).itemsize
        st = v.get('byteStride', 0) or w
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        raw = np.frombuffer(b, np.uint8, offset=o, count=st * (a['count'] - 1) + w)
        x = raw[np.arange(a['count'])[:, None] * st + np.arange(w)[None]].copy().view(t).reshape(-1, k).astype(float)

        if a.get('normalized'):
            x /= np.iinfo(t).max

        return x

    im = []

    for i in J.get('images', []):
        v = J['bufferViews'][i['bufferView']]
        o = v.get('byteOffset', 0)
        im.append(np.asarray(Image.open(io.BytesIO(b[o:o + v['byteLength']])).convert('RGBA'), float) / 255)

    out = []
    nd = J['nodes'][0]
    sc = np.array(nd.get('scale', [1, 1, 1]))
    tr = np.array(nd.get('translation', [0, 0, 0]))

    for p in J['meshes'][0]['primitives']:
        A = p['attributes']
        m = J['materials'][p['material']]
        pb = m.get('pbrMetallicRoughness', {})
        bt = pb.get('baseColorTexture')
        tex = im[J['textures'][bt['index']]['source']] if bt else None
        out.append(dict(p=rd(A['POSITION']) * sc + tr, n=rd(A['NORMAL']), uv=rd(A['TEXCOORD_0']), c=rd(A['COLOR_0'])[:, :3] if 'COLOR_0' in A else 1, t=rd(p['indices']).reshape(-1, 3).astype(int), tex=tex, mask=m.get('alphaMode') == 'MASK', f=np.array(pb.get('baseColorFactor', [1, 1, 1, 1]))[:3], name=m.get('name')))

    return (out, J, im)

S = 6


def soft(a, r):
    h, w = a.shape
    k = int(r * 3) | 1
    b = np.pad(a, k, mode='edge')

    for ax in (0, 1):
        for _ in range(3):
            c = np.cumsum(b, axis=ax)
            n = max(int(r), 1)
            c = np.concatenate([np.zeros_like(np.take(c, [0], ax)), c], ax)
            q = np.take(c, range(n * 2 + 1, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - n * 2 - 1), ax)
            q /= 2 * n + 1
            pd = [(0, 0), (0, 0)]
            pd[ax] = (n, n)
            b = np.pad(q, pd, mode='edge')

    return b[k:k + h, k:k + w]


def view(prims, right, front, box, w, h, opt):
    r, f = (np.array(right, float), np.array(front, float))
    W, H = (w * S, h * S)
    Z = np.full((H, W), -1000000000.0)
    C = np.zeros((H, W, 3))
    Q = np.zeros((H, W))
    Y = np.zeros((H, W))
    LF = np.zeros((H, W), bool)
    x0, x1, y0, y1 = box

    for p in prims:
        X = (p['p'] @ r - x0) / (x1 - x0) * W
        V = (y1 - p['p'][:, 1]) / (y1 - y0) * H
        D = p['p'] @ f
        th, tw = p['tex'].shape[:2]
        tex = p['tex']
        leaf = p['mask']
        N = p['n'] / np.maximum(np.linalg.norm(p['n'], axis=1), 1e-06)[:, None]

        for t in p['t']:
            a, b, c = t
            A = (X[b] - X[a]) * (V[c] - V[a]) - (X[c] - X[a]) * (V[b] - V[a])

            if abs(A) < 1e-09:
                continue

            i0, i1 = (max(int(X[t].min() - 0.5), 0), min(int(X[t].max() + 1.5), W))
            j0, j1 = (max(int(V[t].min() - 0.5), 0), min(int(V[t].max() + 1.5), H))

            if i1 <= i0 or j1 <= j0:
                continue

            gx = np.arange(i0, i1) + 0.5
            gy = (np.arange(j0, j1) + 0.5)[:, None]
            w1 = ((gx - X[a]) * (V[c] - V[a]) - (X[c] - X[a]) * (gy - V[a])) / A
            w2 = ((X[b] - X[a]) * (gy - V[a]) - (gx - X[a]) * (V[b] - V[a])) / A
            w0 = 1 - w1 - w2
            z = w0 * D[a] + w1 * D[b] + w2 * D[c]
            zz = Z[j0:j1, i0:i1]
            k = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (z > zz)

            if not k.any():
                continue

            jj, ii = np.nonzero(k)
            ww = np.stack([w0[jj, ii] if w0.shape == k.shape else np.broadcast_to(w0, k.shape)[jj, ii], np.broadcast_to(w1, k.shape)[jj, ii], np.broadcast_to(w2, k.shape)[jj, ii]], 1)
            uv = ww @ p['uv'][t]
            s = tex[(uv[:, 1] % 1 * th).astype(int) % th, (uv[:, 0] % 1 * tw).astype(int) % tw]

            if leaf:
                g = s[:, 3] >= 0.42
                jj, ii, ww, s = (jj[g], ii[g], ww[g], s[g])

                if not len(jj):
                    continue

            col = ww @ p['c'][t] if not np.isscalar(p['c']) else 1
            n = ww @ N[t]
            zz[jj, ii] = z[jj, ii] if z.shape == k.shape else np.broadcast_to(z, k.shape)[jj, ii]
            C[j0 + jj, i0 + ii] = s[:, :3] * col * p['f']
            Q[j0 + jj, i0 + ii] = n[:, 1] * 0.5 + 0.5
            LF[j0 + jj, i0 + ii] = leaf

    hit = Z > -100000000.0
    zf = np.where(hit, Z, np.nan)
    m = hit.astype(float)
    z0 = np.where(hit, Z, 0)
    occ = np.zeros((H, W))

    for rad, g in ((3 * S, 0.55), (9 * S, 0.45)):
        near = soft(z0 * m, rad) / np.maximum(soft(m, rad), 0.001)
        span = (D.max() - D.min()) * 0.18 * (rad / (9 * S)) ** 0.5
        occ += g * np.clip((Z - near) / span, -1, 1)

    lum = np.clip(1 + opt['depth'] * occ, 0.25, 1.9) * (1 - opt['up'] + 2 * opt['up'] * Q)
    ht = np.linspace(1, 0, H)[:, None]
    lum *= 0.8 + 0.35 * ht
    rng = np.random.default_rng(5)
    gr = rng.normal(size=(h * 2, w * 2)).repeat(S // 2, 0).repeat(S // 2, 1)
    lum = np.where(LF, lum * (1 + opt['grain'] * np.clip(gr, -2, 2)), lum ** 0.4)
    C = C * lum[:, :, None]
    C[~hit] = 0
    warm = np.clip(lum - 1, 0, 0.6)[:, :, None] * LF[:, :, None]
    C = C * (1 + warm * np.array([0.35, 0.12, -0.2]))
    a = m.reshape(h, S, w, S).mean((1, 3))
    rgb = (C * m[:, :, None]).reshape(h, S, w, S, 3).mean((1, 3)) / np.maximum(a, 0.0001)[:, :, None]
    lf = (LF * m).reshape(h, S, w, S).mean((1, 3)) / np.maximum(a, 0.0001)

    return (rgb, a, lf)


def dilate(rgb, a):
    m = (a > 0.02).astype(float)
    c = rgb * m[:, :, None]

    for _ in range(40):
        if m.min() > 0:
            break

        cs = sum((np.roll(c, s, ax) for ax in (0, 1) for s in (1, -1)))
        ms = sum((np.roll(m, s, ax) for ax in (0, 1) for s in (1, -1)))
        g = (m == 0) & (ms > 0)
        c[g] = cs[g] / ms[g][:, None]
        m[g] = 1

    return c

OPT = {}
LEAF = {'birch': (0.0135, 2.9), 'maple': (0.0145, 2.9), 'oak': (0.015, 2.9), 'young': (0.017, 2.8), 'bush': (0.034, 2.7)}


def dabs(rgb, a, lf, aspect, size, fill, seed):
    h, w = a.shape
    K = 4
    H, W = (h * K, w * K)
    rng = np.random.default_rng(seed)
    sy = size * H
    sx = sy * aspect
    ok = (a > 0.45) & (lf > 0.93)
    ys, xs = np.nonzero(ok)
    area = len(ys) * K * K
    n = int(area / (np.pi * sy * sx * 0.55) * fill)
    pick = rng.integers(0, len(ys), n)
    lum = rgb @ np.array([0.3, 0.6, 0.1])
    mean = lum[ok].mean()
    loc = lum[ys[pick], xs[pick]] / mean
    tone = rng.normal(0, 1, n)
    key = loc * 0.85 + tone * 0.38
    out = np.zeros((H, W, 3))
    al = np.zeros((H, W))
    order = np.argsort(key)
    top = ys.min()
    bot = ys.max()

    for o in order:
        i = pick[o]
        cy = (ys[i] + rng.random()) * K
        cx = (xs[i] + rng.random()) * K
        s = rng.uniform(0.65, 1.25)
        ry, rx = (sy * s, sx * s)
        t = rng.normal(0.9, 0.55) * rng.choice([-1, 1])
        j0, j1 = (max(int(cy - ry - 1), 0), min(int(cy + ry + 2), H))
        i0, i1 = (max(int(cx - rx - 1), 0), min(int(cx + rx + 2), W))

        if j1 <= j0 or i1 <= i0:
            continue

        v = (np.arange(j0, j1) + 0.5 - cy)[:, None] / ry
        u = (np.arange(i0, i1) + 0.5 - cx) / rx
        p = u * np.cos(t) + v * np.sin(t)
        q = -u * np.sin(t) + v * np.cos(t)
        r = p * p + (q / (0.62 * (1 - 0.35 * p))) ** 2
        m = r < 1

        if not m.any():
            continue

        b = rgb[ys[i], xs[i]]
        g = np.clip(0.22 + 0.8 * key[o], 0.28, 2.1)
        sh = g * (1.2 - 0.42 * (v * 0.5 + 0.5) - 0.0 * r)
        c = b[None, None, :] / max(b @ np.array([0.3, 0.6, 0.1]), 0.001) * mean * sh[:, :, None] if sh.shape == m.shape else b[None, None, :] / max(b @ np.array([0.3, 0.6, 0.1]), 0.001) * mean * np.broadcast_to(sh, m.shape)[:, :, None]
        out[j0:j1, i0:i1][m] = c[m]
        al[j0:j1, i0:i1][m] = 1

    A = al.reshape(h, K, w, K).mean((1, 3))
    C = out.reshape(h, K, w, K, 3).mean((1, 3)) / np.maximum(A, 0.001)[:, :, None]

    return (C, A)


def leafcard(name):
    OPT[name] = dict(depth=0.6, up=0.2, grain=0, cut=0.5)
    q = load(F / f'{name}.impostor.glb')
    imp = q[0][0]
    old = q[2][0]
    h, w = old.shape[:2]
    w //= 2
    prims = load(F / f'{name}.glb')[0]
    o = OPT[name]
    out = np.zeros((h, w * 2, 4))

    for i, (r, f) in enumerate((((1, 0, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0)))):
        k = (np.abs(imp['p'] @ np.array(f, float)) < 0.001) & (np.floor(np.clip(imp['uv'][:, 0] * 2, 0, 1.999)) == i)
        x = imp['p'][k] @ np.array(r, float)
        u = imp['uv'][k, 0] * 2 - i
        v = imp['uv'][k, 1]
        y = imp['p'][k, 1]
        A = np.polyfit(u, x, 1)
        B = np.polyfit(v, y, 1)
        rgb, a, lf = view(prims, r, f, (A[1], A[0] + A[1], B[0] + B[1], B[1]), w, h, o)
        aspect = abs(B[0]) / h / (abs(A[0]) / w)
        sz, fill = LEAF[name]
        C, L = dabs(rgb, a, lf, aspect, sz, fill, 11 + i)
        ref = old[:, i * w:i * w + w]
        rk = ref[:, :, 3] > 0.5
        bk = (a > 0.35) & (lf < 0.5)
        g = (L > 0.5) & rk
        C *= ref[g & ~bk][:, :3].mean(0) / np.maximum(C[g & ~bk].mean(0), 0.0001)
        B0 = rgb * (ref[bk & rk][:, :3].mean(0) / np.maximum(rgb[bk & rk].mean(0), 0.0001)) if (bk & rk).any() else rgb
        front = bk & ((np.arange(h)[:, None] > h * 0.6) | (L < 0.45))
        c = np.where(front[:, :, None], B0, C)
        al = np.where(front, np.clip(a * 1.6, 0, 1), np.clip(0.45 + (L - 0.5) * 1.7, 0, 1))
        out[:, i * w:i * w + w, :3] = dilate(np.clip(c, 0, 1), al)
        out[:, i * w:i * w + w, 3] = al

    return (out, old)


def barecard(name):
    q = load(F / f'{name}.impostor.glb')
    card, old = q[0][0], q[2][0]
    h, w = old.shape[0], old.shape[1] // 2
    prims = load(F / f'{name}.glb')[0]
    out = np.zeros((h, w * 2, 4))

    for i, (right, front) in enumerate((((1, 0, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0)))):
        mine = (np.abs(card['p'] @ np.array(front, float)) < 1e-3) & (np.floor(np.clip(card['uv'][:, 0] * 2, 0, 1.999)) == i)
        x = card['p'][mine] @ np.array(right, float)
        across = np.polyfit(card['uv'][mine, 0] * 2 - i, x, 1)
        down = np.polyfit(card['uv'][mine, 1], card['p'][mine, 1], 1)
        rgb, a, _ = view(prims, right, front, (across[1], across[0] + across[1], down[0] + down[1], down[1]), w, h, dict(depth=0.5, up=0.1, grain=0))
        solid = old[:, i * w:i * w + w, 3]
        grain = np.random.default_rng(31 + i).normal(size=(h, w))
        grain = sum(np.roll(grain, k, 0) for k in range(9)) / 3
        furrow = 1 + 0.3 * np.clip(grain, -1.8, 1.8)
        tone = np.clip(rgb * furrow[:, :, None], 0, 1) * np.array([0.48, 0.45, 0.43])
        out[:, i * w:i * w + w, :3] = dilate(tone, a)
        out[:, i * w:i * w + w, 3] = solid

    return out, old


def write(src, png, dst):
    d = Path(src).read_bytes()
    n = struct.unpack_from('<I', d, 12)[0]
    J = json.loads(d[20:20 + n])
    b = d[28 + n:]
    vi = J['images'][0]['bufferView']
    out = b''
    J2 = json.loads(json.dumps(J))

    for i, v in enumerate(J['bufferViews']):
        o = v.get('byteOffset', 0)
        x = png if i == vi else b[o:o + v['byteLength']]
        J2['bufferViews'][i]['byteOffset'] = len(out)
        J2['bufferViews'][i]['byteLength'] = len(x)
        out += x + b'\x00' * (-len(x) % 4)

    J2['buffers'][0]['byteLength'] = len(out)
    j = json.dumps(J2, separators=(',', ':')).encode()
    j += b' ' * (-len(j) % 4)
    Path(dst).write_bytes(struct.pack('<III', 1179937895, 2, 28 + len(j) + len(out)) + struct.pack('<II', len(j), 1313821514) + j + struct.pack('<II', len(out), 5130562) + out)


if __name__ == '__main__':
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    for name in sys.argv[2:] or [*LEAF, 'dead']:
        paint = leafcard if name in LEAF else barecard
        sheet = Image.fromarray(np.uint8(np.clip(paint(name)[0], 0, 1) * 255 + 0.5), 'RGBA')
        data = io.BytesIO()
        sheet.save(data, 'PNG', optimize=True)
        write(F / f'{name}.impostor.glb', data.getvalue(), out / f'{name}.impostor.glb')
