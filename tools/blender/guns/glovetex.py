import struct
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

RIG, SRC, OUT = (Path(p).expanduser() for p in sys.argv[1:4])
N = 2048
SHIP = 1024
FINGERS = ("index", "middle", "ring", "pinky")
GREY = np.array((0.3, 0.59, 0.11), np.float32)
RUBBER = np.array((15.5, 16.0, 17.0), np.float32)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smooth(t):
    c = np.clip(t, 0, 1)

    return c * c * (3 - 2 * c)


def line(d, w):
    return np.exp(-0.5 * (d / w) ** 2)


def blur(a, sigma):
    return cv2.GaussianBlur(a, (0, 0), sigma)


def lattice(i, seed):
    i = i.astype(np.int64)
    h = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF

    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535


def noise(q, scale, seed=0):
    x = q / scale
    i = np.floor(x)
    f = (x - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0

    for c in np.ndindex(2, 2, 2):
        w = np.prod([f[:, k] if c[k] else 1 - f[:, k] for k in range(3)], 0)
        out = out + w * lattice(i + np.array(c), seed)

    return out * 2 - 1


def cells(q, scale, seed=0):
    x = q / scale
    i = np.floor(x)
    one = np.full(len(q), 9.0, np.float32)
    two = one.copy()

    for c in np.ndindex(3, 3, 3):
        at = i + np.array(c) - 1
        w = np.stack([lattice(at, seed + k) for k in range(3)], -1)
        d = np.linalg.norm(at + w - x, axis=1).astype(np.float32)
        two = np.where(d < one, one, np.minimum(two, d))
        one = np.minimum(one, d)

    return two - one


def box(u, v, a, b, r):
    x, y = np.abs(u) - a + r, np.abs(v) - b + r

    return np.minimum(np.maximum(x, y), 0) + np.hypot(np.maximum(x, 0), np.maximum(y, 0)) - r


def melt(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)

    return b * (1 - h) + a * h - k * h * (1 - h)


def wrapped(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def around(u, v, a, b):
    return np.where(np.abs(u) / a > np.abs(v) / b, v, u)


def tone(r, g, b):
    return np.array((r, g, b), np.float32)


def geometry():
    rig = np.load(RIG / "rig.npz")
    kind = np.load(RIG / "kind.npz")["tri"]
    place, turn, uv, tris = rig["P"] * 1000, rig["N"], rig["UV"], rig["T"]
    joints = {f: rig["j_" + f] * 1000 for f in (*FINGERS, "thumb")}
    y = unit(joints["middle"][0])
    x = unit(np.cross(y, np.cross(joints["pinky"][0] - joints["index"][0], y)))
    basis = np.stack([x, y, np.cross(x, y)], 1)
    place, turn = place @ basis, unit(turn @ basis)
    joints = {f: j @ basis for f, j in joints.items()}
    px = np.stack([uv[:, 0] * N, (1 - uv[:, 1]) * N], -1)
    owner = np.full((N, N), -1, np.int32)
    bary = np.zeros((N, N, 3), np.float32)

    for t, tri in enumerate(tris):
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
    tri, w = tris[owner[on]], bary[on][..., None]
    e1, e2 = place[tris[:, 1]] - place[tris[:, 0]], place[tris[:, 2]] - place[tris[:, 0]]
    d1, d2 = px[tris[:, 1]] - px[tris[:, 0]], px[tris[:, 2]] - px[tris[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-9, 1e-9, det)[:, None]
    across = np.linalg.norm((e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det, axis=1)
    along = np.linalg.norm((e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det, axis=1)
    spot = (place[tri] * w).sum(1).astype(np.float32)
    facing = unit((turn[tri] * w).sum(1)).astype(np.float32)

    return on, spot, facing, *(a[owner[on]].clip(0.05, 2).astype(np.float32) for a in (across, along)), joints


on, p, n, mu, mv, J = geometry()
mm = float(np.median(mu))
mask = Image.open(SRC / "vmhands.mask.png").convert("RGB").resize((N, N), Image.BILINEAR)
part = np.asarray(mask, np.float32)[on]
backing = part[:, 2] > part[:, 1]
rim = cv2.distanceTransform(np.uint8(on), cv2.DIST_L2, 5)[on] * mm
best = np.full(len(p), 1e9, np.float32)
who = np.zeros(len(p), np.int8)
turn = np.zeros(len(p), np.float32)
run_at = turn.copy()
bones = {}

for d, (f, j) in enumerate(J.items()):
    bones[f] = [np.linalg.norm(j[k + 1] - j[k]) for k in range(3)]
    done = 0.0

    for k in range(3):
        axis = unit(j[k + 1] - j[k])
        up = unit(np.array((-0.62, 0.1, 0.78))) if f == "thumb" else np.array((0.0, 0.0, 1.0))
        side = unit(np.cross(axis, up))
        top = np.cross(side, axis)
        q = p - j[k]
        t = q @ axis
        low, high = -1e3 if k == 0 else 0, 1e3 if k == 2 else bones[f][k]
        held = np.clip(t, max(low, -4.0), min(high, bones[f][k] + 12))
        away = np.linalg.norm(q - held[:, None] * axis, axis=1)
        m = away < best - (6 if f == "thumb" and k == 0 else 0)
        best[m] = away[m]
        who[m] = d
        turn[m] = np.arctan2((q @ side)[m], (q @ top)[m]) + (np.radians(62) if f == "thumb" else 0)
        run_at[m] = (done + t)[m]
        done += bones[f][k]

turn = wrapped(turn)
thumb = (who == 4) & (run_at > 6) & (best < 27)
finger = (who < 4) & (best < 17) & (run_at > -2) & (p[:, 1] > 84)
hand = ~finger & ~thumb
round_ = np.where(
    thumb,
    np.interp(run_at, (0, 30, 47, 62, 80, 100), (19, 16, 12.5, 10.5, 9.5, 7.5)),
    np.interp(run_at, (0, 40, 90), (9.5, 8.6, 7.4)),
)
arc = turn * round_
over = np.cos(turn)
one = np.ones(len(p), np.float32)
height = np.zeros(len(p), np.float32)
paint = np.zeros((len(p), 3), np.float32)
rough = np.full(len(p), 0.9, np.float32)
sewn = np.zeros(len(p), np.float32)


def lay(m, colour, shine):
    global paint, rough

    m = np.clip(m, 0, 1)
    paint = paint * (1 - m[:, None]) + (colour if np.ndim(colour) == 2 else np.array(colour, np.float32)) * m[:, None]
    rough = rough * (1 - m) + shine * m


def dark(k, m):
    global paint

    paint = paint * (1 - k * np.clip(m, 0, 1))[:, None]


def sew(d, along, m):
    global height, sewn

    row = line(d, 0.85) * m
    height = height - 0.30 * row
    dark(0.26, row)
    dash = smooth((0.36 - np.abs((along / 3.0) % 1 - 0.5)) / 0.12)
    thread = np.clip(line(d, 0.34) * 1.2, 0, 1) * dash * m
    height = height + 0.40 * thread
    lay(thread * 0.85, (50, 48.5, 46), 0.75)
    sewn = np.maximum(sewn, thread)


def seam(d, m, deep=0.8, wide=0.55, fold=0.38):
    global height

    height = height - deep * line(d, wide) * m + fold * (line(d - 1.9, 1.15) + line(d + 1.9, 1.15)) * m
    dark(0.62, line(d, wide * 1.2) * m)


def crease(t, m, deep=0.75, wide=0.62, puff=2.3):
    global height

    height = height + deep * (0.62 * line(t, puff) - 1.62 * line(t, wide)) * m
    dark(0.42, line(t, wide * 1.1) * m)


def panel(sd, m, thick=0.7, bevel=1.1):
    global height

    body = smooth(-sd / 0.45 + 0.5) * m
    height = height + thick * smooth(-sd / bevel) * m

    return body


def edge(sd, m):
    global height

    height = height - 0.55 * line(sd - 0.55, 0.5) * m
    dark(0.55, line(sd - 0.5, 0.62) * m)


big = noise(p, 24, 31) * 0.6 + noise(p, 10, 32) * 0.4
soft = noise(p, 15, 33)
height += 0.55 * soft + 0.22 * noise(p, 6.5, 34)
gy, gx = np.nonzero(on)
a, b = gx * mm / 2.8, gy * mm / (2.8 * 0.866)
odd = np.floor(b) % 2 * 0.5
hole = smooth((0.36 - np.hypot((a + odd) % 1 - 0.5, (b % 1 - 0.5) * 0.92)) / 0.16)
knit = np.stack([np.full(len(p), v, np.float32) for v in (47.0, 48.5, 51.0)], 1)
paint[:] = knit * (1 - 0.36 * hole + 0.08 * big)[:, None]
rough[:] = 0.90
height -= 0.34 * hole
shaken = p + 0.9 * np.stack([noise(p, 5, s) for s in (11, 12, 13)], -1)
fine = np.clip(cells(shaken, 2.3, 3) * 2.4, 0, 1)
folded = p + 2.6 * np.stack([noise(p, 12, s) for s in (21, 22, 23)], -1)
large = np.clip(cells(folded, 7.5, 5) * 4.0, 0, 1)
hide = np.stack([np.full(len(p), v, np.float32) for v in (36.0, 34.5, 33.0)], 1)
hide = hide * (1 - 0.20 * (1 - fine) - 0.16 * (1 - large) + 0.13 * big)[:, None]


def leather(m, bright=1.0, shine=0.64):
    global height

    m = np.clip(m, 0, 1)
    height = height + (0.15 * fine + 0.22 * large + 0.34 * hole * 0.75 / 0.75) * m
    lay(m, hide * bright, shine)


def rubber(m, shades, shine):
    lay(m, RUBBER * shades[:, None], shine)


leather(smooth((~backing) * 2.0 - 0.5))
leather(smooth(thumb * 2.0 - 0.5) * smooth((run_at - 8) / 3), 1.08, 0.62)

for d, f in enumerate(FINGERS):
    mine = (finger & (who == d)).astype(np.float32)
    first, second = bones[f][:2]
    at = np.r_[0, np.cumsum(bones[f])]
    dorsal = mine * smooth((over + 0.35) / 0.6)
    volar = mine * smooth((-over - 0.05) / 0.5)

    for k in (1, 2):
        t = run_at - at[k] + 1.2 * np.cos(turn) + 0.9 * noise(p, 7, 50 + k + 3 * d)

        for o, q in ((-5.4, 0.45), (-1.9, 0.9), (1.7, 1.0), (5.2, 0.5)):
            crease(t - o, dorsal * q, 0.5, 0.58, 1.8)

        crease(t, volar, 0.85, 0.75, 2.6)
        crease(t - 4.2, volar * 0.7, 0.6, 0.6, 2.0)

    plates = (
        (at[1] - first * 0.34, 7.8, first * 0.18, 3.0),
        (at[1] + second * 0.52, 7.0, second * 0.26, 2.8),
    )

    for c, wide, long_, r in plates:
        sd = box(arc, run_at - c, wide, long_, r)
        m = mine * (over > 0.1)
        body = panel(sd, m, 1.25, 1.5)
        rib = sum(line(run_at - c - o * long_, 0.55) for o in (-0.45, 0.0, 0.45)) * smooth((-sd - 1.6) / 0.6) * m
        height = height - 0.75 * rib
        rubber(body, 1 + 0.08 * big + 0.50 * line(sd + 1.1, 0.55) - 0.4 * rib, 0.42)
        edge(sd, m)

    cap = run_at - at[2] - 5.0 - 1.0 * np.cos(turn * 2)
    leather(mine * smooth(cap / 0.5), 1.05, 0.58)
    seam(cap, mine)
    sew(cap - 2.2, arc, mine)
    flank = np.abs(turn) * round_ - np.radians(98) * round_
    inner = mine * smooth((at[2] + 2 - run_at) / 2)
    seam(flank, inner, 0.6, 0.5, 0.3)
    sew(flank + 2.0, run_at, inner)

at = np.r_[0, np.cumsum(bones["thumb"])]
mine = thumb.astype(np.float32) * smooth((run_at - 6) / 4)
w1 = noise(p, 8, 71)
w2 = noise(p, 14, 72)
low, high = at[1], at[2]
wide_arc = arc + 0.16 * round_

for o, q in ((-6.4, 0.5), (-3.8, 0.85), (-1.2, 1.0), (1.4, 1.0), (4.0, 0.85), (6.6, 0.5)):
    t = run_at - low - o - 0.055 * wide_arc**2 / 4 - 0.7 * w1
    crease(t, mine * q * smooth((over + 0.55) / 0.5), 0.72, 0.58, 1.35)

for o, q in ((-4.4, 0.6), (-1.6, 1.0), (1.4, 0.95), (4.4, 0.55)):
    crease(run_at - high - o - 1.1 * w1, mine * q * smooth((over + 0.7) / 0.6), 0.60, 0.56, 1.6)

for c0, slope, q in ((13, 0.50, 0.8), (20, 0.40, 1.0), (27, 0.28, 0.8)):
    t = run_at - c0 - slope * np.abs(wide_arc) - 2.2 * w2 - 1.0 * w1
    m = mine * q * smooth((run_at - 9) / 4) * smooth((low - 8 - run_at) / 4) * smooth((np.abs(wide_arc) - 13) / 3)
    crease(t, m, 0.60, 0.75, 2.4)

tip = run_at - high - 7.5 - 0.9 * np.cos(2 * turn)
leather(mine * smooth(tip / 0.5), 1.02, 0.56)
seam(tip, mine)
sew(tip - 2.2, arc, mine)
c, half = (9.5 + low - 9.0) / 2, (low - 9.0 - 9.5) / 2
u = wide_arc / np.interp(run_at, (c - half, c + half), (12.5, 10.2)) * 11
v = run_at - c - 0.016 * wide_arc**2
sd = box(u, v, 11.0, half, 4.6)
body = panel(sd, mine, 1.7, 1.7)
lip = line(sd + 1.5, 0.7) * mine
inner = smooth((-sd - 2.6) / 0.6) * mine
slots = sum(line(v - o, 0.85) for o in np.linspace(-half * 0.42, half * 0.78, 4))
slots = slots * smooth((7.4 - np.abs(u)) / 0.8) * inner
height = height - 1.15 * slots + 0.45 * lip - 0.30 * inner
rubber(body, 1 + 0.08 * big + 1.0 * lip - 0.72 * slots + 0.42 * inner, 0.44)
edge(sd, mine)
sew(sd - 2.3, around(u, v, 11, half), mine)
c, half = (low + high) / 2 + 1.0, (high - low) / 2 - 7.0
sd = box(wide_arc + 0.5, run_at - c - 0.02 * wide_arc**2, 8.6, half, 3.0)
body = panel(sd, mine, 1.4, 1.4)
lip = line(sd + 1.2, 0.6) * mine
rib = sum(line(run_at - c - 0.02 * wide_arc**2 - o * half, 0.62) for o in (-0.45, 0.0, 0.45))
rib = rib * smooth((-sd - 2.0) / 0.6) * mine
height = height - 0.85 * rib + 0.30 * lip
rubber(body, 1 + 0.08 * big + 0.8 * lip - 0.6 * rib, 0.48)
edge(sd, mine)
sew(sd - 2.2, np.where(np.abs(wide_arc) > 8, run_at, wide_arc), mine)

for a0 in (-104.0, 92.0):
    d = (turn - np.radians(a0)) * round_
    m = mine * smooth((run_at - 11) / 4) * smooth((high + 6 - run_at) / 1.5)
    seam(d, m, 0.8, 0.5, 0.5)
    sew(d - 2.1, run_at, m)
    sew(d + 2.1, run_at + 1.5, m)

flat = (n[:, 2] > 0.02) & (p[:, 1] > 60) & (p[:, 2] > -22) & ~thumb
guard = np.full(len(p), 1e3, np.float32)
pads = guard.copy()
ribs = np.zeros(len(p), np.float32)

for f in FINGERS:
    c = J[f][0]
    axis = unit(np.r_[J[f][1][:2] - c[:2], 0])
    side = np.array((axis[1], -axis[0], 0))
    u, v = (p - c) @ side, (p - c) @ axis
    sd = box(u, v + 3.0, 8.0 if f != "pinky" else 7.2, 10.8, 4.8)
    pads = np.minimum(pads, sd)
    guard = melt(guard, sd - 2.4, 5.0)
    bars = sum(line(v + 3.0 - o, 0.6) for o in (-4.2, 0.0, 4.2))
    ribs = np.maximum(ribs, bars * smooth((-sd - 2.0) / 0.7) * flat)

m = flat.astype(np.float32)
body = panel(guard, m, 0.8, 1.2)
height = height + 1.25 * smooth(-pads / 2.4) * m - 0.8 * ribs
rubber(body, 1 + 0.08 * big + 0.45 * line(pads + 1.1, 0.6) - 0.4 * ribs, 0.42)
edge(guard, m)
sew(guard - 2.5, p[:, 0] + p[:, 1] * 0.4, m)
yard = (hand & backing).astype(np.float32)
y = p[:, 1]

for x0, x1 in ((-11.0, -10.0), (11.0, 9.5), (31.0, 27.0)):
    d = p[:, 0] - (x1 + (x0 - x1) * np.clip((y - 30) / 60, 0, 1))
    m = yard * smooth((y - 33) / 3) * smooth((92 - y) / 3) * smooth(guard / 2)
    seam(d, m, 0.55, 0.5, 0.35)
    sew(d - 2.0, y, m)

under = smooth((-n[:, 2] - 0.05) / 0.3) * hand

for (cx, cy), (ax, ay), r in (((19, 40), (15, 23), 9), ((8, 91), (33, 8.5), 6)):
    u, v = p[:, 0] - cx, y - cy
    sd = box(u, v, ax, ay, r)
    body = panel(sd, under, 0.8, 1.3)
    leather(body * 0.9, 1.16, 0.74)
    edge(sd, under)
    sew(sd + 2.1, around(u, v, ax, ay), under)

for c0, c1, q in ((60, -0.18, 1.0), (69, 0.10, 0.8), (30, 0.35, 0.7), (51, -0.32, 0.6)):
    t = y - c0 - c1 * p[:, 0] - 3.0 * w2 - 1.2 * w1
    crease(t, under * q * (0.4 + 0.6 * smooth(0.4 + 1.2 * noise(p, 18, 75))), 0.6, 0.7, 2.6)

outer = (hand * smooth((y - 34) / 4) * smooth((rim < 9) * 1.0)).astype(np.float32)
seam(rim - 2.2, outer, 0.6, 0.5, 0.35)
sew(rim - 4.3, np.where(hand, p[:, 1], run_at), outer)

for k, c in enumerate((17.5, 21.6, 25.8, 30.0)):
    crease(y - c - 1.3 * w1 - 1.2 * w2, (hand | thumb) * (0.9 - 0.12 * k), 0.72, 0.70, 2.0)

z = y - 3.5
weave = np.sin(2 * np.pi * (gx * mm) / 3.0) * np.sin(2 * np.pi * (gy * mm) / 3.0)
strap = smooth((11.5 - np.abs(z)) / 0.5)
height = height * (1 - strap) + strap * (1.4 + 0.16 * weave + 0.25 * soft)
lay(strap, tone(31.0, 31.5, 32.5) * (1 + 0.15 * weave + 0.06 * big)[:, None], 0.84)
edge(np.abs(z) - 11.5, one)
sew(np.abs(z) - 9.2, p[:, 0], one)
u = p[:, 0] + 6
sd = box(u, z, 20, 9.2, 3.2)
m = backing * smooth(n[:, 2] / 0.2)
body = smooth(-sd / 0.45 + 0.5) * m
height = height * (1 - body) + body * (2.5 * smooth(-sd / 1.2 + 0.3))
rubber(body, 1 + 0.08 * big + 0.45 * line(sd + 1.0, 0.55), 0.46)
edge(sd, m)
sew(sd + 2.5, np.where(np.abs(u) > 17, y, u), m)
grip = sum(line(u + 13 - o, 0.7) for o in (0, 3.4, 6.8)) * smooth((6 - np.abs(z)) / 0.6) * body
height = height - 0.75 * grip
dark(0.4, grip)
hem = smooth((-9.4 - y) / 0.6)
ribbed = np.cos(2 * np.pi * p[:, 0] / 2.6)
height = height * (1 - hem) + hem * (0.7 + 0.30 * ribbed)
lay(hem, tone(36.0, 37.0, 39.0) * (1 + 0.20 * ribbed)[:, None], 0.94)


def spread(img, solid):
    _, label = cv2.distanceTransformWithLabels(np.uint8(~solid), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    at = np.argwhere(solid)
    index = np.zeros(label.max() + 1, np.int64)
    index[label[solid]] = np.arange(len(at))
    near = at[index[label]]

    return img[near[..., 0], near[..., 1]]


full = np.zeros((N, N), np.float32)
full[on] = height
full = spread(full, on)
lift = blur(full, 1.4 / mm) - full
wide = blur(full, 4.5 / mm) - full
ridge = np.clip(full - blur(full, 1.6 / mm), 0, 1)[on]
shade = np.exp(-0.62 * np.clip(lift, 0, 1.6) - 0.34 * np.clip(wide, 0, 1.6))[on]
crown = np.clip(-(lift[on]) * 0.55, 0, 0.28)
matte = smooth((rough - 0.5) / 0.1)
wear = smooth((ridge - 0.10) / 0.35) * smooth(0.45 + 0.8 * noise(p, 8, 61)) * (1 - sewn) * (0.35 + 0.65 * matte)
paint = paint * shade[:, None] * (1 + 0.5 * crown + 0.40 * wear)[:, None]
dust = smooth((lift[on] - 0.10) / 0.5) * smooth(0.35 + noise(p, 13, 71)) * 0.10 * (0.25 + 0.75 * matte)
paint = paint * (1 - dust[:, None]) + tone(54.0, 50.0, 44.0) * dust[:, None]
rough = np.clip(rough + 0.08 * noise(p, 7, 81) * (rough < 0.8) - 0.06 * wear * (rough < 0.8) + 0.08 * dust, 0.34, 0.97)
means = struct.unpack("<3f", (SRC / "vmhands.parts").read_bytes())

for m, t in ((backing, means[2]), (~backing, means[1])):
    deep = np.minimum((paint[m] @ GREY) / (paint[m] @ GREY).mean(), 1)
    paint[m] *= (np.maximum(deep, 0.02) ** -0.32)[:, None]
    paint[m] *= t * 255 / (paint[m] @ GREY).mean()

old = np.asarray(Image.open(SRC / "vmhands.jpg").convert("RGB").resize((N, N), Image.LANCZOS), np.float32)
bump = Image.open(SRC / "vmhands.normal.jpg").convert("RGB").resize((N, N), Image.BICUBIC)
bump = np.asarray(bump, np.float32) / 127.5 - 1
sleeve = np.asarray(mask, np.float32)[..., 0] > 60
close = (cv2.distanceTransform(np.uint8(~on), cv2.DIST_L2, 5) < 26) & ~sleeve
skin = np.uint8((old[..., 0] > old[..., 2] * 1.5) & (old[..., 0] > 90))
skin = cv2.dilate(cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((9, 9))), np.ones((25, 25))) > 0
rest = sleeve | (skin & ~on)
img = np.zeros((N, N, 3), np.float32)
img[on] = paint
img = np.where(close[..., None], spread(img, on), np.zeros((N, N, 3), np.float32) + paint.mean(0))
img = np.where(rest[..., None], old, img)
slope = np.zeros((N, N, 2), np.float32)
slope[on] = np.stack((-cv2.Scharr(full, -1, 1, 0)[on] / 32 / mu, cv2.Scharr(full, -1, 0, 1)[on] / 32 / mv), 1)
steep = np.linalg.norm(slope, axis=2, keepdims=True)
slope = slope / np.maximum(steep, 1e-6) * np.tanh(steep / 1.15) * 1.15
slope = slope / np.sqrt(1 + (slope**2).sum(2))[..., None]
slope = np.where(on[..., None], slope, np.where(close[..., None], spread(slope, on), 0))
slope = np.where(rest[..., None], bump[..., :2], slope)
gloss = np.zeros((N, N), np.float32)
gloss[on] = rough
gloss = np.where(rest, 0.92, np.where(close, spread(gloss, on), 0.92))


def ship(a):
    return cv2.resize(a.astype(np.float32), (SHIP, SHIP), interpolation=cv2.INTER_AREA)


def save(name, a, quality):
    img = Image.fromarray(np.uint8(np.clip(np.round(a), 0, 255)))
    img.save(OUT / name, quality=quality, subsampling=0, optimize=True, progressive=True)

    return (OUT / name).stat().st_size


colour = ship(img)
colour = colour + 0.35 * (colour - blur(colour, 0.8))
packed = np.dstack((ship(slope) * 127.5 + 127.5, ship(gloss) * 255))
OUT.mkdir(parents=True, exist_ok=True)
print(save("vmhands.jpg", colour, 90), save("vmhands.normal.jpg", packed, 84))
