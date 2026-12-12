import json
import math
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "near"))
sys.path.insert(0, str(HERE.parent / "scan"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np

import dress
import lap as layout
import near
import pace
import path
import props
import themes
from paint import REGION as KIT_REGION
from scene import CUTOUT, DECAL, GROUND, ROAD, SOLID, Occluders, Scene

SPACING = 2.0
HALF_ROAD = 6.5
LIM = HALF_ROAD + 3.0
FIELD_HALF = 720.0
FIELD_STEP = 2.5
RAIL_HALF = 720.0
RAIL_STEP = 1.25
CELL = 48.0
FAR_CELL = 290.0
DOMAIN_X = 1600.0
DOMAIN_Z = 1300.0
DECAL_LAYER = 7
OLD_DECALS = 5
PAINT_LAYER = 5


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def known(scene):
    return {id(d) for e in scene.items.values() for d, _ in e}


def added(scene, before):
    found = {}

    for (key, lod, kind), entries in scene.items.items():
        for data, _ in entries:
            if id(data) not in before:
                found[id(data)] = (data, kind)

    return list(found.values())


def loop_smooth(pts, sigma):
    return np.stack([near.smooth_loop(pts[:, k], sigma) for k in range(2)], 1)


class Events:
    def __init__(self, T):
        bend = np.roll(T.pts, -4, 0) + np.roll(T.pts, 4, 0) - 2 * T.pts
        curve = near.smooth_loop((bend * T.nrm).sum(1) / 16.0, 5)
        arc = np.abs(curve) > 0.0030
        n = T.n
        self.curve = curve
        self.arc = arc
        self.starts = [i for i in range(n) if arc[i] and not arc[i - 1]]
        self.ends = [i for i in range(n) if not arc[i] and arc[i - 1]]
        ahead = np.full(n, 1e9)
        behind = np.full(n, 1e9)

        for s in self.starts:
            ahead = np.minimum(ahead, ((s - np.arange(n)) % n) * T.spacing)

        for e in self.ends:
            behind = np.minimum(behind, ((np.arange(n) - e) % n) * T.spacing)

        self.ahead = ahead
        self.behind = behind
        self.brake = smooth(150.0, 90.0, ahead) * smooth(-5.0, 15.0, ahead) * (~arc)
        self.exit = smooth(70.0, 10.0, behind) * (~arc)
        mid = np.zeros(n)

        for s in self.starts:
            e = min(self.ends, key=lambda e: (e - s) % n)
            length = (e - s) % n
            centre = (s + length // 2) % n
            gap = np.minimum((np.arange(n) - centre) % n, (centre - np.arange(n)) % n)
            mid = np.maximum(mid, smooth(length * 0.55, 0.0, gap.astype(float)))

        self.apex = mid


def corner_mid(ev, s, n):
    e = min(ev.ends, key=lambda e: (e - s) % n)

    return (s + ((e - s) % n) // 2) % n, (e - s) % n


class Track:
    def __init__(self, theme=None):
        self.theme = theme
        raw, kinds, spacing = layout.centre()
        pts = loop_smooth(raw, 5)
        f = path.fillets(layout.CORNERS)
        origin = f[0]["b"] + f[0]["d1"] * layout.START_ALONG
        start = int(np.argmin(np.linalg.norm(pts - origin, axis=1)))
        self.pts = np.roll(pts, -start, 0)
        self.n = len(self.pts)
        self.spacing = spacing
        self.length = self.n * spacing
        t = np.roll(self.pts, -1, 0) - np.roll(self.pts, 1, 0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        self.tan = t
        self.nrm = np.stack([t[:, 1], -t[:, 0]], 1)
        self.halfs = np.full((self.n, 2), HALF_ROAD)
        self.lim = np.full((self.n, 2), LIM)
        self.lo = 0
        self.hi = self.n
        self.cfg = {"kerb_bend": 0.0026, "kerb_outer": 0.0065, "kerbs": []}
        self.coarse = self.pts[::4]
        self.visual = False
        bend = np.roll(self.pts, -4, 0) + np.roll(self.pts, 4, 0) - 2 * self.pts
        curve = near.smooth_loop((bend * self.nrm).sum(1) / 16.0, 8)
        self.bank = near.smooth_loop(np.clip(curve * 13.0, -0.085, 0.085), 10)
        s = np.arange(self.n) * spacing
        w = 2 * np.pi / self.length
        self.prof = 8.0 * np.sin(w * s + 0.9) + 3.5 * np.sin(2 * w * s + 2.4) + 1.6 * np.sin(3 * w * s + 0.3) + 6.0

    def profile(self, s):
        return np.interp(np.asarray(s) % self.length, np.arange(self.n + 1) * self.spacing, np.append(self.prof, self.prof[0]))

    def bank_at(self, s):
        return np.interp(np.asarray(s) % self.length, np.arange(self.n + 1) * self.spacing, np.append(self.bank, self.bank[0]))

    def nearest(self, x, z):
        shape = np.shape(x)
        x = np.asarray(x, float).ravel()
        z = np.asarray(z, float).ravel()
        d_out = np.empty(len(x))
        s_out = np.empty(len(x))
        lat_out = np.empty(len(x))
        offs = np.arange(-6, 7)

        for a in range(0, len(x), 12000):
            px = x[a : a + 12000]
            pz = z[a : a + 12000]
            d2 = (px[:, None] - self.coarse[None, :, 0]) ** 2 + (pz[:, None] - self.coarse[None, :, 1]) ** 2
            k = d2.argmin(1) * 4
            idx = (k[:, None] + offs) % self.n
            ax = self.pts[idx, 0]
            az = self.pts[idx, 1]
            bx = self.pts[(idx + 1) % self.n, 0]
            bz = self.pts[(idx + 1) % self.n, 1]
            sx = bx - ax
            sz = bz - az
            t = np.clip(((px[:, None] - ax) * sx + (pz[:, None] - az) * sz) / (sx * sx + sz * sz), 0, 1)
            cx = ax + sx * t
            cz = az + sz * t
            dist = np.hypot(px[:, None] - cx, pz[:, None] - cz)
            j = dist.argmin(1)
            r = np.arange(len(j))
            d_out[a : a + 12000] = dist[r, j]
            wrap = (k + offs[j]) % self.n
            s_out[a : a + 12000] = (wrap + t[r, j]) * self.spacing
            lat_out[a : a + 12000] = (px - cx[r, j]) * self.nrm[wrap, 0] + (pz - cz[r, j]) * self.nrm[wrap, 1]

        return d_out.reshape(shape), s_out.reshape(shape), lat_out.reshape(shape)

    def mountains(self, x, z):
        q = np.hypot((x + 30.0) / 760.0, (z - 10.0) / 520.0)
        ridge = 1.0 - np.abs(2 * near.value_noise(x, z, 0.0038, 91) - 1)
        peaks = 0.35 + 0.95 * ridge**1.4
        detail = 0.9 + 0.2 * near.value_noise(x, z, 0.016, 92)
        base = smooth(1.08, 1.9, q)

        return base * base * 230.0 * peaks * detail + smooth(0.95, 1.4, q) * 18.0

    def natural(self, x, z):
        hills = 7.0 * (near.value_noise(x, z, 0.005, 5) - 0.5) + 3.0 * (near.value_noise(x, z, 0.017, 6) - 0.5) + 0.6 * (near.value_noise(x, z, 0.06, 7) - 0.5)

        return hills + self.mountains(x, z)

    def extra(self, x, z, d):
        kind = self.theme["far"] if self.theme else None
        away = smooth(100.0, 190.0, d)

        if kind == "peaks":
            ridge = 1.0 - np.abs(2 * near.value_noise(x, z, 0.0062, 141) - 1)
            spikes = np.clip(ridge - 0.55, 0, 1) ** 1.6 * 210.0
            mounds = (near.value_noise(x, z, 0.011, 142) - 0.4) * 22.0

            return (spikes + np.maximum(mounds, 0)) * away

        if kind == "mesas":
            n = near.value_noise(x, z, 0.0065, 151) + 0.25 * near.value_noise(x, z, 0.02, 152)
            top = smooth(0.66, 0.7, n) * (48.0 + 40.0 * near.value_noise(x, z, 0.003, 153))
            step = smooth(0.58, 0.61, n) * 14.0
            dunes = (np.sin(x * 0.045 + 3.0 * near.value_noise(x, z, 0.01, 154)) * 0.5 + 0.5) * 5.0 * near.value_noise(x, z, 0.004, 155)

            return (top + step + dunes) * away

        if kind == "jungle" and "relief" in self.theme:
            return self.theme["relief"](x, z, d, away)

        if kind == "jungle":
            hills = np.clip(near.value_noise(x, z, 0.0055, 161) - 0.35, 0, 1) ** 1.3 * 120.0
            knolls = np.clip(near.value_noise(x, z, 0.018, 162) - 0.5, 0, 1) * 30.0

            return (hills + knolls) * away

        return 0.0

    def sample(self, x, z):
        d, s, lat = self.nearest(x, z)
        k = 1 - smooth(14.0, 70.0, d)
        base = self.natural(x, z)

        if self.visual:
            base = base + self.extra(x, z, d)

        road = self.profile(s) - self.bank_at(s) * np.clip(lat, -LIM - 2, LIM + 2)
        y = base * (1 - k) + road * k

        if self.visual and self.theme and "carve" in self.theme:
            y = self.theme["carve"](x, z, d, y)

        return y, d

    def height(self, x, z):
        return self.sample(np.asarray(x, float), np.asarray(z, float))[0]

    def ground_normal(self, x, z):
        e = 0.6
        dx = self.height(x + e, z) - self.height(x - e, z)
        dz = self.height(x, z + e) - self.height(x, z - e)
        n = np.stack([-dx, np.full(np.shape(x), 2 * e), -dz], -1)

        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def level(self, ids):
        return self.height

    rail_height = height

    def fold(self, index, offsets):
        return offsets

    def ranged(self, index, grow=0):
        return np.ones(np.shape(index), bool)

    def side(self, index, name):
        if name in ("outer", "inner"):
            ev_curve = (np.roll(self.pts, -4, 0) + np.roll(self.pts, 4, 0) - 2 * self.pts)[index] @ self.nrm[index]
            inner = 1 if ev_curve > 0 else -1

            return -inner if name == "outer" else inner

        return int(name)


class KitScene(Scene):
    def shade(self, data, kind):
        if kind != GROUND or self.ground is None:
            return super().shade(data, kind)

        p = data["pos"]
        surface = self.ground(p[:, 0], p[:, 2])
        deep = p[:, 1] < surface - 0.4

        if not deep.any():
            return super().shade(data, kind)

        lifted = dict(data)
        lifted["pos"] = p.copy()
        lifted["pos"][deep, 1] = surface[deep]

        return super().shade(lifted, kind)


class NoOrtho:
    def pixels(self, x, z):
        return np.zeros((len(x), 4))


def haze(colour, d, theme):
    far = smooth(220.0, 1000.0, d)[:, None]
    lum = colour @ np.array([0.3, 0.59, 0.11])
    colour = colour * (1 - far * 0.2) + lum[:, None] * np.array([0.92, 0.97, 1.06]) * far * 0.2

    return colour * (1 - far * 0.34) + np.array(theme["haze"]) * (0.5 + 0.6 * lum[:, None]) * far * 0.34


def ground_attr(T, x, z, y, d, nrm, theme):
    g = theme["ground"]
    n1 = near.value_noise(x, z, 0.11, 3)
    n2 = near.value_noise(x, z, 0.013, 4)
    n3 = near.value_noise(x, z, 0.43, 5)
    steep = 1 - nrm[..., 1]
    w = np.zeros(x.shape + (4,))
    gravel = smooth(HALF_ROAD + 7.5, HALF_ROAD + 5.5, d) * (d > HALF_ROAD + 0.4)
    patches = np.clip((near.value_noise(x, z, 0.021, 74) - 0.62) * 4.0, 0, 1) * smooth(HALF_ROAD + 10, HALF_ROAD + 26, d)
    scree = smooth(0.12, 0.22, steep)
    dirt = np.clip((n2 - 0.5) * 3.0, 0, 1) * g["patchy"] + scree * 0.6 + patches * 0.8
    paved = (d < HALF_ROAD + 0.4).astype(float)
    main = np.clip(1 - dirt - gravel, 0, 1)
    w[..., 0] = paved
    w[..., 1] = main * (1 - paved)
    w[..., 2] = np.clip(dirt, 0, 1) * (1 - paved) * (1 - gravel)
    w[..., 3] = gravel * (1 - paved)
    w /= np.maximum(w.sum(-1, keepdims=True), 1e-6)
    a = np.array(g["main"])
    b = np.array(g["main_b"])
    tone = np.clip(n2 * 1.5 - 0.25, 0, 1)[..., None]
    main_t = a + (b - a) * tone
    broad = near.value_noise(x, z, 0.004, 79)[..., None]
    main_t = main_t * (0.9 + 0.2 * broad)
    asphalt = np.broadcast_to(np.array(theme["asphalt"]["base"]), x.shape + (3,))
    tint = asphalt * w[..., 0:1] + main_t * w[..., 1:2] + np.array(g["dirt"]) * w[..., 2:3] + np.array(g["gravel"]) * w[..., 3:4]
    tint = tint * (0.9 + 0.2 * n1)[..., None] * (0.95 + 0.1 * n3)[..., None]
    tint = haze(tint.reshape(-1, 3), d.reshape(-1), theme).reshape(tint.shape)

    return w, tint


def crease_of(y, r):
    pad = np.pad(y, 2, mode="edge")
    mean = sum(pad[2 + j : pad.shape[0] - 2 + j, 2 + i : pad.shape[1] - 2 + i] for j in (-2, 0, 2) for i in (-2, 0, 2)) / 9.0

    return np.clip((y - mean) / (r * 0.6), -1.5, 1.5)


def rock_weight(pos, nrm, d, far):
    x, z = pos[:, 0], pos[:, 2]
    ny = nrm[:, 1]
    lump = near.value_noise(x, z, 0.03, 64) - 0.5
    w = smooth(0.88, 0.74, ny + 0.06 * lump)
    w = np.clip((w - 0.5) * 1.7 + 0.5 + lump * 0.5, 0, 1)

    if not far:
        w = w * smooth(HALF_ROAD + 10, HALF_ROAD + 18, d)

    return w


def rock_tone(pos, nrm, crease, d, tint, theme):
    r = theme["rock"]
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    ny = nrm[:, 1]
    warm = np.clip(near.value_noise(x, z, 0.0045, 59) * 1.9 - 0.45, 0, 1)
    broad = near.value_noise(x, z, 0.0012, 61)
    colour = np.array(r["cool"])[None] * (1 - warm[:, None]) + np.array(r["warm"])[None] * warm[:, None]
    colour = colour * (1 - 0.5 * broad[:, None]) + np.array(r["dark"]) * 0.5 * broad[:, None]
    warp = y + 18.0 * (near.value_noise(x, z, 0.006, 57) - 0.5)
    strata = 0.5 + 0.5 * np.sin(warp * (0.3 if theme["far"] == "mesas" else 0.09) + 2.0 * near.value_noise(x, z, 0.012, 58))
    mid = near.value_noise(x, z + y * 0.5, 0.022, 55)
    big = near.value_noise(x, z, 0.0085, 54)
    cliff = smooth(0.8, 0.5, ny)
    colour = colour * (0.74 + 0.2 * strata + 0.14 * mid + 0.16 * big - 0.14 * cliff)[:, None]
    colour = colour * (1 - 0.45 * np.clip(-crease * 1.3, 0, 1) + 0.14 * np.clip(crease * 1.3, 0, 1))[:, None]
    up = smooth(0.62, 0.9, ny)
    moss = near.value_noise(x, z, 0.02, 56)
    green = np.clip(up * 0.7 + (moss - 0.5) * 1.4, 0, 0.75) * max(r["moss"], 0.15 if theme["far"] == "peaks" else 0.0)
    colour = colour * (1 - green[:, None]) + tint * green[:, None]
    line = y + 26 * (near.value_noise(x, z, 0.008, 60) - 0.5) + 10 * (near.value_noise(x, z, 0.03, 62) - 0.5)
    lo, hi = r.get("snow_slope", (0.45, 0.75))
    snow = smooth(r["snow_line"], r["snow_line"] + 30.0, line) * smooth(lo, hi, ny + 0.12 * (mid - 0.5))
    colour = colour * (1 - snow[:, None] * 0.85) + np.array(r["snow"]) * snow[:, None] * 0.85

    return haze(colour, d, theme)


def terrain_parts(scene, lod, key, tris, pos, flat_w, flat_t, flat_n, raw, crease, d, far, theme):
    wr = rock_weight(pos, raw, d, far)
    tone = rock_tone(pos, raw, crease, d, flat_t, theme)
    lo = wr[tris].min(1)
    hi = wr[tris].max(1)
    rock = lo > 0.97
    grass = hi < 0.03
    mixed = ~rock & ~grass
    main = theme["ground"]["layers"][1]

    for sel, layer, layer_b, weight, colour in (
        (rock, props.GROUND_ROCK, props.GROUND_ROCK, 0.0, tone),
        (mixed, main, props.GROUND_ROCK, wr, flat_t * (1 - wr[:, None]) + tone * wr[:, None]),
    ):
        if not sel.any():
            continue

        used, inverse = np.unique(tris[sel].reshape(-1), return_inverse=True)
        w = weight if np.isscalar(weight) else weight[used]
        scene.add(GROUND, (lod,), pos[used], inverse.reshape(-1, 3), np.zeros((len(used), 2)), colour[used], flat_n[used], layer, layer_b, w, key=key)

    if grass.any():
        near.add_ground(scene, lod, key, tris[grass], pos, flat_w, flat_t, flat_n)

    return wr, tone


def relief_normals(T, x, z, r, d):
    e = r * 0.5
    lift = 1 + 0.5 * smooth(20.0, 70.0, d)
    dx = (T.height(x + e, z) - T.height(x - e, z)) / (2 * e)
    dz = (T.height(x, z + e) - T.height(x, z - e)) / (2 * e)

    return np.stack([-dx * lift, np.ones(np.shape(x)), -dz * lift], -1)


def skirts(scene, lod, key, pos, lines, wr, flat_w, skirt_t, flat_n, depth):
    for line in lines:
        e0 = line[:-1]
        e1 = line[1:]
        m = len(e0)

        if m == 0:
            continue

        topi = np.concatenate([e0, e1])
        low = pos[topi] - [0, depth, 0]
        verts = np.concatenate([pos[topi], low])
        t = np.arange(m)
        st = np.concatenate([np.stack([t, t + m, t + 3 * m], 1), np.stack([t, t + 3 * m, t + 2 * m], 1)])
        source = np.concatenate([topi, topi])
        main = np.where(wr[source] > 0.5, props.GROUND_ROCK, near.LAYER[flat_w[source].argmax(1)])
        scene.add(GROUND, (lod,), verts, st, np.zeros((len(verts), 2)), skirt_t[source], flat_n[source], main, weight=0.0, key=key)


def add_cell(T, scene, key, rect, r, lod, theme):
    x0, z0, x1, z1 = rect
    nx = int(round((x1 - x0) / r))
    nz = int(round((z1 - z0) / r))
    xs = x0 + (np.arange(nx + 3) - 1) * r
    zs = z0 + (np.arange(nz + 3) - 1) * r
    gx, gz = np.meshgrid(xs, zs)
    y, d = T.sample(gx, gz)
    gy, gx_ = np.gradient(y, r)
    raw_all = np.stack([-gx_, np.full(y.shape, 1.0), -gy], -1)
    raw_all /= np.linalg.norm(raw_all, axis=-1, keepdims=True)
    nrm_all = relief_normals(T, gx, gz, r, d)
    nrm_all /= np.linalg.norm(nrm_all, axis=-1, keepdims=True)
    crease = crease_of(y, r)[1:-1, 1:-1].reshape(-1)
    y = y[1:-1, 1:-1]
    d = d[1:-1, 1:-1]
    nrm = nrm_all[1:-1, 1:-1]
    raw = raw_all[1:-1, 1:-1].reshape(-1, 3)
    gx = gx[1:-1, 1:-1]
    gz = gz[1:-1, 1:-1]
    under = d < HALF_ROAD + 7.0
    py = y - np.where(under, 0.1 + 0.05 * lod, 0.0)
    w, tint = ground_attr(T, gx, gz, y, d, raw_all[1:-1, 1:-1], theme)
    pos = np.stack([gx, py, gz], -1).reshape(-1, 3)
    flat_w = w.reshape(-1, 4)
    flat_t = tint.reshape(-1, 3)
    flat_n = nrm.reshape(-1, 3)
    row = nx + 1
    j, i = np.mgrid[0:nz, 0:nx]
    a = (j * row + i).reshape(-1)
    tris = np.concatenate([np.stack([a, a + row + 1, a + row], 1), np.stack([a, a + 1, a + row + 1], 1)])
    dtri = d.reshape(-1)[tris]
    hidden = (dtri.max(1) < HALF_ROAD - 0.6) | ((dtri.min(1) > HALF_ROAD + 0.2) & (dtri.max(1) < HALF_ROAD + 6.2) & (lod < 2))
    tris = tris[~hidden]
    wr, tone = terrain_parts(scene, lod, key, tris, pos, flat_w, flat_t, flat_n, raw, crease, d.reshape(-1), False, theme)
    skirt_t = flat_t * (1 - wr[:, None]) + tone * wr[:, None]
    lines = [np.arange(nx + 1), np.arange(nx + 1) + nz * row, np.arange(nz + 1) * row, np.arange(nz + 1) * row + nx]
    skirts(scene, lod, key, pos, lines, wr, flat_w, skirt_t, flat_n, 4.0 + 0.5 * lod)


def build_ground(T, scene, theme):
    gx = np.arange(-DOMAIN_X, DOMAIN_X + 1, CELL)
    gz = np.arange(-DOMAIN_Z, DOMAIN_Z + 1, CELL)
    near_keys = set()

    for xi in range(len(gx) - 1):
        for zi in range(len(gz) - 1):
            cx = (gx[xi] + gx[xi + 1]) / 2
            cz = (gz[zi] + gz[zi + 1]) / 2

            if float(T.nearest(np.array([cx]), np.array([cz]))[0][0]) < 160:
                near_keys.add((xi, zi))

    for xi, zi in sorted(near_keys):
        x0, z0 = gx[xi], gz[zi]
        rect = (x0, z0, x0 + CELL, z0 + CELL)
        key = (int(np.floor((x0 + CELL / 2) / CELL)), int(np.floor((z0 + CELL / 2) / CELL)))
        dist = float(T.nearest(np.array([x0 + CELL / 2]), np.array([z0 + CELL / 2]))[0][0]) - 34

        for lod in range(3):
            r = (3.0 if dist <= 26 else 6.0 if dist <= 68 else 12.0) if lod == 0 else ((6.0 if dist <= 68 else 12.0) if lod == 1 else 12.0)
            add_cell(T, scene, key, rect, r, lod, theme)

    print("near cells", len(near_keys))
    count = 0
    fx0 = -math.ceil(DOMAIN_X / FAR_CELL) * FAR_CELL
    fz0 = -math.ceil(DOMAIN_Z / FAR_CELL) * FAR_CELL

    for x0 in np.arange(fx0, DOMAIN_X, FAR_CELL):
        for z0 in np.arange(fz0, DOMAIN_Z, FAR_CELL):
            key = (1000 + int(np.floor((x0 + FAR_CELL / 2) / FAR_CELL)), 1000 + int(np.floor((z0 + FAR_CELL / 2) / FAR_CELL)))
            nx = int(round(FAR_CELL / 18.0))
            sx = FAR_CELL / nx
            xs = x0 + np.arange(nx + 1) * sx
            zs = z0 + np.arange(nx + 1) * sx
            keep = np.ones((nx, nx), bool)

            for qi in range(nx):
                for qj in range(nx):
                    cxk = int(np.floor((xs[qi] + sx / 2 + DOMAIN_X) / CELL))
                    czk = int(np.floor((zs[qj] + sx / 2 + DOMAIN_Z) / CELL))

                    if (cxk, czk) in near_keys:
                        keep[qj, qi] = False

            if not keep.any():
                continue

            add_far(T, scene, key, xs, zs, keep, theme)
            count += 1

    print("far cells", count)


def add_far(T, scene, key, xs, zs, keep, theme):
    nx = len(xs) - 1
    r = xs[1] - xs[0]
    ext_x = np.concatenate([[xs[0] - r], xs, [xs[-1] + r]])
    ext_z = np.concatenate([[zs[0] - r], zs, [zs[-1] + r]])
    gx, gz = np.meshgrid(ext_x, ext_z)
    y, d = T.sample(gx, gz)
    gy, gx_ = np.gradient(y, r)
    raw_all = np.stack([-gx_, np.full(y.shape, 1.0), -gy], -1)
    raw_all /= np.linalg.norm(raw_all, axis=-1, keepdims=True)
    nrm_all = relief_normals(T, gx, gz, r, d)
    nrm_all /= np.linalg.norm(nrm_all, axis=-1, keepdims=True)
    crease = crease_of(y, r)[1:-1, 1:-1].reshape(-1)
    y = y[1:-1, 1:-1]
    d = d[1:-1, 1:-1]
    nrm = nrm_all[1:-1, 1:-1]
    raw = raw_all[1:-1, 1:-1].reshape(-1, 3)
    gx = gx[1:-1, 1:-1]
    gz = gz[1:-1, 1:-1]
    w, tint = ground_attr(T, gx, gz, y, d, raw_all[1:-1, 1:-1], theme)
    under = np.pad(~keep, 1, constant_values=True)
    sunk = under[:-1, :-1] & under[1:, :-1] & under[:-1, 1:] & under[1:, 1:]
    y = y - np.where(sunk, 4.0, 0.0)
    pos = np.stack([gx, y, gz], -1).reshape(-1, 3)
    flat_w = w.reshape(-1, 4)
    flat_t = tint.reshape(-1, 3)
    flat_n = nrm.reshape(-1, 3)
    row = nx + 1
    j, i = np.mgrid[0:nx, 0:nx]
    a = (j * row + i).reshape(-1)
    tris = np.concatenate([np.stack([a, a + row + 1, a + row], 1), np.stack([a, a + 1, a + row + 1], 1)])
    wr, tone = terrain_parts(scene, 2, key, tris, pos, flat_w, flat_t, flat_n, raw, crease, d.reshape(-1), True, theme)
    skirt_t = flat_t * (1 - wr[:, None]) + tone * wr[:, None]
    lines = []

    for line, ok in (
        (np.arange(nx + 1), keep[0, :]),
        (np.arange(nx + 1) + nx * row, keep[-1, :]),
        (np.arange(nx + 1) * row, keep[:, 0]),
        (np.arange(nx + 1) * row + nx, keep[:, -1]),
    ):
        e0 = line[:-1][ok]
        e1 = line[1:][ok]
        lines.append((e0, e1))

    for e0, e1 in lines:
        if len(e0) == 0:
            continue

        m = len(e0)
        topi = np.concatenate([e0, e1])
        low = pos[topi] - [0, 14.0, 0]
        verts = np.concatenate([pos[topi], low])
        t = np.arange(m)
        st = np.concatenate([np.stack([t, t + m, t + 3 * m], 1), np.stack([t, t + 3 * m, t + 2 * m], 1)])
        source = np.concatenate([topi, topi])
        main = np.where(wr[source] > 0.5, props.GROUND_ROCK, near.LAYER[flat_w[source].argmax(1)])
        scene.add(GROUND, (2,), verts, st, np.zeros((len(verts), 2)), skirt_t[source], flat_n[source], main, weight=0.0, key=key)


def repair_zones(T, ev, line):
    zones = []
    n = T.n
    rng = np.random.default_rng(17)

    for k, s in enumerate(ev.starts):
        a = (s - int(rng.uniform(52, 64))) % n
        b = (s - int(rng.uniform(14, 24))) % n
        ids = (a + np.arange((b - a) % n)) % n
        centre = float(np.mean(line[ids]))
        half = float(rng.uniform(2.8, 4.0))
        zones.append((a, b, max(centre - half, -HALF_ROAD + 0.8), min(centre + half, HALF_ROAD - 0.8), 0.17))

    zones.append(((-38) % n, 6, -HALF_ROAD + 0.8, HALF_ROAD - 0.8, 0.08))

    return zones


def zone_mask(T, zones, idx, offs):
    m = np.zeros(offs.shape)
    depth = np.zeros(offs.shape)
    n = T.n

    for a, b, lo, hi, dark in zones:
        length = (b - a) % n
        inside = (((idx[:, None] - a) % n) <= length).astype(float)
        lateral = smooth(lo - 0.5, lo + 0.2, offs) * (1 - smooth(hi - 0.2, hi + 0.5, offs))
        hit = inside * lateral
        m = np.maximum(m, hit)
        depth = np.maximum(depth, hit * dark)

    return m, depth


def edge_lobes(along, side, scale, seed):
    a = near.value_noise(along, np.full(np.shape(along), side * 37.0), 1 / 7.0, seed)
    b = near.value_noise(along, np.full(np.shape(along), side * 53.0), 1 / 2.3, seed + 1)

    return np.clip((a * 0.75 + b * 0.35 - 0.35) * 2.2, 0, 1) * scale


def road(T, scene, ev, theme):
    A = theme["asphalt"]
    line, bend = near.racing_line(T)
    zones = repair_zones(T, ev, line)
    s_all = np.arange(T.n) * T.spacing
    base = np.array(A["base"])
    ew = A["edge_width"]

    for lod, (step, across) in enumerate(((1, 12), (2, 6), (5, 3))):
        ids = list(range(T.lo, T.hi, step)) + [T.hi]
        rows = []

        for raw in ids:
            i = raw % T.n
            hl, hr = T.halfs[i]
            inner = np.linspace(-hl + ew, hr - ew, across + 1)
            strips = [
                (np.array([-hl - 0.45, -hl - 0.1, -hl + 0.25]), "edge", -1),
                (np.array([-hl + 0.25, -hl + 0.5]), "paint", -1),
                (np.array([-hl + 0.5, -hl + ew]), "blend", -1),
                (inner, "main", 0),
                (np.array([hr - ew, hr - 0.5]), "blend", 1),
                (np.array([hr - 0.5, hr - 0.25]), "paint", 1),
                (np.array([hr - 0.25, hr + 0.1, hr + 0.45]), "edge", 1),
            ]
            rows.append((i, raw, strips))

        groups = []

        for k in range(len(rows) - 1):
            i = rows[k][0]
            key = (int(np.floor(T.pts[i, 0] / CELL)), int(np.floor(T.pts[i, 1] / CELL)))

            if groups and groups[-1][0] == key:
                groups[-1][2] = k + 1
            else:
                groups.append([key, k, k + 1])

        for key, first, last in groups:
            for s in range(len(rows[first][2])):
                kind = rows[first][2][s][1]
                side = rows[first][2][s][2]
                offs = np.array([rows[k][2][s][0] for k in range(first, last + 1)])
                idx = np.array([rows[k][0] for k in range(first, last + 1)])
                x = T.pts[idx, 0, None] + T.nrm[idx, 0, None] * offs
                z = T.pts[idx, 1, None] + T.nrm[idx, 1, None] * offs
                y = T.height(x, z) + 0.014
                hl = T.halfs[idx, 0, None]
                outer = np.minimum(offs + hl, hl - offs)
                y = np.where(outer < -0.2, y - 0.07, y)
                y = y + A["crown"] * np.clip(1 - (offs / hl) ** 2, 0, 1)
                broad = near.value_noise(x, z, 0.06, 12)
                mid = near.value_noise(x, z, 0.21, 13)
                along = s_all[idx][:, None] + 0 * offs
                sector = near.value_noise(along, np.zeros_like(offs), 1 / 160.0, 41) - 0.5
                patchy = near.value_noise(along, offs, 1 / 19.0, 42) - 0.5
                shade = 1 + 0.07 * (broad - 0.5) + 0.04 * (mid - 0.5) + A["sector"] * 2 * sector + A["patch"] * 2 * patchy
                repaired, depth = zone_mask(T, zones, idx, offs)
                shade = shade * (1 - depth)
                off = offs - line[idx, None]
                breakup = 0.55 + 0.9 * near.value_noise(along, offs * 0.3, 1 / 21.0, 15)
                old = 0.12 * np.exp(-((off / 2.1) ** 2)) * breakup
                event = np.clip(ev.brake[idx, None] + ev.apex[idx, None] * 0.55 + ev.exit[idx, None] * 0.5, 0, 1.2)
                pairs = 0.11 * np.exp(-(((np.abs(off) - 0.85) / 0.38) ** 2)) * event * (0.5 + near.value_noise(along, offs, 1 / 9.0, 16))
                shade = shade * (1 - (old + pairs) * A["rubber"] * (1 - repaired * 0.7))
                tint = base[None, None, :] * shade[..., None]
                tint = tint * (1 + repaired[..., None] * (np.array(A["repair"]) - 1))
                lane = np.abs(offs) / hl
                wet = np.clip(A["wet"] * (0.55 + 0.9 * lane**2) * (0.6 + 0.8 * near.value_noise(x, z, 0.05, 18)), 0, 1)
                lobes = edge_lobes(along, side, A["edge_lobes"], 77)
                creep = np.clip(1 - outer / ew, 0, 1)
                edge_t = np.array(A["edge_tint"]) * (0.9 + 0.2 * near.value_noise(x, z, 0.4, 19))[..., None]
                pos = np.stack([x, y, z], -1)
                verts, tris = props.strip(pos)
                normal = T.ground_normal(x, z).reshape(-1, 3)

                if kind == "paint":
                    worn = np.clip(ev.apex[idx, None] * 0.35 + ev.brake[idx, None] * 0.1 + lobes * 0.5, 0, 0.8)
                    wear = np.clip(1.0 - theme["paint"]["wear"] * 0.35 * (0.5 + 0.5 * near.value_noise(along, offs, 0.35, 21)) - worn * 0.3, 0.55, 1.0)
                    colour = np.array(theme["paint"]["edge"])[None, None] * wear[..., None] + tint * (1 - wear[..., None]) * 0.9
                    scene.add(GROUND, (lod,), verts, tris, np.zeros((len(verts), 2)), colour.reshape(-1, 3), normal, PAINT_LAYER, A["edge_layer"], (lobes * creep * 0.7).reshape(-1), key=key, wet=wet.reshape(-1))
                elif kind in ("edge", "blend"):
                    k = np.clip(lobes * (0.35 + creep * 0.9) + smooth(0.2, -0.3, outer) * 0.8, 0, 1)
                    colour = tint * (1 - k[..., None]) + edge_t * k[..., None]
                    scene.add(GROUND, (lod,), verts, tris, np.zeros((len(verts), 2)), colour.reshape(-1, 3), normal, A["layer"], A["edge_layer"], k.reshape(-1), key=key, wet=wet.reshape(-1))
                else:
                    scene.add(ROAD if lod == 0 else GROUND, (lod,), verts, tris, np.zeros((len(verts), 2)), tint.reshape(-1, 3), normal, A["layer"], weight=1.0 if lod == 0 else 0.0, key=key, wet=wet.reshape(-1))

    return line, zones


def kit_decal(T, scene, centre, along_dir, across_dir, length, width, region, tint, alpha, lift=0.03, lods=(0, 1), layer=DECAL_LAYER):
    table = KIT_REGION if layer == DECAL_LAYER else near.REGION
    u0, v0, u1, v1 = table[region]
    d = np.asarray(along_dir, float)
    d = d / np.linalg.norm(d)
    side = np.asarray(across_dir, float)
    side = side / np.linalg.norm(side)
    n = max(int(length / 1.2), 1)
    t = np.linspace(-0.5, 0.5, n + 1) * length
    across = np.linspace(0, 1, max(int(width / 1.0), 1) + 1) * width
    x = centre[0] + d[0] * t[:, None] + side[0] * across[None, :]
    z = centre[1] + d[1] * t[:, None] + side[1] * across[None, :]
    d_, s_, lat_ = T.nearest(x, z)
    y = T.height(x, z) + lift + T.cfg.get("crown", 0.0) * np.clip(1 - (lat_ / HALF_ROAD) ** 2, 0, 1)
    uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * (t[:, None] / length + 0.5), v0 + (v1 - v0) * (across[None, :] / width)), -1)
    verts, tris = props.strip(np.stack([x, y, z], -1))
    scene.add(DECAL, lods, verts, tris, uv.reshape(-1, 2), tint, T.ground_normal(x, z).reshape(-1, 3), layer, weight=alpha)


def path_decal(T, scene, start, count, offset, width, region, tint, alpha, lift=0.034, lods=(0, 1), layer=OLD_DECALS):
    table = KIT_REGION if layer == DECAL_LAYER else near.REGION
    u0, v0, u1, v1 = table[region]
    idx = (start + np.arange(count + 1)) % T.n
    off = offset if np.ndim(offset) else np.full(count + 1, offset)
    across = np.array([-0.5, 0.0, 0.5]) * width
    x = T.pts[idx, 0, None] + T.nrm[idx, 0, None] * (off[:, None] + across)
    z = T.pts[idx, 1, None] + T.nrm[idx, 1, None] * (off[:, None] + across)
    y = T.height(x, z) + lift + T.cfg.get("crown", 0.0) * np.clip(1 - ((off[:, None] + across[None, :]) / HALF_ROAD) ** 2, 0, 1)
    uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * np.linspace(0, 1, count + 1)[:, None], v0 + (v1 - v0) * (across[None, :] / width + 0.5)), -1)
    verts, tris = props.strip(np.stack([x, y, z], -1))
    scene.add(DECAL, lods, verts, tris, uv.reshape(-1, 2), tint, T.ground_normal(x, z).reshape(-1, 3), layer, weight=alpha)


def line_run(T, scene, offset, width, tint, alpha, dash=None):
    n = T.n
    step = 12

    if dash is None:
        for k in range(0, n, step):
            path_decal(T, scene, k, step, offset, width, "line", tint, alpha, 0.036, (0, 1))

        return

    on, period = dash

    for k in range(0, n - period, period):
        path_decal(T, scene, k, on, offset, width, "line", tint, alpha, 0.036, (0, 1))


def markings(T, scene, ev, theme, line, zones):
    rng = np.random.default_rng(23)
    n = T.n
    tan = T.tan
    white = (0.88, 0.88, 0.86)
    P = theme["paint"]
    hl = HALF_ROAD
    count = int((2 * hl - 0.9) // 1.1)

    for k in range(count):
        o = -hl + 0.45 + (k + 0.5) * (2 * hl - 0.9) / count
        c = T.pts[0] + T.nrm[0] * o
        near.decal(T, scene, c, tan[0], 0.9, (2 * hl - 0.9) / count, "check", (0.82, 0.82, 0.80), 0.92, 0.04, (0, 1), 1)

    for slot in range(11):
        s = int(round(-3.0 - slot * 3.5)) % n
        lat = 2.6 * (1 if slot % 2 == 0 else -1)
        right = np.array([-tan[s, 1], tan[s, 0]])
        c = T.pts[s] + right * lat
        front = c + tan[s] * 2.7
        near.decal(T, scene, front, right, 2.5, 0.2, "line", white, 0.9, 0.04, (0, 1))

        for end in (-1.16, 1.16):
            near.decal(T, scene, front - tan[s] * 0.55 + right * end, tan[s], 1.1, 0.16, "line", white, 0.9, 0.04, (0, 1))

    chevrons(T, scene, ev, P["edge"])

    skid = theme["skid"]

    for s in ev.starts:
        for k in range(int(rng.integers(3, 6))):
            length = int(rng.integers(10, 30))
            end = (s - int(rng.integers(0, 14))) % n
            begin = (end - length) % n
            lane = line[(begin + np.arange(length + 1)) % n] + rng.normal(0, 0.7) + np.linspace(0, rng.normal(0, 0.8), length + 1)
            alpha = float(rng.uniform(*skid["alpha"]))
            path_decal(T, scene, begin, length, np.clip(lane, -hl + 1.5, hl - 1.5), rng.uniform(1.6, 1.9), "skid", skid["tint"], alpha, 0.034 + rng.random() * 0.004)

        m, span = corner_mid(ev, s, n)

        for k in range(int(rng.integers(1, 3))):
            length = int(min(span, 60) * rng.uniform(0.6, 1.0)) + 6
            begin = (s + int(rng.integers(-4, 6))) % n
            lane = line[(begin + np.arange(length + 1)) % n] + np.linspace(rng.normal(0, 0.6), rng.normal(0, 2.2), length + 1)
            path_decal(T, scene, begin, length, np.clip(lane, -hl + 1.5, hl - 1.5), rng.uniform(1.6, 1.9), "skid", skid["tint"], float(rng.uniform(*skid["alpha"])) * 0.9, 0.035)

    for _ in range(14):
        s = int(rng.integers(0, n))
        length = int(rng.integers(10, 34))
        lane = line[(s + np.arange(length + 1)) % n] + rng.normal(0, 1.4) + np.linspace(0, rng.normal(0, 0.8), length + 1)
        path_decal(T, scene, s, length, np.clip(lane, -hl + 1.5, hl - 1.5), rng.uniform(1.65, 1.95), "skid", skid["tint"], float(rng.uniform(*skid["alpha"])) * 0.6, 0.034 + rng.random() * 0.004)

    for a, b, lo, hi, dark in zones:
        for end in (a, b):
            mid = (lo + hi) / 2
            c = T.pts[end] + T.nrm[end] * mid
            near.decal(T, scene, c, T.nrm[end], hi - lo, 0.08, "line", (0.16, 0.16, 0.17), 0.14, 0.037, (0,))

    for k in range(10, n - 4, 27):
        side = 1 if ev.curve[k] > 0 else -1
        c = T.pts[k] + T.nrm[k] * side * (hl - 0.9)
        near.decal(T, scene, c, tan[k], 0.85, 0.5, "drain", (0.62, 0.62, 0.64), 1.0, 0.032)

    for spec in theme["decals"]:
        place_decals(T, scene, ev, rng, spec, line)


def chevrons(T, scene, ev, tint):
    n = T.n

    for s in ev.starts:
        for back in (30, 22, 14):
            i = (s - back) % n
            tip = T.pts[i] + T.tan[i] * 0.7

            for arm in (-1, 1):
                d = T.tan[i] * 0.7 + T.nrm[i] * arm * 1.5
                length = float(np.linalg.norm(d))
                near.decal(T, scene, tip - d * 0.5, d, length + 0.2, 0.26, "line", tint, 0.92, 0.039, (0, 1))


def place_decals(T, scene, ev, rng, spec, line):
    n = T.n
    hl = HALF_ROAD
    every = spec["every"]
    rule = spec["rule"]
    k = int(rng.integers(0, every))

    while k < n:
        i = k % n
        length = float(rng.uniform(*spec["len"]))
        width = float(rng.uniform(*spec["width"]))
        alpha = float(rng.uniform(*spec["alpha"]))
        tan = T.tan[i]
        nrm = T.nrm[i]
        step = every

        if rule in ("edge", "edge_line"):
            sign = 1 if rng.random() < 0.5 else -1
            inset = 0.45 if rule == "edge" else rng.uniform(1.0, 2.0)
            outer = T.pts[i] + nrm * sign * (hl + inset)
            kit_decal(T, scene, outer, tan, -nrm * sign, length, width, spec["region"], spec["tint"], alpha, 0.03 + rng.random() * 0.004)
        elif rule == "corner_in":
            if not ev.arc[i]:
                k += 2
                continue

            sign = 1 if ev.curve[i] > 0 else -1
            outer = T.pts[i] + nrm * sign * (hl + 0.5)
            kit_decal(T, scene, outer, tan, -nrm * sign, length, width, spec["region"], spec["tint"], alpha, 0.031 + rng.random() * 0.004)
        elif rule == "lane":
            o = line[i] + rng.choice([-1, 1]) * rng.uniform(0.6, 1.1)
            c = T.pts[i] + nrm * np.clip(o, -hl + 1.2, hl - 1.2) - nrm * width / 2
            kit_decal(T, scene, c, tan, nrm, length, width, spec["region"], spec["tint"], alpha, 0.033)
        else:
            o = rng.uniform(-hl + 1.5, hl - 1.5 - width)
            turn = rng.uniform(-0.3, 0.3)
            d = np.array([tan[0] * math.cos(turn) - tan[1] * math.sin(turn), tan[0] * math.sin(turn) + tan[1] * math.cos(turn)])
            c = T.pts[i] + nrm * o
            kit_decal(T, scene, c, d, np.array([d[1], -d[0]]) * (1 if nrm @ np.array([d[1], -d[0]]) > 0 else -1), length, width, spec["region"], spec["tint"], alpha, 0.029)

        k += int(step * rng.uniform(0.6, 1.4)) + 1


def shoulder(T, scene, ev, theme):
    bands = theme["shoulder"]
    edges = [0.0] + [b["to"] for b in bands]
    es = np.unique(np.concatenate([np.linspace(edges[k], edges[k + 1], 4 if k < len(bands) - 1 else 3) for k in range(len(bands))]))
    es = np.concatenate([[0.12], es[es > 0.12]])

    for lod, step, cols in ((0, 1, es), (1, 3, es[:: max(len(es) // 4, 1)])):
        cols = np.unique(np.concatenate([cols, es[-1:]]))
        ids = np.array(list(range(0, T.n, step)) + [T.n]) % T.n

        for side, sign in ((0, -1), (1, 1)):
            off = sign * (T.halfs[ids, side][:, None] + cols[None, :])
            x = T.pts[ids, 0, None] + T.nrm[ids, 0, None] * off
            z = T.pts[ids, 1, None] + T.nrm[ids, 1, None] * off
            y = T.height(x, z) - 0.012
            e = np.broadcast_to(cols[None, :], x.shape)
            n1 = near.value_noise(x, z, 0.45, 61)
            n2 = near.value_noise(x, z, 0.08, 62)
            n3 = near.value_noise(x, z, 1.3, 63)
            la = np.zeros(x.shape, int)
            lb = np.zeros(x.shape, int)
            weight = np.zeros(x.shape)
            tint = np.zeros(x.shape + (3,))
            lift = np.zeros(x.shape)
            wet = np.zeros(x.shape)
            lo = 0.0

            for b in bands:
                inside = (e >= lo - 1e-6) & (e <= b["to"] + 1e-6)
                la = np.where(inside, b["a"], la)
                lb = np.where(inside, b["b"], lb)
                blend = b.get("blend")
                wv = smooth(blend[0], blend[1], e + (n1 - 0.5) * 0.8) if blend else np.zeros(x.shape)
                weight = np.where(inside, np.clip(wv + (n2 - 0.5) * 0.3, 0, 1), weight)
                tint = np.where(inside[..., None], np.array(b["tint"]) * (0.86 + 0.22 * n3 + 0.1 * (n2 - 0.5))[..., None], tint)
                wet = np.where(inside, b.get("wet", 0.0), wet)
                lo = b["to"]

            lifts = np.array([0.0] + [b["lift"] for b in bands])
            lift = np.interp(e, edges, lifts) * (0.75 + 0.5 * near.value_noise(x, z, 0.07, 64))
            outside = ev.curve[ids, None] * sign < 0
            runoff = (ev.exit[ids, None] + ev.apex[ids, None] * 0.6) * outside * smooth(3.0, 0.6, e)
            tint = tint * (1 - 0.18 * runoff[..., None])
            contact = np.exp(-(((e - (LIM - HALF_ROAD)) / 0.45) ** 2))
            tint = tint * (1 - 0.35 * contact[..., None])
            y = y + lift
            pos = np.stack([x, y, z], -1)
            dy_e = np.gradient(y, axis=1) / np.maximum(np.gradient(e, axis=1), 1e-3)
            gn = T.ground_normal(x, z)
            out = np.stack([T.nrm[ids, 0, None] * sign * np.ones_like(e), np.zeros_like(e), T.nrm[ids, 1, None] * sign * np.ones_like(e)], -1)
            normal = gn - out * dy_e[..., None]
            normal /= np.linalg.norm(normal, axis=-1, keepdims=True)

            for a in range(0, len(ids) - 1, 24 // step):
                bb = min(a + 24 // step + 1, len(ids))
                verts, tris = props.strip(pos[a:bb])
                key = (int(np.floor(T.pts[ids[(a + bb) // 2], 0] / CELL)), int(np.floor(T.pts[ids[(a + bb) // 2], 1] / CELL)))
                part = slice(a, bb)
                scene.add(GROUND, (lod,), verts, tris, np.zeros((len(verts), 2)), tint[part].reshape(-1, 3), normal[part].reshape(-1, 3), la[part].reshape(-1), lb[part].reshape(-1), weight[part].reshape(-1), key=key, wet=wet[part].reshape(-1))


def kerb_wear(T, items, theme):
    K = theme["kerb"]

    for data, kind in items:
        p = data["pos"]
        d, s, lat = T.nearest(p[:, 0], p[:, 2])
        e = d - HALF_ROAD
        chip = near.value_noise(p[:, 0], p[:, 2], 2.2, 81)
        grime = near.value_noise(p[:, 0], p[:, 2], 0.35, 82)
        dirt = np.clip((e - 0.6) / 0.5, 0, 1) * (0.5 + 0.5 * grime)
        rubber = np.clip(1 - e / 0.45, 0, 1) * (0.3 + 0.6 * near.value_noise(p[:, 0], p[:, 2], 0.6, 83))
        t = data["tint"]
        t *= (0.9 + 0.16 * grime)[:, None]
        g = np.array(K["grime"])
        t[:] = t * (1 - dirt[:, None] * 0.55) + g * (dirt[:, None] * 0.55)
        t *= (1 - 0.35 * rubber)[:, None]
        chipped = chip > 0.82
        t[chipped] = t[chipped] * 0.6 + np.array([0.33, 0.32, 0.30]) * 0.4

        if K["cap"] is not None:
            frost = np.clip((near.value_noise(p[:, 0], p[:, 2], 0.5, 84) - 0.45) * 2.5, 0, 1) * np.clip(e / 0.8, 0, 1)
            t[:] = t * (1 - frost[:, None] * 0.7) + np.array(K["cap"]) * frost[:, None] * 0.7


def barrier_wear(T, items, theme):
    B = theme["barrier"]
    mud = np.array(B.get("moss", (0.36, 0.32, 0.26)))

    for data, kind in items:
        if kind != SOLID:
            continue

        p = data["pos"]
        lift = p[:, 1] - T.height(p[:, 0], p[:, 2])
        patch = near.value_noise(p[:, 0], p[:, 2], 0.12, 85)
        streak = near.value_noise(p[:, 0], p[:, 2], 0.9, 86)
        low = np.clip(1 - lift / 0.6, 0, 1)
        t = data["tint"]
        t *= (0.86 + 0.26 * patch)[:, None]
        k = (low * (0.3 + 0.4 * streak))[:, None]
        t[:] = t * (1 - k) + mud * k

        if B.get("cap") is not None:
            top = np.clip((lift - 0.6) / 0.15, 0, 1) * (data["nrm"][:, 1] > 0.3)
            t[:] = t * (1 - top[:, None] * 0.8) + np.array(B["cap"]) * top[:, None] * 0.8


def armco(scene, occ, line, normal, ground):
    fine = props.resample(np.hstack([line, normal]), 2.0)

    if len(fine) < 2:
        return

    for s in range(0, len(fine) - 1, 6):
        part = fine[s : s + 7]
        pts, n = part[:, :2], props.inward(part[:, :2], part[:, 2:].sum(0))
        props.extrude(scene, pts, n, ground, [(0.07, 0.40), (0.0, 0.47), (0.06, 0.55), (0.0, 0.63), (0.07, 0.72)], props.METAL, props.STEEL, (0,), offset=s * 2.0, ao=[0.8, 1.0, 0.75, 1.0, 1.0])
        props.extrude(scene, pts, n, ground, [(0.07, 0.72), (0.09, 0.72), (0.09, 0.40)], props.METAL, props.DARK, (0,), offset=s * 2.0)
        props.extrude(scene, pts[::2] if len(pts) % 2 else pts, n[::2] if len(pts) % 2 else n, ground, [(0.04, 0.40), (0.01, 0.56), (0.05, 0.72)], props.METAL, props.STEEL, (1,), offset=s * 2.0)
        props.extrude(scene, pts[::3], n[::3], ground, [(0.04, 0.40), (0.04, 0.72)], props.METAL, props.STEEL, (2,), offset=s * 2.0)

    for i, row in enumerate(fine):
        x, z = row[0] - row[2] * 0.15, row[1] - row[3] * 0.15
        h = float(ground(np.array([x]), np.array([z]))[0])
        f = props.Frame(x, h, z, -row[3], row[2])

        if i % 2 == 0:
            props.box(scene, f, -0.05, 0.05, -0.15, 0.80, -0.06, 0.06, props.METAL, (0.40, 0.42, 0.44), 0.6, (0,), "flrb")

        if i % 4 == 0:
            props.box(scene, f, -0.06, 0.06, -0.15, 0.80, -0.04, 0.04, props.METAL, (0.40, 0.42, 0.44), 0.6, (1,), "f")

        if i + 1 < len(fine):
            b = fine[i + 1, :2]
            a = row[:2]
            d = b - a
            length = np.linalg.norm(d)
            occ.box((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d[0] / length, d[1] / length, length / 2, 0.15, h + 0.72)


def snow_cap(T, scene, line, normal):
    pts = props.resample(np.hstack([line, normal]), 2.0)

    for s in range(0, len(pts) - 1, 6):
        part = pts[s : s + 7]

        if len(part) < 2:
            continue

        p, n = part[:, :2], props.inward(part[:, :2], part[:, 2:].sum(0))
        props.extrude(scene, p, n, T.height, [(0.12, 0.70), (0.06, 0.80), (-0.02, 0.81), (-0.07, 0.74)], props.CONCRETE, (0.88, 0.91, 0.97), (0,), offset=s * 2.0)


def barriers(T, scene, occ, ev, theme):
    B = theme["barrier"]
    props.STEEL = tuple(B["steel"])
    props.DARK = tuple(B["dark"])
    props.BLUE = tuple(B["stripe"][0])
    props.WHITE = tuple(B["stripe"][1])
    props.CONCRETE_TINT = tuple(B["wall"])
    hairpin = np.abs(ev.curve) > 0.05
    hairpin = np.convolve(np.concatenate([hairpin[-30:], hairpin, hairpin[:30]]).astype(float), np.ones(61), "valid") > 0

    for side, sign in ((0, -1), (1, 1)):
        line = T.pts + T.nrm * (sign * T.lim[:, side])[:, None]
        kind = np.full(T.n, {"armco": 0, "wall": 1}[B["kind"]])
        outer = ev.curve * sign < 0
        kind[hairpin & outer] = 2
        pit = (np.arange(T.n) > T.n - 50) | (np.arange(T.n) < 60)
        kind[pit] = 1
        tunnel = T.cfg.get("tunnel")

        if tunnel:
            a, b = tunnel
            kind[(np.arange(T.n) >= a - 4) & (np.arange(T.n) <= b + 4)] = 1

        votes = np.stack([np.convolve(np.concatenate([(kind == k)[-5:], kind == k, (kind == k)[:5]]).astype(float), np.ones(11), "valid") for k in range(3)], 1)
        kind = votes.argmax(1)
        order = list(range(T.n)) + [0]
        runs = []
        current = [order[0]]

        for i in order[1:]:
            if kind[i % T.n] != kind[current[0] % T.n]:
                current.append(i % T.n)
                runs.append(current)
                current = [i % T.n]
            else:
                current.append(i % T.n)

        runs.append(current)

        for ids in runs:
            ids = np.array(ids)

            if len(ids) < 2:
                continue

            points = line[ids]
            toward = -sign * T.nrm[ids]
            what = int(kind[ids[1]])
            (armco, props.wall, props.tyres)[what](scene, occ, points, toward, T.height)

            if B.get("cap") is not None and what == 0:
                snow_cap(T, scene, points, toward)


def place(T, i, sign, gap):
    away = T.nrm[i] * sign
    c = T.pts[i] + away * (T.lim[i, 0 if sign < 0 else 1] + gap)
    y = float(T.height(np.array([c[0]]), np.array([c[1]]))[0])

    return c, away, y


def arrow_board(T, scene, occ, i, sign, turn_left):
    c = T.pts[i] + T.nrm[i] * sign * (T.lim[i, 0] + 3.2)
    y = float(T.height(np.array([c[0]]), np.array([c[1]]))[0])
    f = props.Frame(c[0], y, c[1], T.nrm[i, 0], T.nrm[i, 1])
    w, h = 6.4, 3.0

    for u in (-w / 2 + 0.3, w / 2 - 0.3):
        props.beam(scene, f.at(u, -0.4, 0.12), f.at(u, 1.2 + h, 0.12), 0.14, props.METAL, (0.5, 0.52, 0.55), (0, 1))

    props.face(scene, [f.at(-w / 2, 1.2, 0.0), f.at(w / 2, 1.2, 0.0), f.at(w / 2, 1.2 + h, 0.0), f.at(-w / 2, 1.2 + h, 0.0)], -f.v, props.PAINT, (0.07, 0.07, 0.08), 2.0)
    props.face(scene, [f.at(w / 2, 1.2, 0.04), f.at(-w / 2, 1.2, 0.04), f.at(-w / 2, 1.2 + h, 0.04), f.at(w / 2, 1.2 + h, 0.04)], f.v, props.METAL, (0.17, 0.18, 0.19), 2.0)
    toward = 1 if turn_left else -1

    for k in range(3):
        u0 = (-1.6 + k * 1.15) * toward * -1
        pts = [(u0 - 0.65 * toward, 1.45), (u0 + 0.25 * toward, 1.2 + h / 2), (u0 - 0.65 * toward, 1.2 + h - 0.25), (u0 - 0.1 * toward, 1.2 + h - 0.25), (u0 + 0.8 * toward, 1.2 + h / 2), (u0 - 0.1 * toward, 1.45)]
        quad_a = [f.at(pts[0][0], pts[0][1], -0.03), f.at(pts[1][0], pts[1][1], -0.03), f.at(pts[4][0], pts[4][1], -0.03), f.at(pts[5][0], pts[5][1], -0.03)]
        quad_b = [f.at(pts[1][0], pts[1][1], -0.03), f.at(pts[2][0], pts[2][1], -0.03), f.at(pts[3][0], pts[3][1], -0.03), f.at(pts[4][0], pts[4][1], -0.03)]

        for quad in (quad_a, quad_b):
            q = np.array(quad)

            if toward > 0:
                q = q[::-1]

            props.face(scene, q, -f.v, props.PAINT, (0.95, 0.74, 0.08), 1.0, glow=True)

    occ.box(f.o[0], f.o[2], f.u[0], f.u[2], w / 2, 0.15, f.o[1] + 4.2)


def distance_board(T, scene, occ, i, sign, bars):
    c = T.pts[i] + T.nrm[i] * sign * (T.lim[i, 0] + 1.6)
    y = float(T.height(np.array([c[0]]), np.array([c[1]]))[0])
    f = props.Frame(c[0], y, c[1], T.nrm[i, 0], T.nrm[i, 1])
    props.beam(scene, f.at(0, -0.3, 0.05), f.at(0, 2.2, 0.05), 0.1, props.METAL, (0.5, 0.52, 0.55), (0, 1))
    props.face(scene, [f.at(-0.7, 1.4, 0.0), f.at(0.7, 1.4, 0.0), f.at(0.7, 2.9, 0.0), f.at(-0.7, 2.9, 0.0)], -f.v, props.PAINT, (0.88, 0.87, 0.84), 1.0)
    props.face(scene, [f.at(0.7, 1.4, 0.03), f.at(-0.7, 1.4, 0.03), f.at(-0.7, 2.9, 0.03), f.at(0.7, 2.9, 0.03)], f.v, props.METAL, (0.17, 0.18, 0.19), 1.0)

    for k in range(bars):
        u = (k - (bars - 1) / 2) * 0.36
        quad = [f.at(u - 0.09, 1.6, -0.02), f.at(u + 0.09, 1.6, -0.02), f.at(u + 0.34, 2.7, -0.02), f.at(u + 0.16, 2.7, -0.02)]
        props.face(scene, quad, -f.v, props.PAINT, (0.82, 0.06, 0.05), 1.0)

    occ.box(f.o[0], f.o[2], f.u[0], f.u[2], 0.8, 0.15, f.o[1] + 3.0)


def flag_pole(T, scene, occ, i, sign, gap, hue, palette):
    c, away, y = place(T, i, sign, gap)
    f = props.Frame(c[0], y, c[1], T.nrm[i, 0], T.nrm[i, 1])
    props.beam(scene, f.at(0, -0.3, 0), f.at(0, 7.4, 0), 0.1, props.METAL, (0.55, 0.57, 0.6), (0, 1), 3)

    for k in range(2):
        w = 3.0
        face_ = [f.at(0.05, 6.9 - k * 1.7, 0.0), f.at(0.05 + w, 6.9 - k * 1.7, 0.0), f.at(0.05 + w, 5.5 - k * 1.7, 0.0), f.at(0.05, 5.5 - k * 1.7, 0.0)]
        tint = palette[(hue + k) % len(palette)]
        props.face(scene, face_, -f.v, props.BANNER, tint, uv=[[0, 0.75], [1, 0.75], [1, 0.5], [0, 0.5]], lods=(0, 1))
        props.face(scene, face_[::-1], f.v, props.BANNER, tint, uv=[[1, 0.5], [0, 0.5], [0, 0.75], [1, 0.75]], lods=(0, 1))

    occ.box(c[0], c[1], f.u[0], f.u[2], 0.15, 0.15, y + 7)


def tent(scene, occ, frame, width, depth, tint):
    f = frame
    a, b = -width / 2, width / 2
    props.box(scene, f, a, b, 0, 2.6, 0, depth, props.PAINT, (0.92, 0.91, 0.87), 2.0, props.ALL, "lrfb", True)
    props.box(scene, f, a - 0.1, b + 0.1, -0.3, 0.1, -0.1, depth + 0.1, props.CONCRETE, (0.62, 0.60, 0.56), 2.0, props.ALL, "lrfbu")
    apex = 4.3
    mid = depth / 2
    roof_a = [f.at(a - 0.5, 2.5, -0.5), f.at(b + 0.5, 2.5, -0.5), f.at(b + 0.5, apex, mid), f.at(a - 0.5, apex, mid)]
    roof_b = [f.at(b + 0.5, 2.5, depth + 0.5), f.at(a - 0.5, 2.5, depth + 0.5), f.at(a - 0.5, apex, mid), f.at(b + 0.5, apex, mid)]
    props.face(scene, roof_a, props.unit(f.up * 1.0 - f.v * 1.1), props.PAINT, tint, 2.0)
    props.face(scene, roof_b, props.unit(f.up * 1.0 + f.v * 1.1), props.PAINT, tint, 2.0)

    for uu, nn in ((a - 0.5, -f.u), (b + 0.5, f.u)):
        scene.add(SOLID, props.ALL, [f.at(uu, 2.5, -0.5), f.at(uu, 2.5, depth + 0.5), f.at(uu, apex, mid)], [[0, 1, 2]], [[0, 0], [1, 0], [0.5, 1]], tint, nn, props.PAINT)

    props.box(scene, f, a + 0.6, b - 0.6, 2.0, 2.45, -0.04, 0.02, props.BANNER, (0.95, 0.95, 0.95), 1.5, (0, 1), "f")
    c = f.at(0, 0, depth / 2)
    occ.box(c[0], c[2], f.u[0], f.u[2], width / 2, depth / 2, f.o[1] + 3.5)


def gallery(T, scene, occ, theme, a, b):
    ids = np.arange(a, b + 1) % T.n
    inner_sign = 1 if np.mean(T.bank[ids]) > 0 else -1
    clear = 7.2
    R = theme["gallery"]
    roof_t = np.array(R["roof"])
    body_t = np.array(R["body"])
    cap_t = np.array(R["cap"])

    for k in range(0, len(ids) - 1, 2):
        i0, i1 = ids[k], ids[min(k + 2, len(ids) - 1)]
        rows = []

        for i in (i0, i1):
            wall_in = T.pts[i] + T.nrm[i] * inner_sign * (LIM + 0.6)
            wall_out = T.pts[i] - T.nrm[i] * inner_sign * (LIM + 0.6)
            yi = float(T.height(np.array([wall_in[0]]), np.array([wall_in[1]]))[0])
            yo = float(T.height(np.array([wall_out[0]]), np.array([wall_out[1]]))[0])
            top = max(yi, yo) + clear
            rows.append((wall_in, wall_out, yi, yo, top))

        (ai, ao, ayi, ayo, at), (bi, bo, byi, byo, bt) = rows
        out_i = (ai - ao) / np.linalg.norm(ai - ao)
        out_o = -out_i
        slab = np.array([[ao[0] - out_i[0] * 1.2, at + 0.2, ao[1] - out_i[1] * 1.2], [ai[0] + out_i[0] * 1.0, at + 0.6, ai[1] + out_i[1] * 1.0], [bi[0] + out_i[0] * 1.0, bt + 0.6, bi[1] + out_i[1] * 1.0], [bo[0] - out_i[0] * 1.2, bt + 0.2, bo[1] - out_i[1] * 1.2]])
        props.face(scene, slab, [0, 1, 0], props.CONCRETE, cap_t, 3.0)
        under = slab - np.array([0, 0.9, 0])
        props.face(scene, under[::-1], [0, -1, 0], props.CONCRETE, roof_t * 0.7, 3.0)
        lip = np.array([slab[0], slab[3], under[3], under[0]])
        props.face(scene, lip, [out_o[0], 0, out_o[1]], props.CONCRETE, body_t, 2.0)
        wall = np.array([[ai[0], ayi - 0.3, ai[1]], [bi[0], byi - 0.3, bi[1]], [bi[0], bt - 0.3, bi[1]], [ai[0], at - 0.3, ai[1]]])
        props.face(scene, wall, [-out_i[0], 0, -out_i[1]], props.CONCRETE, body_t, 3.0, ao=[0.6, 0.6, 1.0, 1.0])

        if k % 6 == 0:
            f = props.Frame(ao[0], ayo, ao[1], out_i[0], out_i[1])
            props.box(scene, f, -0.35, 0.35, -0.3, at - ayo - 0.85, -0.35, 0.35, props.CONCRETE, body_t, 2.0, props.ALL, "flrb", True)
            occ.box(ao[0], ao[1], out_i[0], out_i[1], 0.35, 0.35, at)

        mid = (ai + ao + bi + bo) / 4
        d = bi - ai
        length = float(np.linalg.norm(d))
        occ.box(mid[0], mid[1], d[0] / length, d[1] / length, length / 2 + 0.3, float(np.linalg.norm(ai - ao)) / 2 + 1.0, at + 0.6)

        if k % 4 == 0:
            ctr = (ai + ao) / 2
            lamp_at = np.array([ctr[0], at - 0.95, ctr[1]])
            f = props.Frame(lamp_at[0], lamp_at[1], lamp_at[2], d[0] / length, d[1] / length)
            props.face(scene, [f.at(-0.18, -0.05, -3.0), f.at(-0.18, -0.05, 3.0), f.at(0.18, -0.05, 3.0), f.at(0.18, -0.05, -3.0)], [0, -1, 0], props.PAINT, (1.0, 0.93, 0.78), 1.0, glow=True)


def scenery(T, scene, occ, rng, theme, ev):
    taken = []
    n = T.n
    cfg = [{"type": "gantry", "at": 0, "side": 1, "gap": 0.0}]
    stands = theme.get("stands", True)

    if stands:
        cfg.append({"type": "stand", "at": 12, "side": 1, "gap": 9.0, "length": 56, "tiers": 8})
        cfg.append({"type": "stand", "at": -24, "side": 1, "gap": 9.0, "length": 40, "tiers": 6})
        cfg.append({"type": "tower", "at": 6, "side": -1, "gap": 12.0})

    for k, s0 in enumerate(ev.starts):
        m, span = corner_mid(ev, s0, n)
        cfg.append({"type": "post", "at": int((m + span // 4) % n), "side": "outer", "gap": 5.0, "variant": k})

    for at in T.cfg.get("bridges", []):
        cfg.append({"type": "bridge", "at": at, "side": 1, "gap": 0.0})

    T.cfg["buildings"] = cfg
    T.cfg["houses"] = []
    taken += near.buildings(T, scene, occ)
    palette = theme["flags"]

    for k, i in enumerate(range(-90, 110, 20)):
        for sign in (-1, 1):
            flag_pole(T, scene, occ, i % n, sign, 2.0, k + (0 if sign > 0 else 1), palette)

    for s in ev.starts:
        m, span = corner_mid(ev, s, n)

        for k in range(-1, 2):
            i = (m + k * max(span // 3, 6)) % n
            flag_pole(T, scene, occ, i, T.side(i, "outer"), 3.0, k + 2, palette)

    tents = [(i, -1, 30.0, 16, 7, theme["tent"]) for i in (40, 52)] + [(i, 1, 34.0, 12, 7, theme["tent_b"]) for i in (60, -50)]

    for i, sign, gap, w, d, tint in tents:
        fr, c, away = frame_across(T, i % n, sign, gap)
        tent(scene, occ, fr, w, d, tint)
        taken.append((c, 11.0))

    for k in range(-60, 70, 9):
        i = k % n

        for sign in (-1, 1):
            c = T.pts[i] + T.nrm[i] * sign * (T.lim[i, 0] + 1.2)
            y = float(T.height(np.array([c[0]]), np.array([c[1]]))[0])
            toward = -T.nrm[i] * sign
            props.lamp(scene, occ, c[0], y, c[1], toward[1], -toward[0])

    for s in ev.starts:
        sign_left = ev.curve[(s + 25) % n] > 0

        for dist, bars in ((300, 3), (200, 2), (100, 1)):
            i = (s - int(dist / SPACING)) % n

            if not ev.arc[i]:
                for sg in (-1, 1):
                    distance_board(T, scene, occ, i, sg, bars)
                    taken.append((T.pts[i] + T.nrm[i] * sg * (T.lim[i, 0] + 1.6), 5.0))

        i = (s - int(60 / SPACING)) % n
        outer = -1 if sign_left else 1
        arrow_board(T, scene, occ, i, outer, sign_left)
        taken.append((T.pts[i] + T.nrm[i] * outer * (T.lim[i, 0] + 3.2), 7.0))

    tunnel = T.cfg.get("tunnel")

    if tunnel:
        gallery(T, scene, occ, theme, *tunnel)

    return taken


def frame_across(T, i, sign, gap):
    c, away, y = place(T, i, sign, gap)

    return props.Frame(c[0], y, c[1], away[1], -away[0]), c, away


def forests(T, scene, occ, rng, taken, theme):
    F = theme["forest"]

    if not F["cards"]:
        return

    cells = {}
    xs = np.arange(-1500, 1500, 7.0)
    zs = np.arange(-1200, 1200, 7.0)
    gx, gz = np.meshgrid(xs, zs)
    gx = gx.ravel() + rng.uniform(-3.5, 3.5, gx.size)
    gz = gz.ravel() + rng.uniform(-3.5, 3.5, gz.size)
    y, d = T.sample(gx, gz)
    mask = near.value_noise(gx, gz, 0.0075, 31)
    mask2 = near.value_noise(gx, gz, 0.03, 32)
    density = np.clip((mask - 0.36) * 3.0, 0, 1) * (0.55 + 0.6 * mask2) * F["density"]
    keep = (d > F.get("near", 75)) & (d < 900) & (y < 160) & (rng.random(gx.size) < density * 0.6)
    nrm = T.ground_normal(gx[keep], gz[keep])
    keep_idx = np.nonzero(keep)[0][nrm[:, 1] > 0.84]
    total = 0

    for k in keep_idx:
        x, z, dist = float(gx[k]), float(gz[k]), float(d[k])
        spacing = (6.0 if dist < 60 else 8.0) if dist < 160 else 13.0
        ci, cj = int(x // 12), int(z // 12)

        if any((x - ox) ** 2 + (z - oz) ** 2 < spacing**2 for di in (-1, 0, 1) for dj in (-1, 0, 1) for ox, oz in cells.get((ci + di, cj + dj), [])):
            continue

        cells.setdefault((ci, cj), []).append((x, z))
        height = float(rng.uniform(8.0, 15.0)) * (1.0 if dist < 300 else 1.4)
        key = (1000 + int(np.floor(x / FAR_CELL)), 1000 + int(np.floor(z / FAR_CELL)))
        if dist < 70:
            props.broadleaf(scene, occ, x, float(y[k]), z, height, rng, False) if F["cards"] == "broad" else props.spruce(scene, occ, x, float(y[k]), z, height, rng, False)
        else:
            props.far_tree(scene, x, float(y[k]), z, height, rng, key, False, F["cards"] == "broad")
        total += 1

    print("far trees", total)


def boulders(T, scene, rng, theme):
    tint = np.array(theme["rock"]["cool"]) * 0.5 + np.array(theme["rock"]["warm"]) * 0.5
    count = theme.get("boulders", 400)

    for _ in range(count):
        x = float(rng.uniform(-1300, 1300))
        z = float(rng.uniform(-1050, 1050))
        yy, dd = T.sample(np.array([x]), np.array([z]))

        if dd[0] < 160:
            continue

        size = float(rng.uniform(3, 10))
        props.boulder(scene, x, float(yy[0]) + size * 0.1, z, size, rng, tuple(tint * rng.uniform(0.85, 1.2)))


def write_field(T, out):
    count = int(round(2 * FIELD_HALF / FIELD_STEP)) + 1
    ax = -FIELD_HALF + np.arange(count) * FIELD_STEP
    gx, gz = np.meshgrid(ax, ax)
    y, d = T.sample(gx, gz)
    edge = (d - HALF_ROAD).astype("<f4")
    blob = bytearray(b"DFTF")
    blob += struct.pack("<Iff", count, FIELD_HALF, FIELD_STEP)
    blob += y.astype("<f4").tobytes()
    blob += edge.tobytes()
    blob += struct.pack("<I", 0)
    rc = int(round(2 * RAIL_HALF / RAIL_STEP)) + 1
    rax = -RAIL_HALF + np.arange(rc) * RAIL_STEP
    rx, rz = np.meshgrid(rax, rax)
    dd = T.nearest(rx, rz)[0]
    sd = LIM - dd
    value = np.where((sd > -1.5) & (sd < 4.0), sd, 99.0)
    data = np.clip(np.round(value * 100), -32000, 32000).astype("<i2")
    blob += b"RAIL" + struct.pack("<Iff", rc, RAIL_HALF, RAIL_STEP) + data.tobytes()
    out.write_bytes(bytes(blob))
    print("field", len(blob))


def write_route(T, out):
    lines = ['const api = @import("api.zig");\n', "pub const samples = [_]api.RouteSample{"]

    for i in range(T.n):
        lines.append(f"    .{{ .x = {T.pts[i, 0]:.2f}, .z = {T.pts[i, 1]:.2f}, .left = {HALF_ROAD + 0.6:.2f}, .right = {HALF_ROAD + 0.6:.2f} }},")

    lines += ["};\n", "pub const route: api.Route = .{", "    .samples = &samples,", f"    .spacing = {T.spacing:.4f},", "    .grid = .{"]
    tan = T.tan
    right = np.stack([-tan[:, 1], tan[:, 0]], 1)

    for k in range(11):
        back = 6.0 + k * 7.0
        idx = int(round(-back / T.spacing)) % T.n
        lat = 2.6 * (1 if k % 2 == 0 else -1)
        p = T.pts[idx] + right[idx] * lat
        yaw = math.atan2(tan[idx, 0], tan[idx, 1])
        lines.append(f"        .{{ .x = {p[0]:.2f}, .z = {p[1]:.2f}, .yaw = {yaw:.4f} }},")

    lines += ["    },", "};"]
    out.write_text("\n".join(lines) + "\n")


def tally(scene, label):
    v = sum(len(d["pos"]) for e in scene.items.values() for d, _ in e)
    t = sum(len(tr) for e in scene.items.values() for _, tr in e)
    print("TALLY", label, "verts", v, "tris", t, flush=True)


def features(T):
    f = path.fillets(layout.CORNERS)
    ev = Events(T)
    corner8 = f[8]
    a = int(np.argmin(np.linalg.norm(T.pts - corner8["a"], axis=1)))
    b = int(np.argmin(np.linalg.norm(T.pts - corner8["b"], axis=1)))
    mid = (a + ((b - a) % T.n) // 2) % T.n
    T.cfg["tunnel"] = ((mid - 34) % T.n, (mid + 34) % T.n)
    top = int(np.argmin(np.linalg.norm(T.pts - (f[5]["b"] + f[6]["a"]) / 2, axis=1)))
    back = int(np.argmin(np.linalg.norm(T.pts - (f[0]["b"] * 0.25 + f[1]["a"] * 0.75), axis=1)))
    T.cfg["bridges"] = [top, back]

    return ev


def main():
    tag = sys.argv[1]
    out_dir = Path(sys.argv[2])
    zig_dir = Path(sys.argv[3]) if len(sys.argv) > 3 else None

    if tag == "fields":
        T = Track()
        print("length", T.length, "n", T.n)
        write_field(T, zig_dir / "roadkit_field.bin")
        write_route(T, zig_dir / "roadkit_route.zig")
        return

    theme = themes.ALL[tag]
    near.set_cell(CELL, FAR_CELL)
    near.LAYER = np.array(theme["ground"]["layers"])
    props.LEAFY = theme["forest"]["cards"] == "broad"
    T = Track(theme)
    ev = features(T)
    T.cfg["crown"] = theme["asphalt"]["crown"]
    T.visual = True
    print("length", T.length, "n", T.n, "bank", T.bank.min(), T.bank.max(), "prof", T.prof.min(), T.prof.max())
    J = None

    if tag == "canopy":
        import jungle

        J = jungle.setup(T, ev, theme)

    rng = np.random.default_rng(7)
    cell = 0.5
    ox, oz = 800.0, 580.0
    xs = np.arange(-ox, ox, cell)
    zs = np.arange(-oz, oz, cell)
    gx, gz = np.meshgrid(xs, zs)
    height_grid = np.empty(gx.shape, np.float32)

    for r in range(0, gx.shape[0], 64):
        height_grid[r : r + 64] = T.height(gx[r : r + 64], gz[r : r + 64])

    occ = Occluders(height_grid, -ox, -oz, cell)
    scene = KitScene(occ, theme["light"])
    scene.ground = T.height
    scene.contact = 0.32
    scene.saturation = theme.get("saturation", 1.04)
    build_ground(T, scene, theme)
    tally(scene, "ground")
    line, zones = road(T, scene, ev, theme)
    tally(scene, "road")
    shoulder(T, scene, ev, theme)
    tally(scene, "shoulder")
    markings(T, scene, ev, theme, line, zones)
    tally(scene, "markings")
    before = known(scene)
    T.cfg["kerb_colours"] = theme["kerb"]["colours"]
    T.cfg["kerb_stripe"] = pace.KERB_STRIPE
    near.kerbs(T, scene, NoOrtho())
    kerb_wear(T, added(scene, before), theme)
    tally(scene, "kerbs")
    before = known(scene)
    barriers(T, scene, occ, ev, theme)
    barrier_wear(T, added(scene, before), theme)
    tally(scene, "barriers")
    taken = scenery(T, scene, occ, rng, theme, ev)

    if theme.get("extra"):
        taken += __import__(theme["extra"]).build(T, scene, occ, rng, theme, ev)

    tally(scene, "scenery")
    avoid = [(J.river_at, 18)] if J else []
    pace.features(T, scene, np.random.default_rng(41), ev, theme, line, avoid)
    tally(scene, "pace road")
    pace.place(T, scene, np.random.default_rng(43), ev, theme, avoid)
    tally(scene, "pace props")

    if J:
        taken += jungle.dress(J, scene, occ, rng, taken)
        tally(scene, "jungle")
    items = dress.dress(T, ev, theme, rng, taken, LIM, HALF_ROAD, occ)

    if J:
        items = jungle.keep_items(items)
    forests(T, scene, occ, rng, taken, theme)
    boulders(T, scene, rng, theme)
    tally(scene, "forests")

    for (k, lod, kind), entries in scene.items.items():
        for data, _ in entries:
            span = data["uv"].max(0) - data["uv"].min(0)

            if span.max() > 60:
                data["uv"] = np.mod(data["uv"], 32.0)

    out_dir.mkdir(parents=True, exist_ok=True)
    chunks, stats, size = scene.write(out_dir / "near.bin")
    print("chunks", chunks, "bytes", size)
    print("tris per lod [road ground solid cutout decal]", stats.tolist())

    if zig_dir:
        dress.write_zig(items, theme, zig_dir / f"{tag}_dress.zig")


if __name__ == "__main__":
    main()
