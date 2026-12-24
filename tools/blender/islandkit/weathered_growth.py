"""Leaf cards for bougainvillea, lemon trees and pot plants, cut from the climber sheet."""

import functools
from pathlib import Path

import numpy as np

import climber_atlas

LEAVES = (10, 1036, 108, 230)
UP = np.array([0.0, 1.0, 0.0])
ROOT = 0.95


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def spread(points, count, rng):
    chosen = [int(rng.integers(len(points)))]
    gap = np.linalg.norm(points - points[chosen[0]], axis=1)
    while len(chosen) < min(count, len(points)):
        k = int(gap.argmax())
        chosen.append(k)
        gap = np.minimum(gap, np.linalg.norm(points - points[k], axis=1))
    return np.array(chosen)


@functools.lru_cache(None)
def sheet():
    return np.asarray(climber_atlas.paint())


@functools.lru_cache(None)
def outline(name):
    side = climber_atlas.CELL
    x, y = climber_atlas.cell(name)
    seen = sheet()[y : y + side, x : x + side, 3] > 112
    rows, cols = np.nonzero(seen)
    u, v = (cols + 0.5) / side - 0.5, (rows + 0.5) / side
    halves = []
    for sign in (-1, 1):
        keep = u * sign > -0.02
        halves.append((np.maximum(u[keep] * sign, 0) + 0.7 / side, v[keep]))

    def fit(points, top, low):
        across, down = points
        lean = (across / np.maximum(down - top, 0.02)).max()
        rise = (across / np.maximum(low - down, 0.02)).max()
        best = None
        for angle in np.radians(np.arange(-50, 51, 4)):
            nx, ny = np.cos(angle), np.sin(angle)
            reach = (across * nx + down * ny).max()
            t = (reach - top * ny) / max(lean * nx + ny, 1e-3)
            s = (low * ny - reach) / min(ny - rise * nx, -1e-3)
            upper, lower = np.array([lean * t, top + t]), np.array([rise * s, low - s])
            if t <= 0 or s <= 0 or upper[1] >= lower[1]:
                continue
            over = max(0, upper[0] - 0.5) + max(0, lower[0] - 0.5)
            area = (upper[0] * (lower[1] - top) + lower[0] * (low - upper[1])) / 2
            if best is None or area + over < best[0]:
                best = area + over, upper, lower
        return best

    options = []
    for top in np.linspace(max(0.0, v.min() - 0.14), max(0.0, v.min() - 0.004), 8):
        for low in np.linspace(min(1.0, v.max() + 0.004), min(1.0, v.max() + 0.12), 6):
            fits = [fit(points, top, low) for points in halves]
            if all(fits):
                options.append((sum(f[0] for f in fits), top, low, fits))
    _, top, low, (left, right) = min(options, key=lambda o: o[0])
    ring = [(0, low), left[2] * [-1, 1], left[1] * [-1, 1], (0, top), right[1], right[2]]
    return np.array(ring, float).clip((-0.5, 0), (0.5, 1))


FOLDED = ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5))


class Growth:
    def __init__(self, seed, box):
        self.rng = np.random.default_rng(seed)
        self.box = box
        self.parts = [[] for _ in range(5)]

    def count(self):
        return len(self.parts[0])

    def card(self, name, root, axis, out, size, *, shade=1.0, fold=0.35, bend=0.25, roll=0.35, flat=False, swell=0.6, floor=None):
        rng = self.rng
        axis = unit(np.asarray(axis, float))
        out = unit(np.asarray(out, float))
        side = unit(np.cross(axis, out + rng.uniform(-0.05, 0.05, 3)))
        face = np.cross(side, axis)
        lean = rng.uniform(-roll, roll)
        side, face = side * np.cos(lean) + face * np.sin(lean), face * np.cos(lean) - side * np.sin(lean)
        if face @ out < 0:
            side, face = -side, -face
        ring = outline(name)
        if flat:
            x0, y0 = ring.min(0)
            x1, y1 = ring.max(0)
            ring = np.array([(x0, y1), (x1, y1), (x1, y0), (x0, y0)])
        t = ROOT - ring[:, 1]
        s = ring[:, 0]
        cup = -fold * np.abs(s) - bend * np.maximum(t, 0) ** 2
        p = root + size * (t[:, None] * axis + s[:, None] * side + cup[:, None] * face)
        for k in range(3):
            low, high = p[:, k].min(), p[:, k].max()
            p[:, k] += max(0, self.box[0][k] - low) - max(0, high - self.box[1][k])
        if floor is not None:
            p[:, 1] = np.maximum(p[:, 1], floor + 0.06 * np.abs(s) * size)
        middle = p.mean(0)
        n = unit(out + swell * (p - middle) / size * 1.6 + 0.25 * axis * t[:, None])
        side_px, sheet_px = climber_atlas.CELL, np.array(climber_atlas.SIZE, float)
        mirror = rng.uniform() < 0.5
        at = np.stack((0.5 + (-s if mirror else s), ring[:, 1]), 1) * side_px + climber_atlas.cell(name)
        at = np.clip(at, np.array(climber_atlas.cell(name)) + 0.5, np.array(climber_atlas.cell(name)) + side_px - 0.5)
        deep = 0.86 + 0.26 * np.clip(t, 0, 1) + 0.10 * np.abs(s)
        tint = np.array([1.0, rng.uniform(0.96, 1.0), rng.uniform(0.88, 1.0)]) * rng.uniform(0.86, 1.0)
        rgb = np.clip(255 * shade * tint * deep[:, None], 0, 255)
        ao = np.rint(np.clip(8 + 8 * t, 7, 15)) * 16
        faces = np.array(((0, 1, 2), (0, 2, 3)) if flat else FOLDED)
        cross = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]).sum(0)
        if cross @ face < 0:
            faces = faces[:, ::-1]
        for store, value in zip(self.parts, (p, n, at / sheet_px, rgb, ao)):
            store.extend(value[faces])

    def into(self, model):
        shape = [np.array(part, float) for part in self.parts]
        shape[4] = shape[4].astype(int)
        model.leaves = dict(zip(("p", "n", "uv", "rgb", "ao"), shape))
        model.pin()


def foliage(model):
    return model.within(0, 1024, 256, 256) | model.within(1704, 739, 144, 144)


def plan(budget, whole=4):
    flat = budget < 24
    each = 2 if flat else whole
    return budget // each, flat


def patches(at, phase):
    return np.sin(at @ [2.1, 1.3, 1.7] + phase[0]) + 0.6 * np.sin(at @ [-1.2, 3.1, 2.6] + phase[1])


def vine(model, seed, *, size, flowers, fan=3, outward=None, droop=0.35):
    mask = foliage(model)
    budget = int(mask.sum())
    centres = model.p[mask].mean(1)
    model.drop(mask)
    grow = Growth(seed, model.box)
    rng = grow.rng
    count, flat = plan(budget)
    clumps = max(1, int(np.ceil(count / fan)))
    picks = spread(centres, clumps, rng)
    phase = rng.uniform(0, 6.28, 2)
    level = np.quantile(patches(centres, phase), 1 - flowers)
    left = count
    for i in range(clumps):
        at = centres[picks[i % len(picks)]]
        if outward is not None:
            base = np.asarray(outward, float) * [1, 1, 1 if i % 2 else -1]
        elif at[1] > 5.3 and model.box[1][1] < 6.5 and at[2] > -2.05:
            base = UP
        elif at[0] > 2.13:
            base = np.array([1.0, 0, 0])
        else:
            base = np.array([0.0, 0, -1])
        roof = base[1] > 0.5
        u = unit(np.cross(base, UP if not roof else np.array([1.0, 0, 0])))
        w = np.cross(base, u)
        first = rng.uniform(0, 2 * np.pi)
        full = patches(at, phase) > level
        for j in range(min(fan, left)):
            a = first + j * 2 * np.pi / fan + rng.uniform(-0.5, 0.5)
            lift = rng.uniform(-0.35, 0.65) if roof else rng.uniform(0.15, 0.75)
            axis = np.cos(a) * u + np.sin(a) * w + lift * base - (0 if roof else droop) * UP
            bloom = rng.uniform() < (0.86 if full else 0.10)
            name = ("bloom_a", "bloom_b")[int(rng.integers(2))] if bloom else ("vine_a", "vine_b")[int(rng.integers(2))]
            long = size * rng.uniform(0.78, 1.18)
            root = at - unit(axis) * long * rng.uniform(0.16, 0.34)
            grow.card(name, root, axis, base + 0.35 * unit(axis), long, flat=flat)
        left -= min(fan, left)
    grow.into(model)


def crown(model, seed, *, size):
    mask = foliage(model)
    budget = int(mask.sum())
    centres = model.p[mask].mean(1)
    model.drop(mask)
    grow = Growth(seed, model.box)
    rng = grow.rng
    count, flat = plan(budget)
    middle = (centres.min(0) + centres.max(0)) / 2
    extent = (centres.max(0) - centres.min(0)) / 2 + 0.05
    ranks = np.arange(count) + 0.5
    polar = np.arccos(1 - 1.72 * ranks / count)
    around = np.pi * (1 + 5**0.5) * ranks
    shell = np.stack((np.cos(around) * np.sin(polar), np.cos(polar), np.sin(around) * np.sin(polar)), 1)
    for d in shell:
        out = unit(d / extent)
        lump = 1 + 0.20 * np.sin(d @ [4.1, 2.3, 3.3] + seed) + rng.uniform(-0.16, 0.10)
        long = size * rng.uniform(0.82, 1.16)
        axis = unit(out * rng.uniform(0.35, 1.0) + rng.normal(0, 0.55, 3) + UP * 0.12)
        root = middle + d * extent * 0.86 * lump - axis * long * 0.55
        shade = 0.80 + 0.20 * np.clip(d[1] * 0.7 + 0.6, 0, 1)
        grow.card("lemon", root, axis, out + 0.25 * UP, long, shade=shade, flat=flat, roll=0.7)
    grow.into(model)


def potted(model, seed, *, bloom):
    mask = foliage(model)
    budget = int(mask.sum())
    q = model.p[mask]
    lo, hi = q.min((0, 1)), q.max((0, 1))
    floor = 0.638 if bloom else 0.538
    model.drop(mask)
    grow = Growth(seed, model.box)
    rng = grow.rng
    count, flat = plan(budget)
    middle, span = (lo + hi) / 2, (hi - lo) / 2
    high = hi[1] - lo[1]
    heads = max(2, round(count * 0.28)) if bloom else 0
    green = count - heads
    foot = np.array([middle[0], lo[1], middle[2]])
    for i in range(green):
        a = i * 2.39996 + rng.uniform(-0.3, 0.3)
        r = np.sqrt((i + 0.5) / green)
        d = np.array([np.cos(a), 0, np.sin(a)])
        axis = unit(UP * (1.35 - r) + d * (0.25 + 0.9 * r))
        long = min(high * (0.74 if bloom else 1.0), 0.44) * rng.uniform(0.82, 1.08)
        root = foot + d * span * r * 0.52 - UP * 0.02
        grow.card("geranium" if bloom else "basil", root, axis, unit(d * (0.3 + r) + UP * 0.8), long, flat=flat, shade=0.84 + 0.16 * r, fold=0.5, floor=floor)
    for i in range(heads):
        a = i * 2.39996 + 0.7
        r = np.sqrt((i + 0.2) / heads)
        d = np.array([np.cos(a), 0, np.sin(a)])
        axis = unit(UP + d * 1.1 * r + rng.uniform(-0.15, 0.15, 3))
        long = 0.18 * rng.uniform(0.85, 1.15)
        tip = np.array([middle[0], hi[1] - 0.02 - 0.16 * r * r - rng.uniform(0, 0.05), middle[2]]) + d * span * r * 1.15
        grow.card("umbel", tip - axis * long * 0.9, axis, unit(d * (0.2 + r) + UP * 0.9), long, flat=flat, fold=0.7, bend=0.5, roll=0.5, floor=floor)
    grow.into(model)
