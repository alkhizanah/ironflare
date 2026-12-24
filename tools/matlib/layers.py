import io
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image

N = 512
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "src/client/assets/textures/matlib")
NAMES = "detail plaster storey metal wood concrete shutter fabric shopglass winglass plainglass woodgrain endgrain precast stone paintmetal panel planks adobe corrugated strata snow shingle canvas rock cinder osb rustplate barrel logs stucco flagstone leaf pvcell netmesh".split()
CC0 = "painted_plaster_wall white_stucco white_stucco_02 wood_planks_grey old_planks_02 rough_wood concrete_wall_006 brushed_concrete rough_concrete rough_linen hessian_230 rock_08 rock_face_03 rock_boulder_dry green_metal_rust red_plaster_weathered clay_plaster sandstone_cracks cliff_side snow_02 oriented_strand_board rust_coarse_01 rusty_metal_04 dark_wood".split()
FILES = (("Diffuse", "diff"), ("AO", "ao"), ("Displacement", "disp"))
AGENT = {"User-Agent": "Mozilla/5.0"}
SRC = ""


def grab(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60).read()


def fetch(name):
    folder = os.path.join(SRC, name)
    os.makedirs(folder, exist_ok=True)
    if os.path.exists(os.path.join(folder, "diff.img")):
        return

    listing = json.loads(grab(f"https://api.polyhaven.com/files/{name}"))

    for key, short in FILES:
        if key in listing:
            url = listing[key]["1k"]["jpg"]["url"]
            assert url.startswith("https://dl.polyhaven.org/")
            with open(os.path.join(folder, f"{short}.img"), "wb") as f:
                f.write(grab(url))


HEAL = {
    "rough_wood": [((0.2, 0.47, 0, 1), (0.42, 0.0)), ((0, 0.2, 0.42, 0.62), (0.55, 0.2)), ((0.2, 0.44, 0.0, 0.1), (0.02, 0.22)), ((0.6, 0.86, 0.0, 0.1), (0.02, 0.2)), ((0.14, 0.52, 0.42, 0.7), (0.0, 0.27)), ((0.56, 0.96, 0.42, 0.7), (0.0, 0.27))],
    "green_metal_rust": [((-0.02, 0.26, -0.05, 0.28), (0.42, 0.3)), ((0.27, 0.4, 0.38, 1.02), (0.4, 0.05)), ((0.02, 0.26, 0.5, 1.0), (0.62, -0.05)), ((0.02, 0.26, 0.28, 0.5), (0.62, 0)), ((0.38, 0.62, 0.55, 0.7), (0.33, 0.12)), ((0.58, 0.72, 0, 0.12), (0.2, 0.3)), ((0.24, 0.34, 0.12, 0.24), (0.55, 0.45))],
}


def read(name, kind):
    path = os.path.join(SRC, name, f"{kind}.img")
    if not os.path.exists(path):
        return None

    image = Image.open(path)
    deep = image.mode.startswith("I")
    x = np.asarray(image if deep else image.convert("L"), np.float32) / (65535 if deep else 255)

    for (x0, x1, y0, y1), (du, dv) in HEAL.get(name, ()):
        rows, cols = (np.mgrid[0 : x.shape[0], 0 : x.shape[1]] + 0.5) / x.shape[0]
        inside = lambda at, a, b: np.maximum.reduce([soft(a - 0.035, a + 0.035, at + k) * (1 - soft(b - 0.035, b + 0.035, at + k)) for k in (-1, 0, 1)])
        mask = inside(cols, x0, x1) * (1 if y1 - y0 >= 1 else inside(rows, y0, y1))
        patch = np.roll(x, (-int(dv * x.shape[0]), -int(du * x.shape[1])), (0, 1))
        patch = np.clip(patch - blur(patch, 40) + blur(x, 40) * 0.2 + x.mean() * 0.8, 0, 1)
        x = x * (1 - mask) + patch * mask

    return x


def blur(x, sigma, across=None):
    rows, cols = x.shape
    fy, fx = np.fft.fftfreq(rows)[:, None], np.fft.rfftfreq(cols)[None]
    sx = sigma if across is None else across

    return np.fft.irfft2(np.fft.rfft2(x) * np.exp(-2 * np.pi**2 * ((sigma * fy) ** 2 + (sx * fx) ** 2)), s=x.shape)


def unit(x):
    return (x - x.mean()) / max(x.std(), 1e-6)


def fetch_end(name):
    folder = os.path.join(SRC, name)
    os.makedirs(folder, exist_ok=True)
    if os.path.exists(os.path.join(folder, "op.img")):
        return

    pack = zipfile.ZipFile(io.BytesIO(grab(f"https://ambientcg.com/get?file={name}_1K-JPG.zip")))
    for part, short in (("Color", "diff"), ("Opacity", "op")):
        with open(os.path.join(folder, f"{short}.img"), "wb") as f:
            f.write(pack.read(f"{name}_1K-JPG_{part}.jpg"))


def soft(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


V, U = (np.mgrid[0:N, 0:N] + 0.5) / N


def smooth(seed, cells_u, cells_v=None):
    cells_v = cells_v or cells_u
    grid = np.random.default_rng(seed).random((cells_v, cells_u))
    x, y = U * cells_u, V * cells_v
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    tx, ty = x - ix, y - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    at = lambda i, j: grid[(iy + j) % cells_v, (ix + i) % cells_u]
    top = at(0, 0) + (at(1, 0) - at(0, 0)) * tx
    low = at(0, 1) + (at(1, 1) - at(0, 1)) * tx

    return top + (low - top) * ty


def cloud(seed, cells, octaves=3):
    total, weight, out = 0, 1, 0
    for k in range(octaves):
        out = out + smooth(seed + k * 17, cells * 2**k) * weight
        total += weight
        weight *= 0.5

    return out / total


def photo(name, metres, cut=0.12, cavity=0.7):
    sigma = cut * 1024 / metres
    tone = np.log(read(name, "diff") + 0.02)
    out = unit(tone - blur(tone, sigma))
    relief = np.zeros_like(out)
    ao, height = read(name, "ao"), read(name, "disp")

    if ao is not None and ao.std() > 1e-3:
        shade = np.log(ao + 0.05)
        relief += 0.5 * unit(shade - blur(shade, sigma))
    if height is not None and height.std() > 1e-3:
        bump = height - blur(height, sigma)
        relief += 0.5 * unit(np.minimum(bump, bump.std() * 0.8))

    return unit(out + cavity * unit(relief)) if relief.std() > 0 else out


def resize(x, w, h):
    return np.asarray(Image.fromarray(np.float32(x)).resize((w, h), Image.LANCZOS), np.float32)


def shift(x, du, dv):
    return np.roll(x, (int(dv * x.shape[0]), int(du * x.shape[1])), (0, 1))


def tile(x, nu, nv=None, seed=1):
    nv = nv or nu
    small = resize(x, N // nu, N // nv)
    out = np.tile(small, (nv, nu))
    if nu * nv == 1:
        return out

    pick = soft(0.44, 0.56, smooth(seed, 4) * 0.7 + smooth(seed + 9, 9) * 0.3)
    other = np.tile(shift(small, 0.37, 0.41), (nv, nu))

    return out * np.sqrt(1 - pick) + other * np.sqrt(pick)


def crop(x, part, seed=0):
    size = x.shape[0]
    keep = int(size * part)
    edge = keep // 5
    at = int(np.random.default_rng(seed).integers(0, size))
    y = np.roll(x, (-at, -at * 3), (0, 1))[: keep + edge, : keep + edge]
    ramp = np.linspace(0, 1, edge)
    y = np.concatenate([y[:, :edge] * np.sqrt(ramp) + y[:, keep:] * np.sqrt(1 - ramp), y[:, edge:keep]], 1)
    r = ramp[:, None]
    y = np.concatenate([y[:edge] * np.sqrt(r) + y[keep:] * np.sqrt(1 - r), y[edge:keep]], 0)

    return resize(y, N, N)


def strip(x, lo, hi, wide, tall, along=0.0, flip=False):
    size = x.shape[1]
    y = np.roll(x[:, int(lo * size) : int(hi * size)], int(along * x.shape[0]), 0)
    if flip:
        y = y[:, ::-1]

    fine = resize(y, wide, tall)

    return 0.7 * blur(fine, 11, 0.8) + 0.3 * blur(fine, 2.5, 0.5)


def shape(x, mean, std, low=3.2, high=2.6):
    x = unit(x)
    x = unit(np.where(x < 0, -low * np.tanh(-x / low), high * np.tanh(x / high)))

    return x * std + mean


GREY_BOARDS = [(0.015, 0.185), (0.215, 0.385), (0.415, 0.585), (0.615, 0.785), (0.815, 0.985)]
OLD_BOARDS = [(0.17, 0.3), (0.325, 0.44), (0.47, 0.585), (0.61, 0.73)]


def boards(count, seed, gap, nails=False):
    grey, old, hewn = photo("wood_planks_grey", 1.5, 0.05), photo("old_planks_02", 2, 0.05), photo("rough_wood", 0.5, 0.05)
    rng = np.random.default_rng(seed)
    edges = np.linspace(0, N, count + 1).round().astype(int)
    out = np.zeros((N, N), np.float32)

    for i in range(count):
        a, b = edges[i], edges[i + 1]
        lo, hi = GREY_BOARDS[(i * 3 + seed) % 5]
        first = strip(grey, lo, hi, b - a, N, rng.random(), i % 2 == 1)
        lo, hi = OLD_BOARDS[(i + seed) % 4]
        second = strip(old, lo, hi, b - a, N, rng.random(), i % 3 == 1)
        lo = rng.random() * 0.6
        third = strip(hewn, lo, lo + 0.36, b - a, N, rng.random(), i % 2 == 0)
        out[:, a:b] = np.clip(unit(unit(first) + 0.35 * unit(second) + 0.9 * unit(third)), -2.2, 2) * 0.62
        out[:, a:b] += (rng.random() - 0.5) * 0.9

    at = U * count
    side = np.minimum(at % 1, 1 - at % 1) / count
    wander = 0.85 + 0.3 * smooth(seed + 3, count * 2, 24)
    joint = 1 - soft(gap * 0.35 * wander, gap * wander, side)
    contact = np.exp(-side / (gap * 1.5))
    out = out * 0.75 - contact * 1.1
    out = out * (1 - joint) - 4.4 * joint

    if nails:
        for y in (0.1, 0.9):
            for x in (0.25, 0.75):
                r = np.hypot((at % 1 - x) / count, V - y)
                out -= 3.2 * (1 - soft(0.0035, 0.0065, r)) + 0.7 * (1 - soft(0.006, 0.016, r))

    return out


def hashed(row, col, seed):
    return np.random.default_rng(seed).random((64, 64))[row.astype(int) % 64, col.astype(int) % 64]


def cells(rows, cols, bond, face, seed, joint, spread):
    y = V * rows
    row = np.floor(y)
    x = U * cols + (row % 2) * bond
    col = np.floor(x) % cols
    ey, ex = np.minimum(y % 1, 1 - y % 1) / rows, np.minimum(x % 1, 1 - x % 1) / cols
    du, dv = hashed(row, col, seed), hashed(row, col, seed + 1)
    iy, ix = ((V + dv) * N).astype(int) % N, ((U + du) * N).astype(int) % N
    out = face[iy, ix] + (hashed(row, col, seed + 2) - 0.5) * spread
    rough = 0.6 + 0.8 * smooth(seed + 5, 40)
    edge = np.minimum(ex, ey)
    gap = 1 - soft(joint * 0.5 * rough, joint * rough, edge)

    return out * (1 - gap) - 3.2 * gap - 0.8 * np.exp(-edge / joint), y % 1


def voronoi(count, seed, squash=1.0):
    rng = np.random.default_rng(seed)
    jitter = 0.15 + rng.random((count, count, 2)) * 0.7
    tone = rng.random((count, count))
    x, y = U * count, V * count
    fx, fy = np.floor(x).astype(int), np.floor(y).astype(int)
    first, second = np.full((N, N), 9.0), np.full((N, N), 9.0)
    owner = np.zeros((N, N), int)

    for oy in (-2, -1, 0, 1, 2):
        for ox in (-2, -1, 0, 1, 2):
            gx, gy = (fx + ox) % count, (fy + oy) % count
            d = np.hypot(fx + ox + jitter[gy, gx, 0] - x, (fy + oy + jitter[gy, gx, 1] - y) * squash)
            closer = d < first
            second = np.where(closer, first, np.minimum(second, d))
            owner = np.where(closer, gy * count + gx, owner)
            first = np.where(closer, d, first)

    return first, second, owner, tone.ravel()[owner]


def runs(seed, columns, rows, reach):
    column = soft(0.72, 0.92, smooth(seed, columns, 1))
    length = 0.15 + reach * smooth(seed + 1, columns // 3, 1)

    return column * (1 - soft(0, length, V * rows % 1))


def chips(seed, cells_across, amount):
    edge = smooth(seed, cells_across) * 0.4 + smooth(seed + 1, cells_across * 2 + 3) * 0.33 + smooth(seed + 4, cells_across * 5) * 0.27
    where = soft(0.45, 0.8, cloud(seed + 2, 5, 2))

    return soft(0.755 - amount, 0.785 - amount, edge + where * 0.09)


def scratches(seed, count, longest=0.22):
    rng = np.random.default_rng(seed)
    out = np.zeros((N, N))

    for _ in range(count):
        x, y = rng.random(2)
        angle, length, wide = rng.normal(0, 0.5) + (rng.random() < 0.3) * 1.5, 0.03 + rng.random() ** 2 * longest, 0.0008 + rng.random() * 0.001
        dx, dy = (U - x + 0.5) % 1 - 0.5, (V - y + 0.5) % 1 - 0.5
        along, off = dx * np.cos(angle) + dy * np.sin(angle), dy * np.cos(angle) - dx * np.sin(angle)
        off = off + 2.0 * (along * along - length * length / 4) * rng.normal(0, 0.25)
        body = (1 - soft(wide, wide + 0.002, np.abs(off))) * (1 - soft(length / 2 * 0.6, length / 2, np.abs(along)))
        out = np.maximum(out, body * (0.4 + 0.6 * rng.random()))

    return out


def plaster(base):
    sand = tile(photo("painted_plaster_wall", 2, 0.009, 0.4), 1) + 0.6 * tile(photo("white_stucco_02", 1.8, 0.008, 0.4), 1)
    trowel = unit(blur(tile(photo("painted_plaster_wall", 2, 0.07, 0.2), 1), 5, 9))
    x = np.clip(unit(sand), -1.8, 2) + 0.6 * np.clip(trowel, -1.6, 1.6) + (cloud(11, 5, 3) - 0.5) * 2

    return shape(x, 0.485, 0.02)


def storey(base):
    sand = tile(photo("painted_plaster_wall", 2, 0.007, 0.3), 1) + 0.7 * unit(smooth(21, 256)) + 0.5 * unit(smooth(22, 400))
    trowel = unit(blur(tile(photo("painted_plaster_wall", 2, 0.06, 0.2), 1), 7, 11))
    x = np.clip(unit(sand), -1.7, 2) * 0.0105 + np.clip(trowel, -1.6, 1.6) * 0.0035
    calm = blur(base, 14, 1)
    x = x + calm + (base - calm) * (1 - soft(0.03, 0.09, V))

    return x + 0.495 - x.mean()


def metal(base):
    d1, d2, owner, tone = voronoi(84, 31)
    spangle = unit(tone + 0.25 * smooth(36, 200))
    dull = cloud(31, 5, 4) - 0.5
    x = spangle * 0.22 + dull * 4.2 - scratches(33, 60, 0.14) * 1.5 - runs(35, 40, 1, 0.7) * 0.7 + (smooth(37, 9, 190) - 0.5) * 0.5

    return shape(x, 0.434, 0.03)


def wood(base):
    return shape(boards(5, 2, 0.0095).T, 0.491, 0.072, 5)


def planks(base):
    return shape(boards(6, 5, 0.0095, True), 0.5, 0.072, 5)


def concrete(base):
    x = unit(tile(photo("concrete_wall_006", 2, 0.035), 1)) + 0.6 * unit(tile(photo("brushed_concrete", 2.5, 0.03), 1))
    stain = cloud(55, 4, 4) - 0.5
    grain = smooth(51, 3, 150) - 0.5
    fx, fy = U * 2 % 1, V * 3 % 1
    seam = np.exp(-np.minimum(fx, 1 - fx) / 2 / 0.0022) + np.exp(-np.minimum(fy, 1 - fy) / 3 / 0.0022)
    tx, ty = (U * 4 % 1 - 0.5) / 4, (V * 3 % 1 - 0.5) / 3
    r = np.hypot(tx, ty)
    hole = 1 - soft(0.007, 0.0095, r)
    ring = 1 - soft(0.0125, 0.0155, r)
    seen = hashed(np.floor(V * 3), np.floor(U * 4), 53)
    run = np.exp(-((tx / 0.0045) ** 2)) * soft(0.0, 0.01, ty) * (1 - soft(0.03, 0.05 + 0.1 * seen, ty)) * soft(0.35, 0.6, seen)
    x = unit(np.maximum(unit(x), -2.2)) * 0.6 + stain * 1.8 + grain * 0.7 - np.minimum(seam, 1) * 2.8 - hole * 2.4 - ring * 0.5 - run * 0.8

    return shape(x, 0.48, 0.029, 4.5)


def precast(base):
    x = unit(tile(photo("brushed_concrete", 2.5, 0.03), 1)) + 0.7 * unit(tile(photo("concrete_wall_006", 2, 0.025), 1))
    stain = cloud(135, 4, 4) - 0.5
    pits = soft(0.9, 0.96, smooth(131, 110)) * soft(0.4, 0.75, smooth(132, 7))
    x = unit(np.maximum(unit(x), -1.5)) * 0.6 + stain * 1.6 + (smooth(133, 120, 3) - 0.5) * 0.8 - pits * 1.8

    return shape(x, 0.5, 0.026, 4)


def shutter(base):
    x = tile(photo("green_metal_rust", 1, 0.03), 1)

    return base + unit(x) * 0.016 - scratches(61, 30) * 0.03 + 0.403 - base.mean()


def fabric(base):
    weave = tile(photo("rough_linen", 0.3, 0.02), 2)
    fold = base - blur(base, 3)

    return shape(unit(weave) + unit(blur(base, 6) - blur(base, 90)) * 0.7, 0.479, 0.042) + fold * 0


def glazed(base, mean):
    return base + mean - base.mean()


def woodgrain(base):
    hewn = tile(photo("rough_wood", 0.5, 0.05), 2, 1, 7)
    grey = tile(shift(photo("dark_wood", 2, 0.06), 0.2, 0.3).T, 1)
    x = unit(hewn) + 0.35 * unit(grey)

    return shape(x.T, 0.498, 0.055)


LOG_ENDS = ((214, 172, 0.3), (380, 94, 2.1), (347, 283, 3.7), (89, 329, 5.2))


def endgrain(base):
    fibre = unit(tile(photo("rough_wood", 0.5, 0.04), 2))
    out = 0.33 + fibre * 0.03
    folder = os.path.join(SRC, "TreeEnd005")
    tone = np.log(np.asarray(Image.open(os.path.join(folder, "diff.img")).convert("L"), np.float32) / 255 + 0.02)
    inside = np.asarray(Image.open(os.path.join(folder, "op.img")).convert("L"), np.float32) / 255
    tone = (tone - blur(tone * inside, 24) / (blur(inside, 24) + 1e-3)) * (inside > 0.5)
    size = tone.shape[0]
    yy, xx = np.mgrid[0:N, 0:N] + 0.5

    for cx, cy, turn in LOG_ENDS:
        dx, dy = (xx - cx + N / 2) % N - N / 2, (yy - cy + N / 2) % N - N / 2
        c, s = np.cos(turn) * size * 0.47 / 104, np.sin(turn) * size * 0.47 / 104
        px = np.clip(size * 0.5 + dx * c - dy * s, 0, size - 1).astype(int)
        py = np.clip(size * 0.5 + dx * s + dy * c, 0, size - 1).astype(int)
        part = inside[py, px] * (np.hypot(dx, dy) < 106)
        reach = np.hypot(dx, dy)
        ring = np.sin(np.hypot(dx * 1.06, dy) * 0.62)
        face = 0.6 + np.clip(tone[py, px], -0.9, 0.5) * 0.34 + ring * 0.016 - 0.05 * soft(84, 104, reach) - 0.03 * (1 - soft(10, 60, reach))
        out = out * (1 - part) + face * part

    return shape(out, 0.5, 0.118)


def stone(base):
    x = tile(photo("rock_08", 1.5, 0.12), 1) + 0.6 * tile(photo("rock_boulder_dry", 1.8, 0.1), 1)

    return shape(x, 0.512, 0.068)


def paintmetal(base):
    coat = unit(tile(photo("green_metal_rust", 1, 0.025), 1))
    x = np.clip(coat, -2, 2) * 0.4 - chips(151, 38, -0.012) * 1.8 - scratches(153, 45, 0.12) * 1.2 + (cloud(155, 4, 4) - 0.5) * 2

    return shape(x, 0.495, 0.02, 3.5)


def panel(base):
    x = tile(photo("white_stucco", 2, 0.035), 1) + 0.7 * tile(photo("concrete_wall_006", 2, 0.035), 1)

    x = np.clip(unit(x), -1.5, 1.8) * 0.017
    out = base + x

    return out + 0.5 - out.mean()


def adobe(base):
    x = tile(photo("sandstone_cracks", 2, 0.12), 1) + 0.6 * tile(photo("red_plaster_weathered", 2, 0.1), 1) + 0.4 * tile(photo("clay_plaster", 2, 0.1), 1)

    return shape(x, 0.5, 0.058)


def corrugated(base):
    sheet = unit(cloud(191, 5, 4)) * 0.6 + unit(smooth(193, 60, 3)) * 0.25
    rib = np.sin(U * 12 * 2 * np.pi)
    lap = 1 - soft(0.004, 0.012, np.minimum(U, 1 - U))
    screw = np.zeros((N, N))
    for y in (0.08, 0.92):
        gx = ((U * 6 - 0.125 + 0.5) % 1 - 0.5) / 6
        screw += 1 - soft(0.005, 0.009, np.hypot(gx, V - y))
    x = rib * 1.3 + sheet * 0.5 - runs(193, 48, 1, 0.8) * 0.35 - lap * 0.9 - screw * 0.7

    return shape(x, 0.5, 0.046)


def strata(base):
    return shape(tile(photo("cliff_side", 1.8, 0.22), 1), 0.5, 0.078)


def snow(base):
    x = tile(photo("snow_02", 2, 0.02, 0.2), 1)

    return shape(np.clip(unit(x), -0.8, 1.6) + unit(base) * 0.9, 0.5, 0.032)


def shingle(base):
    slate = tile(photo("rock_08", 1.5, 0.05), 1)
    x, fy = cells(8, 4, 0.5, unit(slate) * 0.75, 221, 0.0045, 1.7)

    return shape(x - (1 - soft(0, 0.14, fy)) * 1.5, 0.5, 0.082)


def canvas(base):
    weave = tile(photo("hessian_230", 0.3, 0.02), 2)

    return shape(unit(weave) * 0.75 + unit(base) * 0.7, 0.5, 0.04)


def rock(base):
    x = tile(photo("rock_face_03", 2.7, 0.14), 1) + 0.6 * tile(photo("rock_boulder_dry", 1.8, 0.1), 1)

    return shape(np.clip(unit(x), -1.9, 2.2), 0.5, 0.072)


def cinder(base):
    face = tile(photo("rough_concrete", 1.2, 0.04), 1) + 0.6 * tile(photo("concrete_wall_006", 2, 0.05), 1)
    x, fy = cells(6, 3, 0.5, unit(face) * 0.9, 251, 0.0055, 1.0)

    return shape(x, 0.5, 0.066)


def osb(base):
    return shape(crop(photo("oriented_strand_board", 2.5, 0.12, 0.4), 0.5, 4), 0.5, 0.056)


def rustplate(base):
    x = unit(tile(photo("rust_coarse_01", 2.2, 0.03), 1)) + 0.6 * unit(tile(photo("rock_08", 1.5, 0.025), 1))
    x = unit(x) * 0.75 + (cloud(271, 5, 4) - 0.5) * 4.5 - soft(0.82, 0.9, smooth(273, 110)) * 1.4

    return shape(x, 0.5, 0.042)


def barrel(base):
    clay = tile(photo("rock_08", 1.5, 0.05), 1)

    return shape(unit(base) + unit(clay) * 0.36, 0.5, 0.11)


def logs(base):
    y = V * 5
    fy, row = y % 1, np.floor(y)
    grain = np.zeros((N, N), np.float32)
    hewn, old = photo("rough_wood", 0.5, 0.05), photo("old_planks_02", 2, 0.05)
    rng = np.random.default_rng(291)
    edges = np.linspace(0, N, 6).round().astype(int)
    for i in range(5):
        a, b = edges[i], edges[i + 1]
        lo = rng.random() * 0.4
        g = strip(hewn, lo, lo + 0.55, b - a, N, rng.random(), i % 2 == 0)
        lo, hi = OLD_BOARDS[i % 4]
        grain[a:b] = (unit(g) + 0.5 * unit(strip(old, lo, hi, b - a, N, rng.random()))).T + (rng.random() - 0.5)
    round_face = np.sin(fy * np.pi) ** 0.6
    x = round_face * 3.4 + unit(grain) * 0.8 - (1 - soft(0.02, 0.06, np.minimum(fy, 1 - fy))) * 1.6

    return shape(x, 0.5, 0.125)


def stucco(base):
    x = tile(photo("white_stucco", 2, 0.012, 0.4), 1) + 0.7 * tile(photo("painted_plaster_wall", 2, 0.03), 1)
    x = np.clip(unit(x), -1.8, 2.2) + (cloud(301, 4, 3) - 0.5) * 2.5

    return shape(x, 0.5, 0.034)


def flagstone(base):
    d1, d2, owner, tone = voronoi(5, 311)
    face = unit(tile(photo("rock_08", 1.5, 0.08), 1))
    move = np.random.default_rng(313).integers(0, N, (25, 2))
    yy, xx = np.mgrid[0:N, 0:N]
    x = face[(yy + move[owner, 0]) % N, (xx + move[owner, 1]) % N] * 0.7 + (tone - 0.5) * 1.6
    edge = d2 - d1 - (smooth(315, 48) - 0.5) * 0.04
    gap = 1 - soft(0.045, 0.085, edge)

    return shape(x * (1 - gap) - gap * 2.8 + gap * face * 0.4 - np.exp(-np.maximum(edge, 0) / 0.1) * 0.8, 0.5, 0.086)


QUIET = "storey shutter fabric endgrain panel snow canvas barrel shopglass winglass".split()
QUALITY = dict(detail=80, storey=82, panel=82, plainglass=80, shutter=80)


def main():
    global SRC
    SRC, painter = sys.argv[1:3]
    wanted = sys.argv[3:] or NAMES[1:]

    for name in CC0:
        fetch(name)
    fetch_end("TreeEnd005")

    layout = os.path.join(SRC, "layout.bin")
    subprocess.run([painter, layout], check=True)
    raw = np.fromfile(layout, np.float32).reshape(2, len(NAMES), N, N)
    os.makedirs(OUT, exist_ok=True)

    for i, name in enumerate(NAMES):
        if name not in wanted:
            continue

        base = raw[0 if name in QUIET else 1, i].astype(np.float64)

        if name in ("shopglass", "winglass", "plainglass", "leaf", "pvcell", "netmesh"):
            out = finish(name, base)
        else:
            out = globals()[name](base)

        Image.fromarray(np.uint8(np.clip(out, 0, 1) * 255 + 0.5)).save(os.path.join(OUT, f"{name}.jpg"), quality=QUALITY.get(name, 84), optimize=True)


def finish(name, base):
    if name == "netmesh":
        fibre = unit(tile(photo("hessian_230", 0.3, 0.015), 2))

        return base + fibre * 0.02 * soft(0.38, 0.5, base)
    if name == "leaf":
        return base + 0.5 - base.mean()
    if name == "winglass":
        wall = unit(tile(photo("white_stucco_02", 1.8, 0.04), 1))

        return base + wall * 0.024 * (V >= 74 / 256)
    if name == "shopglass":
        worn = unit(tile(photo("green_metal_rust", 1, 0.03), 1))

        return base + worn * 0.02 * (V >= 104 / 256)

    return base


if __name__ == "__main__":
    main()
