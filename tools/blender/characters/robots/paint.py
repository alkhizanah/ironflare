import io
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
import swat_paint as sp

WORK, NAME, OUT = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
SOLDIER = here.parents[3] / "src/client/assets/characters/soldier.glb"
OUT.mkdir(parents=True, exist_ok=True)
raw = np.load(WORK / f"{NAME}.npz")
meta = json.loads((WORK / f"{NAME}.json").read_text())
P, tri, uv = raw["P"].astype(np.float32), raw["tri"], raw["uv"].copy()
uv[:, 1] = 1 - uv[:, 1]
nrm = raw["nrm"].astype(np.float32)
part = raw["part"]
size = raw["ao"].shape[0]
corners = np.arange(len(uv)).reshape(-1, 3)
smooth, fbm, vnoise = sp.smooth, sp.fbm, sp.vnoise
ARMOUR, GUN, STEEL, RUBBER, ACCENT, LENS, FRAME, ENAMEL, TITANIUM, EPDM, GRAPHITE, SIGNAL, CHROME, ASH, LOOM, CARBON = range(16)
LOOK = meta["look"]
info = meta["parts"]


def mix(a, b, k):
    return a + (b - a) * np.asarray(k, np.float32)[:, None]


def rgb(c):
    return np.array(c, np.float32) / 255


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def dip(d, w):
    return np.exp(-((d / w) ** 4))


def step(d, s):
    return 1 - smooth(-s, s, d)


def boxsdf(x, y, a, c, r=0.0):
    qx, qy = np.abs(x) - a + r, np.abs(y) - c + r

    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def dots(rows):
    points, turns = [], []

    for r in rows:
        a, c = r[1:4], r[4:7]
        n = max(2, int(np.linalg.norm(c - a) / 0.0015))
        points.append(a + (c - a) * np.linspace(0, 1, n)[:, None])
        turns.append(np.full(n, r[7]))

    return np.concatenate(points), np.concatenate(turns)


tid, bary = sp.raster(uv, corners, size)
cov = np.flatnonzero(tid.ravel() >= 0)
f = tid.ravel()[cov]
b = bary.reshape(-1, 2)[cov]
w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
pos = (P[tri[f]] * w[..., None]).sum(1)
nor = unit((nrm[corners[f]] * w[..., None]).sum(1))
own = part[f]
mat = raw["mats"][own]
shade = np.clip(raw["ao"].astype(np.float32).ravel()[cov], 0, 1)
near, rim, pit = (np.ones(len(pos), np.float32) for _ in range(3))
away = np.zeros((len(pos), 3), np.float32)
bend = np.zeros(len(pos), np.float32)

for i in np.unique(own):
    sel = np.flatnonzero(own == i)
    e = raw["edges"][raw["edges"][:, 0] == i]

    for kind, rows in (("near", e[e[:, 7] > 12]), ("rim", e[e[:, 7] > 40]), ("pit", e[e[:, 7] < -20])):
        if not len(rows):
            continue

        cloud, turn = dots(rows)
        d, k = cKDTree(cloud).query(pos[sel], workers=6)

        if kind == "near":
            near[sel], bend[sel] = d, turn[k]
        elif kind == "rim":
            rim[sel], away[sel] = d, pos[sel] - cloud[k]
        else:
            pit[sel] = d

away = unit(away - nor * (away * nor).sum(1, keepdims=True))
hollow = np.zeros(len(pos), np.float32)
ink = np.zeros((len(pos), 4), np.float32)
line, wear, dirt = (np.array([p[k] for p in info], np.float32)[own] for k in ("line", "wear", "dirt"))
on = line > 0
d = rim - line
groove = dip(d, 0.0011) * on
eps = 0.0003
slope = away * ((dip(d - eps, 0.0011) - dip(d + eps, 0.0011)) / (2 * eps) * 0.0011 * on)[:, None]


def height(D, x, y):
    kind, (a, c), h = D["kind"], D["size"], D["depth"]

    if kind == "bolt":
        q = np.hypot(x, y)
        hexa = np.maximum(np.abs(x) * 0.866 + np.abs(y) * 0.5, np.abs(y))

        return h * (step(q - a * 0.98, 0.0005) - 1.9 * step(hexa - a * 0.52, 0.0004)) - h * dip(q - a * 1.22, a * 0.16)

    if kind == "slot":
        return -h * step(boxsdf(x, y, a, c, min(a, c) * 0.7), 0.0006)

    if kind == "cut":
        return -h * step(boxsdf(x, y, a, c), 0.0006)

    if kind == "vent":
        edge = boxsdf(x, y, a, c, 0.003)
        t = (y + c) / (2 * c / D.get("slats", 4))
        saw = t - np.floor(t)

        return step(edge, 0.0006) * (-h * (0.35 + 0.65 * smooth(0.12, 0.5, saw) * (1 - smooth(0.86, 1.0, saw)))) + h * 0.35 * dip(edge - 0.0022, 0.0014)

    if kind == "panel":
        edge = boxsdf(x, y, a, c, 0.004)

        return h * step(edge, 0.0008) - h * 0.8 * dip(edge - 0.0016, 0.0008)

    return np.zeros_like(x)


for D in meta["decals"]:
    at, n, up = (np.array(D[k], np.float32) for k in ("at", "n", "up"))
    up = np.array((0, 0, 1), np.float32) if abs(up @ n) > 0.95 else up
    u = unit(np.cross(up, n))
    v = np.cross(n, u)
    band = D["kind"] == "band"
    reach = max(D["size"]) * 1.6 + 0.004
    q = pos - at
    x, y = q @ u, q @ v
    sel = np.flatnonzero((own == D["part"]) & (np.abs(x) < reach) & (np.abs(y) < reach) & (np.abs(q @ n) < (0.4 if band else 0.03)) & (nor @ n > (-2 if band else 0.35)))
    x, y = x[sel], y[sel]
    a, c = D["size"]

    if band:
        ink[sel, 0] = np.maximum(ink[sel, 0], step(boxsdf(x, y, a, c), 0.0005))
        continue

    e = 0.00025
    gx = (height(D, x + e, y) - height(D, x - e, y)) / (2 * e)
    gy = (height(D, x, y + e) - height(D, x, y - e)) / (2 * e)
    m = nor[sel]
    slope[sel] += (u - m * (m @ u)[:, None]) * gx[:, None] + (v - m * (m @ v)[:, None]) * gy[:, None]
    hollow[sel] = np.maximum(hollow[sel], np.clip(-height(D, x, y) / D["depth"], 0, 1))

    if D["kind"] == "vent":
        ink[sel, 1] = np.maximum(ink[sel, 1], step(boxsdf(x, y, a, c, 0.003), 0.0005))
    elif D["kind"] == "bolt":
        ink[sel, 2] = np.maximum(ink[sel, 2], step(np.hypot(x, y) - a, 0.0004))
    elif D["kind"] in ("slot", "cut"):
        ink[sel, 3] = np.maximum(ink[sel, 3], step(boxsdf(x, y, a, c), 0.0005))

rng = np.random.default_rng(5)
sheet = Image.new("L", (size, size), 0)
pen = ImageDraw.Draw(sheet)

for _ in range(2600):
    x, y = rng.uniform(0, size, 2)
    a = rng.normal(0.7, 0.55)
    r = rng.gamma(2.0, 11)
    pen.line((x, y, x + math.cos(a) * r, y + math.sin(a) * r), fill=int(rng.uniform(60, 230)), width=1)

cut = np.asarray(sheet, np.float32).ravel()[cov] / 255
big, mid, fine = fbm(pos, 5.0, 3, 3), fbm(pos, 22.0, 9, 4), fbm(pos, 120.0, 21, 3)
tiny = vnoise(pos, 620.0, 33)
hang = np.array([p["bone"].startswith(("DEF-upper", "DEF-fore", "DEF-hand")) for p in info])[own]
streak = np.where(hang, fbm(pos, (9.0, 95.0, 95.0), 43, 3), fbm(pos, (95.0, 9.0, 95.0), 41, 3))
cave = 1 - smooth(0.25, 0.8, shade)
edge = np.clip((np.abs(bend) - 24) / 42, 0.0, 1.0)
bite = 0.0052 * wear * edge * (0.25 + 1.9 * smooth(0.38, 0.72, mid * 0.65 + fine * 0.35))
chip = smooth(0.0, 0.0007, bite - near)
halo = smooth(0.0, 0.0007, bite + 0.0009 - near)
spot = smooth(0.735, 0.775, fine * 0.62 + mid * 0.38) * wear * 0.9 * (1 - cave)
base = np.zeros((len(pos), 3), np.float32)
rough = np.zeros(len(pos), np.float32)
bare, primer = rgb((150, 151, 150)), rgb((74, 66, 58))


def paint(sel, color, r, chips=1.0, under=bare, vary=0.1, scratch=0.35):
    c = np.broadcast_to(rgb(color), (len(sel), 3)).copy()
    c *= (1 + vary * (big[sel] - 0.5) * 2 + 0.05 * (mid[sel] - 0.5) * 2 + 0.035 * (tiny[sel] - 0.5) * 2)[:, None]
    c = mix(c, c * rgb((214, 209, 199)), 0.55 * smooth(0.5, 0.75, streak[sel]))
    c = mix(c, c * 1.1 + 0.02, 0.6 * edge[sel] * (1 - smooth(0.0015, 0.012, near[sel])) * (1 - chip[sel]))
    q = r + 0.1 * (mid[sel] - 0.5) + 0.07 * (tiny[sel] - 0.5)
    c = mix(c, c * 0.62 + 0.05, cut[sel] * scratch * smooth(0.42, 0.6, mid[sel]))
    c = mix(c, primer * (0.8 + 0.4 * fine[sel])[:, None], np.clip(np.maximum(halo[sel], spot[sel] * 1.2), 0, 1) * chips * 0.85)
    m = np.clip(np.maximum(chip[sel], smooth(0.5, 0.9, spot[sel]) * 0.8), 0, 1) * chips
    c = mix(c, under * (0.75 + 0.5 * tiny[sel])[:, None], m)

    return c, q + (0.5 - q) * m


for m, args in (
    (ARMOUR, (LOOK["armour"], 0.62, 1.0, bare, 0.09, 0.45)),
    (GUN, (LOOK["gun"], 0.56, 0.75, rgb((128, 131, 134)), 0.12, 0.4)),
    (ACCENT, (LOOK["accent"], 0.58, 0.9, bare, 0.1, 0.4)),
    (FRAME, (LOOK["frame"], 0.62, 0.5, rgb((108, 110, 112)), 0.14, 0.25)),
):
    sel = np.flatnonzero(mat == m)
    base[sel], rough[sel] = paint(sel, *args)

alloy = rgb((133, 134, 137))

for m, args in (
    (ENAMEL, ((90, 91, 93), 0.38, 0.8, alloy, 0.08, 0.4)),
    (ASH, ((139, 140, 143), 0.4, 0.8, alloy, 0.07, 0.4)),
    (GRAPHITE, ((56, 57, 59), 0.37, 0.7, alloy, 0.1, 0.4)),
    (SIGNAL, ((255, 101, 14), 0.42, 0.35, rgb((108, 109, 111)), 0.06, 0.15)),
):
    sel = np.flatnonzero(mat == m)
    base[sel], rough[sel] = paint(sel, *args)

lengthwise = lambda p, h: np.where(h[:, None], p * np.array((22, 900, 900), np.float32), p * np.array((900, 22, 900), np.float32))
grain = vnoise(lengthwise(pos, hang), 1.0, 81)
coarse = vnoise(lengthwise(pos, hang) * 0.31, 1.0, 83)

for m, color, r in ((TITANIUM, (108, 109, 112), 0.36), (CHROME, (146, 147, 150), 0.33)):
    sel = np.flatnonzero(mat == m)
    brushed = 0.6 * grain[sel] + 0.4 * coarse[sel] - 0.5
    c = rgb(color) * (1 + 0.24 * brushed + 0.1 * (mid[sel] - 0.5))[:, None]
    c = mix(c, c * 1.22 + 0.02, 0.7 * edge[sel] * (1 - smooth(0.0008, 0.005, near[sel])))
    base[sel] = mix(c, rgb((58, 54, 50)), 0.45 * cave[sel] * dirt[sel])
    rough[sel] = r + 0.2 * brushed + 0.08 * (fine[sel] - 0.5) + 0.12 * cut[sel]

sel = np.flatnonzero(mat == EPDM)
base[sel] = rgb((33, 33, 34)) * (0.86 + 0.24 * mid[sel] + 0.12 * tiny[sel])[:, None]
rough[sel] = 0.66 + 0.12 * (mid[sel] - 0.5)
sel = np.flatnonzero(mat == LOOM)
q = pos[sel]
braid = np.sin((q[:, 0] + q[:, 1] * 1.6 + q[:, 2]) * 2100) * np.sin((q[:, 0] - q[:, 1] * 1.6 + q[:, 2]) * 2100)
base[sel] = rgb((49, 50, 51)) * (1 + 0.28 * braid + 0.16 * (mid[sel] - 0.5))[:, None]
rough[sel] = 0.5 - 0.08 * braid
sel = np.flatnonzero(mat == CARBON)
q = pos[sel]
s, t = q[:, 0] / 0.0032, (q[:, 1] - 0.6 * q[:, 2]) / 0.0032
over = ((np.floor(s) + np.floor(t)) % 4 < 2).astype(np.float32)
thread = np.where(over > 0, np.sin(s * 14), np.sin(t * 14))
c = rgb((63, 64, 66)) * (0.86 + 0.3 * over + 0.05 * thread + 0.14 * (mid[sel] - 0.5))[:, None]
c = mix(c, c * 0.62 + 0.05, cut[sel] * 0.4)
base[sel] = mix(c, rgb((116, 114, 110)), 0.6 * edge[sel] * (1 - smooth(0.0006, 0.0035, near[sel])))
rough[sel] = 0.42 + 0.1 * (over - 0.5) + 0.1 * (fine[sel] - 0.5)
sel = np.flatnonzero((mat == ARMOUR) & (ink[:, 0] > 0))
c, q = paint(sel, LOOK["accent"], 0.58, 0.9)
k = ink[sel, 0] * (1 - smooth(0.62, 0.68, mid[sel] * 0.6 + fine[sel] * 0.4))
base[sel], rough[sel] = mix(base[sel], c, k), rough[sel] + (q - rough[sel]) * k
sel = np.flatnonzero(mat == STEEL)
ringed = vnoise(pos[sel], (420.0, 900.0, 420.0), 61)
oil = np.clip(smooth(0.5, 0.72, mid[sel]) * 0.55 + 0.6 * cave[sel], 0, 0.9)
base[sel] = mix(rgb((132, 134, 137)) * (0.82 + 0.2 * ringed + 0.12 * (mid[sel] - 0.5))[:, None], rgb((52, 44, 36)), oil)
rough[sel] = 0.43 + 0.1 * ringed - 0.05 * oil + 0.1 * (fine[sel] - 0.5)
sel = np.flatnonzero(mat == RUBBER)
base[sel] = rgb((31, 31, 33)) * (0.85 + 0.35 * mid[sel] + 0.15 * tiny[sel])[:, None]
base[sel] = mix(base[sel], rgb((70, 68, 64)), 0.35 * smooth(0.55, 0.8, fine[sel]))
rough[sel] = 0.8 + 0.1 * (mid[sel] - 0.5)
sel = np.flatnonzero(mat == LENS)
base[sel] = rgb((116, 62, 14)) * (0.8 + 0.4 * fine[sel])[:, None]
rough[sel] = 0.4
hard = (mat != LENS).astype(np.float32)
base = mix(base, rgb((14, 14, 15)), ink[:, 1] * (0.25 + 0.75 * hollow) * hard)
rough = np.where(ink[:, 1] > 0.5, 0.7, rough)
base = mix(base, rgb((92, 93, 94)) * (0.8 + 0.4 * fine)[:, None], ink[:, 2] * 0.85)
rough = rough + (0.52 - rough) * ink[:, 2]
base = mix(base, rgb((16, 16, 17)), ink[:, 3] * hollow * 0.92)
base = mix(base, rgb((22, 20, 18)), groove * 0.82)
own_kind = mat >= ENAMEL
soot = np.clip(cave * 0.75 + 0.5 * (1 - smooth(0.0, 0.006, pit)) + 0.35 * dip(d, 0.004) * on * smooth(0.4, 0.7, fine), 0, 1) * dirt * hard
dust = rgb(LOOK["dirt"])
grime = mix(np.broadcast_to(rgb((30, 26, 22)), base.shape), dust, smooth(0.35, 0.7, fine) * 0.6)
base = mix(base, grime, 0.62 * soot * (0.45 + 0.8 * mid))
rough = rough + (0.84 - rough) * 0.6 * soot
low = (1 - smooth(0.0, 0.42, pos[:, 1])) * np.where(own_kind, 0.45, 1) * smooth(0.34, 0.66, mid * 0.55 + fine * 0.45) * hard
flat = smooth(0.35, 0.95, nor[:, 1]) * smooth(0.45, 0.72, mid) * (~hang) * hard
veil = np.clip(0.62 * low + 0.34 * flat, 0, 0.8) * dirt * (1 - 0.5 * (mat == STEEL))
base = mix(base, dust * (0.85 + 0.4 * tiny)[:, None], veil)
rough = rough + (0.9 - rough) * veil
occ = 0.42 + 0.58 * smooth(0.02, 0.92, shade)
base *= np.where(hard > 0, occ * (1 - 0.35 * hollow), 1)[:, None]
base = np.clip(base, 0.012, 0.93)
rough = np.clip(rough, 0.36, 0.95)
wave = np.stack([vnoise(pos + o, 34.0, 71) - vnoise(pos - o, 34.0, 71) for o in np.eye(3, dtype=np.float32) * 0.004], 1)
wave -= nor * (wave * nor).sum(1, keepdims=True)
fresh = unit(unit(nor - slope) - wave * np.where((mat == ARMOUR) | (mat == GUN), 0.055, 0.0)[:, None])
q0, e1, e2 = P[tri[:, 0]], P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]
t0, t1, t2 = (uv[corners[:, k]].astype(np.float32) for k in range(3))
face = unit(np.cross(e1, e2))
d1, d2 = t1 - t0, t2 - t0
area = np.maximum((np.cross(e1, e2) * face).sum(1), 1e-14)[:, None]
grads = [(np.cross(e2, face) * d1[:, k : k + 1] + np.cross(face, e1) * d2[:, k : k + 1]) / area for k in (0, 1)]
tilt = []

for g in grads:
    g = unit(g)[f]
    g = unit(g - nor * (g * nor).sum(1, keepdims=True))
    tilt.append((fresh * g).sum(1))

tilt = np.stack(tilt, 1)
tilt *= np.minimum(1, 0.9 / np.maximum(np.linalg.norm(tilt, axis=1), 1e-6))[:, None]


def spread(values):
    canvas = np.zeros((size * size, 3), np.float32)
    canvas[cov] = values
    canvas = canvas.reshape(size, size, 3)
    cover = (tid >= 0).astype(np.float32)
    grown = sp.pull_push(canvas * cover[..., None], cover)

    return Image.fromarray((np.clip(canvas + grown * (1 - cover[..., None]), 0, 1) * 255 + 0.5).astype(np.uint8))


albedo = spread(base)
relief = spread(np.concatenate((tilt * 0.5 + 0.5, rough[:, None]), 1))
albedo.save(WORK / f"{NAME}_base.png")
relief.save(WORK / f"{NAME}_relief.png")
buf = io.BytesIO()
albedo.save(buf, "JPEG", quality=92, subsampling=0, optimize=True)
picture = buf.getvalue()
jpeg = dict(quality=92, subsampling=0, optimize=True, progressive=True)
relief.save(OUT / f"{NAME}.normal.jpg", **jpeg)
relief.resize((1024, 1024), Image.LANCZOS).save(OUT / f"{NAME}.phone.normal.jpg", **jpeg)


def about(values):
    image, weight = np.zeros(size * size, np.float32), np.zeros(size * size, np.float32)
    image[cov], weight[cov] = values, 1
    image, weight = image.reshape(size, size), weight.reshape(size, size)
    x, y = np.clip((uv * size).astype(int), 0, size - 1).T
    total, mass = np.zeros(len(uv)), np.zeros(len(uv))

    for i in range(-4, 5, 2):
        for j in range(-4, 5, 2):
            r, c = np.clip(y + i, 0, size - 1), np.clip(x + j, 0, size - 1)
            total += image[r, c] * weight[r, c]
            mass += weight[r, c]

    return total / np.maximum(mass, 1e-6)


contact = np.clip(about(shade), 0, 1) ** 0.6
glaze = np.clip(about(rough), 0.36, 0.95)
names = list(raw["names"])
doc, blob = sp.read(str(SOLDIER))
joints = [doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]]
left = np.array([joints.index(n) for n in names])
right = np.array([joints.index(n[:-2] + ".R" if n.endswith(".L") else n) for n in names])
B, W = raw["B"], raw["W"]


def collect(faces, flip, P=P):
    turn = slice(None, None, -1 if flip else 1)
    c, vert = corners[faces][:, turn].ravel(), tri[faces][:, turn].ravel()
    sign = np.array((-1 if flip else 1, 1, 1), np.float32)
    J, V = np.zeros((len(c), 4), np.uint8), np.zeros((len(c), 4), np.float32)
    J[:, :2] = (right if flip else left)[B[vert]]
    V[:, :2] = W[vert]
    J[V == 0] = 0
    tint = np.stack((contact[c], contact[c], contact[c], glaze[c]), 1)

    return dict(POSITION=P[vert] * sign, NORMAL=nrm[c] * sign, TEXCOORD_0=uv[c].astype(np.float32), COLOR_0=tint.astype(np.float32), JOINTS_0=J, WEIGHTS_0=V)


def joined(faces, P=P):
    a = collect(faces, False, P)
    twin = collect(faces[raw["twice"][part[faces]]], True, P)

    return {k: np.concatenate((a[k], twin[k])) for k in a}


def weld(data):
    key = np.concatenate((np.round(data["POSITION"] * 20000), np.round(data["NORMAL"] * 60), np.round(data["TEXCOORD_0"] * 8192), data["JOINTS_0"], np.round(data["WEIGHTS_0"] * 100)), 1).astype(np.int64)
    _, first, index = np.unique(key, axis=0, return_index=True, return_inverse=True)

    return {k: v[first] for k, v in data.items()}, index.ravel()


def save(path, data, index, image):
    keep = json.loads(json.dumps(doc))
    keep.pop("animations", None)
    out, views, acc = bytearray(), [], []

    def view(data, **more):
        while len(out) % 4:
            out.append(0)

        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(data), **more})
        out.extend(data)

        return len(views) - 1

    def push(array, kind, comp, target, **more):
        acc.append({"bufferView": view(array.tobytes(), **({"target": target} if target else {})), "componentType": comp, "count": len(array), "type": kind, **more})

        return len(acc) - 1

    at = data["POSITION"].astype("<f4")
    attrs = {
        "POSITION": push(at, "VEC3", 5126, 34962, min=at.min(0).tolist(), max=at.max(0).tolist()),
        "NORMAL": push(unit(data["NORMAL"]).astype("<f4"), "VEC3", 5126, 34962),
        "TEXCOORD_0": push(data["TEXCOORD_0"].astype("<f4"), "VEC2", 5126, 34962),
        "COLOR_0": push((np.clip(data["COLOR_0"], 0, 1) * 65535 + 0.5).astype("<u2"), "VEC4", 5123, 34962, normalized=True),
        "JOINTS_0": push(data["JOINTS_0"].astype("u1"), "VEC4", 5121, 34962),
        "WEIGHTS_0": push(data["WEIGHTS_0"].astype("<f4"), "VEC4", 5126, 34962),
    }
    faces = push(index.astype("<u2").reshape(-1), "SCALAR", 5123, 34963)
    old = doc["accessors"][doc["skins"][0]["inverseBindMatrices"]]
    start = doc["bufferViews"][old["bufferView"]].get("byteOffset", 0) + old.get("byteOffset", 0)
    keep["skins"][0]["inverseBindMatrices"] = push(np.frombuffer(bytes(blob[start : start + 64 * old["count"]]), "<f4").reshape(-1, 16), "MAT4", 5126, None)
    keep["meshes"] = [{"name": NAME, "primitives": [{"attributes": attrs, "indices": faces, "material": 0}]}]
    surface = {"metallicFactor": 0, "roughnessFactor": 0.85}
    keep["materials"] = [{"doubleSided": True, "name": "robot", "pbrMetallicRoughness": surface}]

    if image is not None:
        keep["images"] = [{"bufferView": view(image), "mimeType": "image/jpeg", "name": "body"}]
        keep["samplers"] = [{"magFilter": 9729, "minFilter": 9987}]
        keep["textures"] = [{"sampler": 0, "source": 0}]
        surface["baseColorTexture"] = {"index": 0}

    while len(out) % 4:
        out.append(0)

    keep["accessors"], keep["bufferViews"], keep["buffers"] = acc, views, [{"byteLength": len(out)}]
    text = json.dumps(keep, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    Path(path).write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(out)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + bytes(out))


data, index = weld(joined(np.arange(len(tri))))
save(OUT / f"{NAME}.glb", data, index, picture)
everything = np.concatenate((np.arange(len(tri)), np.flatnonzero(raw["twice"][part])))
seen = np.bincount(f, shade, len(tri)) / np.maximum(np.bincount(f, minlength=len(tri)), 1)
np.savez(WORK / f"{NAME}_faces.npz", open=seen[everything], part=part[everything])

if np.abs(raw["card"] - raw["P"]).max() > 1e-4:
    (WORK / "stand").mkdir(exist_ok=True)
    save(WORK / f"stand/{NAME}.glb", *weld(joined(np.arange(len(tri)), raw["card"].astype(np.float32))), picture)

print("BODY", len(index) // 3, "tris", len(data["POSITION"]), "verts", len(picture) // 1024, "kB, texture filled", round(len(cov) / size**2, 2))
lit = np.flatnonzero(np.array([p["glow"] for p in info])[part])
data, index = weld(joined(lit))
data["POSITION"] = data["POSITION"] + unit(data["NORMAL"]) * 0.0012
save(OUT / f"{NAME}.glow.glb", data, index, None)
print("GLOW", len(index) // 3)
np.eye(3, 4, dtype="<f4")[None].repeat(53, 0).tofile(OUT / f"{NAME}.fit")
