import math

import numpy as np

import near
import props
from props import BARK, CORRUGATED, PAINT, Frame, box, beam, cell_of, strip, unit
from scene import CUTOUT, DECAL, GROUND, SOLID

ROCK = 6
WATER_LAYER = 7
PLANKS, THATCH, STONE = 9, 10, 11
ATLAS = 1024.0
from jungle_textures import ANTHURIUM, CALATHEA, CROWN, FERN, FLOWERS, FROND, SHAFT, ISLAND_SIDE, JAC_SIDE, PACHIRA, SMALL_SIDE, VINE, WATER

PLANTS = (FERN, CALATHEA, ANTHURIUM, FERN, PACHIRA)
TREES = (JAC_SIDE, SMALL_SIDE, ISLAND_SIDE)
UP = np.array([0.0, 1.0, 0.0])

PLAN = [
    (0.00, "start"),
    (0.05, "canopy"),
    (0.17, "river"),
    (0.30, "palms"),
    (0.42, "village"),
    (0.52, "ruins"),
    (0.60, "canopy"),
    (0.72, "falls"),
    (0.86, "palms"),
    (0.965, "start"),
]


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def sector(f):
    name = PLAN[0][1]

    for start, label in PLAN:
        if f >= start:
            name = label

    return name


def sprite_uv(rect, fx, fy):
    x0, y0, x1, y1 = (np.array(rect[1:], float) / ATLAS).tolist()

    return np.stack([x0 + (x1 - x0) * np.asarray(fx, float), y0 + (y1 - y0) * np.asarray(fy, float)], -1)


def leaf_quad(scene, corners, rect, tint, lods, key, normal=None, ao=(0.6, 0.6, 1.0, 1.0), fx=(0, 1), fy=(1, 0)):
    c = np.asarray(corners, float)

    if normal is None:
        normal = unit(np.cross(c[1] - c[0], c[3] - c[0]))

        if normal[1] < 0:
            normal = -normal

        normal = unit(normal + UP * 0.8)

    uv = sprite_uv(rect, [fx[0], fx[1], fx[1], fx[0]], [fy[0], fy[0], fy[1], fy[1]])
    scene.add(CUTOUT, lods, c, [[0, 1, 2], [0, 2, 3]], uv, tint, normal, rect[0], ao=list(ao), key=key)


def card(scene, base, angle, width, height, rect, tint, lods, key, lean=0.0, ao=0.55):
    base = np.asarray(base, float)
    side = np.array([math.cos(angle), 0.0, math.sin(angle)]) * width / 2
    out = np.array([-math.sin(angle), 0.0, math.cos(angle)])
    top = UP * height + out * lean
    corners = [base - side, base + side, base + side + top, base - side + top]
    leaf_quad(scene, corners, rect, tint, lods, key, unit(out * 0.3 + UP * 0.8), (ao, ao, 1.0, 1.0))


def tube(scene, centres, radii, sides, tints, layer, lods, key, ao=None, tile=1.6):
    c = np.asarray(centres, float)
    m = len(c)
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    rows = []
    nrms = []
    ang = np.linspace(0, 2 * np.pi, sides + 1)

    for k in range(m):
        ref = UP if abs(t[k, 1]) < 0.95 else np.array([1.0, 0.0, 0.0])
        s = unit(np.cross(t[k], ref))
        o = np.cross(t[k], s)
        ring = s[None] * np.cos(ang)[:, None] + o[None] * np.sin(ang)[:, None]
        rows.append(c[k] + ring * radii[k])
        nrms.append(ring)

    rows = np.array(rows)
    pos, tris = strip(rows)
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    uv = np.stack(np.broadcast_arrays(np.linspace(0, 2, sides + 1)[None, :], length[:, None] / tile), -1).reshape(-1, 2)
    tint = np.repeat(np.asarray(tints, float).reshape(m, 1, 3), sides + 1, 1).reshape(-1, 3)
    shade = np.ones(len(pos)) if ao is None else np.repeat(np.asarray(ao, float)[:, None], sides + 1, 1).reshape(-1)
    scene.add(SOLID, lods, pos, tris, uv, tint, np.array(nrms).reshape(-1, 3), layer, ao=shade, key=key)


def frond(scene, root, azimuth, rise, length, tint, lods, key, droop=0.9, split=0.45):
    d0 = np.array([math.cos(azimuth) * math.cos(rise), math.sin(rise), math.sin(azimuth) * math.cos(rise)])
    fall = rise - droop
    d1 = np.array([math.cos(azimuth) * math.cos(fall), math.sin(fall), math.sin(azimuth) * math.cos(fall)])
    side = np.array([-math.sin(azimuth), 0.0, math.cos(azimuth)])
    width = length * 0.31
    tilt = UP * width * 0.12
    mid = root + d0 * length * split
    tip = mid + d1 * length * (1 - split)
    rows = np.array([[p - side * width / 2 - tilt, p + side * width / 2 - tilt] for p in (root, mid, tip)])
    pos, tris = strip(rows)
    uv = sprite_uv(FROND, np.repeat([0.0, split, 1.0], 2), np.tile([0.0, 1.0], 3))
    nrm = unit(UP + d0 * 0.25)
    scene.add(CUTOUT, lods, pos, tris, uv, tint, nrm, FROND[0], ao=[0.7, 0.7, 0.95, 0.95, 1.0, 1.0], key=key)


def palm(scene, occ, x, y, z, height, rng, lean=None, full=True, allow=(0, 1, 2)):
    key = cell_of(x, z)

    if lean is None:
        a = rng.uniform(0, 2 * np.pi)
        lean = np.array([math.cos(a), 0.0, math.sin(a)])

    bend = height * rng.uniform(0.06, 0.22)
    base = np.array([x, y - 0.3, z])
    leaf_tone = np.array([1.0, 1.05, 0.78]) * rng.uniform(0.85, 1.15)
    bark = np.array([0.40, 0.35, 0.28]) * rng.uniform(0.85, 1.1)
    count_lod = ((0, 6, 7, 12), (1, 4, 5, 9), (2, 3, 3, 7)) if full else ((0, 3, 3, 7), (1, 3, 3, 7), (2, 3, 3, 7))

    for lod, rings, sides, fronds in count_lod:
        if lod not in allow:
            continue

        t = np.linspace(0, 1, rings + 1)
        centres = base[None] + UP[None] * height * t[:, None] + lean[None] * bend * (t**1.7)[:, None]
        radii = (0.2 + height * 0.012) * (1 - 0.3 * t) + 0.25 * (1 - t) ** 6
        tints = bark[None] * (0.9 + 0.2 * (np.arange(rings + 1) % 2))[:, None]
        tube(scene, centres, radii, sides, tints, BARK, (lod,), key, ao=0.6 + 0.4 * t)
        top = centres[-1] + UP * 0.2
        turn = rng.uniform(0, 2 * np.pi)
        reach = min(max(height * 0.5, 4.0), 7.0)

        for k in range(fronds):
            az = turn + k * 2 * np.pi / fronds + rng.uniform(-0.2, 0.2)
            rise = rng.uniform(0.05, 0.55)
            frond(scene, top, az, rise, reach * rng.uniform(0.85, 1.1), leaf_tone * rng.uniform(0.9, 1.1), (lod,), key, droop=rng.uniform(0.8, 1.3))

        if lod == 0:
            for k in range(2):
                az = turn + rng.uniform(0, 2 * np.pi)
                frond(scene, top - UP * 0.3, az, -0.9, reach * 0.7, np.array([0.95, 0.72, 0.42]) * rng.uniform(0.8, 1.0), (0,), key, droop=0.3)

    occ.crown(top[0], top[2], reach * 0.75, top[1] - 1.8, top[1] + 0.8)

    return top


def crown_cluster(scene, occ, centre, size, rng, lods, key, tone):
    for k in range(3):
        a = rng.uniform(0, np.pi)
        u = np.array([math.cos(a), 0.0, math.sin(a)]) * size / 2
        tilt = rng.uniform(-0.5, 0.5) if k < 2 else rng.choice([-1, 1]) * rng.uniform(0.8, 1.2)
        v = unit(np.array([-math.sin(a), tilt, math.cos(a)])) * size / 2
        c = centre + UP * ((k - 1) * size * 0.14)
        leaf_quad(scene, [c - u - v, c + u - v, c + u + v, c - u + v], CROWN, tone * rng.uniform(0.85, 1.12), lods, key, unit(UP + v * 0.1), (0.7, 0.7, 1.0, 1.0))

    occ.crown(centre[0], centre[2], size * 0.5, centre[1] - 1.0, centre[1] + 1.5)


def giant(scene, occ, base, crown, rng, road_y, over_road, vines=True):
    key = cell_of(base[0], base[2])
    base = np.asarray(base, float)
    crown = np.asarray(crown, float)
    height = crown[1] - base[1]
    toward = crown - base
    toward[1] = 0.0
    top = base + UP * height * rng.uniform(0.72, 0.84) + toward * rng.uniform(0.15, 0.35)
    ctrl = base + UP * height * 0.5 + toward * 0.04
    tone = np.array([0.86, 1.0, 0.76]) * rng.uniform(0.85, 1.1)
    bark = np.array([0.66, 0.62, 0.54]) * rng.uniform(0.85, 1.12)
    moss = np.array([0.34, 0.40, 0.20])
    girth = rng.uniform(0.6, 0.95)
    seed = int(rng.integers(1 << 30))
    spread = rng.uniform(7.0, 10.5)

    for lod, rings, sides, clusters, limbs in ((0, 10, 8, 14, 5), (1, 6, 6, 10, 4), (2, 4, 4, 6, 0)):
        t = np.linspace(0, 1, rings + 1)
        centres = ((1 - t) ** 2)[:, None] * base[None] + (2 * (1 - t) * t)[:, None] * ctrl[None] + (t**2)[:, None] * top[None]
        centres[0, 1] -= 0.6
        radii = girth * (1 - 0.5 * t) * (1 + 1.6 * (1 - t) ** 10)
        tints = moss[None] * (1 - smooth(0.0, 0.35, t)[:, None]) + bark[None] * smooth(0.0, 0.35, t)[:, None]
        tube(scene, centres, radii, sides, tints, BARK, (lod,), key, ao=0.6 + 0.4 * t, tile=2.4)
        sub = np.random.default_rng(seed)

        for k in range(14):
            a = sub.uniform(0, 2 * np.pi)
            dist = spread * math.sqrt(sub.uniform(0.05, 1.0))
            c = crown + np.array([math.cos(a) * dist, sub.uniform(-1.5, 2.5) - dist * 0.15, math.sin(a) * dist])
            size = sub.uniform(4.8, 7.5)
            cs = int(sub.integers(1 << 30))

            if k < clusters:
                crown_cluster(scene, occ, c, size * (1.2 if lod == 2 else 1.0), np.random.default_rng(cs), (lod,), key, tone)

            if k < limbs:
                mid = top + (c - top) * 0.5 + UP * 1.2
                beam(scene, top - UP * 0.4, mid, girth * 0.55, BARK, bark * 0.95, (lod,), 5 if lod == 0 else 4)
                beam(scene, mid, c - UP * 0.4, girth * 0.32, BARK, bark * 0.95, (lod,), 4 if lod == 0 else 3)

    if vines:
        for k in range(int(rng.integers(3, 7))):
            a = rng.uniform(0, 2 * np.pi)
            dist = rng.uniform(1.0, 7.0)
            top = crown + np.array([math.cos(a) * dist, -0.4, math.sin(a) * dist])
            floor = road_y + (7.2 if over_road(top[0], top[2]) else 1.2)
            length = min(rng.uniform(5.0, 12.0), top[1] - floor)

            if length < 2.0:
                continue

            ang = rng.uniform(0, np.pi)
            card(scene, top - UP * length, ang, length * 0.4, length, VINE, tone * 0.95, (0, 1), key, ao=0.8)


def shaft(scene, top, ground_y, sun, width, key, alpha=0.2):
    sun = unit(np.asarray(sun, float))
    length = (top[1] - ground_y) / max(sun[1], 0.3)
    bottom = top - sun * length
    flat = unit(np.array([sun[0], 0.0, sun[2]]))
    sides = [np.array([-flat[2], 0.0, flat[0]]), unit(np.cross(sun, np.array([-flat[2], 0.0, flat[0]])))]

    for s in sides:
        c = [bottom - s * width * 0.8, bottom + s * width * 0.8, top + s * width * 0.5, top - s * width * 0.5]
        uv = sprite_uv(SHAFT, [0, 1, 1, 0], [1, 1, 0, 0])
        scene.add(DECAL, (0, 1), np.array(c), [[0, 1, 2], [0, 2, 3]], uv, (1.0, 0.95, 0.8), UP, SHAFT[0], weight=alpha, glow=True, key=key)


def banana(scene, x, y, z, size, rng, rect=None, tone=None, allow=(0, 1, 2)):
    key = cell_of(x, z)
    rect = PLANTS[int(rng.integers(len(PLANTS)))] if rect is None else rect
    tone = np.array([1.0, 1.04, 0.92]) * rng.uniform(0.85, 1.15) if tone is None else tone
    turn = rng.uniform(0, np.pi)
    width = size * (rect[3] - rect[1]) / (rect[4] - rect[2])

    for lod, count in ((0, 3), (1, 2), (2, 1)):
        if lod not in allow:
            continue

        for k in range(count):
            card(scene, [x, y - 0.1, z], turn + k * np.pi / count, width, size, rect, tone, (lod,), key, lean=rng.uniform(-0.15, 0.15) * size)


def impostor(scene, occ, x, y, z, height, rng, rect=None, allow=(0, 1, 2), far=False):
    key = (1000 + int(np.floor(x / 290.0)), 1000 + int(np.floor(z / 290.0))) if far else cell_of(x, z)
    rect = TREES[int(rng.integers(len(TREES)))] if rect is None else rect
    tone = np.array([0.95, 1.02, 0.9]) * rng.uniform(0.8, 1.1)
    turn = rng.uniform(0, np.pi)
    width = height * (rect[3] - rect[1]) / (rect[4] - rect[2])

    for lod, count in ((0, 2), (1, 2), (2, 2)) if far else ((0, 3), (1, 3), (2, 2)):
        if lod not in allow:
            continue

        for k in range(count):
            card(scene, [x, y - 0.3, z], turn + k * np.pi / count, width, height, rect, tone, (lod,), key)

    occ.crown(x, z, width * 0.35, y + height * 0.35, y + height)


def rock_quad(scene, corners, tint, lods, key, moss=0.0, layer=None):
    c = np.asarray(corners, float)
    n = unit(np.cross(c[1] - c[0], c[3] - c[0]))
    axis = int(np.argmax(np.abs(n)))
    plane = [[2, 1], [0, 2], [0, 1]][axis]
    uv = c[:, plane] * 0.35
    uv = uv - np.floor(uv.min(0))
    up = np.clip(n[1], 0, 1)
    tints = np.array(tint)[None] * (1 - moss * up) + np.array([0.20, 0.28, 0.11])[None] * moss * up
    tints = np.repeat(tints, 4, 0) * np.array([0.82, 0.82, 1.0, 1.0])[:, None] if up < 0.5 else np.repeat(tints, 4, 0)
    if layer is not None:
        scene.add(SOLID, lods, c, [[0, 1, 2], [0, 2, 3]], uv, tints, n, layer, key=key)
    else:
        scene.add(GROUND, lods, c, [[0, 1, 2], [0, 2, 3]], uv, tints, n, ROCK, ROCK, weight=0.0, key=key, own=True)


def stone_box(scene, occ, f, u0, u1, h0, h1, v0, v1, tint, lods, key, moss=0.7):
    p = f.at
    faces = [
        [p(u0, h0, v0), p(u1, h0, v0), p(u1, h1, v0), p(u0, h1, v0)],
        [p(u1, h0, v1), p(u0, h0, v1), p(u0, h1, v1), p(u1, h1, v1)],
        [p(u0, h0, v1), p(u0, h0, v0), p(u0, h1, v0), p(u0, h1, v1)],
        [p(u1, h0, v0), p(u1, h0, v1), p(u1, h1, v1), p(u1, h1, v0)],
        [p(u0, h1, v0), p(u1, h1, v0), p(u1, h1, v1), p(u0, h1, v1)],
    ]

    for c in faces:
        rock_quad(scene, c, tint, lods, key, moss, STONE)

    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    centre = p(cu, 0, cv)
    occ.box(centre[0], centre[2], f.u[0], f.u[2], abs(u1 - u0) / 2, abs(v1 - v0) / 2, f.o[1] + h1)


class Jungle:
    def __init__(self, T, ev, theme):
        self.T = T
        self.ev = ev
        self.theme = theme
        self.features = []
        self.lim = float(T.lim[0, 0])
        n = T.n
        tunnel = T.cfg.get("tunnel")
        self.tunnel = tunnel
        bridges = T.cfg.get("bridges", [])
        straight = np.abs(ev.curve) < 0.0022
        calm = np.array([straight[(i + np.arange(-18, 19)) % n].all() for i in range(n)])
        pick = None

        for i in range(int(0.205 * n), int(0.29 * n)):
            if calm[i] and all(min((i - b) % n, (b - i) % n) > 45 for b in bridges):
                pick = i
                break

        self.river_at = pick if pick is not None else int(0.24 * n)
        self.river()
        self.falls_at = self.side_falls()

    def road_y(self, i):
        p = self.T.pts[i % self.T.n]

        return float(self.T.profile(i % self.T.n * self.T.spacing))

    def river(self):
        T = self.T
        i = self.river_at
        c = T.pts[i]
        nrm = T.nrm[i]
        tan = T.tan[i]
        water = self.road_y(i) - 2.8
        ts = np.arange(-230.0, 141.0, 3.0)
        pts = c[None] + nrm[None] * ts[:, None] + tan[None] * (9.0 * np.sin(ts / 37.0) * smooth(14, 40, np.abs(ts)))[:, None]
        T.visual = False
        natural = T.height(pts[:, 0], pts[:, 1])
        T.visual = True
        keep = np.ones(len(ts), bool)
        low = (ts < -20) & (natural < water + 0.6)

        if low.any():
            stop = ts[low].max()
            keep &= ts > stop

        self.water = water
        self.river_pts = pts[keep]
        self.river_t = ts[keep]
        up = pts[-1]
        flow = unit(np.array([pts[-1, 0] - pts[-4, 0], 0.0, pts[-1, 1] - pts[-4, 1]]))
        self.features.append({"kind": "river", "pts": self.river_pts, "water": water, "lo": self.river_pts.min(0) - 30, "hi": self.river_pts.max(0) + 30})
        self.features.append({"kind": "cliff", "at": up, "face": -flow, "base": water - 1.0, "height": 26.0, "half": 24.0})

    def side_falls(self):
        T, ev = self.T, self.ev
        n = T.n
        best = None

        for s in ev.starts:
            f = s / n

            if 0.72 <= f <= 0.84:
                best = s
                break

        if best is None:
            best = int(0.76 * n)

        m = (best + 30) % n
        sign = -1 if ev.curve[m] > 0 else 1
        sign = -sign
        c = T.pts[m] + T.nrm[m] * sign * 85.0
        face = unit(np.array([-T.nrm[m, 0] * sign, 0.0, -T.nrm[m, 1] * sign]))
        pool = c + np.array([face[0], face[2]]) * 12.0
        y = min(float(T.height(np.array([pool[0]]), np.array([pool[1]]))[0]), self.road_y(m)) + 0.5
        self.features.append({"kind": "pool", "at": pool, "radius": 13.0, "water": y - 2.6, "lo": pool - 40, "hi": pool + 40})
        self.features.append({"kind": "cliff", "at": c, "face": face, "base": y - 3.6, "height": 30.0, "half": 30.0})

        return m, sign, c, face, y

    def wet(self, x, z, pad=0.0):
        for f in self.features:
            if f["kind"] == "river":
                lo, hi = f["lo"], f["hi"]

                if lo[0] < x < hi[0] and lo[1] < z < hi[1] and self.river_dist(np.array([x]), np.array([z]), f["pts"])[0] < 15.0 + pad:
                    return True
            elif f["kind"] == "pool":
                if math.hypot(x - f["at"][0], z - f["at"][1]) < f["radius"] + 8.0 + pad:
                    return True
            else:
                face = np.array([f["face"][0], f["face"][2]])
                local = np.array([x - f["at"][0], z - f["at"][1]])
                ahead = local @ face
                lat = abs(local @ np.array([-face[1], face[0]]))

                if -4.0 < ahead < 30.0 + pad and lat < f["half"] + 4.0:
                    return True

        return False

    def river_dist(self, x, z, pts):
        best = np.full(x.shape, 1e9)

        for a in range(len(pts) - 1):
            p, q = pts[a], pts[a + 1]
            sx, sz = q[0] - p[0], q[1] - p[1]
            t = np.clip(((x - p[0]) * sx + (z - p[1]) * sz) / (sx * sx + sz * sz), 0, 1)
            best = np.minimum(best, np.hypot(x - p[0] - sx * t, z - p[1] - sz * t))

        return best

    def carve(self, x, z, d, y):
        out = y
        guard = smooth(self.lim + 0.8, self.lim + 3.5, d)

        for f in self.features:
            if f["kind"] == "cliff":
                if not f.get("lift"):
                    continue

                local = np.stack([x - f["at"][0], z - f["at"][1]], -1)
                face = np.array([f["face"][0], f["face"][2]])
                side = np.array([-face[1], face[0]])
                back = -(local @ face)
                lat = local @ side
                curve = back + 0.018 * lat * lat
                top = f["base"] + f["height"] - np.maximum(curve - 8.0, 0) * 0.18 - np.maximum(np.abs(lat) - f["half"], 0) * 2.5
                inside = (curve > -1.0) & (np.abs(lat) < f["half"] + 10) & (curve < 140)
                rise = smooth(-1.0, 7.0, curve)
                lifted = np.maximum(out, out * (1 - rise) + top * rise)
                out = np.where(inside, lifted * guard + out * (1 - guard), out)
                continue

            lo, hi = f["lo"], f["hi"]
            box = (x > lo[0]) & (x < hi[0]) & (z > lo[1]) & (z < hi[1])

            if not box.any():
                continue

            if f["kind"] == "river":
                dr = np.full(x.shape, 1e9)
                dr[box] = self.river_dist(x[box], z[box], f["pts"])
                bed = f["water"] - 1.3 + np.maximum(dr - 7.0, 0) * 0.32
            else:
                dr = np.hypot(x - f["at"][0], z - f["at"][1])
                bed = f["water"] - 1.4 + np.maximum(dr - f["radius"] + 2.5, 0) * 0.7

            out = np.where(bed < out, out * (1 - guard) + bed * guard, out)

        return out

    def relief(self, x, z, d, away):
        hills = np.clip(near.value_noise(x, z, 0.0055, 161) - 0.35, 0, 1) ** 1.3 * 130.0
        knolls = np.clip(near.value_noise(x, z, 0.018, 162) - 0.5, 0, 1) * 34.0
        karst = np.clip(near.value_noise(x, z, 0.011, 163) - 0.58, 0, 1) ** 0.6 * 120.0
        bank = np.clip(near.value_noise(x, z, 0.02, 164) - 0.45, 0, 1) * 26.0 * smooth(16.0, 40.0, d) * (1 - away)

        return (hills + knolls + karst) * away + bank


def over_road_fn(T):
    def over(x, z):
        return float(T.nearest(np.array([x]), np.array([z]))[0][0]) < float(T.lim[0, 0]) + 1.5

    return over


def setup(T, ev, theme):
    J = Jungle(T, ev, theme)
    theme["carve"] = J.carve
    theme["relief"] = J.relief

    return J


def water_sheet(scene, rows, tint, key):
    pos, tris = strip(rows)
    scene.add(GROUND, (0, 1, 2), pos, tris, np.zeros((len(pos), 2)) + pos[:, [0, 2]] * 0.05, tint, UP, WATER_LAYER, WATER_LAYER, weight=1.0, key=key, wet=1.0)


def build_water(J, scene, occ):
    T = J.T
    pts = J.river_pts
    seg = 24

    for a in range(0, len(pts) - 1, seg):
        part = pts[a : a + seg + 1]

        if len(part) < 2:
            continue

        tan = np.gradient(part, axis=0)
        tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        side = np.stack([-tan[:, 1], tan[:, 0]], 1)
        across = np.linspace(-10.5, 10.5, 4)
        xz = part[:, None, :] + side[:, None, :] * across[None, :, None]
        rows = np.concatenate([xz[..., :1], np.full(xz.shape[:2] + (1,), J.water), xz[..., 1:]], -1)
        mid = part[len(part) // 2]
        water_sheet(scene, rows, (0.12, 0.20, 0.17), cell_of(mid[0], mid[1]))

    for f in J.features:
        if f["kind"] == "pool":
            c, r = f["at"], f["radius"] + 1.5
            ang = np.linspace(0, 2 * np.pi, 17)
            rows = np.array([[[c[0], f["water"], c[1]]] * 17, [[c[0] + math.cos(a) * r, f["water"], c[1] + math.sin(a) * r] for a in ang]])
            water_sheet(scene, rows, (0.12, 0.21, 0.18), cell_of(c[0], c[1]))


def cliff(J, scene, occ, f, rng, falls):
    at, face = f["at"], f["face"]
    side = np.array([-face[2], 0.0, face[0]])
    key = cell_of(at[0], at[1])
    base_y = f["base"]
    h = f["height"]
    T = J.T
    lats = np.linspace(-f["half"] - 10, f["half"] + 10, 25)
    levels = list(np.linspace(0, 1, 9)) + [1.15, 1.35, 1.6, 1.9, 2.3]
    rows = []
    centre = np.array([at[0], base_y + h * 0.4, at[1]]) - face * 18.0

    for lv in levels:
        row = []

        for lat in lats:
            front = min(lv, 1.0)
            back = -0.018 * lat * lat + 1.0 - front * 3.5
            p = np.array([at[0], 0.0, at[1]]) + side * lat - face * back
            wob = (near.value_noise(np.array([p[0] + lv * 31]), np.array([p[2]]), 0.15, 171)[0] - 0.5) * 3.0
            p = p + face * wob * (1.0 if lv <= 1.0 else 0.4)
            edge = max(abs(lat) - f["half"], 0)
            top = base_y + h - edge * 2.5
            p[1] = base_y - 1.5 + (top - base_y + 1.5) * front

            if lv > 1.0:
                dist = (lv - 1.0) * 40.0
                p = p - face * dist
                g = float(T.height(np.array([p[0]]), np.array([p[2]]))[0])
                p[1] = top + (g - 1.0 - top) * smooth(0.0, 1.0, (lv - 1.0) / 1.3) ** 0.8

            row.append(p)

        rows.append(row)

    rows = np.array(rows)
    pos, tris = strip(rows)
    d_lat = np.gradient(rows, axis=1)
    d_lv = np.gradient(rows, axis=0)
    normal = np.cross(d_lv, d_lat).reshape(-1, 3)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    normal[((pos - centre) * normal).sum(1) < 0] *= -1
    uv = np.stack(np.broadcast_arrays(lats[None, :] * 0.08, (rows[..., 1] - base_y) * 0.08 + np.array(levels)[:, None] * 0.0), -1).reshape(-1, 2)
    uv = uv - np.floor(uv.min(0))
    lv = np.repeat(np.minimum(np.array(levels), 1.0)[:, None], len(lats), 1).reshape(-1)
    up = np.clip(normal[:, 1], 0, 1)
    tint = np.array([0.32, 0.31, 0.28])[None] * (0.85 + 0.3 * lv[:, None]) * (1 - up[:, None] * 0.5) + np.array([0.12, 0.17, 0.06])[None] * up[:, None]
    scene.add(GROUND, (0, 1, 2), pos, tris, uv, tint, normal, ROCK, ROCK, weight=0.0, key=key, own=True)

    for k in range(14):
        lat = rng.uniform(-f["half"], f["half"])
        lv = rng.uniform(0.1, 0.9)
        p = np.array([at[0], 0.0, at[1]]) + side * lat - face * (-0.018 * lat * lat + 1.0 - lv * 3.5) + face * 1.2
        p[1] = base_y + h * lv
        card(scene, p - UP * 3.5, math.atan2(side[2], side[0]), rng.uniform(3, 5), rng.uniform(5, 9), VINE, np.array([0.85, 1.0, 0.7]), (0, 1), key, ao=0.8)

    for k in range(10):
        lat = rng.uniform(-f["half"] - 6, f["half"] + 6)
        p = np.array([at[0], 0.0, at[1]]) + side * lat + face * rng.uniform(2, 6)
        p[1] = base_y + h * 0.95 - max(abs(lat) - f["half"], 0) * 2.5
        crown_cluster(scene, occ, p + face * -4 + UP * 1.5, rng.uniform(5, 8), rng, (0, 1, 2), key, np.array([0.8, 1.0, 0.68]))

    for k, (lat, width) in enumerate(falls):
        top_y = base_y + h - 0.6
        bot_y = f["water"] if "water" in f else base_y + 0.8
        rowsw = []

        for s in np.linspace(0, 1, 6):
            lip = 1.2 + 2.5 * s * (1 - s) * 1.6 - s * 1.0
            centre = np.array([at[0], 0.0, at[1]]) + side * lat + face * (0.018 * lat * lat - 1.0 + 3.5 * (1 - s) + 1.8 + 2.0 * s * (1 - s))
            centre[1] = top_y + (bot_y - top_y) * s
            w = width * (1 + 0.35 * s)
            rowsw.append([centre - side * w / 2, centre + side * w / 2])

        rowsw = np.array(rowsw)
        posw, trisw = strip(rowsw)
        uvw = sprite_uv(WATER, np.tile([0.0, 1.0], 6), np.repeat(np.linspace(0, 1, 6), 2))
        scene.add(CUTOUT, (0, 1, 2), posw, trisw, uvw, (0.95, 1.0, 1.0), face, WATER[0], ao=1.0, key=key, glow=False)
        foot = np.array([at[0], bot_y + 0.2, at[1]]) + side * lat + face * 4.0

        for m in range(3):
            ang = math.atan2(side[2], side[0]) + m * 1.0
            card(scene, foot - UP * 0.5, ang, width * 1.6, 3.0, WATER, np.array([1.0, 1.0, 1.0]), (0, 1, 2), key, ao=1.0)


def frame_at(T, i, sign, off, face_road=True):
    c = T.pts[i] + T.nrm[i] * sign * off
    toward = -T.nrm[i] * sign if face_road else -T.tan[i] * sign
    y = float(T.height(np.array([c[0]]), np.array([c[1]]))[0])

    return Frame(c[0], y, c[1], toward[0], toward[1]), c, y


def stilt_hut(scene, occ, f, rng, wide, deep, stilts):
    key = cell_of(f.o[0], f.o[2])
    wood = np.array([0.80, 0.64, 0.48]) * rng.uniform(0.85, 1.15)
    dark = wood * 0.6
    deck = stilts
    hu, hv = wide / 2, deep / 2

    for u in (-hu + 0.3, 0.0, hu - 0.3):
        for v in (-hv + 0.3, hv - 0.3, -hv - 1.4):
            beam(scene, f.at(u, -1.5, v), f.at(u, deck, v), 0.24, BARK, dark, (0, 1), 4)

    box(scene, f, -hu - 0.2, hu + 0.2, deck, deck + 0.25, -hv - 1.8, hv + 0.2, PLANKS, wood * 0.9, 1.2, (0, 1, 2), "udlrfb", key=key)
    box(scene, f, -hu, hu, deck + 0.25, deck + 2.5, -hv, hv, PLANKS, wood * 1.1, 2.0, (0, 1, 2), "lrfb", key=key)

    for u in np.linspace(-hu * 0.6, hu * 0.6, 2 if wide < 6 else 3):
        props.face(scene, [f.at(u - 0.45, deck + 1.0, -hv - 0.02), f.at(u + 0.45, deck + 1.0, -hv - 0.02), f.at(u + 0.45, deck + 1.9, -hv - 0.02), f.at(u - 0.45, deck + 1.9, -hv - 0.02)], -f.v, PAINT, (0.06, 0.06, 0.05), 1.0, (0, 1), key=key)

    props.face(scene, [f.at(-0.5, deck + 0.25, -hv - 0.02), f.at(0.5, deck + 0.25, -hv - 0.02), f.at(0.5, deck + 2.1, -hv - 0.02), f.at(-0.5, deck + 2.1, -hv - 0.02)], -f.v, PAINT, (0.05, 0.04, 0.03), 1.0, (0, 1), key=key)

    for u in np.linspace(-hu, hu, 5):
        beam(scene, f.at(u, deck + 0.25, -hv - 1.7), f.at(u, deck + 1.2, -hv - 1.7), 0.1, BARK, dark, (0,), 3)

    beam(scene, f.at(-hu, deck + 1.2, -hv - 1.7), f.at(hu, deck + 1.2, -hv - 1.7), 0.1, BARK, dark, (0,), 3)
    ridge = deck + 2.5 + wide * 0.32
    tin = rng.random() < 0.4
    roof_tint = (np.array([0.50, 0.30, 0.18]) if rng.random() < 0.5 else np.array([0.28, 0.40, 0.38])) if tin else np.array([0.78, 0.64, 0.44]) * rng.uniform(0.85, 1.1)
    layer = CORRUGATED if tin else THATCH
    ov = 0.7

    for s in (-1, 1):
        a = f.at(s * (hu + ov), deck + 2.3, -hv - 2.2)
        b = f.at(0, ridge, -hv - 2.2)
        c = f.at(0, ridge, hv + ov)
        dd = f.at(s * (hu + ov), deck + 2.3, hv + ov)
        corners = [a, b, c, dd] if s < 0 else [b, a, dd, c]
        n = unit(np.cross(np.array(corners[1]) - corners[0], np.array(corners[3]) - corners[0]))
        n = n if n[1] > 0 else -n
        props.face(scene, corners, n, layer, roof_tint, 1.5, (0, 1, 2), key=key)

    for v in (-hv, hv):
        tri = np.array([f.at(-hu, deck + 2.5, v), f.at(hu, deck + 2.5, v), f.at(0, ridge, v)])
        n = -f.v if v < 0 else f.v
        scene.add(SOLID, (0, 1, 2), tri, [[0, 1, 2]], [[0, 0], [wide / 4, 0], [wide / 8, 0.8]], wood * 1.0, n, PLANKS, key=key)

    for u in (-0.35, 0.35):
        beam(scene, f.at(u, -1.5, -hv - 2.9), f.at(u, deck, -hv - 1.8), 0.08, BARK, dark, (0,), 3)

    centre = f.at(0, 0, 0)
    occ.box(centre[0], centre[2], f.u[0], f.u[2], hu + 0.7, hv + 2.0, f.o[1] + ridge)


def ruins(J, scene, occ, rng, i, sign):
    T = J.T
    f, c, y = frame_at(T, i, sign, 34.0, False)
    key = cell_of(c[0], c[1])
    stone = np.array([0.52, 0.50, 0.44])
    size = 18.0

    for k in range(5):
        half = size / 2 - k * 1.9
        h0, h1 = k * 1.7 - 1.0, (k + 1) * 1.7
        stone_box(scene, occ, f, -half, half, h0, h1, -half, half, stone * rng.uniform(0.9, 1.1), (0, 1, 2), key, 0.8)

    for k in range(9):
        h = k * 0.95
        stone_box(scene, occ, f, -1.8, 1.8, h - 0.5, h + 0.45, -size / 2 - 1.6 + k * 0.95, -size / 2 + 0.2 + k * 0.95, stone * 0.95, (0, 1), key, 0.5)

    top = 5 * 1.7
    half = size / 2 - 4 * 1.9 - 0.4

    for u0, u1, v0, v1, hh in ((-half, -0.9, -half, -half + 0.6, 2.6), (0.9, half, -half, -half + 0.5, 1.8), (-half, half, half - 0.6, half, 2.9), (-half, -half + 0.6, -half, half, 2.4), (half - 0.6, half, -half, half * 0.2, 1.4)):
        stone_box(scene, occ, f, u0, u1, top, top + hh, v0, v1, stone * 1.05, (0, 1, 2), key, 0.9)

    stone_box(scene, occ, f, -1.6, 1.6, top + 2.4, top + 3.0, -half - 0.2, -half + 0.8, stone, (0, 1), key, 0.9)

    for k in range(10):
        a = rng.uniform(0, 2 * np.pi)
        p = f.at(math.cos(a) * rng.uniform(4, 9), top - k * 0.3, math.sin(a) * rng.uniform(4, 9))
        card(scene, p - UP * 3.0, rng.uniform(0, np.pi), 3.0, rng.uniform(4, 6), VINE, np.array([0.85, 1.0, 0.7]), (0, 1), key, ao=0.8)

    for k in range(16):
        ang = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(size * 0.55, size * 0.9)
        p = f.at(math.cos(ang) * r, 0, math.sin(ang) * r)
        yy = float(T.height(np.array([p[0]]), np.array([p[2]]))[0])
        banana(scene, p[0], yy, p[2], rng.uniform(1.8, 3.4), rng)

    row_i = (i - 40) % T.n

    for k in range(9):
        j = (row_i + k * 5) % T.n
        g, cc, yy = frame_at(T, j, sign, 15.5 + rng.uniform(-0.5, 1.5))
        kk = cell_of(cc[0], cc[1])

        if rng.random() < 0.25:
            ang = rng.uniform(0, np.pi)
            h = Frame(cc[0], yy, cc[1], math.cos(ang), math.sin(ang))
            stone_box(scene, occ, h, -2.2, 2.2, -0.3, 0.9, -0.5, 0.5, stone, (0, 1, 2), kk, 0.9)
            continue

        height = rng.uniform(2.0, 5.5)
        stone_box(scene, occ, g, -0.9, 0.9, -0.5, 0.4, -0.9, 0.9, stone * 0.9, (0, 1, 2), kk, 0.7)
        stone_box(scene, occ, g, -0.6, 0.6, 0.4, height, -0.6, 0.6, stone * rng.uniform(0.95, 1.1), (0, 1, 2), kk, 0.6)

        if height > 4.0:
            stone_box(scene, occ, g, -0.85, 0.85, height, height + 0.5, -0.85, 0.85, stone, (0, 1, 2), kk, 0.9)

    gate = (i + 30) % T.n
    g, cc, yy = frame_at(T, gate, sign, 22.0, False)
    kk = cell_of(cc[0], cc[1])

    for u in (-2.6, 2.6):
        stone_box(scene, occ, g, u - 0.8, u + 0.8, -0.5, 5.0, -0.8, 0.8, stone, (0, 1, 2), kk, 0.7)

    stone_box(scene, occ, g, -3.6, 3.6, 5.0, 6.1, -1.0, 1.0, stone * 1.05, (0, 1, 2), kk, 0.9)
    card(scene, g.at(-2.0, 1.5, -1.1), math.atan2(g.u[2], g.u[0]), 3.5, 4.4, VINE, np.array([0.85, 1.0, 0.7]), (0, 1), kk, ao=0.8)

    return [(c, size * 0.8), (cc, 6.0)]


def dress(J, scene, occ, rng, taken):
    T = J.T
    n = T.n
    tunnel = J.tunnel
    over = over_road_fn(T)
    out = []
    giants = palms = plants = 0

    def in_tunnel(i, pad=14):
        if not tunnel:
            return False

        a, b = tunnel

        return (i - a) % n <= (b - a) % n + pad or (a - i) % n <= pad

    def near_river(i, pad=24):
        return min((i - J.river_at) % n, (J.river_at - i) % n) < pad

    def blocked(p, r):
        if J.wet(float(p[0]), float(p[1]), r):
            return True

        return any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < (rr + r) ** 2 for q, rr in taken + out)

    def ground(x, z):
        return float(T.height(np.array([x]), np.array([z]))[0])

    i = 0
    side_flip = 1

    while i < n:
        f = i / n
        sec = sector(f)
        step = 6

        if in_tunnel(i):
            i += 4
            continue

        if sec == "canopy" and not near_river(i):
            side_flip = -side_flip

            for sign in (side_flip, -side_flip) if rng.random() < 0.45 else (side_flip,):
                off = float(T.lim[i, 0]) + rng.uniform(4.0, 10.0)
                c = T.pts[i] + T.nrm[i] * sign * off + T.tan[i] * rng.uniform(-3, 3)

                if blocked(c, 2.5):
                    continue

                y = ground(c[0], c[1])
                reach = rng.uniform(3.0, 9.0)
                target = T.pts[i] + T.nrm[i] * sign * (off - reach - rng.uniform(4, 8))
                ry = J.road_y(i)
                top_y = ry + rng.uniform(15.0, 21.0)
                giant(scene, occ, (c[0], y, c[1]), (target[0], top_y, target[1]), rng, ry, over)
                out.append((c, 3.0))

                if rng.random() < 0.45:
                    p = T.pts[i] + T.nrm[i] * sign * rng.uniform(-4.0, 9.0) + T.tan[i] * rng.uniform(-6, 6)
                    shaft(scene, np.array([p[0], top_y - 1.5, p[1]]), ry, J.theme["light"]["sun_dir"], rng.uniform(1.4, 2.6), cell_of(p[0], p[1]), rng.uniform(0.12, 0.22))
                giants += 1

            step = int(rng.integers(5, 9))

        elif sec in ("palms", "falls", "start", "river"):
            for sign in (-1, 1):
                if rng.random() < (0.55 if sec != "start" else 0.3):
                    off = float(T.lim[i, 0]) + rng.uniform(4.0, 14.0)
                    c = T.pts[i] + T.nrm[i] * sign * off + T.tan[i] * rng.uniform(-4, 4)

                    if blocked(c, 2.0) or (sec == "river" and near_river(i, 12)):
                        continue

                    lean = np.array([-T.nrm[i, 0] * sign, 0.0, -T.nrm[i, 1] * sign]) * 0.8 + np.array([T.tan[i, 0], 0, T.tan[i, 1]]) * rng.uniform(-0.6, 0.6)
                    palm(scene, occ, c[0], ground(c[0], c[1]), c[1], rng.uniform(7.0, 13.0), rng, unit(lean))
                    out.append((c, 1.5))
                    palms += 1

            if sec != "start" and rng.random() < 0.18:
                sign = rng.choice([-1, 1])
                off = float(T.lim[i, 0]) + rng.uniform(16.0, 26.0)
                c = T.pts[i] + T.nrm[i] * sign * off

                if not blocked(c, 3.0):
                    ry = J.road_y(i)
                    giant(scene, occ, (c[0], ground(c[0], c[1]), c[1]), (c[0] - T.nrm[i, 0] * sign * 4, ry + rng.uniform(17, 23), c[1] - T.nrm[i, 1] * sign * 4), rng, ry, over)
                    out.append((c, 3.0))
                    giants += 1

            step = int(rng.integers(5, 9))

        elif sec in ("village", "ruins"):
            step = 8

        for sign in (-1, 1):
            for k in range(5):
                if rng.random() < (0.3 if sec in ("start",) else 0.8):
                    off = float(T.lim[i, 0]) + rng.uniform(1.5, 9.0)
                    c = T.pts[i] + T.nrm[i] * sign * off + T.tan[i] * rng.uniform(-step, step) * 0.5

                    if blocked(c, 0.8) or (near_river(i, 14)):
                        continue

                    roll = rng.random()

                    if roll < 0.15:
                        banana(scene, c[0], ground(c[0], c[1]), c[1], rng.uniform(0.7, 1.1), rng, FLOWERS, np.array([1.05, 1.0, 0.95]))
                    else:
                        banana(scene, c[0], ground(c[0], c[1]), c[1], rng.uniform(1.4, 3.2) if roll < 0.75 else rng.uniform(3.0, 4.5), rng)

                    plants += 1

        i += step

    village = [k for k in range(n) if sector(k / n) == "village"]

    if village:
        for k, i in enumerate(range(village[0] + 6, village[-1] - 6, 14)):
            sign = 1 if k % 2 else -1
            off = float(T.lim[i, 0]) + rng.uniform(9.0, 15.0)
            f, c, y = frame_at(T, i, sign, off, False)

            if blocked(c, 6.0):
                continue

            wide = rng.uniform(4.5, 7.0)
            stilt_hut(scene, occ, f, rng, wide, rng.uniform(4.0, 5.5), rng.uniform(1.6, 3.0))
            out.append((c, 6.5))

            for m in range(2):
                p = c + T.tan[i] * rng.choice([-1, 1]) * rng.uniform(6, 9) + T.nrm[i] * sign * rng.uniform(2, 8)
                palm(scene, occ, p[0], ground(p[0], p[1]), p[1], rng.uniform(8, 14), rng)
                out.append((p, 1.5))

    ruin_i = int(0.555 * n)
    out += ruins(J, scene, occ, rng, ruin_i, -1 if J.ev.curve[ruin_i] > 0 else 1)

    for f in J.features:
        if f["kind"] == "cliff":
            if f is J.features[1]:
                cliff(J, scene, occ, f, rng, [(-4.0, 5.5), (6.0, 3.0)])
            else:
                cliff(J, scene, occ, dict(f, water=f["base"] + 1.0), rng, [(-6.0, 4.5), (3.0, 7.0), (12.0, 3.0)])

    build_water(J, scene, occ)
    bridge(J, scene, occ)
    far_palms(J, scene, occ, rng, taken + out)
    print("jungle giants", giants, "palms", palms, "plants", plants)

    return out


def bridge(J, scene, occ):
    T = J.T
    n = T.n
    i0 = J.river_at
    span = 14
    stone = np.array([0.36, 0.34, 0.30])

    for sign in (-1, 1):
        ids = np.arange(i0 - span, i0 + span + 1) % n
        off = float(T.lim[i0, 0]) + 1.6
        rows_top = []

        for k, i in enumerate(ids):
            p = T.pts[i] + T.nrm[i] * sign * off
            rows_top.append((p, J.road_y(i)))

        key = cell_of(*T.pts[i0])

        for k in range(len(ids) - 1):
            (p, y), (q, y2) = rows_top[k], rows_top[k + 1]
            u = (k - span) / span
            rise = max(y - J.water - 1.0, 0.6)
            arch = J.water + 0.2 + rise * math.sqrt(max(0.0, 1 - (u * 1.25) ** 2))
            arch2 = J.water + 0.2 + rise * math.sqrt(max(0.0, 1 - (((k + 1 - span) / span) * 1.25) ** 2))
            out_n = np.array([T.nrm[ids[k], 0] * sign, 0.0, T.nrm[ids[k], 1] * sign])
            a = np.array([p[0], arch, p[1]])
            b = np.array([q[0], arch2, q[1]])
            c = np.array([q[0], y2 + 1.0, q[1]])
            d = np.array([p[0], y + 1.0, p[1]])
            rock_quad(scene, [a, b, c, d], stone, (0, 1, 2), key, 0.3, STONE)
            inner = -out_n * 2.5
            a2 = np.array([p[0], J.water - 1.0, p[1]]) + inner
            b2 = np.array([q[0], J.water - 1.0, q[1]]) + inner
            rock_quad(scene, [a2, b2, b + inner, a + inner], stone * 0.35, (0, 1), key, 0.0, STONE)
            rock_quad(scene, [a, b, b + inner, a + inner], stone * 0.45, (0, 1), key, 0.0, STONE)
            top_a = np.array([p[0], y + 1.0, p[1]])
            top_b = np.array([q[0], y2 + 1.0, q[1]])
            rock_quad(scene, [top_b, top_a, top_a - out_n * 0.6, top_b - out_n * 0.6], stone * 1.1, (0, 1), key, 0.6, STONE)
            rock_quad(scene, [top_a - out_n * 0.6, top_b - out_n * 0.6, top_b - out_n * 0.6 - UP * 1.0, top_a - out_n * 0.6 - UP * 1.0], stone, (0, 1), key, 0.2, STONE)


def reach(d):
    if d < 70:
        return (0, 1, 2)

    if d < 200:
        return (1, 2)

    return (2,)


def far_palms(J, scene, occ, rng, taken):
    T = J.T
    count = 0
    grid = {}

    def free(x, z, r):
        ci, cj = int(x // 16), int(z // 16)

        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for ox, oz, orr in grid.get((ci + di, cj + dj), []):
                    if (x - ox) ** 2 + (z - oz) ** 2 < (r + orr) ** 2:
                        return False

        return True

    for q, rr in taken:
        grid.setdefault((int(q[0] // 16), int(q[1] // 16)), []).append((q[0], q[1], rr))

    xs = rng.uniform(-1150, 1150, 260000)
    zs = rng.uniform(-950, 950, 260000)
    d_all = T.nearest(xs, zs)[0]
    mask = near.value_noise(xs, zs, 0.012, 181)
    pick = (d_all > 16) & (d_all < 950) & (rng.random(len(xs)) < np.clip((mask - 0.22) * 2.4, 0.08, 1.0) * np.where(d_all < 120, 1.0, 0.55))
    xs, zs, d_all = xs[pick], zs[pick], d_all[pick]
    ys, _ = T.sample(xs, zs)
    nrm = T.ground_normal(xs, zs)

    for x, z, y, d, n in zip(xs, zs, ys, d_all, nrm):
        if n[1] < 0.55:
            continue

        roll = rng.random()
        tree = roll < 0.6 or d > 110
        bush = d < 60 and roll > 0.8
        r = 4.0 if tree else (1.6 if bush else 2.5)

        if not free(x, z, r) or J.wet(float(x), float(z), r):
            continue

        grid.setdefault((int(x // 16), int(z // 16)), []).append((x, z, r))

        allow = reach(d) if d < 110 else (0, 1, 2)

        if bush:
            banana(scene, float(x), float(y), float(z), rng.uniform(2.2, 4.5), rng, allow=allow)
        elif tree:
            impostor(scene, occ, float(x), float(y), float(z), rng.uniform(9.0, 20.0) * (1.0 if d < 200 else 1.3), rng, allow=allow, far=d >= 110)
        else:
            palm(scene, occ, float(x), float(y), float(z), rng.uniform(9.0, 17.0), rng, full=d < 90, allow=allow)

        count += 1

        if count >= 20000:
            break

    print("far trees", count)


KEEP = {"lights", "kiosk", "lantern", "sign", "lookout", "walltent", "table", "barrel", "firewood"}


def keep_items(items):
    return [it for it in items if it[0] in KEEP]
