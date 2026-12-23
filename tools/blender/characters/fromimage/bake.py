import json
import os
import struct
import sys

import cv2
import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from PIL import Image
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree

import shape
from paint import raster, smooth, spread
from shape import SCALE, cover, flow, pixels, sample

SIZE = 2048
REACH = 0.02
LIMIT = 350_000
KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


GLOVE = ((190, 0), (335, 0), (335, 110), (318, 185), (190, 185))


def flip(points, middle=1024):
    return tuple((middle - x, y) for x, y in points)


def box(x0, y0, x1, y1):
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


def gloves(front, back, rough=0.58):
    return [(v, tuple((x, y + top) for x, y in g), rough, None) for v, top in ((0, front), (1, back)) for g in (GLOVE, flip(GLOVE))]


def boots(front, back, sole, rough=0.6, under=0.58):
    return [(0, box(0, front, 1024, 1536), rough, None), (1, box(0, back, 1024, 1536), rough, None), (0, box(0, sole, 1024, 1536), under, None), (1, box(0, sole, 1024, 1536), under, None)]


def studs(view, spots, size=6, rough=0.42):
    return [(view, tuple((x + size * np.cos(a), y + size * np.sin(a)) for a in np.linspace(0, 5.8, 13)), rough, None) for x, y in spots]


HOSE = ((410, 215), (402, 250), (410, 290), (430, 330), (452, 352), (478, 345), (460, 320), (445, 285), (440, 250), (452, 215))
PIPE = ((400, 212), (410, 200), (440, 205), (460, 240), (485, 300), (470, 320), (445, 290), (420, 255), (402, 240))
LOOKS = {
    "echo": {
        "cloth": 0.9, "scuff": 0.3, "print": (290, 770),
        "parts": gloves(712, 712) + boots(1335, 1345, 1430, 0.6, 0.55) + studs(0, ((389, 906), (639, 906)), 6, 0.45)
        + [(0, ((436, 128), (582, 128), (584, 160), (565, 190), (540, 190), (510, 172), (480, 194), (450, 183), (436, 160)), 0.5, None)],
        "lens": [(0.18, ((445, 133), (575, 133), (578, 160), (560, 180), (540, 180), (520, 163), (508, 160), (495, 163), (482, 183), (455, 172), (443, 155)))],
    },
    "havoc": {
        "cloth": 0.86, "scuff": 0.9,
        "parts": gloves(698, 700) + boots(1222, 1228, 1408)
        + [
            (0, ((448, 105), (470, 100), (560, 100), (575, 130), (575, 180), (560, 240), (510, 243), (470, 235), (452, 195), (446, 150)), 0.52, None),
            (0, ((552, 180), (575, 170), (612, 185), (622, 205), (612, 240), (588, 254), (560, 240), (550, 215)), 0.5, None),
            (0, box(385, 543, 580, 590), 0.58, "grey"), (1, box(435, 541, 637, 592), 0.58, "grey"),
            (0, box(501, 537, 550, 595), 0.38, "bright"),
        ]
        + studs(0, ((506, 261), (505, 300), (506, 321), (508, 415), (507, 517), (510, 617), (528, 794), (470, 349), (584, 350), (380, 362), (654, 361), (367, 633), (405, 644), (454, 634), (667, 612), (406, 849), (640, 850)))
        + studs(1, ((511, 337), (358, 353), (662, 353), (456, 651), (576, 651), (356, 612), (253, 686), (763, 686), (385, 843), (638, 843))),
        "lens": [(0.2, tuple((x + 20 * np.cos(a), 137 + 23 * np.sin(a)) for a in np.linspace(0, 6.1, 20))) for x in (477, 545)],
    },
    "abyss": {
        "cloth": 0.8, "scuff": 0.6,
        "parts": [(0, box(0, 0, 1024, 1536), 0.72, "grey"), (1, box(0, 0, 1024, 1536), 0.72, "grey")] + gloves(648, 655) + boots(1250, 1252, 1420, 0.57, 0.55)
        + [
            (0, ((436, 105), (470, 90), (555, 90), (585, 108), (588, 145), (565, 172), (535, 172), (512, 152), (490, 172), (450, 168), (435, 145)), 0.5, None),
            (0, ((478, 195), (500, 180), (530, 180), (550, 200), (545, 225), (520, 237), (495, 235), (480, 222)), 0.42, None),
            (0, HOSE, 0.5, None), (0, flip(HOSE, 1018), 0.5, None), (1, PIPE, 0.5, None), (1, flip(PIPE, 1022), 0.5, None),
            (0, ((450, 352), (570, 352), (573, 400), (565, 428), (455, 428), (447, 395)), 0.48, None), (1, box(462, 300, 560, 352), 0.48, None),
            (0, box(362, 554, 664, 627), 0.58, "grey"), (1, box(360, 554, 660, 624), 0.58, "grey"),
            (0, box(486, 557, 544, 626), 0.38, "bright"),
        ],
        "lens": [(0.17, ((446, 112), (470, 102), (550, 102), (575, 115), (578, 145), (560, 163), (535, 162), (520, 145), (510, 139), (498, 145), (485, 163), (455, 160), (444, 140)))],
    },
    "tundra": {
        "cloth": 0.88, "scuff": 0.9, "fur": 1.46,
        "parts": [(0, box(340, 0, 690, 345), 0.94, None), (1, box(340, 0, 690, 290), 0.94, None)] + gloves(702, 722) + boots(1330, 1335, 1435)
        + [
            (0, ((444, 130), (580, 130), (582, 165), (562, 180), (530, 178), (512, 164), (497, 178), (463, 180), (444, 165)), 0.45, None),
            (0, box(372, 554, 645, 607), 0.57, "dark"), (1, box(365, 556, 642, 606), 0.57, "dark"),
            (0, box(489, 553, 538, 610), 0.38, "bright"),
        ]
        + studs(0, ((484, 337), (580, 349), (476, 461), (478, 554), (478, 659), (483, 760), (431, 676)), 8) + studs(0, ((651, 640), (654, 660)), 9) + studs(1, ((337, 662),), 10),
        "lens": [(0.2, ((452, 135), (575, 135), (577, 160), (560, 176), (530, 172), (512, 158), (497, 172), (465, 176), (450, 160)))],
    },
    "thorn": {
        "cloth": 0.84, "scuff": 0.9, "brim": 0.025,
        "parts": [(0, box(0, 0, 1024, 1536), 0.93, "green"), (1, box(0, 0, 1024, 1536), 0.93, "green")] + gloves(688, 688) + boots(1325, 1330, 1432, 0.62, 0.6)
        + [
            (0, ((448, 118), (580, 118), (580, 150), (563, 163), (528, 161), (514, 150), (505, 161), (468, 163), (448, 150)), 0.45, None),
            (0, box(320, 1259, 440, 1290), 0.6, None), (0, box(590, 1259, 705, 1290), 0.6, None), (1, box(320, 1259, 430, 1290), 0.6, None), (1, box(590, 1259, 700, 1290), 0.6, None),
        ]
        + studs(0, ((342, 1275), (676, 1275)), 12) + studs(1, ((343, 1275), (672, 1275)), 12)
        + studs(0, ((569, 396), (640, 404), (413, 805), (673, 805), (406, 917), (682, 919))) + studs(1, ((392, 797), (622, 797), (383, 912), (630, 912))),
        "lens": [(0.2, ((455, 125), (572, 125), (574, 145), (560, 157), (530, 155), (516, 143), (505, 155), (470, 157), (456, 145)))],
    },
    "dune": {
        "cloth": 0.87, "scuff": 0.7,
        "parts": gloves(690, 690) + boots(1262, 1268, 1425, 0.62, 0.6)
        + [
            (0, ((446, 119), (568, 119), (570, 142), (552, 156), (518, 156), (508, 144), (498, 156), (468, 158), (448, 145)), 0.42, None),
            (0, ((385, 268), (430, 262), (600, 480), (668, 590), (668, 662), (555, 572), (400, 430), (396, 360)), 0.6, "brown"),
            (1, ((590, 260), (645, 266), (642, 302), (402, 625), (355, 698), (348, 640), (420, 515)), 0.6, "brown"),
        ]
        + studs(0, ((460, 394), (511, 452), (572, 506), (248, 662), (779, 660))) + studs(1, ((247, 664), (756, 666))),
        "lens": [(0.2, ((452, 125), (560, 125), (562, 140), (550, 150), (520, 150), (508, 138), (497, 150), (470, 152), (455, 143)))],
    },
}


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def model(path):
    raw = open(path, "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    doc, start = json.loads(raw[20 : 20 + size]), 28 + size

    def view(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        kind, w = np.dtype(KINDS[a["componentType"]]), WIDTH[a["type"]]
        at = start + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        x = np.ndarray((a["count"], w), kind, raw, at, (v.get("byteStride", kind.itemsize * w), kind.itemsize))

        return x / np.iinfo(kind).max if a.get("normalized") else x.copy()

    prim = doc["meshes"][0]["primitives"][0]
    at = {k: view(i) for k, i in prim["attributes"].items()}

    if "skins" in doc:
        names = [doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]]
        at["bone"] = np.array(names)[at["JOINTS_0"][np.arange(len(at["POSITION"])), at["WEIGHTS_0"].argmax(1)]]

    return at, view(prim["indices"]).reshape(-1, 3).astype(np.int64)


def scene(P, I):
    s = rtcore_scene.EmbreeScene()
    TriangleMesh(s, P.astype(np.float32), I.astype(np.int32))

    return s


def cast(s, o, d, far):
    r = s.run(o.astype(np.float32), d.astype(np.float32), dists=np.full(len(o), far, np.float32), output=1)

    return r["primID"], r["tfar"], np.stack((1 - r["u"] - r["v"], r["u"], r["v"]), 1)


def links(P, I):
    e = np.concatenate((I[:, :2], I[:, 1:], I[:, [2, 0]]))
    g = coo_matrix((np.ones(len(e) * 2, np.float32), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(P), len(P))).tocsr()

    return diags(1 / np.maximum(np.asarray(g.sum(1)).ravel(), 1).astype(np.float32)) @ g


def normals(P, I, rounds):
    f = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    n = np.zeros_like(P)

    for k in range(3):
        for c in range(3):
            n[:, c] += np.bincount(I[:, k], f[:, c], len(P))

    n = unit(n)
    g = links(P, I)

    for _ in range(rounds):
        n = unit(n + g @ n)

    return n.astype(np.float32)


def register(P, I, Q, M):
    rng = np.random.default_rng(3)
    tree = cKDTree(np.c_[Q, M * 0.03])

    for step in range(6):
        n = normals(P, I, 2)
        some = rng.permutation(len(P))[:60000]
        dist, j = tree.query(np.c_[P[some], n[some] * 0.03], workers=4)
        ok = dist < 0.03
        move, at = Q[j[ok]] - P[some][ok], P[some][ok]
        d, k = cKDTree(at).query(P, k=24, workers=4)
        w = np.exp(-((d / 0.02) ** 2)) + 1e-9
        P = P + (move[k] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
        print("register", step, "median mm", round(float(np.median(dist[ok])) * 1000, 2), flush=True)

    return P


def source(name, work, gen, s, cache):
    if os.path.exists(cache):
        c = np.load(cache)

        return c["P"], c["I"], c["N"]

    seed = {"thorn": 7, "dune": 7}.get(name, 42)
    P, I, F, B = shape.fit(f"{gen}/{name}_f.{seed}.ply", f"{work}/../ref/{name}_f.png", f"{work}/../ref/{name}_b.png")
    P = register(shape.match(P, I, F, B), I, s["P"], s["N"]).astype(np.float32)
    N = normals(P, I, 1)
    np.savez(cache, P=P, I=I, N=N)

    return P, I, N


def project(p, n, P, I, N):
    s = scene(P, I)
    best = np.full(len(p), np.inf, np.float32)
    out = np.zeros((len(p), 3), np.float32)

    for sign in (1, -1):
        k, t, b = cast(s, p - sign * n * 1e-5, sign * n, REACH)
        hit = k >= 0
        m = np.zeros((len(p), 3), np.float32)
        m[hit] = unit((N[I[k[hit]]] * b[hit][..., None]).sum(1))
        good = hit & ((m * n).sum(1) > 0.15) & (t < best)
        best[good], out[good] = t[good], m[good]

    return out, best


def nearest(p, n, P, N):
    d, j = cKDTree(np.c_[P, N * 0.02]).query(np.c_[p, n * 0.02], k=6, workers=6)
    w = 1 / (d + 0.0008) ** 2

    return unit((N[j] * w[..., None]).sum(1)).astype(np.float32), (P[j] * w[..., None]).sum(1) / w.sum(1, keepdims=True)


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s)


def level(L, img, solid, count=5):
    lab = cv2.cvtColor(blur(img, 2).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[..., 0] *= 0.35
    some = lab[solid > 0][::17]
    _, _, mid = cv2.kmeans(some, count, None, (3, 40, 0.2), 3, cv2.KMEANS_PP_CENTERS)
    d = np.stack([((lab - c) ** 2).sum(-1) for c in mid], -1)
    w = np.exp(-(d - d.min(-1, keepdims=True)) / 60)
    w /= w.sum(-1, keepdims=True)
    base = np.zeros_like(L)

    for c in range(count):
        m = w[..., c] * solid
        base += w[..., c] * blur(L * m, 26) / np.maximum(blur(m, 26), 1e-3)

    return L - base


def relief(img, fine, broad, scuff, printed=None):
    solid = nd.binary_erosion(img[..., 3] > 250, iterations=5).astype(np.float32)
    rgb = spread(img)
    L = np.log(cv2.cvtColor(np.clip(rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255 + 0.05)
    flat = level(L, rgb, solid)

    if scuff > 0:
        ball = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        flat -= scuff * np.maximum(flat - blur(cv2.morphologyEx(flat, cv2.MORPH_OPEN, ball), 0.8), 0)

    keep = np.ones_like(L)

    if printed:
        hsv = cv2.cvtColor(blur(rgb, 1).astype(np.uint8), cv2.COLOR_RGB2HSV)
        m = np.uint8((hsv[..., 2] > 178) & (hsv[..., 1] < 170))
        m[: printed[0]] = m[printed[1] :] = 0
        ring = cv2.dilate(m, np.ones((9, 9), np.uint8)) - cv2.erode(m, np.ones((9, 9), np.uint8))
        keep = 1 - blur(np.float32(ring), 1.5)

    small = keep * np.tanh((blur(flat, 0.9) - blur(flat, 6)) * 1.6) / 1.6
    height = fine * small
    band = np.tanh((blur(flat, 3) - blur(flat, 26)) * 1.8) / 1.8
    h, w = L.shape
    wy = 2 * np.pi * np.fft.fftfreq(h)[:, None]
    wx = 2 * np.pi * np.fft.fftfreq(w)[None]
    d = 1j * wy
    k = 0.35
    solve = (np.conj(d) + 0.02 * k * 6) / (np.abs(d) ** 2 + 0.25 * wx**2 + 0.02 * k)
    solve[0, 0] = 0
    wide = np.real(np.fft.ifft2(np.fft.fft2(band) * solve)).astype(np.float32)
    wide = blur(wide, 1.5) - blur(wide, 34)
    fy, fx = np.gradient(height)
    by, bx = np.gradient(wide * broad)

    return np.dstack((fx, fy, bx, by)), solid


def paint(name, s, refs, P, T, p, n, look):
    grad = np.zeros((len(p), 3), np.float32)
    seen = np.zeros(len(p), np.float32)
    rough = np.zeros(len(p), np.float32)
    lens = np.zeros((len(p), len(LOOKS[name]["lens"])), np.float32)
    fur = LOOKS[name].get("fur")

    for img, back in ((s["F"], False), (s["B"], True)):
        sign = -1 if back else 1
        depth, own = raster(pixels(P, back), T, (sign * P[:, 2])[T][..., None], img.shape[:2])
        depth[own < 0] = -9
        u = flow(cover(P, T, back), img[..., 3] > 127)
        g, solid = relief(img, look["fine"], look["broad"][int(back)], look["scuff"], look["print"])
        at = pixels(p, back).astype(np.float32)
        clear = sign * p[:, 2] > sample(nd.maximum_filter(depth[..., 0], 3), at, 0)[:, 0] - 0.014
        at += sample(u, at)
        w = np.where(clear, np.clip((sign * n[:, 2] - 0.12) / 0.45, 0, 1), 0) * sample(solid, at)[:, 0]
        w = smooth(w).astype(np.float32)
        d = sample(g, at)
        slope = d[:, :2] + d[:, 2:]

        if fur:
            slope *= 1 + 0.9 * smooth((p[:, 1:2] - fur) / 0.04)

        size = np.linalg.norm(slope, axis=1, keepdims=True)
        slope *= np.tanh(size / 0.9) * 0.9 / np.maximum(size, 1e-6)
        grad[:, 0] += sign * slope[:, 0] * w
        grad[:, 1] -= slope[:, 1] * w
        seen += w
        r, g = drawn(name, img, f"{refs}/{name}_{'fb'[int(back)]}.png", int(back))
        rough += sample(r, at)[:, 0] * w
        lens += sample(g, at) * np.where(clear & (n[:, 2] > -0.3), 1, 0)[:, None]

    return grad / np.maximum(seen, 1)[:, None], np.minimum(seen, 1), rough / np.maximum(seen, 1e-6), lens


def limb(bone):
    out = np.zeros(len(bone), np.int64)

    for i, b in enumerate(bone):
        side = 1 if b.endswith(".L") else 2 if b.endswith(".R") else 0
        arm = any(k in b for k in ("arm", "hand", "f_", "thumb"))
        leg = any(k in b for k in ("thigh", "shin", "foot", "toe"))
        out[i] = side + (0 if arm else 2) if side and (arm or leg) else 0

    return out


def occlusion(p, n, P, I, part, own, rays=96, far=0.16):
    s = scene(P, I)
    i = np.arange(rays) + 0.5
    r, a = np.sqrt(i / rays), i * 2.399963
    local = np.stack((r * np.cos(a), r * np.sin(a), np.sqrt(1 - i / rays)), 1)
    side = unit(np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, (1.0, 0, 0), (0, 1.0, 0))))
    up = np.cross(n, side)
    spin = np.random.default_rng(5).random(len(p)) * 6.2832
    side, up = side * np.cos(spin)[:, None] + up * np.sin(spin)[:, None], up * np.cos(spin)[:, None] - side * np.sin(spin)[:, None]
    dark = np.zeros(len(p), np.float32)

    for x, y, z in local:
        k, t, _ = cast(s, p + n * 0.003, side * x + up * y + n * z, far)
        hit = k >= 0
        dark[hit] += (1 - t[hit] / far) * np.where(part[I[k[hit], 0]] == own[hit], 1, 0.3)

    return 1 - dark / rays


def pad(a, ok):
    i = nd.distance_transform_edt(~ok, return_distances=False, return_indices=True)

    return a[i[0], i[1]]


def shrink(a, ok):
    h = SIZE // 2
    m = ok.reshape(h, 2, h, 2).astype(np.float32)
    w = m.sum((1, 3))
    v = (a.reshape(h, 2, h, 2, -1) * m[..., None]).sum((1, 3)) / np.maximum(w, 1)[..., None]

    return pad(v, w > 0)


def save(path, xyz, rough, quality):
    n = unit(xyz)
    out = np.dstack((n[..., 0], n[..., 1], n[..., 2] if rough is None else rough * 2 - 1))
    img = Image.fromarray(np.uint8(np.clip(np.round(out * 127.5 + 127.5), 0, 255)))
    img.save(path, **({"quality": quality, "subsampling": 0, "optimize": True} if path.endswith("jpg") else {}))


def gate(img, kind):
    hsv = cv2.cvtColor(blur(spread(img), 1.2).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    hue, sat, value = hsv[..., 0], hsv[..., 1] / 255, hsv[..., 2] / 255

    leaf = blur(np.float32((hue > 19) & (hue < 45) & (sat > 0.25)), 9) > 0.4

    return {"grey": sat < 0.27, "dark": value < 0.36, "bright": value > 0.4, "brown": value < 0.55, "green": leaf}[kind]


def drawn(name, img, ref, view):
    _, (x0, y0, x1, y1) = shape.outline(ref)
    k = SCALE * 1.9 / (y1 - y0)
    place = lambda q: np.int32(np.round((np.array(q) * k + (SCALE * 0.6 - k * (x0 + x1) / 2, SCALE * 1.95 - k * y1)) * 16))
    look = LOOKS[name]
    out = np.full(img.shape[:2], look["cloth"], np.float32)

    for side, points, rough, kind in look["parts"]:
        if side == view:
            m = np.zeros(out.shape, np.uint8)
            cv2.fillPoly(m, [place(points)], 1, shift=4)
            out[(m > 0) & (gate(img, kind) if kind else True)] = rough

    lens = np.zeros((*out.shape, len(look["lens"])), np.float32)

    for i, (rough, points) in enumerate(look["lens"] if view == 0 else ()):
        m = np.zeros(out.shape, np.uint8)
        cv2.fillPoly(m, [place(points)], 1, shift=4)
        out[m > 0] = rough
        lens[..., i] = blur(m.astype(np.float32), 0.9)

    return blur(out, 0.7), lens


def fill(p, colour, arm, source, rows, value):
    here = np.flatnonzero(source)[::3]
    key = np.c_[p, colour / 255 * 0.3, arm * 0.3]
    d, j = cKDTree(key[here]).query(key[rows], k=12, workers=6)
    w = 1 / (d + 0.003) ** 2
    value[rows] = (value[here][j] * w).sum(1) / w.sum(1)

    return value


def mend(p, lens, loose, reach=0.008):
    for i in range(lens.shape[1]):
        pane = lens[:, i] > 0.5

        if pane.any():
            d, _ = cKDTree(p[pane][::2]).query(p[loose], workers=6)
            lens[loose, i] = np.maximum(lens[loose, i], smooth((reach - d) / 0.004))

    return lens


def glassy(p, geo, lens):
    for i in range(lens.shape[1]):
        m = lens[:, i] > 0.5

        if m.sum() < 20:
            continue

        lo, hi = np.percentile(p[m], [1, 99], axis=0)
        mid, half = (lo + hi) / 2, (hi - lo) / 2
        tilt = unit(geo[m].mean(0))
        n = np.zeros_like(p)
        n[:, 0] = np.clip((p[:, 0] - mid[0]) / half[0], -1.2, 1.2) * min(0.62, half[0] / 0.07)
        n[:, 1] = np.clip((p[:, 1] - mid[1]) / half[1], -1.2, 1.2) * 0.3 + np.clip(tilt[1], -0.15, 0.2)
        n[:, 2] = 1
        k = lens[:, i : i + 1]
        geo = unit(geo * (1 - k) + unit(n) * k)

    return geo


def main():
    name, kind, home, rig, out = sys.argv[1:6]
    tag = ".phone" if kind == "phone" else ""
    work = f"{home}/w5" if tag else f"{home}/w"
    s = np.load(f"{work}/{name}.shape.npz")
    low, T = model(f"{rig}/{name}{tag}.glb")
    base, _ = model(f"{work}/{name}.glb")
    gap, j = cKDTree(base["TEXCOORD_0"]).query(low["TEXCOORD_0"])
    P, N, uv = base["POSITION"][j].astype(np.float32), unit(base["NORMAL"][j]).astype(np.float32), low["TEXCOORD_0"].astype(np.float64)
    print(name, kind, "tris", len(T), "layout gap", float(gap.max()), flush=True)
    HP, HI, HN = source(name, f"{home}/w", f"{home}/gen", s, f"{out}/../work/{name}.high.npz")
    q = (uv * SIZE)[T].reshape(-1, 2)
    e1, e2 = P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]
    d1, d2 = uv[T[:, 1]] - uv[T[:, 0]], uv[T[:, 2]] - uv[T[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
    along, down = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det
    packed = np.concatenate((np.zeros((len(T), 3, 1), np.float32), P[T], N[T]), -1)
    tex, own = raster(q, np.arange(len(q)).reshape(-1, 3), packed, (SIZE, SIZE))
    ok = own >= 0
    ys, xs = np.nonzero(ok)
    face = own[ys, xs]
    p, n = tex[ys, xs, 1:4], unit(tex[ys, xs, 4:7])
    look = json.loads(os.environ.get("LOOK", "{}"))
    look = {"fine": 3.8, "broad": (1.0, 2.1), "scuff": LOOKS[name]["scuff"], "keep": 0.6, "print": LOOKS[name].get("print")} | look
    sharp, dist = project(p, n, HP, HI, HN)
    calm, skin = nearest(p, n, s["P"], normals(s["P"], s["I"], 6))
    agree = smooth(((sharp * calm).sum(1) - 0.6) / 0.25) * smooth((REACH - np.minimum(dist, REACH)) / 0.008)
    print("sharp share", round(float((agree > 0.5).mean()), 3), "hit mm 50/95", np.percentile(dist[np.isfinite(dist)] * 1000, [50, 95]).round(2), flush=True)
    geo = unit(sharp * agree[:, None] + calm * (1 - agree[:, None]))
    grad, seen, rough, lens = paint(name, s, f"{home}/ref", P, T, p, n, look)
    brim = LOOKS[name].get("brim")
    ahead = p[:, 2] > np.median(p[lens.max(1) > 0.5, 2]) + (brim or 0.06)
    lens = mend(p, lens, seen < 0.5)

    if brim:
        top = np.percentile(p[lens.max(1) > 0.5, 1], 97)
        ahead |= (n[:, 1] > 0.3) & (p[:, 1] > top - 0.012)
        lens[ahead] = 0

    soft, _ = nearest(p, n, s["P"], normals(s["P"], s["I"], 45))
    trust = (seen * (1 - look["keep"]))[:, None]
    geo = glassy(p, unit(geo * (1 - trust) + soft * trust), lens)
    grad *= 1 - np.minimum(lens.sum(1, keepdims=True), 1)
    grad -= geo * (grad * geo).sum(1, keepdims=True)
    full = unit(geo - grad)
    fn = unit(np.cross(e1, e2))[face]
    ax, dn = along[face], down[face]
    area = (np.cross(ax, dn) * fn).sum(1, keepdims=True)
    tt = np.cross(dn, n) / area
    bb = np.cross(n, ax) / area
    size = np.sqrt(np.maximum((tt**2).sum(1), (bb**2).sum(1)))[:, None]
    tt, bb = tt / size, bb / size
    a, b, c = (tt * tt).sum(1), (tt * bb).sum(1), (bb * bb).sum(1)
    x, y = (full * tt).sum(1), (full * bb).sum(1)
    z = np.maximum((full * n).sum(1), 0.25)
    div = np.maximum(a * c - b * b, 0.02)
    cx, cy = (x * c - y * b) / div, (y * a - x * b) / div
    slope = np.stack((cx, cy), 1) / z[:, None]
    tilt = np.linalg.norm(slope, axis=1, keepdims=True)
    slope *= np.minimum(1, 1.9 / np.maximum(tilt, 1e-6))
    local = unit(np.concatenate((slope, np.ones((len(slope), 1))), 1))
    print("tilt mean", round(float(tilt.mean()), 3), "clamped", round(float((tilt > 1.9).mean()), 4), flush=True)
    colour = np.asarray(Image.open(f"{work}/{name}.color.png").convert("RGB"), np.float32)[ys, xs]
    part = limb(low["bone"])
    glass = lens.max(1) > 0.5
    near_glass = (rough < 0.52) & (p[:, 1] > p[glass, 1].min() - 0.03)
    pale = (rough > 0.4) & (colour.max(1) > 70) if brim else False
    stray = near_glass & (ahead | pale | (n[:, 2] < 0.15))
    arm = np.isin(part[T[face, 0]], (1, 2))
    low_arm = p[arm, 1].min()
    stray |= ~arm & (np.abs(p[:, 0]) > 0.15) & (rough > 0.5) & (rough < 0.65) & (p[:, 1] > low_arm - 0.15) & (p[:, 1] < low_arm + 0.2)
    known = (seen > 0.5) & ~stray
    mask = ~known & (p[:, 2] > np.median(p[glass, 2]) + 0.03) & (p[:, 1] < p[glass, 1].min()) & (p[:, 1] > p[glass, 1].min() - 0.15) & (brim is None)
    rough = fill(p, colour, arm, known & (rough > 0.49), np.flatnonzero(mask), rough)
    rough = fill(p, colour, arm, known & (rough > 0.49) & ~near_glass, np.flatnonzero(~known & ~mask), rough)

    for i, (shine, _) in enumerate(LOOKS[name]["lens"]):
        k = np.where(seen < 0.5, lens[:, i], 0)
        rough = rough * (1 - k) + shine * k
    maps = np.zeros((SIZE, SIZE, 4), np.float32)
    maps[ys, xs] = np.c_[local, rough]
    big = pad(maps, ok)
    save(f"{out}/{name}{tag}.normal.png", big[..., :3], big[..., 3], 0)
    half = shrink(maps, ok)

    for path, r in ((f"{out}/{name}{tag}.normal.jpg", half[..., 3]), (f"{out}/z/{name}{tag}.normal.jpg", None)):
        for quality in range(92, 60, -2):
            save(path, half[..., :3], r, quality)

            if os.path.getsize(path) <= LIMIT:
                break

    print("jpg quality", quality, os.path.getsize(f"{out}/{name}{tag}.normal.jpg"), flush=True)

    if os.environ.get("AO", "1") == "1":
        few = (ys % 2 == 0) & (xs % 2 == 0)
        _, near = cKDTree(np.c_[P, N * 0.03]).query(np.c_[s["P"], s["N"] * 0.03], workers=6)
        o = occlusion(skin[few], calm[few], s["P"], s["I"], part[near], part[T[face[few], 0]])
        m = np.zeros((SIZE // 2, SIZE // 2), np.float32)
        have = np.zeros_like(m, bool)
        m[ys[few] // 2, xs[few] // 2], have[ys[few] // 2, xs[few] // 2] = o, True
        w = blur(have.astype(np.float32), 1.0)
        m = np.where(have, blur(m * have, 1.0) / np.maximum(w, 1e-3), 0)
        m = cv2.warpAffine(pad(m, have), np.float32([[2, 0, 0.0], [0, 2, 0.0]]), (SIZE, SIZE), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        print("ao 5/25/50", np.percentile(o, [5, 25, 50]).round(2), flush=True)
        Image.fromarray(np.uint8(np.clip(m * 255 + 0.5, 0, 255))).save(f"{out}/{name}{tag}.ao.png")

    if os.environ.get("DUMP"):
        np.savez(os.environ["DUMP"], P=P, N=N, uv=uv, T=T, rough=big[..., 3])


if __name__ == "__main__":
    main()
