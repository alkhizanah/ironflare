import math
from pathlib import Path

import numpy as np

import near
import props
from scene import GROUND, SOLID

BANDS = np.array([
    (0.60, 0.24, 0.14),
    (0.72, 0.34, 0.18),
    (0.84, 0.50, 0.26),
    (0.90, 0.72, 0.52),
    (0.66, 0.28, 0.16),
    (0.80, 0.44, 0.24),
    (0.46, 0.20, 0.13),
    (0.86, 0.58, 0.34),
])
HARD = np.array([0.2, -0.4, 0.5, 1.0, -0.2, 0.3, 0.9, -0.5])
BAND = 3.2
WOOD = [(0.50, 0.34, 0.22), (0.42, 0.28, 0.18), (0.58, 0.42, 0.28), (0.36, 0.24, 0.16)]
FRONTS = [(0.66, 0.20, 0.13), (0.20, 0.46, 0.48), (0.84, 0.62, 0.22), (0.88, 0.80, 0.64), (0.34, 0.50, 0.68), (0.52, 0.30, 0.42), (0.40, 0.52, 0.30)]
ACCENT = [(0.94, 0.20, 0.36), (0.10, 0.66, 0.70), (0.98, 0.76, 0.10), (0.96, 0.46, 0.10), (0.30, 0.40, 0.90)]
DIRT, SAND = 3, 12


SCANS = Path(__file__).resolve().parent / "mesa_scans"
CACHE = {}


def scan_mesh(name):
    if name not in CACHE:
        path = SCANS / f"{name}.npz"
        CACHE[name] = dict(np.load(path)) if path.exists() else None

    return CACHE[name]


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def strata(pos):
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    warp = y + 1.6 * (near.value_noise(x, z, 0.01, 301) - 0.5) + 0.02 * x
    b = warp / BAND
    i = np.floor(b).astype(int) % len(BANDS)
    j = (i + 1) % len(BANDS)
    f = smooth(0.88, 1.0, b - np.floor(b))[:, None]
    colour = BANDS[i] * (1 - f) + BANDS[j] * f
    streak = near.value_noise(x * 1.0 + z * 1.0, y * 0.05, 0.35, 302)
    varnish = np.clip((streak - 0.55) * 2.4, 0, 1) * smooth(0, 1, (near.value_noise(x, z, 0.04, 303) - 0.3) * 2)
    grain = 0.9 + 0.2 * near.value_noise(x + y, z - y, 0.6, 304)

    return colour * (1 - 0.45 * varnish[:, None]) * grain[:, None]


def hardness(y, x, z):
    b = (y + 1.6 * (near.value_noise(x, z, 0.01, 301) - 0.5) + 0.02 * x) / BAND

    return HARD[np.floor(b).astype(int) % len(HARD)]


def grid_normals(rows):
    du = np.gradient(rows, axis=0)
    dv = np.gradient(rows, axis=1)
    n = np.cross(dv, du)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    return n


def rock_grid(scene, rows, lods, key, flip=False, ao=None, nsign=None):
    r, c = rows.shape[:2]
    pos, tris = props.strip(rows)

    if flip:
        tris = tris[:, ::-1]

    n = grid_normals(rows).reshape(-1, 3) * ((-1 if flip else 1) if nsign is None else nsign)
    along = np.cumsum(np.r_[0, np.linalg.norm(np.diff(rows[:, 0], axis=0), axis=1)])
    across = np.concatenate([np.zeros((r, 1)), np.cumsum(np.linalg.norm(np.diff(rows, axis=1), axis=2), axis=1)], 1)
    uv = np.stack([np.repeat(along, c) * props.ROCK_TILE * 0.8, (across.reshape(-1) + rows[:, :1, 1].repeat(c, 1).reshape(-1)) * props.ROCK_TILE * 0.8], 1)
    tint = strata(pos)
    shade = np.ones(len(pos)) if ao is None else ao.reshape(-1)
    scene.add(GROUND, lods, pos, tris, uv, tint, n, props.GROUND_ROCK, weight=0.0, ao=shade, key=key, own=True)


class Mesa:
    def __init__(self, T, scene, occ, rng, theme, ev):
        self.T = T
        self.scene = scene
        self.occ = occ
        self.rng = rng
        self.theme = theme
        self.ev = ev
        self.taken = []
        self.items = []
        n = T.n
        bend = np.roll(T.pts, -4, 0) + np.roll(T.pts, 4, 0) - 2 * T.pts
        self.kappa = near.smooth_loop((bend * T.nrm).sum(1) / 64.0, 4)
        self.n = n
        self.road_y = T.profile(np.arange(n) * T.spacing)
        tunnel = T.cfg.get("tunnel")
        self.tunnel = tunnel
        self.bridges = T.cfg.get("bridges", [])

    def idx(self, f):
        return int(round(f * self.n)) % self.n

    def ids(self, f0, f1, step=1):
        a, b = self.idx(f0), self.idx(f1)

        return np.arange(a, a + (b - a) % self.n + 1, step) % self.n

    def near_feature(self, i, gap):
        n = self.n

        for b in self.bridges:
            if min((i - b) % n, (b - i) % n) < gap:
                return True

        return False

    def ground(self, x, z):
        return self.T.height(np.atleast_1d(x), np.atleast_1d(z))

    def claim(self, c, r):
        self.taken.append((np.array([c[0], c[1]]), r))

    def wall(self, f0, f1, sign, dist, height, seed, lods=props.ALL, ramp=40.0, rough=1.0, cap=16.0, shadow=True):
        T = self.T
        ids = self.ids(f0, f1, 2)
        m = len(ids)
        s = np.arange(m) * T.spacing * 2
        total = s[-1]
        e = dist[0] + (dist[1] - dist[0]) * near.value_noise(s, seed * 7.0, 0.012, seed)
        e += 2.5 * rough * (near.value_noise(s, seed * 3.0, 0.05, seed + 1) - 0.5)
        gully = np.clip((near.value_noise(s, seed * 9.0, 0.035, seed + 6) - 0.66) * 3.0, 0, 1) * rough
        e += gully * 3.0
        window = np.minimum(smooth(0, ramp, s), smooth(total, total - ramp, s))
        e += (1 - window) * 12.0
        inner = np.sign(self.kappa[ids]) == sign
        limit = np.where(inner, 0.5 / np.maximum(np.abs(self.kappa[ids]), 1e-4), 1e9)
        e = np.minimum(e, limit)
        keep = e > T.lim[ids, 0] + 2.0

        if not keep.any():
            return

        h = height[0] + (height[1] - height[0]) * near.value_noise(s, seed * 5.0, 0.018, seed + 2)
        notch = np.clip((near.value_noise(s, seed * 11.0, 0.03, seed + 3) - 0.72) * 3.0, 0, 0.5)
        h *= 1 - notch
        h *= window * 0.9 + 0.1
        h *= 1 - 0.25 * gully
        nrm = T.nrm[ids] * sign
        tan = T.tan[ids]
        base = T.pts[ids] + nrm * e[:, None]
        yg = self.ground(base[:, 0], base[:, 1])
        ry = self.road_y[ids]
        top = np.maximum(ry + h, yg + 2.0)
        count = int(max(height[1], 6) / 1.6) + 2
        cols = []
        ao = []
        toe = base - nrm * 3.5
        toe_y = self.ground(toe[:, 0], toe[:, 1]) - 0.4
        cols.append(np.stack([toe[:, 0], toe_y, toe[:, 1]], 1))
        ao.append(np.full(m, 0.7))
        talus = np.minimum(yg + 1.8, top)
        cols.append(np.stack([base[:, 0] - nrm[:, 0] * 1.2, talus, base[:, 1] - nrm[:, 1] * 1.2], 1))
        ao.append(np.full(m, 0.62))

        for k in range(count):
            y = np.minimum(np.floor(talus / 1.6) * 1.6 + 1.6 + k * 1.6, top)
            push = 1.3 * hardness(y, base[:, 0], base[:, 1]) * rough
            lean = (y - talus) * 0.06
            jitter = 0.5 * rough * (near.value_noise(s * 0.3 + k * 1.7, y * 0.4, 0.5, seed + 4) - 0.5)
            out = -push + lean + jitter
            p = base + nrm * out[:, None]
            cols.append(np.stack([p[:, 0], y, p[:, 1]], 1))
            ao.append(0.72 + 0.28 * smooth(0, 10, y - talus))

        lip = base + nrm * 1.6
        cols.append(np.stack([lip[:, 0], top + 0.5, lip[:, 1]], 1))
        ao.append(np.ones(m))
        back = base + nrm * cap
        cols.append(np.stack([back[:, 0], top + 0.9 + 1.5 * near.value_noise(s, seed, 0.04, seed + 5), back[:, 1]], 1))
        ao.append(np.ones(m))
        far = base + nrm * (cap + 3)
        cols.append(np.stack([far[:, 0], top - 30, far[:, 1]], 1))
        ao.append(np.full(m, 0.8))
        rows = np.stack(cols, 1)
        shade = np.stack(ao, 1)
        rows[0, :] = rows[0, 0]
        rows[-1, :] = rows[-1, 0]
        flip = sign < 0
        chunk = 8

        for a in range(0, m - 1, chunk):
            b = min(a + chunk + 1, m)
            sel = np.arange(a, b)

            if not keep[sel].all():
                good = keep[sel]

                if good.sum() < 2:
                    continue

                sel = sel[good]

            mid = rows[sel[len(sel) // 2], 2]
            key = props.cell_of(mid[0], mid[2])

            for lod in lods:
                if lod == 0:
                    rs, cs = sel, np.arange(rows.shape[1])
                elif lod == 1:
                    rs = sel[:: 2] if len(sel) > 2 else sel
                    rs = np.unique(np.r_[rs, sel[-1]])
                    cs = np.unique(np.r_[0, 1, np.arange(2, rows.shape[1] - 3, 2), rows.shape[1] - 3, rows.shape[1] - 2, rows.shape[1] - 1])
                else:
                    rs = np.unique(np.r_[sel[::4], sel[-1]])
                    cs = np.unique(np.r_[0, 1, np.arange(2, rows.shape[1] - 3, 4), rows.shape[1] - 3, rows.shape[1] - 2, rows.shape[1] - 1])

                rock_grid(self.scene, rows[np.ix_(rs, cs)], (lod,), key, flip, shade[np.ix_(rs, cs)], -1 if sign > 0 else 1)

        if shadow:
            for k in range(m):
                if keep[k]:
                    c = base[k] + nrm[k] * cap * 0.5
                    self.occ.box(c[0], c[1], tan[k, 0], tan[k, 1], T.spacing * 1.2, cap * 0.5 + 1.0, top[k])

        for k in range(0, m, 4):
            if keep[k]:
                c = base[k] + nrm[k] * 7.0
                self.claim(c, 9.0)

    def arch(self, i, span, rise, thick, depth, seed, side=0.0, away=None):
        T = self.T
        rng = np.random.default_rng(seed)
        nrm = np.array([T.nrm[i, 0], 0.0, T.nrm[i, 1]])
        tan = np.array([T.tan[i, 0], 0.0, T.tan[i, 1]])
        centre = np.array([T.pts[i, 0], 0.0, T.pts[i, 1]]) + nrm * side

        if away is not None:
            centre = centre + nrm * away
            nrm, tan = tan, -nrm

        cy = self.road_y[i] if away is None else float(self.ground(centre[0], centre[2])[0])
        steps = 30
        t = np.linspace(0, np.pi, steps)
        legs = []

        for end in (0, 1):
            foot = centre + nrm * (-span if end == 0 else span)
            fy = float(self.ground(foot[0], foot[2])[0])
            legs.append(fy)

        path = []
        radial = []

        for k, a in enumerate(t):
            p = centre + nrm * (-span * math.cos(a)) + np.array([0, cy + rise * math.sin(a), 0])
            r = np.array([-math.cos(a) * rise / span, math.sin(a), 0.0])
            r = nrm * (-math.cos(a)) * 1.0 + np.array([0, math.sin(a) * span / rise, 0])
            r = r / np.linalg.norm(r)
            path.append(p)
            radial.append(r)

        for end, k in ((0, 0), (1, steps - 1)):
            p = path[k]
            down = [p + np.array([0, -d, 0]) for d in (3.0, 6.5)]
            floor = legs[end] - 2.0

            if p[1] > floor:
                down.append(np.array([p[0], floor, p[2]]))

            if end == 0:
                path = down[::-1] + path
                radial = [radial[0]] * len(down) + radial
            else:
                path = path + down
                radial = radial + [radial[-1]] * len(down)

        path = np.array(path)
        radial = np.array(radial)
        count = len(path)
        sides = 10
        ang = np.linspace(0, 2 * np.pi, sides + 1)
        rows = []
        u = np.linspace(0, 1, count)
        swell = 1.0 + 0.9 * (np.abs(u - 0.5) * 2) ** 3

        for k in range(count):
            r = radial[k]
            wobble = 1 + 0.18 * (near.value_noise(k * 0.7, seed, 0.9, seed) - 0.5)
            ring = []

            for a in ang:
                q = math.cos(a) * thick * 0.5 * swell[k] * wobble
                w = math.sin(a) * depth * 0.5 * (0.8 + 0.4 * swell[k] / 1.9)
                bump = 1 + 0.12 * (near.value_noise(k * 0.9 + a, seed + 1, 1.3, seed + 7) - 0.5)
                ring.append(path[k] + r * q * bump + tan * w * bump)

            rows.append(ring)

        rows = np.array(rows)
        key = props.cell_of(centre[0], centre[2])
        rock_grid(self.scene, rows, (0, 1), key, True)
        rock_grid(self.scene, rows[::3][:, ::2], (2,), key, True)

        for end in (0, 1):
            foot = centre + nrm * (-span if end == 0 else span)
            self.occ.box(foot[0], foot[2], tan[0], tan[2], depth * 0.5, thick * 0.9, legs[end] + rise * 0.6)
            self.claim((foot[0], foot[2]), thick + 3)

    def spire(self, x, z, height, radius, seed, lods=props.ALL, sides=8):
        rng = np.random.default_rng(seed)
        ring_a = np.linspace(0, 2 * np.pi, 9)[:-1]
        y0 = float(self.ground(x + np.cos(ring_a) * radius * 1.4, z + np.sin(ring_a) * radius * 1.4).min()) - 1.5 - radius * 0.3
        levels = [y0]

        while levels[-1] < y0 + height:
            levels.append(levels[-1] + rng.uniform(1.4, 3.2) * max(1.0, height / 30.0))

        levels = np.array(levels)
        hard = hardness(levels, np.full(len(levels), x), np.full(len(levels), z))
        taper = 1 - 0.45 * (levels - y0) / height
        r = radius * taper * (1 + 0.22 * hard)
        r[0] *= 1.5
        r[-1] = radius * 0.95
        tops = np.array([levels[-1], levels[-1] + 0.9])
        ang = np.linspace(0, 2 * np.pi, sides + 1) + rng.uniform(0, 1)
        squash = rng.uniform(0.75, 1.25)
        ring = np.stack([np.cos(ang) * squash, np.zeros(sides + 1), np.sin(ang) / squash], 1)
        drift = np.cumsum(rng.normal(0, radius * 0.06, (len(levels), 2)), 0)
        rows = [np.array([x + dx, lv, z + dz]) + ring * rr * (1 + 0.22 * rng.uniform(-1, 1, (sides + 1, 1))) for lv, rr, (dx, dz) in zip(levels, r, drift)]
        cap_r = radius * 1.25
        dx, dz = drift[-1]
        rows.append(np.array([x + dx, tops[1], z + dz]) + ring * cap_r * (1 + 0.18 * rng.uniform(-1, 1, (sides + 1, 1))))
        rows.append(np.array([x + dx, tops[1] + 0.3, z + dz]) + ring * cap_r * 0.4)
        rows = np.array(rows)
        rows[:, -1] = rows[:, 0]
        key = props.cell_of(x, z)
        full = [l for l in lods if l < 2]
        if full:
            rock_grid(self.scene, rows, tuple(full), key, True)

        if 2 in lods:
            pick = np.unique(np.r_[0, np.arange(1, len(rows) - 2, 3), len(rows) - 2, len(rows) - 1])
            rock_grid(self.scene, rows[pick][:, ::2], (2,), key, True)

        self.occ.box(x, z, 1, 0, radius * 0.8, radius * 0.8, levels[-1])
        self.claim((x, z), radius + 2.5)

    def scan(self, name, x, z, size, yaw, shade=1.0, lods=props.ALL, sink=0.12):
        full = scan_mesh(name)

        if full is None:
            return False

        low = scan_mesh(name + "_lo") or full

        if size < 3.0:
            full = low

        y = float(self.ground(x, z)[0])
        c, s_ = math.cos(yaw), math.sin(yaw)
        key = props.cell_of(x, z)
        top = 0.0

        for mesh, sel in ((full, tuple(l for l in lods if l < 2)), (low, tuple(l for l in lods if l == 2))):
            if not sel:
                continue

            p = mesh["pos"].astype(np.float64)
            k = size / max(float(np.ptp(p[:, [0, 2]], axis=0).max()), 0.1)
            p = p * k
            q = np.stack([p[:, 0] * c - p[:, 2] * s_, p[:, 1] - size * sink, p[:, 0] * s_ + p[:, 2] * c], 1) + [x, y, z]
            n = mesh["nrm"].astype(np.float64)
            n = np.stack([n[:, 0] * c - n[:, 2] * s_, n[:, 1], n[:, 0] * s_ + n[:, 2] * c], 1)
            axis = np.argmax(np.abs(n), axis=1)
            plane = np.array([[2, 1], [0, 2], [0, 1]])[axis]
            uv = np.take_along_axis(q - [x, y, z], plane, 1) * props.ROCK_TILE * 0.8
            ao = np.clip(0.55 + (q[:, 1] - y) / max(size, 0.5) * 0.9, 0.55, 1.0)
            tint = strata(q) * shade
            self.scene.add(GROUND, sel, q, mesh["tris"], uv - np.floor(uv.min(0)), tint, n, props.GROUND_ROCK, weight=0.0, ao=ao, key=key, own=True)
            top = max(top, float(q[:, 1].max()))

        self.occ.box(x, z, c, s_, size * 0.4, size * 0.4, top)
        self.claim((x, z), size * 0.5 + 1)

        return True

    def rock(self, x, z, size, rng, lods=props.ALL):
        names = ["namaqualand_boulder_02", "namaqualand_boulder_04"]

        if size > 6:
            names = ["namaqualand_cliff_01", "namaqualand_cliff_02"] + names[:2]

        if not self.scan(names[int(rng.integers(len(names)))], x, z, size, rng.uniform(0, 2 * np.pi), rng.uniform(0.9, 1.08), lods):
            y = float(self.ground(x, z)[0])
            props.boulder(self.scene, x, y + size * 0.05, z, size * 0.5, rng, tuple(BANDS[int(rng.integers(len(BANDS)))]))

    def scrub(self, x, z, count, spread, seed):
        rng = np.random.default_rng(seed)

        for _ in range(count):
            a = rng.uniform(0, 2 * np.pi)
            r = spread * math.sqrt(rng.random())
            px, pz = x + math.cos(a) * r, z + math.sin(a) * r
            y = float(self.ground(px, pz)[0])
            props.shrub(self.scene, px, y, pz, rng.uniform(0.5, 1.3), rng)

    def frame_at(self, i, sign, e, shift=0.0):
        T = self.T
        away = T.nrm[i] * sign
        c = T.pts[i] + away * e + T.tan[i] * shift
        y = float(self.ground(c[0], c[1])[0])

        return props.Frame(c[0], y, c[1], away[1], -away[0]), c, y

    def facade(self, i, sign, e, width, depth, height, front, seed, shift=0.0):
        rng = np.random.default_rng(seed)
        f, c, y = self.frame_at(i, sign, e, shift)
        y = min(y, float(self.road_y[i]) + 0.3)
        f.o[1] = y
        wood = WOOD[rng.integers(len(WOOD))]
        paint = FRONTS[rng.integers(len(FRONTS))]
        painted = rng.random() < 0.6
        body = paint if painted else wood
        a, b = -width / 2, width / 2
        props.box(self.scene, f, a, b, -0.8, height, 0, depth, props.CORRUGATED, body, 1.2, props.ALL, "lrfb", True)
        props.box(self.scene, f, a - 0.2, b + 0.2, height, height + 0.25, -0.1, depth + 0.3, props.CORRUGATED, (0.46, 0.42, 0.38), 2.0, props.ALL, "udlrfb")
        top = height + front
        props.box(self.scene, f, a, b, height, top, -0.1, 0.15, props.CORRUGATED, body, 1.2, props.ALL, "fblr")
        props.box(self.scene, f, a - 0.2, b + 0.2, top, top + 0.3, -0.3, 0.3, props.PAINT, (0.30, 0.22, 0.16), 1.0, (0, 1), "ufblr")
        step = rng.uniform(0.6, 1.2)
        props.box(self.scene, f, -width * 0.22, width * 0.22, top + 0.3, top + 0.3 + step, -0.1, 0.15, props.CORRUGATED, body, 1.2, (0, 1), "fblru")
        sign_col = ACCENT[rng.integers(len(ACCENT))] if rng.random() < 0.5 else (0.90, 0.84, 0.70)
        sh0, sh1 = height + front * 0.18, top - front * 0.2
        props.box(self.scene, f, a + 0.5, b - 0.5, sh0, sh1, -0.28, -0.1, props.PAINT, sign_col, 1.0, (0, 1), "f")
        ink = (0.16, 0.11, 0.09) if sum(sign_col) > 1.6 else (0.94, 0.90, 0.80)
        letters = int(rng.integers(4, 8))
        span = (b - a - 1.6)
        lw = span / letters

        for k in range(letters):
            u0 = a + 0.8 + k * lw + lw * 0.15
            props.box(self.scene, f, u0, u0 + lw * 0.7, sh0 + (sh1 - sh0) * 0.22, sh1 - (sh1 - sh0) * 0.22, -0.31, -0.28, props.PAINT, ink, 1.0, (0,), "f")

        porch = 3.2
        props.box(self.scene, f, a, b, porch, porch + 0.18, -2.8, 0.0, props.CORRUGATED, (0.52, 0.46, 0.40), 1.5, (0, 1), "ud")

        for u in np.linspace(a + 0.3, b - 0.3, 4):
            props.beam(self.scene, f.at(u, -0.2, -2.6), f.at(u, porch, -2.6), 0.18, props.CORRUGATED, wood, (0, 1), 4)

        props.box(self.scene, f, a, b, -0.5, 0.3, -2.9, 0.0, props.CORRUGATED, (0.44, 0.32, 0.22), 1.0, (0, 1), "uf")
        door = rng.uniform(-0.8, 0.8)
        props.box(self.scene, f, door - 0.6, door + 0.6, 0.3, 2.5, -0.06, -0.02, props.PAINT, (0.16, 0.11, 0.08), 1.0, (0,), "f")

        for u in (a + width * 0.2, b - width * 0.2):
            props.box(self.scene, f, u - 0.7, u + 0.7, 0.9, 2.5, -0.06, -0.02, props.WINDOWS, (0.62, 0.66, 0.70), 1.4, (0,), "f")

        if height > 5.0:
            for u in np.linspace(a + 1.2, b - 1.2, 3):
                props.box(self.scene, f, u - 0.55, u + 0.55, 3.9, 5.2, -0.06, -0.02, props.WINDOWS, (0.62, 0.66, 0.70), 1.4, (0,), "f")

        mid = f.at(0, 0, depth / 2)
        self.occ.box(mid[0], mid[2], f.u[0], f.u[2], width / 2, depth / 2, y + top)
        self.claim((mid[0], mid[2]), max(width, depth) * 0.6 + 1)

    def water_tower(self, x, z, scale=1.0):
        y = float(self.ground(x, z)[0])
        f = props.Frame(x, y, z, 1, 0.3)
        leg = 9.0 * scale
        r = 2.4 * scale
        wood = (0.52, 0.36, 0.24)

        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            props.beam(self.scene, f.at(su * 2.2 * scale, -0.5, sv * 2.2 * scale), f.at(su * 1.6 * scale, leg, sv * 1.6 * scale), 0.3, props.CORRUGATED, wood, props.ALL, 4)

        for h in (2.5, 5.5):
            for p, q in (((-1, -1), (1, 1)), ((1, -1), (-1, 1))):
                props.beam(self.scene, f.at(p[0] * 2.0 * scale, h * scale, p[1] * 2.0 * scale), f.at(q[0] * 2.0 * scale, (h + 2.5) * scale, q[1] * 2.0 * scale), 0.12, props.METAL, (0.30, 0.26, 0.22), (0, 1), 3)

        sides = 10
        ang = np.linspace(0, 2 * np.pi, sides + 1)
        ring = np.stack([np.cos(ang), np.zeros(sides + 1), np.sin(ang)], 1)
        c = np.array([x, y, z])
        rows = np.array([c + [0, leg, 0] + ring * r, c + [0, leg + 3.8 * scale, 0] + ring * r, c + [0, leg + 3.8 * scale, 0] + ring * r * 1.08, c + [0, leg + 5.6 * scale, 0] + ring * 0.2])
        pos, tris = props.strip(rows)
        n = grid_normals(rows).reshape(-1, 3)
        uv = np.stack([np.tile(ang, 4) * r * 0.6, pos[:, 1] * 0.5], 1)
        tint = np.array([wood] * (sides + 1) * 2 + [(0.40, 0.36, 0.34)] * (sides + 1) * 2)
        self.scene.add(SOLID, props.ALL, pos, tris[:, ::-1], uv, tint, -n, props.CORRUGATED)
        self.occ.box(x, z, 1, 0, r, r, y + leg + 5)
        self.claim((x, z), r + 3)

    def bunting(self, i, half, lift, seed):
        T = self.T
        rng = np.random.default_rng(seed)
        a = T.pts[i] - T.nrm[i] * half
        b = T.pts[i] + T.nrm[i] * half
        ya = float(self.ground(a[0], a[1])[0])
        yb = float(self.ground(b[0], b[1])[0])

        for p, y in ((a, ya), (b, yb)):
            props.beam(self.scene, [p[0], y - 0.3, p[1]], [p[0], y + lift + 0.6, p[1]], 0.2, props.CORRUGATED, WOOD[0], (0, 1), 4)
            self.occ.box(p[0], p[1], 1, 0, 0.2, 0.2, y + lift)

        count = int(half * 2 / 1.1)
        tan = np.array([T.tan[i, 0], 0, T.tan[i, 1]])

        for k in range(count):
            t0 = (k + 0.1) / count
            t1 = (k + 0.9) / count

            def at(t):
                p = a + (b - a) * t
                sag = 1.6 * 4 * t * (1 - t)

                return np.array([p[0], ya + (yb - ya) * t + lift - sag, p[1]])

            p0, p1 = at(t0), at(t1)
            tip = (p0 + p1) / 2 + [0, -0.6, 0]
            colour = ACCENT[(k + seed) % len(ACCENT)]

            for nrm, order in ((tan, [0, 1, 2]), (-tan, [0, 2, 1])):
                self.scene.add(SOLID, (0, 1), [p0, p1, tip], [order], [[0, 0.5], [1, 0.5], [0.5, 0.75]], colour, nrm, props.PAINT)

    def feather(self, i, sign, e, colour, shift=0.0):
        f, c, y = self.frame_at(i, sign, e, shift)
        props.beam(self.scene, f.at(0, -0.3, 0), f.at(0, 5.2, 0), 0.08, props.METAL, (0.3, 0.3, 0.32), (0, 1), 3)
        pts = [f.at(0.05, 1.4, 0), f.at(0.95, 1.6, 0), f.at(1.05, 4.6, 0), f.at(0.05, 5.15, 0)]
        props.face(self.scene, pts, -f.v, props.PAINT, colour, lods=(0, 1))
        props.face(self.scene, pts[::-1], f.v, props.PAINT, colour, lods=(0, 1))
        stripe = [f.at(0.05, 1.4, -0.01), f.at(0.3, 1.45, -0.01), f.at(0.3, 5.0, -0.01), f.at(0.05, 5.15, -0.01)]
        props.face(self.scene, stripe, -f.v, props.PAINT, (0.95, 0.93, 0.88), lods=(0,))

    def billboard(self, i, sign, e, seed):
        rng = np.random.default_rng(seed)
        T = self.T
        away = T.nrm[i] * sign
        c = T.pts[i] + away * e
        y = float(self.ground(c[0], c[1])[0])
        toward = -away * 0.55 - T.tan[i] * 0.85
        toward /= np.linalg.norm(toward)
        f = props.Frame(c[0], y, c[1], -toward[1], toward[0])
        w, lo, hi = 10.0, 3.2, 7.6

        for u in (-w * 0.3, w * 0.3):
            props.beam(self.scene, f.at(u, -0.4, 0.3), f.at(u, lo + 0.2, 0.3), 0.35, props.CORRUGATED, WOOD[1], props.ALL, 4)

        props.box(self.scene, f, -w / 2 - 0.2, w / 2 + 0.2, lo - 0.2, hi + 0.2, 0.0, 0.3, props.PAINT, (0.24, 0.20, 0.18), 1.0, props.ALL, "udlrb")
        v0 = [0.25, 0.5][int(rng.integers(2))]
        board = [f.at(-w / 2, lo, -0.02), f.at(w / 2, lo, -0.02), f.at(w / 2, hi, -0.02), f.at(-w / 2, hi, -0.02)]
        props.face(self.scene, board, -f.v, props.BANNER, (0.95, 0.95, 0.95), uv=[[0, v0 + 0.25], [1.6, v0 + 0.25], [1.6, v0], [0, v0]], lods=(0, 1))
        props.face(self.scene, board, -f.v, props.PAINT, ACCENT[int(rng.integers(len(ACCENT)))], lods=(2,))
        strip = [f.at(-w / 2, hi - 1.0, -0.05), f.at(w / 2, hi - 1.0, -0.05), f.at(w / 2, hi, -0.05), f.at(-w / 2, hi, -0.05)]
        props.face(self.scene, strip, -f.v, props.PAINT, ACCENT[int(rng.integers(len(ACCENT)))], lods=(0, 1))
        props.box(self.scene, f, -w / 2, w / 2, lo - 0.6, lo - 0.45, -0.9, 0.0, props.METAL, (0.3, 0.3, 0.32), 1.0, (0,), "u")
        self.occ.box(c[0], c[1], f.u[0], f.u[2], w / 2, 0.3, y + hi)
        self.claim(c, 7.0)

    def windsock(self, x, z, seed):
        rng = np.random.default_rng(seed)
        y = float(self.ground(x, z)[0])
        top = y + 7.0
        props.beam(self.scene, [x, y - 0.3, z], [x, top + 0.3, z], 0.16, props.METAL, (0.82, 0.80, 0.76), (0, 1), 4)
        wind = np.array([0.8, -0.18, 0.55])
        wind /= np.linalg.norm(wind)
        side = props.unit(np.cross(wind, [0, 1, 0]))
        up = np.cross(side, wind)
        sides = 6
        ang = np.linspace(0, 2 * np.pi, sides + 1)
        segs = 5
        rows = []
        tint = []

        for k in range(segs + 1):
            r = 0.55 - 0.06 * k
            c = np.array([x, top, z]) + wind * (0.3 + k * 0.62) + [0, -0.03 * k * k, 0]
            rows.append([c + (side * math.cos(a) + up * math.sin(a)) * r for a in ang])

        rows = np.array(rows)
        pos, tris = props.strip(rows)
        n = grid_normals(rows).reshape(-1, 3)
        band = np.repeat(np.arange(segs + 1), sides + 1)
        colour = np.where((band % 2 == 0)[:, None], np.array([0.96, 0.42, 0.10]), np.array([0.94, 0.92, 0.88]))
        uv = np.stack([np.tile(ang, segs + 1), band * 0.5], 1)
        self.scene.add(SOLID, (0, 1), pos, np.concatenate([tris, tris[:, ::-1]]), uv, colour, n, props.PAINT)
        self.claim((x, z), 2.0)

    def pumpjack(self, x, z, yaw, seed):
        y = float(self.ground(x, z)[0])
        f = props.Frame(x, y, z, math.cos(yaw), math.sin(yaw))
        steel = (0.30, 0.30, 0.32)
        body = (0.82, 0.62, 0.16)
        props.box(self.scene, f, -4.0, 3.2, -0.4, 0.5, -1.2, 1.2, props.CONCRETE, (0.64, 0.58, 0.50), 2.0, props.ALL, "ulrfb", True)

        for v in (-0.9, 0.9):
            props.beam(self.scene, f.at(-1.2, 0.5, v), f.at(0.0, 4.6, v * 0.2), 0.22, props.METAL, body, (0, 1), 4)
            props.beam(self.scene, f.at(1.2, 0.5, v), f.at(0.0, 4.6, v * 0.2), 0.22, props.METAL, body, (0, 1), 4)

        tilt = 0.12 * math.sin(seed)
        a = f.at(-3.4, 4.8 - 3.4 * tilt, 0)
        b = f.at(3.2, 4.8 + 3.2 * tilt, 0)
        props.beam(self.scene, a, b, 0.55, props.METAL, body, props.ALL, 4)
        head = f.at(3.4, 4.8 + 3.4 * tilt, 0)
        props.box(self.scene, props.Frame(head[0], head[1] - 1.6, head[2], f.u[0], f.u[2]), -0.3, 0.6, 0, 2.2, -0.35, 0.35, props.METAL, body, 1.0, (0, 1))
        props.beam(self.scene, f.at(3.8, 3.0 + 3.4 * tilt, 0), f.at(3.8, 0.4, 0), 0.06, props.METAL, steel, (0,), 3)
        props.box(self.scene, f, -4.0, -2.6, 0.5, 1.9, -0.8, 0.8, props.METAL, steel, 1.0, (0, 1))
        props.box(self.scene, f, -3.9, -2.9, 1.0, 3.4, -1.1, -0.9, props.METAL, (0.60, 0.16, 0.10), 1.0, (0, 1))
        props.box(self.scene, f, -3.9, -2.9, 1.0, 3.4, 0.9, 1.1, props.METAL, (0.60, 0.16, 0.10), 1.0, (0, 1))
        self.occ.box(x, z, f.u[0], f.u[2], 3.6, 1.2, y + 5)
        self.claim((x, z), 6.0)

    def derrick(self, x, z, height, seed):
        y = float(self.ground(x, z)[0])
        steel = (0.36, 0.30, 0.26)
        base, top = 3.0, 0.7
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

        def at(sx, sz, h):
            w = base + (top - base) * h / height

            return [x + sx * w, y + h, z + sz * w]

        for sx, sz in corners:
            props.beam(self.scene, at(sx, sz, -0.5), at(sx, sz, height), 0.22, props.METAL, steel, props.ALL, 3)

        levels = np.linspace(0, height, 8)

        for k in range(len(levels) - 1):
            h0, h1 = levels[k], levels[k + 1]

            for j in range(4):
                p, q = corners[j], corners[(j + 1) % 4]
                props.beam(self.scene, at(*p, h0), at(*q, h1), 0.08, props.METAL, steel, (0, 1), 3)
                props.beam(self.scene, at(*p, h1), at(*q, h1), 0.1, props.METAL, steel, (0,), 3)

        f = props.Frame(x, y + height, z, 1, 0)
        props.box(self.scene, f, -1.0, 1.0, 0, 0.6, -1.0, 1.0, props.METAL, (0.70, 0.22, 0.12), 1.0, props.ALL)
        props.box(self.scene, props.Frame(x, y, z, 1, 0), -4.5, 4.5, -0.3, 0.4, -4.5, 4.5, props.CORRUGATED, (0.46, 0.34, 0.24), 2.0, (0, 1), "ulrfb")
        self.occ.box(x, z, 1, 0, 1.5, 1.5, y + height)
        self.claim((x, z), 7.0)

    def riverbed(self, f0, f1, sign, dist, width, seed):
        T = self.T
        ids = self.ids(f0, f1, 2)
        m = len(ids)
        s = np.arange(m) * T.spacing * 2
        e = dist + 12 * np.sin(s / 55.0 + seed) + 6 * (near.value_noise(s, seed, 0.03, seed) - 0.5)
        inner = np.sign(self.kappa[ids]) == sign
        limit = np.where(inner, 0.6 / np.maximum(np.abs(self.kappa[ids]), 1e-4), 1e9)
        e = np.minimum(e, limit)
        across = np.array([-1.0, -0.7, -0.3, 0.0, 0.3, 0.7, 1.0])
        wobble = 1 + 0.35 * (near.value_noise(s, seed + 3, 0.04, seed + 2) - 0.5)
        rows = []

        for k in range(m):
            i = ids[k]
            c = T.pts[i] + T.nrm[i] * sign * e[k]
            pts = c[None] + T.nrm[i][None] * sign * (across * width * 0.5 * wobble[k])[:, None]
            yy = self.ground(pts[:, 0], pts[:, 1]) + 0.07
            rows.append(np.stack([pts[:, 0], yy, pts[:, 1]], 1))

        rows = np.array(rows)
        pos, tris = props.strip(rows)
        a = np.abs(np.tile(across, m))
        clay = np.array([0.90, 0.80, 0.66])
        bank = np.array([0.80, 0.56, 0.36])
        crack = near.value_noise(pos[:, 0], pos[:, 2], 0.9, seed + 9)
        colour = clay * (1 - smooth(0.6, 1.0, a))[:, None] + bank * smooth(0.6, 1.0, a)[:, None]
        colour = colour * (1 - smooth(0.35, 0.0, a) * 0.22 * (0.6 + 0.8 * crack))[:, None]
        chunk = 10

        for a0 in range(0, m - 1, chunk):
            b0 = min(a0 + chunk + 1, m)
            sub = rows[a0:b0]
            p, t = props.strip(sub)
            col = colour.reshape(m, len(across), 3)[a0:b0].reshape(-1, 3)
            uv0 = p[:, [0, 2]] * 0.18
            mid = sub[len(sub) // 2, 3]
            key = props.cell_of(mid[0], mid[2])
            self.scene.add(GROUND, (0, 1, 2), p, t[:, ::-1], uv0, col, [0, 1, 0], DIRT, weight=0.0, ao=1.0, key=key, own=True)

        rng = np.random.default_rng(seed)

        for k in range(0, m, 3):
            for side in (-1, 1):
                if rng.random() < 0.55:
                    i = ids[k]
                    c = T.pts[i] + T.nrm[i] * sign * (e[k] + side * width * 0.5 * wobble[k] * rng.uniform(0.85, 1.15))
                    self.rock(c[0], c[1], float(rng.uniform(0.8, 2.6)), rng)

            if rng.random() < 0.35:
                i = ids[k]
                c = T.pts[i] + T.nrm[i] * sign * (e[k] + rng.choice([-1, 1]) * width * 0.75)
                self.scrub(c[0], c[1], 4, 2.5, seed * 100 + k)

    def tunnel_dress(self):
        T = self.T
        a, b = self.tunnel
        ids = np.arange(a, a + (b - a) % self.n + 1) % self.n
        inner = 1 if np.mean(T.bank[ids]) > 0 else -1
        lim = T.lim[0, 0] + 0.6
        glow_warm = (1.0, 0.82, 0.52)

        rows = []
        heights = np.linspace(0.9, 6.2, 8)

        for k, i in enumerate(ids[::2]):
            base = T.pts[i] + T.nrm[i] * inner * (lim - 0.1)
            y = float(self.ground(base[0], base[1])[0])
            push = 0.55 + 0.3 * near.value_noise(k * 0.9 + heights, heights * 0.7, 0.8, 71) + 0.2 * np.sin(heights * 1.3 + k * 0.4)
            pts = base[None] - T.nrm[i][None] * inner * push[:, None]
            rows.append(np.stack([pts[:, 0], y + heights, pts[:, 1]], 1))

        rows = np.array(rows)
        key = props.cell_of(*rows[len(rows) // 2, 0, [0, 2]])
        rock_grid(self.scene, rows, (0, 1), key, inner > 0, np.full(rows.shape[:2], 1.0))

        for k in range(len(ids) - 1):
            i0, i1 = ids[k], ids[k + 1]
            p0 = T.pts[i0] + T.nrm[i0] * inner * (lim - 0.75)
            p1 = T.pts[i1] + T.nrm[i1] * inner * (lim - 0.75)
            y0 = float(self.ground(p0[0], p0[1])[0])
            y1 = float(self.ground(p1[0], p1[1])[0])
            out = -np.array([T.nrm[i0, 0], 0, T.nrm[i0, 1]]) * inner
            props.face(self.scene, [[p0[0], y0 + 1.15, p0[1]], [p1[0], y1 + 1.15, p1[1]], [p1[0], y1 + 1.32, p1[1]], [p0[0], y0 + 1.32, p0[1]]][:: inner], out, props.PAINT, glow_warm, lods=(0, 1), glow=True)

            if k % 3 == 0:
                c = T.pts[i0] - T.nrm[i0] * inner * (lim + 0.6)
                y = float(self.ground(c[0], c[1])[0])
                d = T.tan[i0]
                f = props.Frame(c[0], y, c[1], d[0], d[1])
                props.box(self.scene, f, -0.5, 0.5, 6.2, 6.5, -0.6, 0.6, props.PAINT, glow_warm, 1.0, (0, 1), "d")

        self.wall_ids = ids
        span = (b - a) % self.n
        f0 = (a - 26) / self.n
        f1 = (a + span + 26) / self.n
        self.wall(f0, f1, inner, (lim + 1.4, lim + 3.5), (12.0, 22.0), 41, ramp=28.0, rough=0.6, cap=22.0)

    def build(self):
        rng = self.rng
        n = self.n
        T = self.T

        self.wall(0.083, 0.100, 1, (14.0, 15.5), (6.0, 10.0), 11, ramp=10.0, rough=0.7, cap=10.0)
        self.wall(0.083, 0.100, -1, (14.0, 15.5), (6.0, 10.0), 12, ramp=10.0, rough=0.7, cap=10.0)
        self.wall(0.155, 0.330, 1, (17.0, 30.0), (16.0, 34.0), 13)
        self.wall(0.165, 0.330, -1, (18.0, 32.0), (14.0, 30.0), 14)
        self.wall(0.525, 0.630, 1, (18.0, 30.0), (14.0, 30.0), 15)
        self.wall(0.525, 0.630, -1, (19.0, 32.0), (16.0, 32.0), 16)
        self.wall(0.700, 0.730, 1, (14.0, 16.0), (7.0, 12.0), 17, ramp=14.0, rough=0.8, cap=10.0)
        self.wall(0.700, 0.730, -1, (14.0, 16.0), (8.0, 13.0), 18, ramp=14.0, rough=0.8, cap=10.0)
        self.wall(0.840, 0.925, -1, (26.0, 40.0), (18.0, 32.0), 19)
        self.wall(0.350, 0.420, 1, (45.0, 70.0), (22.0, 38.0), 20, lods=(1, 2))

        if self.tunnel:
            self.tunnel_dress()

        self.arch(self.idx(0.215), 19.0, 18.0, 4.8, 7.5, 51)
        self.arch(self.idx(0.585), 24.0, 26.0, 5.5, 8.0, 52, away=70.0)
        self.arch(self.idx(0.775), 16.0, 15.0, 4.0, 6.0, 53, away=-48.0)

        spires = 0

        for f0, f1, sign, near_e, far_e, count in ((0.10, 0.18, 1, 34, 90, 10), (0.33, 0.43, -1, 26, 80, 14), (0.33, 0.43, 1, 30, 70, 8), (0.73, 0.83, 1, 30, 90, 14), (0.73, 0.83, -1, 30, 80, 10), (0.92, 0.99, 1, 40, 90, 6), (0.20, 0.32, 1, 45, 80, 6), (0.20, 0.32, -1, 45, 80, 6)):
            for _ in range(count):
                i = self.idx(rng.uniform(f0, f1))
                e = rng.uniform(near_e, far_e)
                c = T.pts[i] + T.nrm[i] * sign * e
                d = float(T.nearest(np.array([c[0]]), np.array([c[1]]))[0][0])

                if d < near_e - 4 or any((c[0] - p[0]) ** 2 + (c[1] - p[1]) ** 2 < (r + 4) ** 2 for p, r in self.taken):
                    continue

                group = int(rng.integers(1, 4))

                for g in range(group):
                    gx = c[0] + rng.uniform(-6, 6) * g
                    gz = c[1] + rng.uniform(-6, 6) * g
                    h = rng.uniform(9, 24) * (1.0 if g == 0 else 0.6)
                    self.spire(gx, gz, h, rng.uniform(1.6, 3.2), int(rng.integers(1 << 30)))
                    spires += 1

                self.scrub(c[0], c[1], 6, 7, int(rng.integers(1 << 30)))

                for _ in range(int(rng.integers(1, 4))):
                    self.rock(c[0] + rng.uniform(-9, 9), c[1] + rng.uniform(-9, 9), float(rng.uniform(2.0, 7.0)), rng)

        buttes = 0

        for _ in range(400):
            if buttes >= 34:
                break

            x = float(rng.uniform(-1000, 1000))
            z = float(rng.uniform(-800, 800))
            d = float(T.nearest(np.array([x]), np.array([z]))[0][0])

            if d < 160 or d > 650 or any((x - p[0]) ** 2 + (z - p[1]) ** 2 < (r + 30) ** 2 for p, r in self.taken):
                continue

            self.spire(x, z, rng.uniform(40, 85), rng.uniform(14, 30), int(rng.integers(1 << 30)), (1, 2), 12)
            buttes += 1

        stones = 0

        for f0, f1 in ((0.155, 0.33), (0.525, 0.63), (0.083, 0.10), (0.70, 0.73), (0.84, 0.925)):
            for i in self.ids(f0, f1, 4):
                for sign in (-1, 1):
                    if rng.random() < 0.6:
                        e = T.lim[i, 0] + rng.uniform(3.0, 9.0)
                        c = T.pts[i] + T.nrm[i] * sign * e + T.tan[i] * rng.uniform(-3, 3)
                        size = float(rng.uniform(1.2, 4.5)) * (2.0 if rng.random() < 0.15 else 1.0)
                        self.rock(c[0], c[1], size, rng)
                        stones += 1

        print("mesa spires", spires, "buttes", buttes, "stones", stones)
        self.riverbed(0.335, 0.430, -1, 36.0, 11.0, 61)
        self.riverbed(0.760, 0.835, -1, 40.0, 9.0, 62)

        town = self.ids(0.437, 0.523, 1)
        bridge = self.bridges[0] if self.bridges else -1000

        for sign in (-1, 1):
            k = 0

            while k < len(town):
                i = town[k]
                width = float(rng.uniform(7.0, 10.5))

                if min((i - bridge) % n, (bridge - i) % n) < 9 or self.near_feature(i, 9):
                    k += 3
                    continue

                if rng.random() < 0.12:
                    k += int(width / T.spacing) + 2
                    continue

                height = float(rng.uniform(4.2, 7.4))
                self.facade(i, sign, 15.5 + rng.uniform(0, 1.0), width, rng.uniform(8.0, 12.0), height, rng.uniform(1.6, 2.8), int(rng.integers(1 << 30)))
                k += int((width + rng.uniform(0.6, 2.4)) / T.spacing) + 1

        for f, sign, e in ((0.452, 1, 30.0), (0.478, -1, 32.0), (0.505, 1, 34.0), (0.418, -1, 26.0), (0.535, 1, 40.0)):
            i = self.idx(f)
            c = T.pts[i] + T.nrm[i] * sign * e
            self.water_tower(c[0], c[1], rng.uniform(0.95, 1.15))

        for k, f in enumerate((0.445, 0.466, 0.505, 0.517)):
            self.bunting(self.idx(f), 14.6, 8.4, k)

        for k, f in enumerate((0.208, 0.222, 0.0, 0.012, 0.988)):
            self.bunting(self.idx(f), 13.0 if f > 0.1 else 13.6, 8.4, k + 3)

        flags = 0

        for f0, f1, every in ((0.94, 1.06, 14), (0.20, 0.23, 10), (0.437, 0.523, 12), (0.636, 0.69, 10)):
            for i in self.ids(f0 % 1.0, f1 % 1.0, every):
                for sign in (-1, 1):
                    if self.tunnel and (i - self.tunnel[0]) % n <= (self.tunnel[1] - self.tunnel[0]) % n + 6:
                        continue

                    self.feather(i, sign, T.lim[i, 0] + 1.4, ACCENT[(flags + (sign > 0)) % len(ACCENT)])
                    flags += 1

        for k, (f, sign) in enumerate(((0.035, -1), (0.090, 1), (0.165, -1), (0.345, 1), (0.420, -1), (0.62, 1), (0.69, -1), (0.79, 1), (0.86, 1), (0.93, -1))):
            i = self.idx(f)
            self.billboard(i, sign, T.lim[i, 0] + 6.5, 70 + k)

        for x, z in ((self.at(0.125, -1, 26)), self.at(0.79, -1, 24), self.at(0.03, 1, 40)):
            self.windsock(x, z, 7)

        for k, (f, sign, e) in enumerate(((0.12, -1, 44), (0.135, -1, 60), (0.15, -1, 52), (0.86, 1, 40), (0.89, 1, 56), (0.80, 1, 36))):
            x, z = self.at(f, sign, e)
            self.pumpjack(x, z, rng.uniform(0, 6.28), k + 1)

        for f, sign, e in ((0.128, -1, 78), (0.875, 1, 74), (0.355, 1, 30)):
            x, z = self.at(f, sign, e)
            self.derrick(x, z, 22.0, 5)

        edge = 0

        for i in range(0, n, 3):
            f = i / n

            if (0.437 < f < 0.523) or f > 0.96 or f < 0.04:
                continue

            if self.tunnel and (i - self.tunnel[0]) % n <= (self.tunnel[1] - self.tunnel[0]) % n + 10:
                continue

            for sign in (-1, 1):
                if rng.random() < 0.45:
                    e = T.lim[i, 0] + rng.uniform(2.5, 7.0)
                    c = T.pts[i] + T.nrm[i] * sign * e + T.tan[i] * rng.uniform(-2, 2)
                    y = float(self.ground(c[0], c[1])[0])
                    props.shrub(self.scene, c[0], y, c[1], rng.uniform(0.45, 1.0), rng)
                    edge += 1

        for i in range(0, n, 2):
            f = i / n

            if (0.437 < f < 0.523) or f > 0.965 or f < 0.035:
                continue

            if self.tunnel and (i - self.tunnel[0]) % n <= (self.tunnel[1] - self.tunnel[0]) % n + 10:
                continue

            for sign in (-1, 1):
                if rng.random() < 0.7:
                    e = T.lim[i, 0] + 3.0 + rng.exponential(14.0)
                    c = T.pts[i] + T.nrm[i] * sign * e + T.tan[i] * rng.uniform(-2, 2)

                    if any((c[0] - p[0]) ** 2 + (c[1] - p[1]) ** 2 < r * r for p, r in self.taken[-60:]):
                        continue

                    self.scrub(c[0], c[1], int(rng.integers(2, 5)), 2.2, int(rng.integers(1 << 30)))
                    edge += 1

        print("mesa edge scrub", edge)

        return self.taken

    def at(self, f, sign, e):
        i = self.idx(f)
        c = self.T.pts[i] + self.T.nrm[i] * sign * e

        return float(c[0]), float(c[1])


def build(T, scene, occ, rng, theme, ev):
    return Mesa(T, scene, occ, rng, theme, ev).build()
