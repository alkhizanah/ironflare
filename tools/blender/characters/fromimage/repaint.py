import sys

import cv2
import numba as nb
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import bridge
import synth
from shape import SCALE, cover, flow, outline, pixels
from swap import mesh

SIZE = 2048
W, H, GAP = 912, 1520, 80


@nb.njit(cache=True)
def raster(q, val, h, w):
    c = val.shape[2]
    z = np.full((h, w), -1e9, np.float32)
    out = np.zeros((h, w, c), np.float32)

    for k in range(len(q)):
        a, b, d = q[k, 0], q[k, 1], q[k, 2]
        area = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])

        if abs(area) < 1e-9:
            continue

        x0, x1 = max(int(np.floor(min(a[0], b[0], d[0]))), 0), min(int(np.ceil(max(a[0], b[0], d[0]))) + 1, w)
        y0, y1 = max(int(np.floor(min(a[1], b[1], d[1]))), 0), min(int(np.ceil(max(a[1], b[1], d[1]))) + 1, h)

        for y in range(y0, y1):
            for x in range(x0, x1):
                gx, gy = x + 0.5, y + 0.5
                u = ((b[0] - gx) * (d[1] - gy) - (b[1] - gy) * (d[0] - gx)) / area
                v = ((d[0] - gx) * (a[1] - gy) - (d[1] - gy) * (a[0] - gx)) / area
                m = 1 - u - v

                if u < -1e-4 or v < -1e-4 or m < -1e-4:
                    continue

                t = u * val[k, 0, 0] + v * val[k, 1, 0] + m * val[k, 2, 0]

                if t > z[y, x]:
                    z[y, x] = t

                    for i in range(c):
                        out[y, x, i] = u * val[k, 0, i] + v * val[k, 1, i] + m * val[k, 2, i]

    return z, out


def smooth(t):
    t = np.clip(t, 0, 1)

    return t * t * (3 - 2 * t)


def take(img, at, order=cv2.INTER_LINEAR):
    n = len(at)
    side = 4096
    rows = int(np.ceil(n / side))
    m = np.zeros((rows * side, 2), np.float32)
    m[:n] = at - 0.5
    m = m.reshape(rows, side, 2)
    out = cv2.remap(img.astype(np.float32), m[..., 0], m[..., 1], order, borderMode=cv2.BORDER_REPLICATE)

    return out.reshape(rows * side, -1)[:n]


def source(path, halo):
    a, (x0, y0, x1, y1) = outline(path)
    k = SCALE * 1.9 / (y1 - y0)
    rgb = a[..., :3].astype(np.float32)
    sky = np.median(rgb[a[..., 3] < 5], 0) if (a[..., 3] < 5).any() else np.array((212, 216, 230))
    rim = ~nd.binary_erosion(a[..., 3] > 235, iterations=9)
    solid = nd.binary_erosion(a[..., 3] > 235, iterations=1) & ~(rim & (np.abs(rgb - sky).max(-1) < 60))
    void = nd.binary_dilation(~(a[..., 3] > 235), iterations=22)
    solid &= (not halo) | ~nd.binary_dilation(void & (rgb.min(-1) > 172), iterations=1)
    i = nd.distance_transform_edt(~solid, return_distances=False, return_indices=True)

    rgb = rgb[i[0], i[1]]
    rgb = np.clip(rgb + 0.35 * (rgb - cv2.GaussianBlur(rgb, (0, 0), 0.8)), 0, 255)

    return rgb, a[..., 3], k, (W / 2 - k * (x0 + x1) / 2, SCALE * 1.95 - k * y1)


def basis(n):
    x, y, z = n[:, 0], n[:, 1], n[:, 2]

    return np.stack((x, y, z, x * x, y * y, x * y, y * z), 1)


def relight(rgb, mask, normal, name, amount=0.5, calm=0.2):
    lab = cv2.cvtColor((rgb / 255).astype(np.float32), cv2.COLOR_RGB2LAB)
    luma = np.log(np.maximum(rgb @ (0.2126, 0.7152, 0.0722), 6)).astype(np.float32)
    feat = (cv2.GaussianBlur(lab, (0, 0), 2) * (0.35, 1, 1)).astype(np.float32)
    pts = feat[mask]
    pick = np.random.default_rng(1).choice(len(pts), 20000)
    cv2.setRNGSeed(4)
    _, _, mid = cv2.kmeans(pts[pick], 6, None, (3, 60, 0.05), 4, cv2.KMEANS_PP_CENTERS)
    group = np.full(mask.shape, -1)
    group[mask] = ((pts[:, None] - mid[None]) ** 2).sum(-1).argmin(1)
    B = basis(normal[mask])
    G = group[mask]
    y = luma[mask]
    A = np.concatenate((np.eye(6)[G], B), 1)
    use = np.ones(len(y), bool)

    for _ in range(4):
        c = np.linalg.lstsq(A[use][::7], y[use][::7], rcond=None)[0]
        e = y - A @ c
        use = np.abs(e - np.median(e)) < 0.45

    shade = np.zeros(mask.shape, np.float32)
    shade[mask] = B @ c[6:]
    print(name, "light spread in picture", round(float(np.exp(np.quantile(shade[mask], 0.95) - np.quantile(shade[mask], 0.05))), 2), flush=True)
    drop = np.zeros(mask.shape, np.float32)

    for g in range(6):
        m = group == g

        if m.sum() < 400:
            continue

        w = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 26)
        flat = luma - amount * shade
        low = cv2.GaussianBlur(np.where(m, flat, 0).astype(np.float32), (0, 0), 26) / np.maximum(w, 1e-3)
        d = amount * shade + calm * (low - np.median(flat[m]))
        drop[m] = d[m]

    w = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 9)
    drop = cv2.GaussianBlur(np.where(mask, drop, 0).astype(np.float32), (0, 0), 9) / np.maximum(w, 1e-3)
    gain = np.exp(np.clip(-drop, -0.2, 0.25))

    for g in range(6):
        m = group == g

        if m.sum() > 400:
            k = luma[m]
            shift = np.log(np.exp(k).mean() / (np.exp(k) * gain[m]).mean())
            drop[m] = shift

    drop[group < 0] = 0
    back = cv2.GaussianBlur(drop.astype(np.float32), (0, 0), 14) / np.maximum(cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 14), 1e-3)

    return gain * np.exp(back)


def normals(P, I, dense, denseN):
    key = np.unique(np.round(P, 6), axis=0, return_inverse=True)[1].ravel()
    f = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    flat = np.zeros((key.max() + 1, 3))

    for k in range(3):
        np.add.at(flat, key[I[:, k]], f)

    flat = flat[key]
    flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-9)
    fine = denseN[dense.query(P, workers=6)[1]]
    N = np.where((fine * flat).sum(1, keepdims=True) > 0.5, fine, flat)

    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def soften(P, N, radius):
    i = synth.thin(P, N, radius / 4)
    Q, M = P[i], N[i]
    d, j = cKDTree(np.c_[Q, M * radius * 0.8]).query(np.c_[Q, M * radius * 0.8], k=48, workers=6)
    w = np.exp(-((d / radius) ** 2) * 2)
    S = (M[j] * w[..., None]).sum(1)
    S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
    _, k = cKDTree(np.c_[Q, M * radius * 0.8]).query(np.c_[P, N * radius * 0.8], workers=6)

    return S[k]


def texels(P, N, U, I):
    q = U * SIZE
    val = np.concatenate((np.ones((len(P), 1)), P, N), 1)
    z, t = raster(q[I], val[I], SIZE, SIZE)

    return z > 0, t[..., 1:4], t[..., 4:7]


HALO = {"thorn"}
TRIM = {"tundra": (150, 11)}
SORTS = {
    "echo": [[(185, 122, 235)], [(82, 40, 106), (58, 28, 76), (128, 66, 158), (138, 72, 168)], [(56, 38, 66), (38, 33, 40)], [(205, 185, 220)]],
    "havoc": [[(110, 50, 50), (75, 34, 34), (50, 24, 25), (140, 75, 72)], [(62, 62, 68), (40, 40, 45), (24, 24, 27), (90, 90, 96)], [(128, 122, 92), (95, 90, 66), (160, 152, 118), (66, 62, 46)]],
    "abyss": [[(38, 68, 86), (22, 40, 52), (60, 92, 112), (14, 27, 36)], [(48, 46, 50), (28, 28, 31), (90, 88, 92), (68, 65, 70)], [(200, 192, 180)], [(28, 92, 96), (90, 150, 165)]],
    "tundra": [[(150, 146, 140), (112, 109, 104), (182, 178, 172), (82, 80, 77)], [(62, 60, 66), (38, 37, 40), (90, 88, 95)], [(98, 86, 60), (60, 52, 36), (125, 112, 82)], [(72, 78, 95), (52, 57, 70), (95, 101, 119)], [(218, 198, 172), (178, 157, 132)], [(85, 70, 60), (55, 45, 39)]],
    "thorn": [[(110, 78, 64), (75, 52, 43), (50, 36, 30), (150, 115, 98)], [(120, 120, 50), (75, 78, 38), (45, 48, 26), (165, 155, 70), (95, 95, 60), (85, 80, 62), (58, 54, 43)], [(45, 47, 50), (28, 29, 31), (70, 72, 76)]],
    "dune": [[(185, 145, 100), (150, 115, 78), (208, 168, 124), (118, 88, 58), (216, 191, 166), (190, 163, 138)], [(95, 60, 48), (65, 40, 33), (120, 80, 64)], [(55, 46, 47), (32, 28, 30)]],
}
BANDS = {"abyss": (0.25, 1.36, 1.5, -0.114, -0.013, [(1.42, 1.44, 1.412, 1.436), (1.456, 1.476, 1.448, 1.472)], 0, 0.014)}
CALM = {"echo": (0.05, 9), "abyss": (0.12, 9), "tundra": (0.14, 1.56), "dune": (0.16, 1.3), "thorn": (0.18, 1.5)}
FLAT = {"tundra": ((-0.23, 0.71, -0.6), (-0.13, 0.86, 0.0), True)}
BOXES = {"havoc": ((0.062, 1.622, 0.104), (0.2, 1.708, 0.3), 2, 0.035)}
LOUD = {"thorn": 1, "tundra": 4}
WIDE = {"echo": (1.3, 1, 1, 1)}
KEEP = {
    "thorn": ([(410, 125, 560, 180)], []),
    "echo": ([(380, 92, 532, 300)], []),
    "havoc": ([(385, 108, 562, 268), (432, 545, 500, 612)], []),
    "abyss": ([(375, 95, 535, 250), (385, 345, 525, 448), (425, 562, 500, 640)], [(400, 300, 515, 372)]),
    "tundra": ([(385, 140, 530, 335), (425, 556, 495, 620)], []),
    "dune": ([(395, 126, 524, 170), (345, 345, 580, 590)], []),
}
PLAIN = {"echo": (1.5, 0.12), "abyss": (2.0, 0.08), "tundra": (2.0, 0.05)}
ZONES = {
    "thorn": [
        {
            "where": lambda p, n: (p[:, 0] < -0.13) & (p[:, 1] > 1.0) & (p[:, 1] < 1.6) & ((p[:, 2] < 0.05) | (p[:, 1] > 1.22)),
            "front": [(385, 250), (300, 295), (225, 500), (200, 660), (235, 750), (260, 600), (300, 560), (400, 570), (470, 530), (530, 400), (600, 370), (680, 290), (560, 300), (440, 290)],
            "back": [(640, 245), (725, 300), (790, 490), (808, 650), (772, 745), (740, 690), (640, 575), (600, 525), (510, 405), (410, 310), (380, 270), (560, 285)],
            "rule": (60, 60, 4, 0),
        },
    ],
}


def group(show, sorts):
    lab = lambda x: cv2.GaussianBlur(cv2.cvtColor((x / 255).astype(np.float32), cv2.COLOR_RGB2LAB), (0, 0), 1)
    tone = lab(show)
    gap = [np.min([((tone - cv2.cvtColor(np.float32([[c]]) / 255, cv2.COLOR_RGB2LAB)) ** 2).sum(-1) for c in s], 0) for s in sorts]

    return cv2.medianBlur(np.argmin(gap, 0).astype(np.uint8), 9)


def main():
    name, shape, front, rear, out, body, *more = sys.argv[1:]
    s = np.load(shape)
    dense, denseN = cKDTree(s["P"]), s["N"]
    P, U, I = mesh(body)
    N = normals(P, I, dense, denseN)
    broad = soften(s["P"][::12], s["N"][::12], 0.03)
    broadP = cKDTree(np.c_[s["P"][::12], s["N"][::12] * 0.02])
    near = lambda p, n: broad[broadP.query(np.c_[p, n * 0.02], workers=6)[1]]
    BN = near(P, N)
    views = []
    show = np.zeros((H, W * 2 + GAP, 3), np.float32)
    good = np.zeros((H, W * 2 + GAP), np.uint8)

    for back in (False, True):
        sign = -1 if back else 1
        q = pixels(P, back)
        z, t = raster(q[I], np.concatenate((sign * P[:, 2:], N, BN), 1)[I], H, W)
        inside = z > -1e8
        top = nd.maximum_filter(np.where(inside, z, -9), 5)
        rgb, alpha, k, move = source(rear if back else front, name in HALO)
        M = np.array([[k, 0, move[0]], [0, k, move[1]]])
        u = flow(cover(P, I, back), cv2.warpAffine(alpha, M, (W, H), flags=cv2.INTER_AREA) > 127)
        small = cv2.warpAffine(rgb, M, (W, H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
        matte = cv2.warpAffine(alpha, M, (W, H), flags=cv2.INTER_AREA) > 200
        gy, gx = np.mgrid[0:H, 0:W].astype(np.float32)
        tn = cv2.remap(t[..., 4:7], gx - u[..., 0], gy - u[..., 1], cv2.INTER_LINEAR)
        ln = np.linalg.norm(tn, axis=-1)
        mask = matte & (ln > 0.5)
        tn /= np.maximum(ln, 1e-6)[..., None]
        tn[..., 0] *= sign
        tn[..., 2] *= sign
        gain = relight(small, mask, tn, name + (" back" if back else " front"))
        lit = small * gain[..., None]
        base = (W + GAP) if back else 0
        show[:, base : base + W] = lit
        step = nd.maximum_filter(np.where(inside, z, -9), 11) - nd.minimum_filter(np.where(inside, z, -9), 11)
        flat = cv2.remap(((step < 0.045) & (sign * t[..., 6] > 0.45) & (sign * t[..., 3] > 0.2)).astype(np.float32), gx - u[..., 0], gy - u[..., 1], cv2.INTER_LINEAR) > 0.6
        rim = nd.distance_transform_edt(matte).astype(np.float32)
        rows, cut = TRIM.get(name, (0, 0))
        rim[:rows] = np.maximum(rim[:rows] - cut, 0)
        good[:, base : base + W] = flat & (rim > 4)
        w12 = cv2.GaussianBlur(inside.astype(np.float32), (0, 0), 14)
        calm = cv2.GaussianBlur(np.where(inside, z * SCALE, 0).astype(np.float32), (0, 0), 14) / np.maximum(w12, 1e-3)
        dy, dx = np.gradient(calm)
        face = 1 / np.sqrt(1 + dx * dx + dy * dy)
        fz, bz = sign * t[..., 3], sign * t[..., 6]
        plain = np.maximum(smooth((face - 0.4) / 0.3) * smooth((bz + 0.1) / 0.2), smooth((bz - 0.15) / 0.3)) > 0.5
        whole, head = (cv2.morphologyEx((plain & inside).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r))) > 0 for r in (15, 45))
        whole[: int(SCALE * 0.33)] = head[: int(SCALE * 0.33)]
        whole = nd.binary_erosion(whole, iterations=2) & inside
        whole = cv2.GaussianBlur(whole.astype(np.float32), (0, 0), 1.5)
        views.append((sign, back, top, u, rim, face, whole, rgb, gain, k, move, base))

    zones = ZONES.get(name, [])
    good *= 129
    only = np.zeros(good.shape, bool)

    for (*_, base), boxes in zip(views, KEEP.get(name, ([], []))):
        for x0, y0, x1, y1 in boxes:
            only[y0:y1, base + x0 : base + x1] = True

    good[only] &= 128

    for z, item in enumerate(zones):
        for _, back, *_, k, move, base in views:
            poly = item["back" if back else "front"]

            if poly:
                m = np.zeros((H, W), np.uint8)
                cv2.fillPoly(m, [np.round(np.array(poly) * k + move).astype(np.int32)], 1)
                good[:, base : base + W] |= (m & (good[:, base : base + W] & 1)) << (z + 1)

    def rule(p, n, came):
        y, x = np.clip(came[:, 1], 0, H - 1).astype(int), np.clip(came[:, 0], 0, good.shape[1] - 1).astype(int)
        zone = np.where(only[y, x], 128, 1).astype(np.uint8)
        low = p[:, 1] < 0.14
        hold = PLAIN.get(name, (1.0, 0.04))
        tilt = smooth((np.abs(n[:, 1]) - 0.3) / 0.45) * ~low
        extra = np.stack((np.where(low, 2.0, 5.0) + 90 * tilt, np.where(low, 5.0, 14.0) + 40 * tilt, np.full(len(p), hold[0]), np.full(len(p), hold[1])), 1)

        for z, item in enumerate(zones):
            m = item["where"](p, n)
            zone[m] = 2 << z
            extra[m] = item["rule"]

        return zone, extra

    def where(p, n, b):
        best = np.zeros(len(p), np.float32)
        spot = np.zeros((len(p), 2), np.float32)

        for sign, back, top, u, rim, face, whole, *_, base in views:
            at = pixels(p, back).astype(np.float32)
            seen = sign * p[:, 2] > take(top, at, cv2.INTER_NEAREST)[:, 0] - 0.016
            free = np.ones(len(p), np.float32)

            for item in zones:
                free[item["where"](p, n)] = 0

            w = np.maximum(free * smooth((take(face, at)[:, 0] - 0.4) / 0.3) * smooth((sign * n[:, 2] - 0.02) / 0.1) * smooth((sign * b[:, 2] + 0.1) / 0.2), smooth((sign * b[:, 2] - 0.15) / 0.3) * smooth((sign * n[:, 2] - 0.02) / 0.12))
            w = np.maximum(w, free * take(whole, at)[:, 0] * smooth((sign * n[:, 2] + 0.02) / 0.06))
            w = np.maximum(w, smooth((sign * n[:, 2] - 0.35) / 0.25) * smooth((sign * b[:, 2] - 0.12) / 0.2)) * seen
            gap = take(rim, at + take(u, at))[:, 0]
            w = w * smooth((gap - 1.5) / 2) * np.maximum(smooth((gap - 6) / 4), smooth((sign * b[:, 2] - 0.4) / 0.2))
            to = at + take(u, at)
            hit = w > best
            best[hit] = w[hit]
            spot[hit] = to[hit] + (base, 0)

        return best, spot

    def colour(spot):
        got = np.zeros((len(spot), 3), np.float32)

        for *_, rgb, gain, k, move, base in views:
            m = (spot[:, 0] >= base - GAP / 2) & (spot[:, 0] < base + W + GAP / 2)
            at = spot[m] - (base, 0)
            real = (at - move) / k
            got[m] = np.clip(take(rgb, real, cv2.INTER_CUBIC), 0, 255) * take(gain, at)

        return got

    on, tp, tn = texels(P, N, U, I)
    p, n = tp[on], tn[on]
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    sure, spot = where(p, n, near(p, n))
    i = synth.thin(p, n, 0.004)
    crowd = cKDTree(np.c_[p[i], n[i] * 0.006])
    _, j = crowd.query(crowd.data, k=70, workers=6)
    share = (sure[i] > 0.5)[j].mean(1).astype(np.float32)

    def settle(p, n, sure):
        _, j = crowd.query(np.c_[p, n * 0.006], k=4, workers=6)

        return sure * smooth((share[j].mean(1) - 0.3) / 0.25)

    def lift(p, sure, spot):
        if name not in FLAT:
            return sure, spot

        lo, hi, side = FLAT[name]
        sign, back, top, u, *_, base = views[side]
        at = pixels(p, back).astype(np.float32)
        m = ((p > lo) & (p < hi)).all(1) & (sign * p[:, 2] > take(top, at, cv2.INTER_NEAREST)[:, 0] - 0.02)

        return np.where(m, 1, sure).astype(np.float32), np.where(m[:, None], at + take(u, at) + (base, 0), spot).astype(np.float32)

    sure, spot = lift(p, settle(p, n, sure), spot)
    known = sure > 0.5
    print(name, "straight from the pictures", round(float(known.mean()), 3), flush=True)
    blur = [cv2.GaussianBlur(show / 255, (0, 0), v).astype(np.float32) for v in (5.0, 2.8, 1.4, 0.8)]
    soft = cv2.GaussianBlur(show / 255, (0, 0), 7).astype(np.float32)
    tone = cv2.GaussianBlur(cv2.cvtColor((show / 255).astype(np.float32), cv2.COLOR_RGB2LAB), (0, 0), 1.5) * np.array((0.45, 1, 1), np.float32)
    seed = tone[good > 0]
    cv2.setRNGSeed(9)
    seed = seed[np.random.default_rng(2).choice(len(seed), 40000)]
    _, _, mid = cv2.kmeans(seed, 6, None, (3, 80, 0.02), 6, cv2.KMEANS_PP_CENTERS)
    kind = np.stack([((tone - m) ** 2).sum(-1) for m in mid], -1).argmin(-1).astype(np.uint8)
    kind = cv2.medianBlur(kind, 5)
    grey = cv2.GaussianBlur(np.log(np.maximum(show @ np.array((0.21, 0.72, 0.07), np.float32), 8)), (0, 0), 1.2)
    lines = cv2.GaussianBlur(cv2.Sobel(grey, cv2.CV_32F, 1, 0, ksize=3), (0, 0), sigmaX=0.6, sigmaY=9)
    lines = cv2.GaussianBlur(np.abs(lines), (0, 0), 2.5)
    lines = np.clip(lines / 0.35, 0, 1)
    soft = np.concatenate((soft, lines[..., None]), 2).astype(np.float32)
    hold = (known & (take(good.astype(np.float32), spot, cv2.INTER_NEAREST)[:, 0] > 0)) | (sure > 0.8)
    A, AN, AX, AY, at, made, _, tint, odds = synth.fill(p, n, spot, hold, blur, good, soft, rule, kind)
    tree = cKDTree(np.c_[A, AN * 0.012])

    if name in SORTS:
        kind = group(show, SORTS[name])

    i = synth.thin(A, AN, 5 / SCALE)
    odds = synth.belong(A[i], AN[i], ~made[i], bridge.read(kind, at[i]), int(kind.max()) + 1, 10)
    d, j = cKDTree(np.c_[A[i], AN[i] * 0.012]).query(np.c_[A, AN * 0.012], k=8, workers=6)
    w = np.exp(-((d / 0.006) ** 2)) + 1e-9
    odds = (odds[j] * w[..., None]).sum(1)
    odds = odds * np.array(WIDE.get(name, 1), np.float32)
    label = np.where(made, odds.argmax(1), bridge.read(kind, at))
    label = bridge.tidy(A, AN, made, label, odds.shape[1])

    if name in BOXES:
        lo, hi, which, _ = BOXES[name]
        label[made & ((A > lo) & (A < hi)).all(1)] = which

    if name in BANDS:
        x, low, high, z0, z1, bands, under, floor = BANDS[name]
        t = np.clip((A[:, 2] - z0) / (z1 - z0), 0, 1)
        box = made & (A[:, 0] > x) & (A[:, 1] > low) & (A[:, 1] < high)
        inside = [(A[:, 1] > a + (c - a) * t) & (A[:, 1] < b + (d - b) * t) for a, b, c, d in bands]
        label[box & (A[:, 1] > bands[0][0] + (bands[0][2] - bands[0][0]) * t - floor)] = 1
        label[box & (A[:, 1] > bands[0][0] + (bands[0][2] - bands[0][0]) * t) & (A[:, 1] < bands[1][1] + (bands[1][3] - bands[1][1]) * t)] = under

        for m in inside:
            label[box & m] = 2

    flat = bridge.level(A, AN, at, made, label, kind, show)
    ring, tied = bridge.round_body(A, AN, at, made, show, kind, label, W + GAP / 2)
    broad_log = np.log(np.maximum(cv2.GaussianBlur(show, (0, 0), 5), 5)).astype(np.float32)
    todo = [("", P, U, I, N)]

    for path in more:
        Pp, Up, Ip = mesh(path)
        todo.append((".phone", Pp, Up, Ip, normals(Pp, Ip, dense, denseN)))

    for tag, P, U, I, N in todo:
        on, tp, tn = texels(P, N, U, I)
        p, n = tp[on], tn[on]
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        sure, spot = where(p, n, near(p, n))
        sure, spot = lift(p, settle(p, n, sure), spot)
        d, j = tree.query(np.c_[p, n * 0.012], k=12, workers=6)
        w = np.exp(-((d / 0.0016) ** 2)) + 1e-7
        fit = (np.eye(odds.shape[1], dtype=np.float32)[label[j]] * np.exp(-((d / 0.004) ** 2))[..., None]).sum(1)
        fit /= np.maximum(fit.max(1, keepdims=True), 1e-9)
        fit = fit.argmax(1)
        got, low = np.zeros((len(p), 3), np.float32), np.zeros((len(p), 3), np.float32)
        w[label[j] != fit[:, None]] *= 1e-3
        w /= w.sum(1, keepdims=True)

        for k in range(12):
            use = w[:, k] > 0.004
            i = j[use, k]
            e = p[use] - A[i]
            shift = np.stack(((e * AX[i]).sum(1), -(e * AY[i]).sum(1)), 1) * SCALE
            to = (at[i] + shift).astype(np.float32)
            got[use] += np.log(np.maximum(colour(to), 4)) * w[use, k : k + 1]
            low[use] += take(broad_log, to) * w[use, k : k + 1]

        even = (flat[j] * w[..., None]).sum(1)
        around = (ring[j] * w[..., None]).sum(1)
        tie = (tied[j] * w).sum(1)[:, None]
        lo, hi, which, _ = BOXES.get(name, ((9, 9, 9), (9, 9, 9), 0, 0))
        part = ((p > lo) & (p < hi)).all(1) & (fit == which)
        amp, reach = CALM.get(name, (9, -9))
        amp = np.where(part, BOXES[name][3] if name in BOXES else amp, amp)[:, None]
        still = even + np.clip(got - low, -amp, amp)
        quiet = smooth((reach - p[:, 1:2]) / 0.05)
        quiet = np.maximum(quiet * (fit != LOUD.get(name, -1))[:, None], part[:, None])
        plain = still * quiet + (got + (tint[j] * w[..., None]).sum(1)) * (1 - quiet)
        tie *= quiet if name in CALM else 1
        got = np.exp(plain * (1 - tie) + (even + around + np.clip(got - low, -0.6 * np.minimum(amp, 0.2), 0.6 * np.minimum(amp, 0.2))) * tie)
        mix = smooth((sure - 0.42) / 0.16)[:, None]
        rgb = got * (1 - mix) + colour(spot) * mix
        img = np.zeros((SIZE, SIZE, 3), np.float32)
        img[on] = rgb
        i = nd.distance_transform_edt(~on, return_distances=False, return_indices=True)
        Image.fromarray(np.clip(img[i[0], i[1]] + 0.5, 0, 255).astype(np.uint8)).save(f"{out}/{name}{tag}.color.png")


if __name__ == "__main__":
    main()
