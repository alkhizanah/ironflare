import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RIG, SRC, OUT = (Path(p).expanduser() for p in sys.argv[1:4])
N = 2048
SHIP = 1024
FINGERS = ("index", "middle", "ring", "pinky")


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, sigma):
    f = np.fft.rfftfreq(N)[None, :] ** 2 + np.fft.fftfreq(N)[:, None] ** 2
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * np.pi**2 * sigma**2 * f), s=a.shape).astype(np.float32)


def lattice(i, seed):
    i = i.astype(np.int64)
    h = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535


def noise(p, scale, seed=0):
    x = p / scale
    i = np.floor(x)
    f = (x - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0

    for c in np.ndindex(2, 2, 2):
        w = np.prod([f[:, k] if c[k] else 1 - f[:, k] for k in range(3)], 0)
        out = out + w * lattice(i + np.array(c), seed)

    return out * 2 - 1


def cells(p, scale, seed=0):
    x = p / scale
    i = np.floor(x)
    one = np.full(len(p), 9.0, np.float32)
    two = one.copy()

    for c in np.ndindex(3, 3, 3):
        at = i + np.array(c) - 1
        q = np.stack([lattice(at, seed + k) for k in range(3)], -1)
        d = np.linalg.norm(at + q - x, axis=1).astype(np.float32)
        two = np.where(d < one, one, np.minimum(two, d))
        one = np.minimum(one, d)

    return two - one


def box(u, v, a, b, r):
    x, y = np.abs(u) - a + r, np.abs(v) - b + r
    return np.minimum(np.maximum(x, y), 0) + np.hypot(np.maximum(x, 0), np.maximum(y, 0)) - r


def line(d, w):
    return np.exp(-0.5 * (d / w) ** 2)


rig = np.load(RIG / "rig.npz")
kind = np.load(RIG / "kind.npz")["tri"]
P, NRM, UV, T = rig["P"] * 1000, rig["N"], rig["UV"], rig["T"]
J = {f: rig["j_" + f] * 1000 for f in (*FINGERS, "thumb")}
y = unit(J["middle"][0])
x = unit(np.cross(y, np.cross(J["pinky"][0] - J["index"][0], y)))
R = np.stack([x, y, np.cross(x, y)], 1)
Q, QN = P @ R, unit(NRM @ R)
J = {f: j @ R for f, j in J.items()}
px = np.stack([UV[:, 0] * N, (1 - UV[:, 1]) * N], -1)
owner = np.full((N, N), -1, np.int32)
bary = np.zeros((N, N, 3), np.float32)

for t, tri in enumerate(T):
    if kind[t] != 0:
        continue

    a, b, c = px[tri]
    det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])

    if abs(det) < 1e-9:
        continue

    lo = np.maximum(np.floor(px[tri].min(0)).astype(int) - 3, 0)
    hi = np.minimum(np.ceil(px[tri].max(0)).astype(int) + 4, N)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
    w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / det
    w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / det
    w = np.stack([w0, w1, 1 - w0 - w1], -1)
    inside = w.min(-1)
    sub = np.s_[lo[1] : hi[1], lo[0] : hi[0]]
    size = max(np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c))
    take = (inside >= -1e-4) | ((inside > -3 / max(size, 3)) & (owner[sub] < 0))
    owner[sub][take] = t
    bary[sub][take] = w[take]

on = owner >= 0
tri, w = T[owner[on]], bary[on][..., None]
p = (Q[tri] * w).sum(1)
n = unit((QN[tri] * w).sum(1))
e1, e2 = Q[T[:, 1]] - Q[T[:, 0]], Q[T[:, 2]] - Q[T[:, 0]]
d1, d2 = px[T[:, 1]] - px[T[:, 0]], px[T[:, 2]] - px[T[:, 0]]
det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
det = np.where(np.abs(det) < 1e-9, 1e-9, det)[:, None]
mmu = np.linalg.norm((e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det, axis=1)
mmv = np.linalg.norm((e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det, axis=1)
mmu, mmv = mmu[owner[on]].clip(0.05, 2), mmv[owner[on]].clip(0.05, 2)
print("texels", on.sum(), "mm per texel", np.median(mmu), np.median(mmv))

warp = p + 1.6 * np.stack([noise(p, 7, s) for s in (11, 12, 13)], -1)
fine = np.clip(cells(warp, 2.3, 3) * 2.4, 0, 1)
broad = cells(p + 3 * np.stack([noise(p, 14, s) for s in (21, 22, 23)], -1), 9, 5)
fold = 1 - np.clip(broad * 5.5, 0, 1)
blotch = 0.6 * noise(p, 26, 31) + 0.4 * noise(p, 11, 32)
height = 0.13 * fine - 0.13 * fold * (0.5 + 0.5 * noise(p, 18, 41))
shade = 1 + 0.24 * blotch - 0.16 * (1 - fine) - 0.06 * fold
stitch = np.zeros(len(p), np.float32)
seam = np.zeros(len(p), np.float32)
plate = np.zeros(len(p), np.float32)
web = np.zeros(len(p), np.float32)
back, front = step(0.05, 0.4, n[:, 2]), step(0.05, 0.4, -n[:, 2])


def panel(sd, along, lift, on_side, tone=None, sewn=True):
    global height, seam, stitch, plate

    inner = step(0.7, -0.7, sd) * on_side
    height = height + lift * inner - 0.4 * line(sd - 0.7, 0.55) * on_side
    seam = np.maximum(seam, line(sd - 0.5, 0.5) * on_side)
    thread = line(sd + 2.1, 0.5) * on_side * sewn
    dash = step(0.18, 0.3, np.abs((along / 4.2) % 1 - 0.5))
    height = height - 0.35 * thread + 0.42 * thread * dash
    stitch = np.maximum(stitch, thread * dash)

    if tone is not None:
        plate = np.maximum(plate, inner * tone)

    return inner


reach = {}

for f, j in J.items():
    best = None

    for k in range(3):
        ab = j[k + 1] - j[k]
        t = np.clip(((p - j[k]) @ ab) / (ab @ ab), 0, 1)
        d = np.linalg.norm(p - j[k] - t[:, None] * ab, axis=1)
        best = d if best is None else np.minimum(best, d)

    reach[f] = best

near = np.stack(list(reach.values()), -1).argmin(-1)

for d, (f, j) in enumerate(J.items()):
    mine = near == d
    bones = [unit(j[k + 1] - j[k]) for k in range(3)]
    up = np.array([0.0, 0.0, 1.0])

    if f == "thumb":
        up = unit(np.array([-0.62, 0.1, 0.78]))

    for k in (1, 2):
        axis = unit(bones[k - 1] + bones[k])
        side = unit(np.cross(axis, up))
        top = np.cross(side, axis)
        t = (p - j[k]) @ axis + 0.9 * noise(p, 5, 50 + k)
        over = n @ top
        close = mine * step(12, 8, np.abs(t)) * (reach[f] < 20)
        folds = sum(g * line(t - o, 0.62) for o, g in ((-5.2, 0.6), (-1.9, 1), (1.6, 1), (4.9, 0.65)))
        height = height - 0.62 * folds * close * step(-0.35, 0.3, over)
        shade = shade - 0.36 * folds * close * step(-0.35, 0.3, over)
        bulge = np.cos(np.clip(t / 3.4, -3, 3) * np.pi) * close * step(0, 0.5, over)
        height = height + 0.22 * bulge
        inner = (line(t, 0.8) + 0.6 * line(t - 3.4, 0.6)) * close * step(0.1, 0.55, -over)
        height, shade = height - 0.7 * inner, shade - 0.38 * inner

    for k, (wide, part) in enumerate(((6.2, 0.33), (5.4, 0.27))):
        axis = bones[k]
        side = unit(np.cross(axis, up))
        top = np.cross(side, axis)
        length = np.linalg.norm(j[k + 1] - j[k])
        mid = j[k] + axis * length * (0.64 if k == 0 and f != "thumb" else 0.5)
        u, v = (p - mid) @ side, (p - mid) @ axis
        long = length * (0.21 if k == 0 and f != "thumb" else part)
        sd = box(u, v, wide, long, 2.6)
        panel(sd, np.where(np.abs(u) / wide > np.abs(v) / long, v, u), 0.9, mine * step(0.1, 0.45, n @ top), 0.4, False)

    if f == "thumb":
        continue

    axis = unit(bones[0] + np.array([0.0, 1.0, 0.0]))
    side = unit(np.cross(axis, up))
    u, v = (p - j[0]) @ side, (p - j[0]) @ axis
    wide = 7.6 if f == "pinky" else 8.8
    sd = box(u, v, wide, 11.5, 4.2)
    mine_back = back * (near < 4) * mine
    inner = panel(sd, np.where(np.abs(u) / wide > np.abs(v) / 11.5, v, u), 1.7, mine_back, 1.0, False)
    core = step(-3.2, -4.2, sd) * inner
    ribs = sum(line(v - o, 0.75) for o in (-4.2, 0, 4.2))
    height = height + core * (0.5 - 0.75 * ribs)
    shade = shade - 0.3 * core * ribs

for (cx, cy), (a, b), r in (((19, 40), (15, 23), 9), ((-13, 34), (11, 19), 8), ((8, 91), (33, 8.5), 6)):
    u, v = p[:, 0] - cx, p[:, 1] - cy
    sd = box(u, v, a, b, r)
    panel(sd, np.where(np.abs(u) / a > np.abs(v) / b, v, u), 0.7, front * (reach["thumb"] > 13), 0.4)

yy = p[:, 1] - 4
band = step(11.6, 10.6, np.abs(yy))
edge = np.abs(np.abs(yy) - 11.1)
height = height * (1 - band) + band * (1.7 + 0.1 * np.sin(p[:, 0] * 2 * np.pi / 1.9) * np.sin(yy * 2 * np.pi / 1.9))
shade = shade * (1 - band) + band * (1 + 0.06 * blotch + 0.05 * np.sin(p[:, 0] * 2 * np.pi / 1.9))
seam = np.maximum(seam * (1 - band), line(np.abs(yy) - 12.2, 0.9))
height = height - 0.5 * line(np.abs(yy) - 12.4, 0.8)
stitch = stitch * (1 - band)
plate = plate * (1 - band)
web = np.maximum(web, band)
row = line(np.abs(yy) - 8.7, 0.55) * band
dash = step(0.18, 0.3, np.abs((p[:, 0] / 4.2) % 1 - 0.5))
stitch = np.maximum(stitch, row * dash)
height = height - 0.3 * row + 0.4 * row * dash
sd = box(p[:, 0] + 8, yy, 21, 9.4, 3)
tab = panel(sd, np.where(np.abs(p[:, 0] + 8) / 21 > np.abs(yy) / 9.4, yy, p[:, 0]), 1.3, back, 0.85)
web = web * (1 - tab)

shade = shade * (1 - 0.3 * plate) * (1 - 0.36 * web) * (1 - 0.42 * np.clip(seam, 0, 1))
H = np.zeros((N, N), np.float32)
H[on] = height


def spread(img, mask, rounds=40):
    img, mask = img.copy(), mask.copy()

    for _ in range(rounds):
        acc = np.zeros_like(img)
        num = np.zeros(mask.shape, np.float32)

        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m = np.roll(mask, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * (m[..., None] if img.ndim == 3 else m)
            num += m

        fill = ~mask & (num > 0)
        img[fill] = acc[fill] / (num[fill][:, None] if img.ndim == 3 else num[fill])
        mask |= fill

    return img


H = spread(H, on)
lift = blur(H, 5) - H
wide = blur(H, 16) - H
ridge = np.clip(H - blur(H, 4), 0, 1)
cavity = np.exp(-0.55 * np.clip(lift, 0, 2) - 0.16 * np.clip(wide, 0, 2))[on]
worn = np.clip(ridge[on] * 2.2, 0, 1) * (0.6 + 0.4 * noise(p, 9, 61))
scuff = step(0.35, 0.8, noise(p, 15, 71) + 0.35 * noise(p, 3.1, 72)) * (1 - web)
shade = (shade * cavity + 0.55 * worn + 0.24 * scuff * fine) * (1 - stitch) + stitch * 1.22
shade = np.clip(shade, 0.3, 1.6)

base = np.asarray(Image.open(SRC / "material_baseColor.png").convert("RGB"), np.float32)
lum = base @ np.array((0.3, 0.59, 0.11), np.float32)
own = lum[on]
source = np.asarray(Image.open(SRC / "material_normal.png").convert("RGB"), np.float32) / 127.5 - 1
sewn = step(0.28, 0.6, np.hypot(source[..., 0], source[..., 1])).astype(np.float32)
sewn = np.clip(blur(sewn, 1.6)[on] * 1.6, 0, 1) * (1 - web) * (1 - plate) * (1 - tab)
shade = shade * (1 - 0.34 * sewn)
soft = blur(np.where(on, lum, 0), 24)[on] / np.maximum(blur(on.astype(np.float32), 24)[on], 1e-3)
detail = np.clip(own / np.maximum(soft, 1), 0.55, 1.5)
mask = np.asarray(Image.open(OUT / "vmhands.mask.png").convert("RGB").resize((N, N), Image.BILINEAR), np.float32)[on]
part = np.where(mask[:, 2] > mask[:, 1], 2, 1)
value = shade * (0.45 + 0.55 * detail)
means = list(struct.unpack("<3f", (OUT / "vmhands.parts").read_bytes()))
target = np.where(part == 2, means[2], means[1]) * 255

for k in (1, 2):
    value[part == k] /= value[part == k].mean()

hue = np.stack([blur(np.where(on, base[..., c], 0), 24)[on] for c in range(3)], -1)
hue = hue / np.maximum(hue @ np.array((0.3, 0.59, 0.11), np.float32), 1)[:, None]
paint = np.zeros((N, N, 3), np.float32)
paint[on] = np.clip(hue * (value * target)[:, None], 0, 255)
paint = spread(paint, on)
filled = np.zeros((N, N, 3), np.float32)
grown = spread(on.astype(np.float32), on) > 0
seed = Image.open(OUT / "vmhands.mask.png").convert("RGB").resize((N, N), Image.BILINEAR)
keep = np.asarray(seed, np.float32)[..., 0] > 60
final = np.where((grown & ~keep)[..., None], paint, base)

gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2
gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2
turned = source.copy()
flat = web[:, None]
d = np.stack([-gx[on] / mmu, gy[on] / mmv], -1)
d = d / np.maximum(1, np.linalg.norm(d, axis=1, keepdims=True) / 1.4)
s = source[on]
turned[on] = unit(np.concatenate([s[:, :2] * (1 - 0.7 * flat) + d * np.maximum(s[:, 2:], 0.3), np.maximum(s[:, 2:], 0.3)], -1))
turned = np.where((grown & ~keep)[..., None], spread(np.where(on[..., None], turned, 0), on), source)


def half(a):
    return a.reshape(SHIP, 2, SHIP, 2, 3).mean((1, 3))


bump = unit(half(turned)) * 127.5 + 127.5
Image.fromarray(np.uint8(np.clip(half(final) + 0.5, 0, 255))).save(OUT / "vmhands.jpg", quality=92, subsampling=0, optimize=True)
Image.fromarray(np.uint8(np.clip(bump + 0.5, 0, 255))).save(OUT / "vmhands.normal.jpg", quality=88, subsampling=0, optimize=True)
print({f: (OUT / f).stat().st_size for f in ("vmhands.jpg", "vmhands.normal.jpg")})
