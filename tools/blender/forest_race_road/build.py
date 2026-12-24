import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import paint

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "src/client/assets/props/forest_race_road"
UP = np.array([0.0, 1.0, 0.0])


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


class Mesh:
    def __init__(self):
        self.p, self.n, self.t, self.c, self.i = [], [], [], [], []

    def add(self, pos, normal, uv, tone, tris):
        base = len(self.p)
        self.p += [np.asarray(p, float) for p in pos]
        self.n += [unit(np.asarray(n, float)) for n in normal]
        self.t += list(uv)
        self.c += list(tone)
        self.i += [[base + k for k in tri] for tri in tris]

    @property
    def tris(self):
        return len(self.i)


def png(img, colors=None):
    out = io.BytesIO()
    if colors and img.mode != "P":
        img = img.convert("RGBA").quantize(colors, method=Image.Quantize.FASTOCTREE, dither=0) if img.mode == "RGBA" else img.quantize(colors)
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def glb(path, mesh, image=None, cut=True):
    pos = np.array(mesh.p, "<f4")
    nrm = np.clip(np.round(np.array(mesh.n) * 127), -127, 127).astype("i1")
    nrm = np.hstack([nrm, np.zeros((len(nrm), 1), "i1")])
    uv = np.array(mesh.t, "<f4")
    tone = np.clip(np.array(mesh.c) * 255, 0, 255)
    if tone.ndim == 1:
        tone = np.repeat(tone[:, None], 3, 1)
    col = np.hstack([tone, np.full((len(tone), 1), 255)]).astype("u1")
    idx = np.array(mesh.i, "<u2").reshape(-1)
    parts = [(pos, 5126, "VEC3", 34962), (nrm, 5120, "VEC3", 34962), (uv, 5126, "VEC2", 34962), (col, 5121, "VEC4", 34962), (idx, 5123, "SCALAR", 34963)]
    blob, views, accs = b"", [], []
    for arr, kind, shape, target in parts:
        data = arr.tobytes()
        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target}
        if kind == 5120:
            view["byteStride"] = 4
        acc = {"bufferView": len(views), "componentType": kind, "count": len(arr), "type": shape}
        if kind in (5120, 5121):
            acc["normalized"] = True
        if arr is pos:
            acc["min"], acc["max"] = pos.min(0).tolist(), pos.max(0).tolist()
        views.append(view)
        accs.append(acc)
        blob += data + b"\0" * (-len(data) % 4)
    mat = {"name": "road", "doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
    if cut:
        mat |= {"alphaMode": "MASK", "alphaCutoff": 0.45}
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": path.stem}], "materials": [mat],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}]}
    if image:
        mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
        doc["textures"], doc["samplers"] = [{"sampler": 0, "source": 0}], [{"magFilter": 9729, "minFilter": 9987}]
        doc["images"] = [{"mimeType": "image/png", "bufferView": len(views)}]
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(image)})
        blob += image + b"\0" * (-len(image) % 4)
    doc |= {"bufferViews": views, "accessors": accs, "buffers": [{"byteLength": len(blob)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)


def region(name):
    lo, hi = paint.REGIONS[name]
    return lo / paint.SIZE, hi / paint.SIZE


def trunk(m, height, radius, bend, sides, rings, top=1.0):
    lo, hi = region("bark")
    pos, nrm, uv, tone = [], [], [], []
    for r in range(rings + 1):
        t = r / rings * top
        flare = 1 + 0.55 * max(0, 1 - t * 22)
        rad = radius * (1 - t) ** 0.85 * flare + 0.02
        c = np.array([bend[0] * t * t, height * t - (0.5 if r == 0 else 0), bend[1] * t * t])
        for s in range(sides + 1):
            a = s / sides * 2 * np.pi
            d = np.array([np.cos(a), 0, np.sin(a)])
            pos.append(c + d * rad)
            nrm.append(d + UP * 0.1)
            uv.append((t * 0.98 + 0.01, lo + (hi - lo) * s / sides))
            tone.append(1.0 - 0.38 * t)
    tris = []
    for r in range(rings):
        for s in range(sides):
            a, b = r * (sides + 1) + s, (r + 1) * (sides + 1) + s
            tris += [(a, b, a + 1), (a + 1, b, b + 1)]
    m.add(pos, nrm, uv, tone, tris)


def bough(m, root, yaw, pitch, length, width, name, fold, dark, light, flat=False):
    lo, hi = region(name)
    out = np.array([np.cos(yaw), 0, np.sin(yaw)])
    side = np.array([-np.sin(yaw), 0, np.cos(yaw)])
    along = unit(out * np.cos(pitch) + UP * np.sin(pitch))
    lift = unit(np.cross(side, along))
    lift = lift if lift[1] > 0 else -lift
    half = width / 2
    tip = root + along * length - UP * length * 0.05
    pos, nrm, uv, tone = [], [], [], []
    rows = [(-1, lo), (1, hi)] if flat else [(-1, hi), (0, lo), (1, hi)]
    for s, v in rows:
        drop = -lift * abs(s) * half * np.sin(fold) if not flat else -UP * s * half * np.sin(fold)
        wing = side * s * half * np.cos(fold)
        for u, base in ((0.0, root), (0.985, tip)):
            pos.append(base + wing + drop)
            nrm.append(out * (0.35 + 0.35 * u) + UP * 0.75 + side * s * 0.35)
            uv.append((u, v))
            tone.append(dark + (light - dark) * u)
    tris = [(0, 1, 2), (2, 1, 3)] if flat else [(0, 1, 2), (2, 1, 3), (2, 3, 4), (4, 3, 5)]
    m.add(pos, nrm, uv, tone, tris)


def conifer(seed, height, radius, clear, reach, count, shape, names, level, hue):
    rng = np.random.default_rng(seed)
    m = Mesh()
    bend = rng.normal(0, 0.02, 2) * height
    keep, grow = [(1, 1.0), (0.5, 1.32), (0.26, 1.75)][level]
    trunk(m, height, radius, bend, (7, 5, 3)[level], (6, 3, 2)[level])
    boughs = []
    for k in range(count):
        t = (k + rng.uniform(0, 1)) / count
        y = clear + (0.985 - clear) * t ** 0.92
        sector = 0.80 + 0.26 * np.sin(k * 2.39996 + t * 9 + seed) * np.sin(t * 23 + seed)
        crown = shape(t) * reach * sector * rng.choice([0.52, 0.82, 1.0, 1.0, 1.18]) * rng.uniform(0.86, 1.10)
        yaw = k * 2.39996 + rng.uniform(-0.4, 0.4)
        pitch = -0.42 + 0.80 * t ** 1.5 + rng.uniform(-0.22, 0.20)
        boughs.append((t, y, max(crown, 0.55), yaw, pitch, names[int(rng.random() < 0.35)], rng.uniform(0.70, 1.20)))
    step = max(1, round(1 / keep))
    for k, (t, y, r, yaw, pitch, name, fold) in enumerate(boughs):
        if k % step:
            continue
        root = np.array([bend[0] * y * y, height * y, bend[1] * y * y])
        depth = 0.80 + 0.24 * t
        width = (0.55 + r * 0.80) * grow
        bough(m, root, yaw, pitch, r * (1 + 0.04 * level), min(width, r * 1.75), name, fold, 0.56 * depth, 1.02 * depth)
    if level < 2:
        for k in range((9, 4)[level]):
            y = rng.uniform(clear * 0.45, clear * 1.02)
            root = np.array([0, height * y, 0]) + np.array([bend[0], 0, bend[1]]) * y * y
            bough(m, root, rng.uniform(0, 6.28), rng.uniform(-0.35, 0.05), reach * rng.uniform(0.35, 0.65), reach * 0.24, "snag", 0.5, 0.8, 1.0, True)
    for a in (0, np.pi / 2) if level == 0 else (0.8,):
        top = np.array([bend[0], height * 0.93, bend[1]])
        bough(m, top, a, np.pi / 2 - 0.02, height * 0.085, height * 0.045, "thin", 0.0, 0.95, 1.1)
    m.c = [np.asarray(hue) * c for c in m.c]
    return m


def raster(mesh, tex, right, w, h, aa=3, shade=True):
    p, uv, tone = np.array(mesh.p), np.array(mesh.t), np.array(mesh.c)
    fwd = np.cross(right, UP)
    x, y, z = p @ right, p[:, 1], p @ fwd
    pad = np.ptp(x) * 0.02
    x0, x1, y0, y1 = x.min() - pad, x.max() + pad, max(y.min(), -0.3), y.max() * 1.01
    W, H = w * aa, h * aa
    sx, sy = (x - x0) / (x1 - x0) * W, (1 - (y - y0) / (y1 - y0)) * H
    depth = np.full((H, W), -1e9)
    rgba = np.zeros((H, W, 4))
    a = np.asarray(tex.convert("RGBA")).astype(float)
    th, tw = a.shape[:2]
    nrm = np.array(mesh.n)
    for tri in mesh.i:
        X, Y = sx[tri], sy[tri]
        area = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
        if abs(area) < 1e-6:
            continue
        bx0, bx1 = max(int(X.min()), 0), min(int(X.max()) + 1, W)
        by0, by1 = max(int(Y.min()), 0), min(int(Y.max()) + 1, H)
        if bx0 >= bx1 or by0 >= by1:
            continue
        yy, xx = np.mgrid[by0:by1, bx0:bx1] + 0.5
        l0 = ((Y[1] - Y[2]) * (xx - X[2]) + (X[2] - X[1]) * (yy - Y[2])) / area
        l1 = ((Y[2] - Y[0]) * (xx - X[2]) + (X[0] - X[2]) * (yy - Y[2])) / area
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        L = np.stack([l0, l1, l2], -1)
        d = L @ z[tri]
        t = L @ uv[tri]
        px = a[np.clip((t[..., 1] * th).astype(int), 0, th - 1), np.clip((t[..., 0] * tw).astype(int), 0, tw - 1)]
        hit = inside & (px[..., 3] > 115) & (d > depth[by0:by1, bx0:bx1])
        light = (L @ tone[tri])
        light = light if light.ndim == 3 else light[..., None]
        if shade:
            light = light * (0.80 + 0.20 * np.clip(L @ (nrm[tri] @ fwd), -1, 1))[..., None]
        depth[by0:by1, bx0:bx1][hit] = d[hit]
        rgba[by0:by1, bx0:bx1][hit] = np.dstack([np.clip(px[..., :3] * light, 0, 255), np.full(px.shape[:2], 255.0)])[hit]
    cover = rgba[..., 3:] / 255
    rgb = (rgba[..., :3] * cover).reshape(h, aa, w, aa, 3).sum((1, 3))
    wt = cover.reshape(h, aa, w, aa, 1).sum((1, 3))
    alpha = np.clip(wt / (aa * aa) * 1.35, 0, 1) * 255
    img = Image.fromarray(np.dstack([rgb / np.maximum(wt, 1e-6), alpha]).astype(np.uint8), "RGBA")
    return paint.bleed(img), (x0, x1, y0, y1)


def hull(img, columns=1):
    a = np.asarray(img)[..., 3] > 60
    h, w = a.shape
    pts = []
    for v0, v1 in ((0.0, 0.12), (0.12, 0.42), (0.42, 0.80), (0.80, 1.0)):
        rows = a[int(v0 * h):max(int(v1 * h), int(v0 * h) + 1)]
        xs = np.where(rows.any(0))[0]
        lo, hi = (xs.min() / w, (xs.max() + 1) / w) if len(xs) else (0.45, 0.55)
        pts.append((v0, v1, lo, hi))
    left = [(pts[0][2], 0.0)] + [(min(pts[k][2], pts[k + 1][2]) if k + 1 < 4 else pts[k][2], pts[k][1]) for k in range(4)]
    right = [(pts[0][3], 0.0)] + [(max(pts[k][3], pts[k + 1][3]) if k + 1 < 4 else pts[k][3], pts[k][1]) for k in range(4)]
    return left, right


def inset(first, knots):
    first = np.where(np.isfinite(first), first, 1e9)
    edge = np.minimum(np.append(first, 1e9), np.insert(first, 0, 1e9))
    x = np.array([edge[int(knots[max(k - 1, 0)]):int(knots[min(k + 1, len(knots) - 1)]) + 1].min() for k in range(len(knots))])
    spans = [np.arange(int(a), int(b) + 1) for a, b in zip(knots, knots[1:])]
    for _ in range(40):
        for k in range(len(knots)):
            best = 1e9
            for q in (k - 1, k):
                if 0 <= q < len(spans):
                    v = spans[q]
                    f = (v - v[0]) / (v[-1] - v[0])
                    own, other = (f, x[k - 1]) if q == k - 1 else (1 - f, x[k + 1])
                    seen = own > 1e-6
                    best = min(best, ((edge[v][seen] - (1 - own[seen]) * other) / own[seen]).min())
            x[k] += 0.5 * (best - x[k])
    for k, v in enumerate(spans):
        f = (v - v[0]) / (v[-1] - v[0])
        over = ((1 - f) * x[k] + f * x[k + 1] - edge[v]).max()
        if over > 0:
            x[k] -= over
            x[k + 1] -= over
    return x


def outline(img, rows):
    a = np.asarray(img)[..., 3] > 60
    h, w = a.shape
    first = np.array([np.where(r)[0].min() if r.any() else np.inf for r in a])
    last = np.array([w - 1 - np.where(r)[0].max() if r.any() else np.inf for r in a])
    knots = np.linspace(np.where(a.any(1))[0].min(), h, rows).round()
    left, rite = inset(first, knots) / w, 1 - inset(last, knots) / w
    return [(max(u, 0.0), v / h) for u, v in zip(left, knots)], [(min(u, 1.0), v / h) for u, v in zip(rite, knots)]


def card(m, img, box, right, at, scale, rect, tone, simple=False, rows=0):
    x0, x1, y0, y1 = box
    fwd = np.cross(right, UP)
    fitted = rows
    left, rite = outline(img, fitted) if fitted else hull(img)
    rows = range(fitted) if fitted else [0, 2, 4] if simple else [0, 1, 2, 3, 4]
    if simple:
        widen = min(left[2][0], left[1][0]), max(rite[2][0], rite[1][0])
        left[2], rite[2] = (widen[0], left[2][1]), (widen[1], rite[2][1])
    pos, nrm, uv, col = [], [], [], []
    for k in rows:
        for (u, v), s in ((left[k], -1), (rite[k], 1)):
            pos.append(at + right * (x0 + (x1 - x0) * u) * scale + UP * (y1 + (y0 - y1) * v) * scale)
            nrm.append(right * s * 0.45 + UP * 0.7 + fwd * 0.35)
            uv.append((rect[0] + (rect[2] - rect[0]) * u, rect[1] + (rect[3] - rect[1]) * v))
            col.append(tone)
    n = len(rows)
    tris = [t for k in range(n - 1) for t in ((k * 2, k * 2 + 2, k * 2 + 1), (k * 2 + 1, k * 2 + 2, k * 2 + 3))]
    m.add(pos, nrm, uv, col, tris)


SPRUCE = lambda t: (1 - t) ** 0.78 * (0.62 + 0.38 * min(1, t * 6)) + 0.03
PINE = lambda t: (0.45 + 0.75 * np.sin(np.pi * min(1, t * 1.05) ** 0.8)) * (1 - t * 0.55)
YOUNG = lambda t: (1 - t) ** 0.95 + 0.04
STAND = [(1.0, 1.0, 0.96), (0.86, 0.95, 0.98), (1.08, 1.04, 0.89), (0.94, 1.0, 0.93), (0.80, 0.88, 0.87)]
cards = {}
TREES = {
    "fir": dict(seed=11, height=25.0, radius=0.29, clear=0.13, reach=5.0, count=155, shape=SPRUCE, names=("full", "thin"), hue=(0.93, 1.0, 0.98)),
    "scotch": dict(seed=29, height=23.0, radius=0.27, clear=0.40, reach=4.5, count=117, shape=PINE, names=("thin", "full"), hue=(1.03, 1.0, 0.91)),
    "sapling": dict(seed=41, height=8.0, radius=0.11, clear=0.06, reach=1.75, count=46, shape=YOUNG, names=("full", "thin"), hue=(1.0, 1.04, 0.88)),
}


def vivid(img, gain=1.08):
    a = np.asarray(img).astype(float)
    seen = a[..., 3] > 100
    mean = a[seen][:, :3].mean(0)
    rgb = np.clip(mean + (a[..., :3] - mean) * gain, 6, 255)
    return paint.bleed(Image.fromarray(np.dstack([rgb, a[..., 3]]).astype(np.uint8), "RGBA"))


def tiles(shots):
    strip = Image.new("RGBA", (256 * len(shots), 512), (0, 0, 0, 0))
    for k, s in enumerate(shots):
        strip.paste(vivid(s[1]), (256 * k, 0))
    strip = strip.quantize(128, method=Image.Quantize.FASTOCTREE, dither=0)
    return [strip.crop((256 * k, 0, 256 * k + 256, 512)) for k in range(len(shots))]


def join(parts):
    out = Image.new("P", (256 * len(parts), 512))
    out.putpalette(parts[0].palette.getdata()[1], parts[0].palette.mode)
    for k, part in enumerate(parts):
        out.paste(part, (256 * k, 0))
    return out


def facing(name, img, box):
    m = Mesh()
    card(m, img, box, np.array([1.0, 0, 0]), np.zeros(3), 1, (0, 0, 1, 1), 1.0, rows=7)
    glb(OUT / f"{name}.distant.glb", m)


def group(name, m, sheet):
    img, box = raster(m, sheet, np.array([1.0, 0, 0]), 384, 512, 3, False)
    flat = Mesh()
    for right in (np.array([1.0, 0, 0]), np.array([0, 0, -1.0])):
        card(flat, img, box, right, np.zeros(3), 1, (0, 0, 1, 1), 1.0, rows=6)
    glb(OUT / f"{name}.impostor.glb", flat, png(img, 128))
    facing(name, img, box)


def tree(name, tex, shots):
    spec = TREES[name]
    levels = [conifer(level=l, **spec) for l in range(1 if name == "sapling" else 2)]
    if name == "sapling":
        shots.append((name, *raster(levels[0], tex, np.array([1.0, 0, 0]), 256, 512, 2)))
        return levels
    glb(OUT / f"{name}.glb", levels[0], png(tex, 128))
    for l in range(1, len(levels)):
        glb(OUT / f"{name}.lod{l}.glb", levels[l])
    flat = Mesh()
    img, box = raster(levels[0], tex, np.array([1.0, 0, 0]), 256, 512, 2)
    shots.append((name, img, box))
    for right in (np.array([1.0, 0, 0]), np.array([0, 0, 1.0])):
        card(flat, img, box, right, np.zeros(3), 1, (0, 0, 1, 1), 1.0, rows=7)
    cards[name] = flat
    facing(name, img, box)
    step = f"{0.025 * spec['height'] / 25:.5f} " if len(levels) > 1 else ""
    (OUT / f"{name}.lods").write_text(f"foliage {step}impostor 345 distant 108\n")
    p = np.array(levels[0].p)
    print(name, [l.tris for l in levels], flat.tris, "min", p.min(0).round(3), "max", p.max(0).round(3))
    return levels


def copse(name, seed, shots, trees, spread, faces):
    rng = np.random.default_rng(seed)
    firs, tall, young = ([s for s in shots if s[0] == n] for n in ("fir", "scotch", "sapling"))
    pick = [firs[0], tall[0], firs[0], young[0]]
    sheet = join([next(f for f, s in zip(faces, shots) if s is p) for p in pick])
    m = Mesh()
    for i in range(trees * 2):
        low = i >= trees
        k = 3 if low else int(rng.integers(3))
        a = np.pi / 4 + rng.uniform(-0.25, 0.25)
        at = np.array([(i % trees + 0.5 + 0.5 * low) / trees * 2 - 1 + rng.uniform(-0.08, 0.08), 0, rng.uniform(-1, 1)]) * np.array([spread[0], 0, spread[1]])
        size = rng.uniform(0.75, 1.25) if low else rng.uniform(0.62, 1.12)
        tone = np.array(STAND[i % len(STAND)]) * (rng.uniform(0.62, 0.80) if low else rng.uniform(0.78, 1.04))
        for turn in (0,) if low else (0, np.pi / 2):
            yaw = rng.uniform(-0.4, 0.4) if low else a + turn
            right = np.array([np.cos(yaw), 0, np.sin(yaw)])
            card(m, pick[k][1], pick[k][2], right, at - UP * 0.8, size, (k / 4, 0, (k + 1) / 4, 1), tone, True)
    glb(OUT / f"{name}.glb", m, png(sheet))
    group(name, m, sheet)
    (OUT / f"{name}.lods").write_text("foliage impostor 160 distant 80\n")
    p = np.array(m.p)
    print(name, m.tris, "min", p.min(0).round(3), "max", p.max(0).round(3))
    return m


def wall():
    tex = paint.stones()
    embed = png(tex, 128)
    for level, (cols, name) in enumerate(((5, "wall"),)):
        rng = np.random.default_rng(4)
        m = Mesh()
        top = [0.0 if c in (0, cols) else rng.uniform(-0.06, 0.05) for c in range(cols + 1)]
        for face in (-1, 1):
            pos, nrm, uv, tone = [], [], [], []
            for c in range(cols + 1):
                x = -3 + 6 * c / cols
                belly = 0 if c in (0, cols) else rng.uniform(-0.03, 0.03)
                for y, z, v in ((-0.35, 0.32, 0.99), (0.82 + top[c], 0.25 + belly, 0.17), (0.90 + top[c], 0.12, 0.09)):
                    pos.append((x, y, z * face))
                    nrm.append((0, 0.15 if y < 0.85 else 1, face))
                    uv.append((c / cols * 0.998 if face < 0 else 1 - c / cols * 0.998, v))
                    tone.append(0.56 if y < 0 else 0.78 if y < 0.85 else 0.90)
            tris = []
            for c in range(cols):
                for r in range(2):
                    a, b = c * 3 + r, (c + 1) * 3 + r
                    quad = [(a, b, a + 1), (a + 1, b, b + 1)]
                    tris += quad if face > 0 else [t[::-1] for t in quad]
            m.add(pos, nrm, uv, tone, tris)
        pos, uv, tone = [], [], []
        for c in range(cols + 1):
            x = -3 + 6 * c / cols
            for s in (-1, 1):
                pos.append((x, 0.90 + top[c], 0.12 * s))
                uv.append((c / cols, 0.10 + 0.03 * s))
                tone.append(0.92)
        m.add(pos, [UP] * len(pos), uv, tone, [t for c in range(cols) for t in ((c * 2, c * 2 + 1, c * 2 + 2), (c * 2 + 1, c * 2 + 3, c * 2 + 2))])
        for s in (-1, 1):
            q = [(3 * s, -0.35, -0.32), (3 * s, -0.35, 0.32), (3 * s, 0.9, 0.14), (3 * s, 0.9, -0.14)]
            m.add(q, [(s, 0.1, 0)] * 4, [(0.1, 0.99), (0.2, 0.99), (0.2, 0.05), (0.1, 0.05)], [0.7, 0.7, 1, 1], [(0, 2, 1), (0, 3, 2)] if s > 0 else [(0, 1, 2), (0, 2, 3)])
        glb(OUT / f"{name}.glb", m, embed if level == 0 else embed, cut=False)
        p = np.array(m.p)
        print(name, m.tris, "min", p.min(0).round(3), "max", p.max(0).round(3))


def scrub(tex):
    rng = np.random.default_rng(3)
    m = Mesh()
    for k in range(7):
        low = k >= 4
        v0, v1 = (0.52, 0.985) if low else (0.02, 0.485)
        a = k / (3 if low else 4) * np.pi + rng.uniform(-0.25, 0.25)
        right = np.array([np.cos(a), 0, np.sin(a)])
        fwd = np.cross(right, UP)
        at = right * rng.uniform(-1, 1) * 0.3 + fwd * rng.uniform(-1, 1) * 0.3 + (np.array([1.35, 0, 0.5]) if low else 0)
        w, h = (1.7, 0.66) if low else (2.2, 1.3)
        w, h = w * rng.uniform(0.8, 1.15), h * rng.uniform(0.78, 1.12)
        tilt = fwd * rng.uniform(-0.22, 0.22) * h
        dark, light = (0.66, 0.92) if low else (0.70, 1.25)
        q = [at - right * w / 2 - UP * 0.04, at + right * w / 2 - UP * 0.04, at + right * w / 2 + UP * h + tilt, at - right * w / 2 + UP * h + tilt]
        m.add(q, [UP + right * -0.3, UP + right * 0.3, UP + right * 0.4, UP - right * 0.4], [(0.01, v1), (0.99, v1), (0.99, v0), (0.01, v0)], [dark, dark, light, light], [(0, 1, 2), (0, 2, 3)])
    glb(OUT / "scrub.glb", m, tex)
    (OUT / "scrub.lods").write_text("foliage\n")
    p = np.array(m.p)
    print("scrub", m.tris, "min", p.min(0).round(3), "max", p.max(0).round(3))


def sheet(meshes, path):
    cells = []
    for m, tex in meshes:
        for a in (0.3, 1.5):
            img, _ = raster(m, tex, np.array([np.cos(a), 0, np.sin(a)]), 300, 900, 2)
            back = Image.new("RGBA", img.size, (165, 182, 200, 255))
            back.alpha_composite(img)
            cells.append(back.convert("RGB"))
    out = Image.new("RGB", (300 * len(cells), 900))
    for k, c in enumerate(cells):
        out.paste(c, (300 * k, 0))
    out.save(path)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tex, shots = paint.atlas(), []
    built = {n: tree(n, tex, shots) for n in TREES}
    faces = tiles(shots)
    for n, flat in cards.items():
        glb(OUT / f"{n}.impostor.glb", flat, png(join([f for f, s in zip(faces, shots) if s[0] == n])))
    copse("stand", 19, shots, 5, (8, 6), faces)
    wall()
    shrub = png(paint.scrub(), 96)
    scrub(shrub)
    if len(sys.argv) > 1:
        sheet([(built["fir"][0], tex), (built["scotch"][0], tex), (built["fir"][1], tex), (built["sapling"][0], tex)], sys.argv[1])
