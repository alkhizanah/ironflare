import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scan"))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import numpy as np

import props
from grade import summer
import scene as scene_module
from route import normals
from scene import CELL, DECAL, GROUND, ROAD, SOLID, Grid, Occluders, Scene

PAVED, GRASS, DIRT, GRAVEL = range(4)
FAR_CELL = 290.0
ROCK_TILE = 0.2
ROCK_TINT = (0.62, 0.57, 0.49)
LAYER = np.array([0, 2, 3, 4])
ASPHALT, ASPHALT_NORMAL, PAINT_LAYER = 0, 1, 5
CANON = np.array([[0.47, 0.47, 0.475], [0.43, 0.41, 0.22], [0.42, 0.34, 0.24], [0.56, 0.53, 0.47]])
REGION = {
    "skid": (0.0, 0.0, 1.0, 0.25),
    "line": (0.0, 0.25, 1.0, 0.5),
    "patch": (0.0, 0.5, 0.5, 0.75),
    "crack": (0.5, 0.5, 1.0, 0.75),
    "drain": (0.004, 0.754, 0.246, 0.996),
    "stain": (0.25, 0.75, 0.5, 1.0),
    "check": (0.5, 0.75, 0.75, 1.0),
}


def set_cell(size, far):
    global CELL, FAR_CELL
    CELL = size
    FAR_CELL = far
    scene_module.CELL = size
    props.CELL = size


def blur(a, radius):
    if radius < 1:
        return a

    for axis in (0, 1):
        pad = [(radius + 1, radius) if k == axis else (0, 0) for k in range(a.ndim)]
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        upper = np.take(c, range(2 * radius + 1, c.shape[axis]), axis)
        lower = np.take(c, range(0, c.shape[axis] - 2 * radius - 1), axis)
        a = ((upper - lower) / (2 * radius + 1)).astype(np.float32)

    return a


def value_noise(x, z, scale, seed):
    def lattice(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF

        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

    gx = np.asarray(x, np.float64) * scale
    gz = np.asarray(z, np.float64) * scale
    i = np.floor(gx).astype(np.int64)
    j = np.floor(gz).astype(np.int64)
    fx = gx - i
    fz = gz - j
    fx = fx * fx * (3 - 2 * fx)
    fz = fz * fz * (3 - 2 * fz)
    top = lattice(i, j) * (1 - fx) + lattice(i + 1, j) * fx
    bottom = lattice(i, j + 1) * (1 - fx) + lattice(i + 1, j + 1) * fx

    return top * (1 - fz) + bottom * fz


def smooth_loop(v, sigma):
    r = int(sigma * 3)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()

    return np.convolve(np.concatenate([v[-r:], v, v[:r]]), k, "valid")


def in_poly(x, z, poly):
    inside = np.zeros(np.shape(x), bool)
    n = len(poly)

    for i in range(n):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % n]
        cross = ((az > z) != (bz > z)) & (x < (bx - ax) * (z - az) / (bz - az + 1e-9) + ax)
        inside ^= cross

    return inside


def line_distance(x, z, line):
    best = np.full(np.shape(x), 1e9)

    for a, b in zip(line[:-1], line[1:]):
        a = np.asarray(a, float)
        d = np.asarray(b, float) - a
        t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
        best = np.minimum(best, np.hypot(x - a[0] - d[0] * t, z - a[1] - d[1] * t))

    return best


class Track:
    def __init__(self, work, config):
        self.work = work
        self.cfg = config
        route = json.loads((work / "route.json").read_text())
        self.pts = np.array(route["points"], float)[:, :2]
        self.n = len(self.pts)
        self.halfs = np.stack([smooth_loop(np.array(route["halfs"], float)[:, k], 9) for k in (0, 1)], 1)
        _, self.nrm = normals(self.pts)
        f = np.load(work / "field.npz")
        self.f = f
        self.field = f["field"]
        self.signed = f["signed"]
        self.seg = f["seg"]
        self.lim = f["lim"]
        axis = f["axis"]
        self.half = float(-axis[0])
        self.step = float(axis[1] - axis[0])
        meta = json.loads((work / "dsm.json").read_text())
        dtm = np.load(work / "dtm.npy")
        dsm = np.load(work / "dsm.npy")
        self.dtm = Grid(dtm, meta["x0"], meta["z0"], meta["cell"])
        self.rise = Grid(np.nan_to_num(dsm - dtm), meta["x0"], meta["z0"], meta["cell"])
        self.dsm = dsm
        self.meta = meta
        self.signed_grid = Grid(self.signed, -self.half, -self.half, self.step)
        self.band_grid = Grid(f["band"], -self.half, -self.half, self.step)
        a, b = config["range"]
        self.lo, self.hi = a, min(b, self.n)

    def height(self, x, z):
        d = self.field
        top = d.shape[0] - 1
        gx = np.clip((np.asarray(x) + self.half) / self.step, 0, top - 0.001)
        gz = np.clip((np.asarray(z) + self.half) / self.step, 0, top - 0.001)
        i = gx.astype(np.int64)
        j = gz.astype(np.int64)
        fx = gx - i
        fz = gz - j
        h00 = d[j, i]
        h11 = d[j + 1, i + 1]
        upper = h00 + (h11 - d[j + 1, i]) * fx + (d[j + 1, i] - h00) * fz
        lower = h00 + (d[j, i + 1] - h00) * fx + (h11 - d[j, i + 1]) * fz

        return np.where(fz > fx, upper, lower)

    def ground_normal(self, x, z):
        e = 0.6
        dx = self.height(x + e, z) - self.height(x - e, z)
        dz = self.height(x, z + e) - self.height(x, z - e)
        n = np.stack([-dx, np.full(np.shape(x), 2 * e), -dz], -1)

        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def segment(self, x, z):
        i = np.clip(np.round((np.asarray(x) + self.half) / self.step).astype(np.int64), 0, self.seg.shape[1] - 1)
        j = np.clip(np.round((np.asarray(z) + self.half) / self.step).astype(np.int64), 0, self.seg.shape[0] - 1)

        return self.seg[j, i]

    def ranged(self, index, grow=0):
        if self.hi - self.lo + 2 * grow >= self.n:
            return np.ones(np.shape(index), bool)

        return ((np.asarray(index) - self.lo + grow) % self.n) <= (self.hi - self.lo + 2 * grow)

    def fold(self, index, offsets):
        index = np.asarray(index) % self.n
        second = self.pts[(index + 4) % self.n] + self.pts[(index - 4) % self.n] - 2 * self.pts[index]
        bend = (second * self.nrm[index]).sum(-1) / 16.0
        room = np.maximum(0.86 / np.maximum(np.abs(bend), 1e-4), 2.5)
        shape = np.shape(offsets)
        sign = np.sign(bend).reshape(np.shape(bend) + (1,) * (len(shape) - np.ndim(bend)))
        limit = room.reshape(sign.shape)

        return np.where((offsets * sign > 0) & (np.abs(offsets) > limit), sign * limit, offsets)

    def rail_height(self, x, z):
        if not self.cfg.get("rail_on_road"):
            return self.height(x, z)

        x = np.asarray(x, float)
        z = np.asarray(z, float)
        seed = self.segment(x, z)
        near = (seed[..., None] + np.arange(-6, 7)) % self.n
        d = (self.pts[near, 0] - x[..., None]) ** 2 + (self.pts[near, 1] - z[..., None]) ** 2
        order = np.argsort(d, axis=-1)[..., :2]
        chosen = np.take_along_axis(near, order, -1)
        weight = 1.0 / np.maximum(np.sqrt(np.take_along_axis(d, order, -1)), 0.05)
        level = self.height(self.pts[chosen, 0], self.pts[chosen, 1])

        return (level * weight).sum(-1) / weight.sum(-1)

    def level(self, ids):
        if not self.cfg.get("rail_on_road"):
            return self.height

        ids = np.asarray(ids) % self.n
        ids = np.unique((ids[:, None] + np.arange(-4, 5)).reshape(-1) % self.n)
        points = self.pts[ids]
        heights = self.height(points[:, 0], points[:, 1])

        def ground(x, z):
            x = np.asarray(x, float)
            z = np.asarray(z, float)
            d = (points[:, 0] - x[..., None]) ** 2 + (points[:, 1] - z[..., None]) ** 2
            order = np.argsort(d, axis=-1)[..., :2]
            weight = 1.0 / np.maximum(np.sqrt(np.take_along_axis(d, order, -1)), 0.05)

            return (heights[order] * weight).sum(-1) / weight.sum(-1)

        return ground

    def side(self, index, name):
        if name == "north":
            return -1 if self.nrm[index, 1] > 0 else 1

        if name == "south":
            return 1 if self.nrm[index, 1] > 0 else -1

        if name in ("outer", "inner"):
            away = 1 if (self.pts[index] - self.pts.mean(0)) @ self.nrm[index] > 0 else -1

            return away if name == "outer" else -away

        return int(name)

    def masks(self):
        count = self.field.shape[0]
        axis = -self.half + np.arange(count) * self.step
        gx, gz = np.meshgrid(axis, axis)
        reach = self.cfg.get("corridor", 22.0)
        core = (self.signed < reach) & self.ranged(self.seg)
        ring = (self.signed < reach + 1.5) & self.ranged(self.seg, 3)
        flat = (self.signed < self.cfg.get("tree_band", 42.0)) & self.ranged(self.seg, 10)

        for poly in self.cfg.get("paved_extra", []):
            core |= in_poly(gx, gz, poly)

        for poly in self.cfg.get("keep_scan", []):
            inside = in_poly(gx, gz, poly)
            flat &= ~inside

        return core, ring, flat


class Ortho:
    def __init__(self, work):
        meta = json.loads((work / "ortho" / "tiles.json").read_text())
        self.x0 = meta["x0"]
        self.z0 = meta["z0"]
        self.px = meta["px"]
        self.full = np.load(work / "ortho.npy", mmap_mode="r")
        cache = work / "ortho_half.npz"

        if not cache.exists():
            k = int(round(0.5 / self.px))
            h = self.full.shape[0] // k
            w = self.full.shape[1] // k
            mean = np.zeros((h, w, 4), np.float32)
            rough = np.zeros((h, w), np.float32)

            for j in range(h):
                block = np.asarray(self.full[j * k : (j + 1) * k, : w * k], np.float32).reshape(k, w, k, 4)
                mean[j] = block.mean((0, 2))
                small = block[::2, :, ::2, :3] @ np.array([0.3, 0.59, 0.11], np.float32)
                rough[j] = small.std((0, 2))

            np.savez(cache, mean=mean, rough=rough)

        self.cell = int(round(0.5 / self.px)) * self.px
        data = np.load(cache)
        self.mean = data["mean"]
        self.rough = data["rough"]

    def pixels(self, x, z):
        i = np.clip(((x - self.x0) / self.px).astype(np.int64), 0, self.full.shape[1] - 1)
        j = np.clip(((z - self.z0) / self.px).astype(np.int64), 0, self.full.shape[0] - 1)

        return np.asarray(self.full[j, i], np.float32)

    def classes(self):
        rgb = self.mean[..., :3]
        alpha = self.mean[..., 3]
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        top = rgb.max(-1)
        sat = (top - rgb.min(-1)) / np.maximum(top, 1)
        lum = rgb @ np.array([0.3, 0.59, 0.11], np.float32)
        rough = blur(self.rough, 1)
        sat_s = blur(sat.astype(np.float32), 1)
        paint = (lum > 200) | (b - r > 30)
        paved = (sat_s < 0.095) & (rough < 17) & (lum > 55)
        grass = (~paved) & ((g - (r + b) / 2 > 3) | ((sat_s > 0.13) & (rough > 12) & (lum > 75)))
        gravel = (~paved) & (~grass) & ((sat_s < 0.12) | (lum > 165))
        dirt = ~(paved | grass | gravel)
        w = np.stack([paved, grass, dirt, gravel], -1).astype(np.float32)
        w[paint] = [1, 0, 0, 0]
        w[alpha < 200] = [0, 0, 1, 0]
        w = blur(w, 1)
        good = ((alpha > 200) & ~paint).astype(np.float32)
        colour = blur(rgb * good[..., None], 3) / np.maximum(blur(good, 3), 1e-3)[..., None] / 255
        trusted = blur(good, 3)

        return (
            Grid(w, self.x0 + self.cell / 2, self.z0 + self.cell / 2, self.cell),
            Grid(colour.astype(np.float32), self.x0 + self.cell / 2, self.z0 + self.cell / 2, self.cell),
            Grid(trusted, self.x0 + self.cell / 2, self.z0 + self.cell / 2, self.cell),
        )


def barrier_height(track):
    out = np.zeros((track.n, 2))

    for side, sign in ((0, -1), (1, 1)):
        offsets = sign * (track.lim[:, side, None] + np.arange(0.1, 1.6, 0.25))
        x = track.pts[:, 0, None] + track.nrm[:, 0, None] * offsets
        z = track.pts[:, 1, None] + track.nrm[:, 1, None] * offsets
        v = track.rise.sample(x, z).max(1)
        out[:, side] = np.convolve(np.concatenate([v[-4:], v, v[:4]]), np.ones(9) / 9, "valid")

    return out


def retaining_runs(track):
    out = np.zeros((track.n, 2), bool)

    if not track.cfg.get("retaining"):
        return out

    road_height = track.height(track.pts[:, 0], track.pts[:, 1])

    for side, sign in ((0, -1), (1, 1)):
        offset = sign * (track.lim[:, side] + 4.0)
        x = track.pts[:, 0] + track.nrm[:, 0] * offset
        z = track.pts[:, 1] + track.nrm[:, 1] * offset
        drop = road_height - track.height(x, z)
        other = np.abs(track.segment(x, z) - np.arange(track.n))
        flag = (smooth_loop(drop, 4) > 2.6) & (np.minimum(other, track.n - other) < 25)
        out[:, side] = np.convolve(np.concatenate([flag[-5:], flag, flag[:5]]), np.ones(11), "valid") >= 8

    return out


def ground(track, scene, ortho):
    weights, colour, trusted = ortho.classes()
    retain = retaining_runs(track)
    road_height = track.height(track.pts[:, 0], track.pts[:, 1])
    core, _, _ = track.masks()
    half, count = int(track.half), track.field.shape[0] - 1
    centre = (core[:-1, :-1] | core[1:, 1:] | core[1:, :-1] | core[:-1, 1:])
    signed = track.signed

    for lod, r in enumerate((1, 2, 4)):
        size = count // r
        include = centre[: size * r, : size * r].reshape(size, r, size, r).any((1, 3))
        corner = signed[::r, ::r][: size + 1, : size + 1]
        cut = -(0.45 + 0.55 * (r - 1))
        covered = (corner[:-1, :-1] < cut) & (corner[1:, 1:] < cut) & (corner[:-1, 1:] < cut) & (corner[1:, :-1] < cut) & road_cells(track, r, size)
        draw = include & ~covered
        vj, vi = np.mgrid[0 : size + 1, 0 : size + 1]
        x = vi * r - half
        z = vj * r - half
        x = x.astype(float)
        z = z.astype(float)
        edge = track.signed_grid.sample(x, z)
        y = track.height(x, z)
        under = (edge < 0.4) & road_vertex(track, x, z)
        y = y - np.where(under, 0.06 + 0.07 * (r - 1), 0.0)
        near_i = track.segment(x, z)
        lateral = (x - track.pts[near_i, 0]) * track.nrm[near_i, 0] + (z - track.pts[near_i, 1]) * track.nrm[near_i, 1]
        which = (lateral > 0).astype(np.int64)
        shelf = retain[near_i, which] & (edge > 0.4) & (np.abs(lateral) < track.lim[near_i, which] + 1.9)
        y = np.where(shelf, np.maximum(y, road_height[near_i] - 0.14), y)
        steep = track.ground_normal(x, z)
        cliff = np.zeros(x.shape, bool)

        if track.cfg.get("cliffs"):
            cliff = (steep[..., 1] < track.cfg.get("cliff_steepness", 0.8)) & (edge > 0.9) & ~shelf
        w = weights.sample(x, z)
        base = summer(np.clip(colour.sample(x, z), 0, 1), track.cfg.get("season", 0.0))
        trust = np.clip(trusted.sample(x, z) * 1.6, 0, 1)
        trap = np.zeros(x.shape, bool)

        for poly in track.cfg.get("traps", []):
            trap |= in_poly(x, z, poly)

        w[trap] = [0, 0, 0, 1]
        reclaim = np.clip((edge - track.cfg.get("gravel_keep", 1e9)) / 6.0, 0, 1) * (1 - w[..., PAVED])
        moved = w[..., GRAVEL] * reclaim * (0.55 + 0.4 * value_noise(x, z, 0.07, 61))
        w[..., GRAVEL] -= moved
        w[..., GRASS] += moved * (0.35 + 0.5 * value_noise(x, z, 0.13, 62))
        w[..., DIRT] += moved - moved * (0.35 + 0.5 * value_noise(x, z, 0.13, 62))
        sod = np.clip((edge - track.cfg.get("dirt_keep", 1e9)) / 5.0, 0, 1) * (1 - w[..., PAVED]) * ~trap
        turned = w[..., DIRT] * sod * np.clip(0.45 + 0.6 * value_noise(x, z, 0.06, 63), 0, 0.92)
        w[..., DIRT] -= turned
        w[..., GRASS] += turned
        verge = (edge > 0.2) & (edge < 1.3) & ~trap
        verge_mix = np.clip(1 - (edge - 0.2) / 1.1, 0, 1) * 0.55
        w[verge] = w[verge] * (1 - verge_mix[verge, None]) + np.array([0, 0, 0.3, 0.7]) * verge_mix[verge, None]
        w = w / np.maximum(w.sum(-1, keepdims=True), 1e-6)
        canon = w @ np.array(track.cfg.get("canon", CANON))
        amount = (0.58 * trust * (1 - track.cfg.get("paved_ortho", 0.35) * w[..., PAVED]))[..., None]
        tint = canon * (1 - amount) + base * amount
        tint[trap] = np.array([0.63, 0.50, 0.42])
        tint *= (0.9 + 0.2 * value_noise(x, z, 0.11, 3))[..., None]
        dry = np.clip((value_noise(x, z, 0.035, 71) - 0.45) * 2.6, 0, 1) * w[..., GRASS] * track.cfg.get("dry_patches", 0.0)
        lush = np.clip((0.4 - value_noise(x, z, 0.05, 72)) * 3.0, 0, 1) * w[..., GRASS] * track.cfg.get("dry_patches", 0.0)
        tint = tint * (1 + (np.array([1.2, 1.02, 0.7]) - 1) * dry[..., None]) * (1 + (np.array([0.82, 0.92, 0.8]) - 1) * lush[..., None])
        tint *= (0.94 + 0.12 * value_noise(x, z, 0.43, 4))[..., None]
        rake = np.sin((x * 0.49 + z * 0.87) * 5.2 + value_noise(x, z, 0.2, 8) * 5)
        tint[trap] *= (1 + 0.07 * rake[trap])[:, None]
        normal = steep
        push = np.where(cliff, (value_noise(x, z, 0.42, 51) - 0.35) * 0.9 + (value_noise(x, z, 1.3, 52) - 0.5) * 0.5, 0.0)
        flat_normal = normal[..., [0, 2]] / np.maximum(np.linalg.norm(normal[..., [0, 2]], axis=-1, keepdims=True), 1e-6)
        pos = np.stack([x + flat_normal[..., 0] * push, y + np.where(cliff, (value_noise(x, z, 0.7, 53) - 0.5) * 0.45, 0.0), z + flat_normal[..., 1] * push], -1)
        cj, ci = np.nonzero(draw)

        if len(cj) == 0:
            continue

        keys = np.stack([np.floor((ci * r - half + r / 2) / CELL), np.floor((cj * r - half + r / 2) / CELL)], 1).astype(np.int64)
        unique, which = np.unique(keys, axis=0, return_inverse=True)
        which = which.reshape(-1)
        flat_pos = pos.reshape(-1, 3)
        flat_w = w.reshape(-1, 4)
        flat_tint = tint.reshape(-1, 3)
        flat_nrm = normal.reshape(-1, 3)
        row = size + 1
        full_include = np.pad(include, 1)
        full_draw = np.pad(draw, 1)

        for k, key in enumerate(unique):
            sel = which == k
            j = cj[sel]
            i = ci[sel]
            a = j * row + i
            tris = np.concatenate([np.stack([a, a + row + 1, a + row], 1), np.stack([a, a + 1, a + row + 1], 1)])
            rocky = cliff.reshape(-1)[tris].sum(1) >= 2

            if track.cfg.get("cliffs"):
                corner = flat_pos[tris]
                face = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
                steepness = np.abs(face[:, 1]) / np.maximum(np.linalg.norm(face, axis=1), 1e-9)
                rocky = (steepness < track.cfg.get("cliff_steepness", 0.8)) & ((edge.reshape(-1)[tris] > 0.6).sum(1) >= 2)

            if rocky.any():
                add_rock(scene, lod, (int(key[0]), int(key[1])), tris[rocky], flat_pos, flat_tint, flat_nrm)

            if (~rocky).any():
                add_ground(scene, lod, (int(key[0]), int(key[1])), tris[~rocky], flat_pos, flat_w, flat_tint, flat_nrm)
            edges = []

            for dj, di, p0, p1 in ((-1, 0, 0, 1), (1, 0, row + 1, row), (0, -1, row, 0), (0, 1, 1, row + 1)):
                nj = j + dj
                ni = i + di
                outer = ~full_include[nj + 1, ni + 1]
                other = full_draw[nj + 1, ni + 1] & ((np.floor((ni * r - half + r / 2) / CELL) != key[0]) | (np.floor((nj * r - half + r / 2) / CELL) != key[1]))

                for chosen, depth in ((outer, 1.6), (other, 0.3 + 0.1 * r)):
                    if chosen.any():
                        edges.append((a[chosen] + p0, a[chosen] + p1, depth))

            for e0, e1, depth in edges:
                m = len(e0)
                top = np.concatenate([e0, e1])
                low = flat_pos[top] - [0, depth, 0]
                verts = np.concatenate([flat_pos[top], low])
                t = np.arange(m)
                tris = np.concatenate([np.stack([t, t + m, t + 3 * m], 1), np.stack([t, t + 3 * m, t + 2 * m], 1)])
                source = np.concatenate([top, top])
                main = flat_w[source].argmax(1)
                scene.add(GROUND, (lod,), verts, tris, np.zeros((len(verts), 2)), flat_tint[source], flat_nrm[source], LAYER[main], weight=0.0, key=(int(key[0]), int(key[1])))

    return weights, colour


def road_vertex(track, x, z):
    return track.ranged(track.segment(x, z), -1)


def road_cells(track, r, size):
    half = int(track.half)
    cj, ci = np.mgrid[0:size, 0:size]

    return track.ranged(track.segment(ci * r - half + r / 2.0, cj * r - half + r / 2.0), -3)


def add_rock(scene, lod, key, tris, pos, tint, nrm):
    corner = pos[tris]
    face = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-9)
    face[face[:, 1] < 0] *= -1
    along_x = np.abs(face[:, 2]) >= np.abs(face[:, 0])
    base = np.floor(corner.reshape(-1, 3).min(0) * ROCK_TILE)
    u = np.where(along_x[:, None], corner[..., 0] * ROCK_TILE - base[0], corner[..., 2] * ROCK_TILE - base[2])
    uv = np.stack([u, (corner[..., 1].max() - corner[..., 1]) * ROCK_TILE], -1).reshape(-1, 2)
    normal = (np.repeat(face, 3, 0) + nrm[tris].reshape(-1, 3)) / 2
    flat = corner.reshape(-1, 3)
    strata = value_noise(flat[:, 1] * 2.3 + flat[:, 0] * 0.1, flat[:, 2] * 0.1, 0.8, 55)
    moss = value_noise(flat[:, 0], flat[:, 2] + flat[:, 1], 0.19, 56)
    colour = np.array(ROCK_TINT) * (0.8 + 0.4 * strata)[:, None]
    green = np.clip((moss - 0.6) * 2.5, 0, 0.5)[:, None]
    colour = colour * (1 - green) + tint[tris].reshape(-1, 3) * green
    scene.add(GROUND, (lod,), flat, np.arange(len(flat)).reshape(-1, 3), uv, colour, normal, props.GROUND_ROCK, weight=0.0, key=key, own=True)


def add_ground(scene, lod, key, tris, pos, w, tint, nrm):
    total = w[tris].sum(1)
    order = np.argsort(-total, axis=1)[:, :2]
    a = order[:, 0]
    b = order[:, 1]
    lone = total[np.arange(len(tris)), b] < 0.04
    b = np.where(lone, a, b)
    swap = a > b
    a, b = np.where(swap, b, a), np.where(swap, a, b)
    pair = a * 4 + b
    code = tris * 16 + pair[:, None]
    unique, inverse = np.unique(code.reshape(-1), return_inverse=True)
    vid = unique // 16
    va = (unique % 16) // 4
    vb = unique % 4
    wa = w[vid, va]
    wb = w[vid, vb]
    mix = np.where(va == vb, 0.0, wb / np.maximum(wa + wb, 1e-6))
    scene.add(GROUND, (lod,), pos[vid], inverse.reshape(-1, 3), np.zeros((len(vid), 2)), tint[vid], nrm[vid], LAYER[va], LAYER[vb], mix, key=key)


def racing_line(track):
    second = np.roll(track.pts, -3, 0) + np.roll(track.pts, 3, 0) - 2 * track.pts
    bend = (second * track.nrm).sum(1) / 9.0
    line = smooth_loop(bend, 7) * 190 - smooth_loop(bend, 30) * 150

    return np.clip(line, -(track.halfs[:, 0] - 1.9), track.halfs[:, 1] - 1.9), np.abs(smooth_loop(bend, 5))


def road(track, scene):
    line, bend = racing_line(track)
    braking = np.clip(smooth_loop(np.maximum.reduce([np.roll(bend, -k) for k in range(10, 55, 5)]) - bend, 6) * 40, 0, 1)

    for lod, (step, across) in enumerate(((1, 12), (2, 6), (5, 3))):
        ids = list(range(track.lo, track.hi, step)) + [track.hi]
        rows = []

        for raw in ids:
            i = raw % track.n
            hl, hr = track.halfs[i]
            inner = np.linspace(-hl + 0.47, hr - 0.47, across + 1)
            strips = [
                (np.array([-hl - 0.3, -hl + 0.0, -hl + 0.30]), "edge"),
                (np.array([-hl + 0.30, -hl + 0.47]), "paint"),
                (inner, "main"),
                (np.array([hr - 0.47, hr - 0.30]), "paint"),
                (np.array([hr - 0.30, hr + 0.0, hr + 0.3]), "edge"),
            ]
            rows.append((i, raw, strips))

        groups = []

        for k in range(len(rows) - 1):
            i = rows[k][0]
            key = (int(np.floor(track.pts[i, 0] / CELL)), int(np.floor(track.pts[i, 1] / CELL)))

            if groups and groups[-1][0] == key:
                groups[-1][2] = k + 1
            else:
                groups.append([key, k, k + 1])

        for key, first, last in groups:
            for s in range(5):
                kind = rows[first][2][s][1]
                offs = np.array([rows[k][2][s][0] for k in range(first, last + 1)])
                idx = np.array([rows[k][0] for k in range(first, last + 1)])
                offs = track.fold(idx, offs)
                raw = np.array([rows[k][1] for k in range(first, last + 1)])
                x = track.pts[idx, 0, None] + track.nrm[idx, 0, None] * offs
                z = track.pts[idx, 1, None] + track.nrm[idx, 1, None] * offs
                y = track.height(x, z) + 0.014
                hl = track.halfs[idx, 0, None]
                hr = track.halfs[idx, 1, None]
                outer = np.minimum(offs + hl, hr - offs)
                y = np.where(outer < -0.2, y - 0.06, y)
                grain = value_noise(x, z, 0.9, 11)
                broad = value_noise(x, z, 0.09, 12)
                mid = value_noise(x, z, 0.31, 13)

                if kind == "paint":
                    wear = np.clip(0.78 + 0.35 * mid + 0.25 * grain - 0.2, 0.62, 1.05)
                    tint = np.array([0.80, 0.79, 0.76])[None, None] * wear[..., None]
                    layer = PAINT_LAYER
                else:
                    section = value_noise(raw[:, None] * 1.0, np.zeros_like(offs), 1 / 34.0, 14)
                    shade = track.cfg.get("asphalt", 0.375) + 0.075 * (broad - 0.5) + 0.05 * (mid - 0.5) + 0.07 * (section - 0.5)
                    off = offs - line[idx, None]
                    rubber = (0.17 * np.exp(-((off / 1.7) ** 2)) + 0.13 * np.exp(-(((np.abs(off) - 0.82) / 0.42) ** 2))) * track.cfg.get("rubber", 1.0)
                    rubber *= 0.75 + 0.5 * braking[idx, None] + 0.35 * (value_noise(raw[:, None] * 1.0, offs, 0.35, 15) - 0.5)
                    shade = shade * (1 - rubber)
                    tint = np.stack([shade, shade * 1.004, shade * 1.025], -1)
                    dust = np.clip(1 - outer / 1.5, 0, 1) * (0.35 + 0.65 * value_noise(x, z, 0.55, 16))
                    tint = tint * (1 - dust[..., None] * 0.75) + np.array([0.47, 0.43, 0.36]) * (dust[..., None] * 0.75)
                    layer = ASPHALT

                pos = np.stack([x, y, z], -1)
                verts, tris = props.strip(pos)
                normal = track.ground_normal(x, z).reshape(-1, 3)
                scene.add(ROAD if lod == 0 else GROUND, (lod,), verts, tris, np.zeros((len(verts), 2)), tint.reshape(-1, 3), normal, layer, weight=1.0 if lod == 0 else 0.0, key=key)

    return line, braking


def decal(track, scene, centre, direction, length, width, region, tint, alpha=1.0, lift=0.03, lods=(0, 1), parts=None):
    u0, v0, u1, v1 = REGION[region]
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    side = np.array([-d[1], d[0]])
    n = parts or max(int(length / 1.2), 1)
    t = np.linspace(-0.5, 0.5, n + 1) * length
    across = np.linspace(-0.5, 0.5, max(int(width / 1.2), 1) + 1) * width
    x = centre[0] + d[0] * t[:, None] + side[0] * across[None, :]
    z = centre[1] + d[1] * t[:, None] + side[1] * across[None, :]
    y = track.height(x, z) + lift

    if track.cfg.get("crown"):
        y = y + track.cfg["crown"] * np.clip(1 - (track.nearest(x, z)[2] / track.halfs[0, 0]) ** 2, 0, 1)

    uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * (t[:, None] / length + 0.5), v0 + (v1 - v0) * (across[None, :] / width + 0.5)), -1)
    verts, tris = props.strip(np.stack([x, y, z], -1))
    scene.add(DECAL, lods, verts, tris, uv.reshape(-1, 2), tint, track.ground_normal(x, z).reshape(-1, 3), 5, weight=alpha)


def path_decal(track, scene, start, count, offset, width, region, tint, alpha, lift=0.034, lods=(0, 1)):
    u0, v0, u1, v1 = REGION[region]
    idx = (start + np.arange(count + 1)) % track.n
    off = offset if np.ndim(offset) else np.full(count + 1, offset)
    across = np.array([-0.5, 0.0, 0.5]) * width
    x = track.pts[idx, 0, None] + track.nrm[idx, 0, None] * (off[:, None] + across)
    z = track.pts[idx, 1, None] + track.nrm[idx, 1, None] * (off[:, None] + across)
    y = track.height(x, z) + lift
    uv = np.stack(np.broadcast_arrays(u0 + (u1 - u0) * np.linspace(0, 1, count + 1)[:, None], v0 + (v1 - v0) * (across[None, :] / width + 0.5)), -1)
    verts, tris = props.strip(np.stack([x, y, z], -1))
    scene.add(DECAL, lods, verts, tris, uv.reshape(-1, 2), tint, track.ground_normal(x, z).reshape(-1, 3), 5, weight=alpha)


def markings(track, scene, line, braking):
    rng = np.random.default_rng(23)
    info = json.loads(Path(track.cfg["track"]).read_text())
    start = info["start_sample"]
    tan = np.roll(track.pts, -1, 0) - np.roll(track.pts, 1, 0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    white = (0.86, 0.85, 0.82)
    boost = track.cfg.get("decal_boost", 1.0)

    if track.ranged(start):
        hl, hr = track.halfs[start]
        n = int((hl + hr - 0.9) // 1.1)

        for k in range(n):
            o = -hl + 0.45 + (k + 0.5) * (hl + hr - 0.9) / n
            c = track.pts[start] + track.nrm[start] * o
            decal(track, scene, c, tan[start], 0.9, (hl + hr - 0.9) / n, "check", (0.82, 0.82, 0.80), 0.9, 0.034, (0, 1), 1)

        for slot in range(11):
            s = int(round(start - info["grid_first"] - slot * info["grid_gap"])) % track.n

            if not track.ranged(s):
                continue

            lat = info["grid_side"] * (1 if slot % 2 == 0 else -1)
            route_right = np.array([-tan[s, 1], tan[s, 0]])
            c = track.pts[s] + route_right * lat
            front = c + tan[s] * 2.7
            decal(track, scene, front, route_right, 2.5, 0.2, "line", white, 0.95, 0.032, (0, 1))

            for end in (-1.16, 1.16):
                decal(track, scene, front - tan[s] * 0.55 + route_right * end, tan[s], 1.1, 0.16, "line", white, 0.95, 0.032, (0, 1))

            o = float((c - track.pts[s]) @ track.nrm[s])
            path_decal(track, scene, s - 1, int(rng.integers(5, 10)), o + rng.uniform(-0.15, 0.15), 1.9, "skid", (0.55, 0.55, 0.55), rng.uniform(0.25, 0.5))
            decal(track, scene, c - tan[s] * rng.uniform(0, 1.5), tan[s], 1.5, 1.2, "stain", (0.5, 0.5, 0.5), rng.uniform(0.3, 0.6))

    span = (track.hi - track.lo) % track.n or track.n

    for _ in range(int(span * 0.09)):
        k = int(rng.integers(0, span - 30))
        s = (track.lo + k) % track.n

        if rng.random() > 0.25 + braking[s]:
            continue

        length = int(rng.integers(8, 26))
        lane = line[(s + np.arange(length + 1)) % track.n] + rng.normal(0, 1.1) + np.linspace(0, rng.normal(0, 0.9), length + 1)
        hl, hr = track.halfs[s]
        path_decal(track, scene, s, length, np.clip(lane, -hl + 1.5, hr - 1.5), rng.uniform(1.65, 1.95), "skid", (0.55, 0.55, 0.56), min(rng.uniform(0.18, 0.42) * boost, 0.9), 0.034 + rng.random() * 0.004)

    for k in range(8, span - 8, 23):
        s = (track.lo + k + int(rng.integers(0, 9))) % track.n
        hl, hr = track.halfs[s]
        o = rng.uniform(-hl + 2.0, hr - 2.0)
        c = track.pts[s] + track.nrm[s] * o
        shade = rng.uniform(0.55, 0.78)
        decal(track, scene, c, tan[s], rng.uniform(2.0, 7.0), rng.uniform(1.1, 3.0), "patch", (shade, shade, shade * 1.03), min(rng.uniform(0.45, 0.75) * boost, 0.95), 0.026)

    for k in range(4, span - 8, 11):
        s = (track.lo + k + int(rng.integers(0, 6))) % track.n
        hl, hr = track.halfs[s]
        c = track.pts[s] + track.nrm[s] * rng.uniform(-hl + 1.2, hr - 1.2)
        turn = rng.uniform(-0.35, 0.35) + (math.pi / 2 if rng.random() < 0.3 else 0)
        d = np.array([tan[s, 0] * math.cos(turn) - tan[s, 1] * math.sin(turn), tan[s, 0] * math.sin(turn) + tan[s, 1] * math.cos(turn)])
        decal(track, scene, c, d, rng.uniform(4.0, 8.0), rng.uniform(0.9, 1.8), "crack", (0.9, 0.9, 0.9), min(rng.uniform(0.3, 0.55) * boost, 0.9), 0.03)

    if track.cfg.get("centre_line"):
        for k in range(0, span - 6, 9):
            path_decal(track, scene, (track.lo + k) % track.n, 4, 0.0, 0.17, "line", (0.95, 0.70, 0.12), 0.9, 0.036, (0, 1))

    for k in range(12, span - 4, 23):
        s = (track.lo + k) % track.n
        side = track.side(s, "north")
        half = track.halfs[s, 0 if side < 0 else 1]
        c = track.pts[s] + track.nrm[s] * side * (half - 0.78)
        decal(track, scene, c, tan[s], 0.85, 0.5, "drain", (0.62, 0.62, 0.64), 1.0, 0.032)


def kerbs(track, scene, ortho):
    found = []

    for side, sign in ((0, -1), (1, 1)):
        score = np.zeros(track.n)

        for extra in (0.2, 0.45, 0.7, 0.95, 1.2):
            off = sign * (track.halfs[:, side] + extra)

            for along in (-0.35, 0.35):
                t = np.roll(track.pts, -1, 0) - track.pts
                x = track.pts[:, 0] + track.nrm[:, 0] * off + t[:, 0] * along
                z = track.pts[:, 1] + track.nrm[:, 1] * off + t[:, 1] * along
                p = ortho.pixels(x, z)
                score += ((p[:, 2] - p[:, 0] > 35) & (p[:, 3] > 200)) / 10.0

        flag = (smooth_loop(score, 3) > 0.09) & track.ranged(np.arange(track.n))

        if "kerb_bend" in track.cfg:
            second = np.roll(track.pts, -3, 0) + np.roll(track.pts, 3, 0) - 2 * track.pts
            bend = smooth_loop((second * track.nrm).sum(1) / 9.0, 5)
            flag = (bend * sign > track.cfg["kerb_bend"]) & (np.abs(bend) < 1.0 / (track.halfs[:, side] + 2.0))

            if "kerb_outer" in track.cfg:
                flag |= -bend * sign > track.cfg["kerb_outer"]

        for k in track.cfg.get("kerbs", []):
            if k["side"] == sign:
                flag[np.arange(k["from"], k["to"]) % track.n] = True

        flag &= np.convolve(np.concatenate([flag[-4:], flag, flag[:4]]), np.ones(9), "valid") >= 4
        start = int(np.argmin(flag))
        order = (np.arange(track.n) + start) % track.n
        run = []

        for i in list(order) + [order[0]]:
            if flag[i]:
                run.append(i)
                continue

            if len(run) >= 5:
                found.append((side, sign, run))

            run = []

    for side, sign, run in found:
        ids = np.array(run)
        floor = track.level(ids)
        line = track.pts[ids] + track.nrm[ids] * (sign * track.halfs[ids, side])[:, None]
        out = track.nrm[ids] * sign
        fine = props.resample(np.hstack([line, out]), 0.5)

        for k in range(0, len(fine) - 1, 2):
            seg = fine[k : k + 3]
            pts, n = seg[:, :2], seg[:, 2:]
            blue = (k // track.cfg.get("kerb_stripe", 2)) % 2 == 0
            colours = track.cfg.get("kerb_colours", [[0.10, 0.45, 0.66], [0.84, 0.83, 0.80]])
            tint = colours[0] if blue else colours[1]
            tint = tuple(np.array(tint) * (0.88 + 0.2 * value_noise(pts[0, 0], pts[0, 1], 0.7, 31)))
            kerb(floor, scene, pts, n, [(-0.1, 0.012), (0.16, 0.062), (0.5, 0.05), (0.62, 0.082), (0.95, 0.07), (1.18, -0.04)], tint, (0,))
            kerb(floor, scene, pts[::2], n[::2], [(-0.1, 0.012), (0.16, 0.07), (0.95, 0.07), (1.18, -0.04)], tint, (1,))

        for k in range(0, len(fine) - 1, 8):
            seg = fine[k : k + 9 : 4] if len(fine) - k > 8 else fine[[k, len(fine) - 1]]
            kerb(floor, scene, seg[:, :2], seg[:, 2:], [(-0.1, 0.03), (1.15, 0.05)], tuple(np.mean(track.cfg.get("kerb_colours", [[0.10, 0.45, 0.66], [0.84, 0.83, 0.80]]), 0)), (2,))

    return found


def kerb(floor, scene, pts, out, profile, tint, lods):
    rows = []

    for e, h in profile:
        x = pts[:, 0] + out[:, 0] * e
        z = pts[:, 1] + out[:, 1] * e
        rows.append(np.stack([x, floor(x, z) + h, z], 1))

    grid = np.stack(rows, 1)
    count = len(profile)

    for j in range(count - 1):
        verts, tris = props.strip(grid[:, j : j + 2])
        dd = profile[j + 1][0] - profile[j][0]
        dh = profile[j + 1][1] - profile[j][1]
        length = math.hypot(dd, dh)
        nrm = np.stack([-out[:, 0] * dh / length, np.full(len(pts), dd / length), -out[:, 1] * dh / length], 1)
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        uv = np.stack([np.stack([run / 1.2, np.full(len(pts), profile[j][0] / 1.2)], 1), np.stack([run / 1.2, np.full(len(pts), profile[j + 1][0] / 1.2)], 1)], 1)
        scene.add(SOLID, lods, verts, tris, uv.reshape(-1, 2), tint, np.repeat(nrm, 2, 0), props.PAINT, ao=1.0)


def barriers(track, scene, occ):
    tall = barrier_height(track)
    cut = json.loads(Path(track.cfg["track"]).read_text())
    lines = []

    for side, sign in ((0, -1), (1, 1)):
        line = track.pts + track.nrm * (sign * track.lim[:, side])[:, None]
        kind = np.where((tall[:, side] > 0.75) & track.cfg.get("walls_from_scan", True), 1, 0)

        for rule in track.cfg.get("barriers", []):
            near = line_distance(line[:, 0], line[:, 1], rule["points"]) < rule.get("radius", 4.0)
            kind[near] = {"armco": 0, "wall": 1, "tyres": 2}[rule["type"]]

        second = np.roll(track.pts, -3, 0) + np.roll(track.pts, 3, 0) - 2 * track.pts
        bend = smooth_loop((second * track.nrm).sum(1) / 9.0, 6)
        outer = (bend * sign < 0) & (np.abs(bend) > track.cfg.get("tyre_bend", 0.022))
        kind[(np.convolve(np.concatenate([outer[-8:], outer, outer[:8]]).astype(float), np.ones(17), "valid") > 0) & (kind == 0)] = 2

        for rule in track.cfg.get("barrier_ranges", []):
            if rule["side"] in ("north", "south"):
                chosen = [i % track.n for i in range(rule["from"], rule["to"]) if track.side(i % track.n, rule["side"]) == sign]
            else:
                chosen = [i % track.n for i in range(rule["from"], rule["to"])] if rule["side"] == sign else []

            kind[chosen] = {"armco": 0, "wall": 1, "tyres": 2}[rule["type"]]

        votes = np.stack([np.convolve(np.concatenate([(kind == k)[-5:], kind == k, (kind == k)[:5]]).astype(float), np.ones(11), "valid") for k in range(3)], 1)
        kind = votes.argmax(1)
        show = np.ones(track.n, bool)

        if track.cfg.get("rail_on_road"):
            level = track.height(track.pts[:, 0], track.pts[:, 1])
            show &= track.height(line[:, 0], line[:, 1]) - level < 1.6

        for i in range(track.n):
            j = (i + 1) % track.n
            mid = (line[i] + line[j]) / 2
            signed = float(track.signed_grid.sample(mid[0], mid[1]))
            other = abs(int(track.segment(mid[0], mid[1])) - i)
            other = min(other, track.n - other)

            if np.linalg.norm(line[j] - line[i]) > 3 or signed < -0.2 or (signed < 0.6 and other > 25):
                show[i] = False

            if any(c[0] <= mid[0] <= c[2] and c[1] <= mid[1] <= c[3] for c in cut.get("rail_cut", [])):
                show[i] = False

        start = int(np.argmin(show))
        run = []

        def emit(run):
            if len(run) < 2:
                return

            ids = np.array(run)
            points = line[ids]
            toward = -sign * track.nrm[ids]
            what = int(kind[ids[0]])
            build = (props.armco, props.wall, props.tyres)[what]
            build(scene, occ, points, toward, track.level(ids))
            lines.append((side, sign, ids, what))

        for step in range(track.n + 1):
            i = (start + step) % track.n

            if not show[i]:
                if run:
                    emit(run + [i] if np.linalg.norm(line[i] - line[run[-1]]) < 3 else run)

                run = []
                continue

            if run and kind[i] != kind[run[0]]:
                emit(run + [i])
                run = []

            run.append(i)

    for closure in cut.get("closures", []):
        points = np.array(closure["points"], float)

        fine = props.resample(points, 1.0)
        i = track.segment(fine[:, 0], fine[:, 1])
        toward = track.pts[i] - fine
        n = props.inward(fine, toward.sum(0))
        props.tyres(scene, occ, fine, n, track.rail_height, 3)

    for extra in track.cfg.get("extras", []):
        fine = props.resample(np.array(extra["points"], float), 1.0)
        i = track.segment(fine[:, 0], fine[:, 1])
        n = props.inward(fine, (track.pts[i] - fine).sum(0))

        if extra["type"] == "fence":
            props.fence(scene, fine, n, track.rail_height, 0.05, 2.4)
        else:
            {"armco": props.armco, "wall": props.wall, "tyres": props.tyres}[extra["type"]](scene, occ, fine, n, track.rail_height)

    for rule in track.cfg.get("fences", []):
        ids = np.arange(rule["from"], rule["to"]) % track.n
        sign = track.side(int(ids[len(ids) // 2]), rule["side"])
        side = 0 if sign < 0 else 1
        points = track.pts[ids] + track.nrm[ids] * (sign * (track.lim[ids, side] + rule.get("gap", 0.25)))[:, None]
        props.fence(scene, points, -sign * track.nrm[ids], track.rail_height)

    return lines


def buildings(track, scene, occ):
    taken = []

    for b in track.cfg.get("buildings", []):
        i = b["at"] % track.n
        sign = track.side(i, b["side"])
        side = 0 if sign < 0 else 1
        away = track.nrm[i] * sign
        c = track.pts[i] + away * (track.lim[i, side] + b["gap"])

        if b["type"] == "gantry":
            left = track.pts[i] - track.nrm[i] * (track.lim[i, 0] + 0.9)
            right = track.pts[i] + track.nrm[i] * (track.lim[i, 1] + 0.9)
            mid = (left + right) / 2
            u = right - left
            span = float(np.linalg.norm(u))
            u /= span
            forward = track.pts[(i + 2) % track.n] - track.pts[(i - 2) % track.n]

            if -u[1] * forward[0] + u[0] * forward[1] < 0:
                u = -u

            y = float(track.height(mid[0], mid[1]))
            props.gantry(scene, occ, props.Frame(mid[0], y, mid[1], u[0], u[1]), span)
            continue

        y = float(track.rail_height(c[0], c[1]))
        frame = props.Frame(c[0], y, c[1], away[1], -away[0])

        if b["type"] == "board":
            props.board(scene, occ, frame, b["length"], b.get("variant", 0))
            taken.append((c + away * 0.5, b["length"] / 2 + 1.5))
        elif b["type"] == "post":
            props.marshal_post(scene, occ, frame, b.get("variant", 0))
            taken.append((c + away, 3.5))
        elif b["type"] == "bridge":
            left = track.pts[i] - track.nrm[i] * (track.lim[i, 0] + 1.2)
            right = track.pts[i] + track.nrm[i] * (track.lim[i, 1] + 1.2)
            mid = (left + right) / 2
            u = (right - left) / np.linalg.norm(right - left)
            height = float(track.height(mid[0], mid[1]))
            props.bridge(scene, occ, props.Frame(mid[0], height, mid[1], u[0], u[1]), float(np.linalg.norm(right - left)), track.height)

            for end in (left, right):
                for step in (1.0, 4.0, 7.0):
                    taken.append((end + (end - mid) / np.linalg.norm(end - mid) * step, 3.0))
        elif b["type"] == "tower":
            props.timing_tower(scene, occ, frame)
            taken.append((c + away * 0.5, 7.0))
        elif b["type"] == "garage":
            props.garage(scene, occ, frame, b["bays"])
            length = b["bays"] * 4.2

            for u in np.arange(-length / 2, length / 2 + 1, 6):
                taken.append((c + frame.u[[0, 2]] * u + away * 3, 7.0))
        elif b["type"] == "stand":
            props.grandstand(scene, occ, frame, b["length"], b.get("tiers", 7))

            for u in np.arange(-b["length"] / 2, b["length"] / 2 + 1, 6):
                taken.append((c + frame.u[[0, 2]] * u + away * 3, 8.0))

    for b in track.cfg.get("houses", []):
        angle = math.radians(b["yaw"])
        x, z = b["pos"]
        u = (math.cos(angle), math.sin(angle))
        v = np.array([-u[1], u[0]])
        c = np.array([x, z]) - v * b["depth"] / 2
        along = np.array(u) * b["width"] / 2
        across = v * b["depth"] / 2
        corners = np.array([[x, z] + along * i + across * j for i in (-1, 0, 1) for j in (-1, 0, 1)])
        heights = track.height(corners[:, 0], corners[:, 1])
        y = float(np.percentile(heights, 65))
        props.house(scene, occ, props.Frame(c[0], y, c[1], u[0], u[1]), b["width"], b["depth"], b["height"], tuple(b.get("wall", (0.78, 0.76, 0.70))), tuple(b.get("roof", (0.45, 0.20, 0.15))), y - float(heights.min()) + 0.8)

        for s in np.arange(-b["width"] / 2, b["width"] / 2 + 0.1, 5):
            taken.append((np.array([x, z]) + np.array(u) * s, b["depth"] / 2 + 2.5))

    for rule in track.cfg.get("lamps", []):
        for k in range(rule["from"], rule["to"], rule["every"]):
            i = k % track.n
            sign = track.side(i, rule["side"])
            side = 0 if sign < 0 else 1
            c = track.pts[i] + track.nrm[i] * sign * (track.lim[i, side] + 1.1)

            if any(np.linalg.norm(c - p) < r for p, r in taken):
                continue

            toward = -track.nrm[i] * sign
            y = float(track.height(c[0], c[1]))
            props.lamp(scene, occ, c[0], y, c[1], toward[1], -toward[0])

    return taken


def retaining_walls(track, scene, occ):
    retain = retaining_runs(track)
    road_height = track.height(track.pts[:, 0], track.pts[:, 1])
    total = 0

    for side, sign in ((0, -1), (1, 1)):
        line = track.pts + track.nrm * (sign * (track.lim[:, side] + 1.9))[:, None]
        outward = track.nrm * sign
        start = int(np.argmin(retain[:, side]))
        run = []

        for step in range(track.n + 1):
            i = (start + step) % track.n

            if retain[i, side] and (not run or np.linalg.norm(line[i] - line[run[-1]]) < 3):
                run.append(i)
                continue

            if len(run) >= 6:
                total += len(run)

                for lods, stride, chunk in (((0, 1), 2, 8), ((2,), 6, 4)):
                    ids = run[::stride] + [run[-1]]

                    for s in range(0, len(ids) - 1, chunk):
                        part = np.array(ids[s : s + chunk + 1])
                        face_xy = line[part] + outward[part] * 0.25
                        low = np.minimum(track.height(face_xy[:, 0] + outward[part, 0] * 0.4, face_xy[:, 1] + outward[part, 1] * 0.4), road_height[part] - 1.0) - 0.7
                        top = road_height[part] + 0.02
                        run_u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line[part], axis=0), axis=1))]) + s * stride
                        rows = np.stack([np.stack([face_xy[:, 0], low, face_xy[:, 1]], 1), np.stack([face_xy[:, 0] - outward[part, 0] * 0.12, top, face_xy[:, 1] - outward[part, 1] * 0.12], 1)], 1)
                        verts, tris = props.strip(rows)
                        uv = np.stack([np.stack([run_u / 2.5, low / 2.5], 1), np.stack([run_u / 2.5, top / 2.5], 1)], 1).reshape(-1, 2)
                        normal = np.repeat(np.stack([outward[part, 0], np.zeros(len(part)), outward[part, 1]], 1), 2, 0)
                        shade = np.tile([0.65, 1.0], len(part))
                        scene.add(SOLID, lods, verts, tris, uv - np.floor(uv.min(0)), (0.58, 0.56, 0.50), normal, props.CONCRETE, ao=shade)
                        inner = face_xy - outward[part] * 0.5
                        cap = np.stack([np.stack([face_xy[:, 0], top + 0.04, face_xy[:, 1]], 1), np.stack([inner[:, 0], top + 0.04, inner[:, 1]], 1)], 1)
                        verts, tris = props.strip(cap)
                        scene.add(SOLID, lods, verts, tris, uv - np.floor(uv.min(0)), (0.70, 0.68, 0.62), np.array([0, 1.0, 0]), props.CONCRETE)

            run = []

    return total


def rocks(track, scene, occ):
    rng = np.random.default_rng(71)
    chance = track.cfg.get("rocks", 0)
    road_height = track.height(track.pts[:, 0], track.pts[:, 1])
    placed = 0

    for i in range(0, track.n, 3):
        for side, sign in ((0, -1), (1, 1)):
            if rng.random() > chance:
                continue

            offset = sign * (track.lim[i, side] + rng.uniform(1.0, 4.5))
            x = track.pts[i, 0] + track.nrm[i, 0] * offset + rng.uniform(-1, 1)
            z = track.pts[i, 1] + track.nrm[i, 1] * offset + rng.uniform(-1, 1)
            y = float(track.height(x, z))

            if y < road_height[i] + 0.3 or float(track.signed_grid.sample(x, z)) < float(track.band_grid.sample(x, z)) + 0.9:
                continue

            size = float(rng.uniform(0.35, 1.0) if rng.random() < 0.85 else rng.uniform(1.0, 1.9))
            props.boulder(scene, float(x), y + size * 0.1, float(z), size, rng, tuple(np.array(ROCK_TINT) * rng.uniform(0.85, 1.2)))
            placed += 1

    return placed


def backdrop_trees(track, scene, rng):
    meta_path = track.work / "clean.json"
    wanted = track.cfg.get("backdrop_trees", 0)

    if not wanted or not meta_path.exists():
        return 0

    meta = json.loads(meta_path.read_text())
    data = np.load(track.work / "clean.npz")
    tile = [i for i, name in enumerate(meta["textures"]) if Path(name).stem.startswith(track.cfg.get("backdrop_name", "canopy"))]

    if not tile:
        return 0

    part = next(i for i in range(meta["parts"]) if int(data[f"mat{i}"][0]) == tile[0])
    pos = data[f"pos{part}"]
    tris = data[f"idx{part}"].reshape(-1, 3).astype(np.int64)
    corner = pos[tris]
    centre = corner.mean(1)
    near = np.full(len(centre), 1e9)
    route = track.pts[::6]

    for s in range(0, len(centre), 4096):
        near[s : s + 4096] = np.hypot(centre[s : s + 4096, 0, None] - route[None, :, 0], centre[s : s + 4096, 2, None] - route[None, :, 1]).min(1)

    outside = (np.abs(track.rise.sample(centre[:, 0], centre[:, 2])) < 0.01) | (np.abs(centre[:, 0]) > track.meta.get("x1", 232)) | (np.abs(centre[:, 2]) > 172)
    inside = np.load(track.work / "inside.npy")
    m = track.meta
    ci = ((centre[:, 0] - m["x0"]) / m["cell"]).astype(np.int64)
    ri = ((centre[:, 2] - m["z0"]) / m["cell"]).astype(np.int64)
    valid = (ci >= 0) & (ri >= 0) & (ci < inside.shape[1]) & (ri < inside.shape[0])
    scanned = np.zeros(len(centre), bool)
    scanned[valid] = inside[ri[valid], ci[valid]] > 0.5
    usable = ~scanned & (near < track.cfg.get("backdrop_reach", 230.0))
    area = np.linalg.norm(np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0]), axis=1) * np.clip(1.4 - near / 230.0, 0.15, 1.0) * usable
    pick = rng.choice(len(tris), size=wanted, p=area / area.sum())

    for t in pick:
        a, b = rng.random(2)

        if a + b > 1:
            a, b = 1 - a, 1 - b

        p = corner[t, 0] + (corner[t, 1] - corner[t, 0]) * a + (corner[t, 2] - corner[t, 0]) * b
        key = (1000 + int(np.floor(p[0] / FAR_CELL)), 1000 + int(np.floor(p[2] / FAR_CELL)))
        broad = track.cfg.get("forest") == "broad"
        props.far_tree(scene, float(p[0]), float(p[1]), float(p[2]), float(rng.uniform(5.0, 10.5)), rng, key, rng.random() < 0.06, broad and rng.random() < 0.85)

    return wanted


def vegetation(track, scene, occ, ortho, weights, taken):
    rng = np.random.default_rng(41)
    axis = np.arange(-track.half + 0.5, track.half, 1.0)
    gx, gz = np.meshgrid(axis, axis)
    _, _, flat = track.masks()
    flat = flat[:-1, :-1]
    gx = gx[flat]
    gz = gz[flat]
    rise = track.rise.sample(gx, gz)
    edge = track.signed_grid.sample(gx, gz)
    band = track.band_grid.sample(gx, gz)
    keep = (rise > 2.2) & (rise < 22) & (edge > band + 1.8)
    keep &= track.ranged(track.segment(gx, gz), 10)
    w = weights.sample(gx, gz)
    keep &= w[:, PAVED] < 0.5
    order = np.nonzero(keep)[0]
    order = order[np.argsort(-rise[order], kind="stable")]
    chosen = []
    cells = {}

    def free(x, z, spacing):
        i, j = int(x // 6), int(z // 6)

        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for ox, oz in cells.get((i + di, j + dj), []):
                    if (x - ox) ** 2 + (z - oz) ** 2 < spacing**2:
                        return False

        return not any((x - p[0]) ** 2 + (z - p[1]) ** 2 < r**2 for p, r in taken)

    def claim(x, z):
        cells.setdefault((int(x // 6), int(z // 6)), []).append((x, z))

    corridor = track.cfg.get("corridor", 22.0)

    for k in order:
        x = float(gx[k] + rng.uniform(-0.4, 0.4))
        z = float(gz[k] + rng.uniform(-0.4, 0.4))

        if free(x, z, 3.2 if edge[k] < corridor else track.cfg.get("far_spacing", 5.0)):
            claim(x, z)
            chosen.append((x, z, float(rise[k])))

    for line in track.cfg.get("tree_lines", []):
        fine = props.resample(np.array(line["points"], float), line.get("spacing", 3.5))

        for x, z in fine:
            x = float(x + rng.uniform(-1.4, 1.4))
            z = float(z + rng.uniform(-1.4, 1.4))

            if free(x, z, 2.4):
                claim(x, z)
                chosen.append((x, z, float(rng.uniform(*line.get("height", [6.0, 11.0])))))

    trees = 0

    for x, z, h in chosen:
        p = ortho.pixels(np.array([x]), np.array([z]))[0]
        y = float(track.height(x, z))
        distance = float(track.signed_grid.sample(x, z))
        far = distance > corridor

        if far:
            y = float(track.dtm.sample(x, z))

        height = float(np.clip(h * 1.12, 2.8, 13.0))
        green = p[1] >= p[0] * 0.97
        needle = green or rng.random() < 0.45

        broad = track.cfg.get("forest") == "broad" and rng.random() < 0.86

        if distance > track.cfg.get("tree_detail", 55.0):
            key = (1000 + int(np.floor(x / FAR_CELL)), 1000 + int(np.floor(z / FAR_CELL)))
            props.far_tree(scene, x, y, z, height, rng, key, not needle, broad)
        elif broad:
            props.broadleaf(scene, occ, x, y, z, height, rng, not far)
        elif needle:
            props.spruce(scene, occ, x, y, z, height, rng, not far)
        else:
            props.birch(scene, occ, x, y, z, height * 0.95, rng)

        trees += 1

    trees += backdrop_trees(track, scene, rng)
    slopes = np.nonzero((edge > corridor) & (edge < track.cfg.get("scrub_reach", 90.0)) & (w[:, PAVED] < 0.25) & track.ranged(track.segment(gx, gz), 10))[0]

    for k in rng.choice(slopes, size=min(int(track.cfg.get("scrub", 0)), len(slopes)), replace=False):
        x = float(gx[k] + rng.uniform(-0.5, 0.5))
        z = float(gz[k] + rng.uniform(-0.5, 0.5))

        if not free(x, z, 1.8):
            continue

        key = (1000 + int(np.floor(x / FAR_CELL)), 1000 + int(np.floor(z / FAR_CELL)))
        props.far_shrub(scene, x, float(track.dtm.sample(x, z)), z, float(rng.uniform(0.7, 2.1)), rng, key)
    bushes = 0

    for _ in range(int(track.cfg.get("shrubs", 900))):
        k = int(rng.integers(0, len(gx)))
        x = float(gx[k] + rng.uniform(-0.5, 0.5))
        z = float(gz[k] + rng.uniform(-0.5, 0.5))

        if not (band[k] + 1.2 < edge[k] < track.cfg.get("corridor", 22.0)) or w[k, PAVED] > 0.15 or w[k, GRAVEL] > 0.4 or not track.ranged(track.segment(x, z)):
            continue

        if any(in_poly(np.array(x), np.array(z), p) for p in track.cfg.get("traps", [])) or not free(x, z, 1.3):
            continue

        claim(x, z)
        props.shrub(scene, x, float(track.height(x, z)), z, float(rng.uniform(0.35, 1.15)), rng)
        bushes += 1

    return trees, bushes


def main():
    work = Path(sys.argv[1])
    config_path = Path(sys.argv[2])
    cfg = json.loads(config_path.read_text())
    cfg["track"] = str(config_path.parent / cfg["track"])
    set_cell(cfg.get("cell", 48.0), cfg.get("far_cell", 290.0))
    track = Track(work, cfg)
    props.LEAFY = bool(cfg.get("leafy_birch", False))

    if "--mask" in sys.argv:
        core, ring, flat = track.masks()
        np.savez(work / "near_mask.npz", core=core, ring=ring, flat=flat, range=np.array(cfg["range"]))
        print("mask core", int(core.sum()), "flat", int(flat.sum()))

        return

    out = Path(sys.argv[3])
    meta = track.meta
    cell = 0.4
    n = int(round(2 * track.half / cell))
    axis = -track.half + np.arange(n) * cell
    gx, gz = np.meshgrid(axis, axis)
    core, _, flat = track.masks()
    nearest = lambda mask: mask[np.clip(np.round((gz + track.half) / track.step).astype(int), 0, mask.shape[0] - 1), np.clip(np.round((gx + track.half) / track.step).astype(int), 0, mask.shape[1] - 1)]
    surface = Grid(track.dsm, meta["x0"], meta["z0"], meta["cell"]).sample(gx, gz)
    ground_height = track.height(gx, gz)
    surface = np.where(nearest(flat), track.dtm.sample(gx, gz), surface)
    surface = np.where(nearest(core), ground_height, surface)
    occ = Occluders(np.nan_to_num(surface, nan=-1e4).astype(np.float32), -track.half, -track.half, cell)
    scene = Scene(occ, cfg["light"])
    scene.ground = track.height
    scene.contact = float(cfg.get("contact_ao", 0.0))
    scene.saturation = float(cfg.get("saturation", 1.0))
    ortho = Ortho(work)
    weights, _ = ground(track, scene, ortho)
    line, braking = road(track, scene)
    markings(track, scene, line, braking)
    found = kerbs(track, scene, ortho)
    barriers(track, scene, occ)
    taken = buildings(track, scene, occ)
    print("retaining samples", retaining_walls(track, scene, occ), "rocks", rocks(track, scene, occ))
    trees, bushes = vegetation(track, scene, occ, ortho, weights, taken)
    out.parent.mkdir(parents=True, exist_ok=True)
    chunks, stats, size = scene.write(out)
    print("kerb runs", [(s, int(r[0]), int(r[-1])) for _, s, r in found])
    print("trees", trees, "shrubs", bushes)
    print("chunks", chunks, "bytes", size)
    print("tris per lod [road ground solid cutout decal]", stats.tolist())


if __name__ == "__main__":
    main()
