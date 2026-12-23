import argparse
import ctypes
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numba
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
CAST = ROOT / "src/client/assets/characters"
NAMES = "mint_cyclist olive_sentinel desert_outlaw blue_summit echo havoc abyss tundra thorn dune".split()
WORLD = 0.95
NEAR, FAR = 3000, 1048
STRAPS = 374, 64
ROUGH = {"pack": 0.62, "web": 0.56, "clip": 0.52}


def read(path):
    data = Path(path).read_bytes()
    size = struct.unpack("<I", data[12:16])[0]

    return json.loads(data[20 : 20 + size]), data[28 + size :]


def raw(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    kind = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[acc["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)

    return np.frombuffer(blob, kind, acc["count"] * width, start).reshape(-1, width)


def view_bytes(doc, blob, index):
    view = doc["bufferViews"][index]
    start = view.get("byteOffset", 0)

    return bytes(blob[start : start + view["byteLength"]])


@numba.njit(cache=True)
def cast(origins, rays, P, T, farthest):
    n = len(origins)
    hit = np.full(n, -1, np.int64)
    dist = np.full(n, np.nan)
    bary = np.zeros((n, 2))

    for i in range(n):
        o, d = origins[i], rays[i]
        best = -1.0 if farthest else 1e18

        for k in range(len(T)):
            a, b, c = P[T[k, 0]], P[T[k, 1]], P[T[k, 2]]
            e1, e2 = b - a, c - a
            h = np.array((d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]))
            det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2]

            if abs(det) < 1e-14:
                continue

            s = o - a
            u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det

            if u < -1e-6 or u > 1 + 1e-6:
                continue

            q = np.array((s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]))
            v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / det

            if v < -1e-6 or u + v > 1 + 1e-6:
                continue

            t = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / det

            if t <= 1e-7:
                continue

            if (farthest and t > best) or (not farthest and t < best):
                best, hit[i], dist[i] = t, k, t
                bary[i, 0], bary[i, 1] = u, v

    return hit, dist, bary


@numba.njit(cache=True)
def fill(S, Z, I, T, base):
    h, w = Z.shape

    for k in range(len(T)):
        a, b, c = S[T[k, 0]], S[T[k, 1]], S[T[k, 2]]
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])

        if abs(d) < 1e-9:
            continue

        x0, x1 = max(0, int(min(a[0], b[0], c[0]))), min(w - 1, int(max(a[0], b[0], c[0])) + 1)
        y0, y1 = max(0, int(min(a[1], b[1], c[1]))), min(h - 1, int(max(a[1], b[1], c[1])) + 1)

        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5, y + 0.5
                u = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])) / d
                v = ((b[0] - a[0]) * (py - a[1]) - (px - a[0]) * (b[1] - a[1])) / d

                if u < 0 or v < 0 or u + v > 1:
                    continue

                z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])

                if z > Z[y, x]:
                    Z[y, x] = z
                    I[y, x] = k + base


class Body:
    def __init__(self, path):
        doc, blob = read(path)
        prim = doc["meshes"][0]["primitives"][0]
        at = prim["attributes"]
        self.P = raw(doc, blob, at["POSITION"]).astype(float)
        self.N = raw(doc, blob, at["NORMAL"]).astype(float)
        self.T = raw(doc, blob, prim["indices"]).astype(np.int64).reshape(-1, 3)
        joints = raw(doc, blob, at["JOINTS_0"]).astype(int)
        weights = raw(doc, blob, at["WEIGHTS_0"]).astype(float)
        self.names = [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]
        self.W = np.zeros((len(self.P), len(self.names)))
        np.add.at(self.W, (np.arange(len(self.P))[:, None], joints), weights)
        self.W /= self.W.sum(1, keepdims=True)
        limb = [i for i, n in enumerate(self.names) if any(k in n for k in ("upper_arm", "forearm", "hand", "thumb", "f_"))]
        load = self.W[:, limb].sum(1)
        head = self.W[:, self.names.index("DEF-head")]
        self.torso = self.T[((load[self.T] > 0.55) | (head[self.T] > 0.2)).sum(1) == 0]


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def blur(v, sigma):
    if sigma <= 0:
        return v

    reach = int(np.ceil(sigma * 3))
    k = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    k /= k.sum()
    flat = v.reshape(len(v), -1)
    pad = np.vstack((2 * flat[:1] - flat[reach:0:-1], flat, 2 * flat[-1:] - flat[-2 : -reach - 2 : -1]))
    out = np.stack([np.convolve(pad[:, i], k, "valid") for i in range(flat.shape[1])], 1)

    return out.reshape(v.shape)


def fill_gaps(v):
    good = np.isfinite(v)

    return np.interp(np.arange(len(v)), np.flatnonzero(good), v[good])


def drape(d, sigma, sink):
    top = blur(d, sigma)

    for _ in range(5):
        top = blur(np.maximum(top, d), sigma)

    return np.maximum(top, blur(np.maximum(top, d - sink), 2))


SIZE = 0.86
TWEAK = {
    "mint_cyclist": {},
    "olive_sentinel": {},
    "desert_outlaw": {"over": 0.162, "front": 0.142, "tuck": 0.2, "square": 2.0, "even": 22},
    "blue_summit": {"drop": 0.03, "clear": 0.2, "over": 0.178, "front": 0.142, "tuck": 0.205},
    "echo": {},
    "havoc": {},
    "abyss": {"over": 0.146, "front": 0.13, "chest": -0.085, "lock": 0.11},
    "tundra": {"over": 0.165, "front": 0.138, "chest": -0.03, "puff": (0.021, 0.015, 0.07)},
    "thorn": {},
    "dune": {"over": 0.158, "front": 0.132},
}
STUB = np.array((0.113, 0.136, -0.030))
CORNER = np.array((0.172, -0.108, -0.045))
PANEL = -0.0044
HANDLE_TOP = 0.2195


class Seat:
    def __init__(self, body, name):
        tune = TWEAK[name]
        torso = body.P[np.unique(body.torso)]
        band = torso[(torso[:, 1] > 1.2) & (torso[:, 1] < 1.42) & (np.abs(torso[:, 0]) < 0.12)]
        self.size = tune.get("size", SIZE)
        self.middle = (band[:, 2].min() + band[:, 2].max()) / 2
        tops = np.array([(x, 1.35, self.middle) for x in (-0.17, 0.17)])
        _, up, _ = cast(tops, np.tile((0.0, 1.0, 0.0), (2, 1)), body.P, body.torso, True)
        self.shoulder = 1.365 + float(np.nanmean(up))
        self.y = self.shoulder + 0.012 - HANDLE_TOP * self.size - tune.get("drop", 0)
        xs = np.linspace(-0.165, 0.165, 23)
        ys = np.linspace(self.y - 0.17 * self.size, self.y + 0.13 * self.size, 25)
        grid = np.array([(x, y, -1.0) for y in ys for x in xs])
        hit, away, bary = cast(grid, np.tile((0.0, 0.0, 1.0), (len(grid), 1)), body.P, body.torso, False)
        good = (hit >= 0) & (away - 1 < self.middle - 0.03)
        depth = np.where(good, 1 - away, np.nan).reshape(25, 23)
        inner = np.abs(xs) < 0.13
        row = np.nanpercentile(depth[:, inner], 75, axis=1)
        plain = ys < self.shoulder - tune.get("clear", 0.1)
        slope = np.polyfit((ys - self.y)[plain], row[plain], 1)[0]
        self.lean = float(np.clip(np.arctan(slope) + tune.get("lean", 0), -0.3, 0.3))
        c, s = np.cos(self.lean), np.sin(self.lean)
        self.turn = np.array(((1, 0, 0), (0, c, s), (0, -s, c)), float)
        points = grid + np.outer(np.where(good, away, 0), (0, 0, 1))
        self.level = (points - (0, self.y, 0)) @ self.turn[:, 2]
        self.level[~good] = np.nan
        flat = self.level.reshape(25, 23)[plain][:, inner]
        rest = float(np.nanpercentile(flat, 50)) + tune.get("press", 0.018)
        self.gap = (np.nanmax(flat) - rest, rest - np.nanmin(flat))
        self.origin = np.array((0, self.y, 0)) + self.turn[:, 2] * (rest - PANEL * self.size)
        load = np.zeros(len(body.names))
        ok = np.flatnonzero(good)
        tri = body.torso[hit[ok]]
        share = np.stack((1 - bary[ok].sum(1), bary[ok, 0], bary[ok, 1]), 1)
        load = (body.W[tri] * share[..., None]).sum(1).mean(0)
        keep = [i for i, n in enumerate(body.names) if n.startswith("DEF-spine")]
        only = np.zeros_like(load)
        only[keep] = load[keep]
        self.load = only / only.sum()

    def place(self, p):
        return self.origin + np.asarray(p) * self.size @ self.turn.T

    def frame(self):
        return np.hstack((self.turn * self.size, self.origin[:, None]))


def curve(keys, count):
    keys = np.asarray(keys, float)
    at = np.linspace(0, len(keys) - 1, count)
    k = np.minimum(at.astype(int), len(keys) - 2)
    t = (at - k)[:, None]
    p = np.vstack((2 * keys[0] - keys[1], keys, 2 * keys[-1] - keys[-2]))
    a, b, c, d = p[k], p[k + 1], p[k + 2], p[k + 3]

    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)


def even(line, step):
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = np.linspace(0, run[-1], max(3, int(round(run[-1] / step)) + 1))

    return np.stack([np.interp(at, run, line[:, i]) for i in range(line.shape[1])], 1)


def surface(bodies, points, away, reach):
    height = np.full(len(points), np.nan)
    load = np.zeros((len(points), bodies[0].W.shape[1]))

    for k, body in enumerate(bodies):
        hit, dist, bary = cast(points + away * reach, -away, body.P, body.torso, False)
        level = reach - dist
        level[np.abs(level) > reach * 0.98] = np.nan
        ok = np.flatnonzero(np.isfinite(level))

        if k == 0:
            share = np.stack((1 - bary[ok].sum(1), bary[ok, 0], bary[ok, 1]), 1)
            load[ok] = (body.W[body.torso[hit[ok]]] * share[..., None]).sum(1)

        height = np.fmax(height, level)

    return height, load


STEP = 0.004


class Band:
    def __init__(self, bodies, line, out, width, rise, sigma, seat=None, ends=(0, 0), taut=False, loose=None, puff=None):
        self.line = line
        n = len(line)
        along = unit(np.gradient(line, axis=0))
        out = unit(out - (out * along).sum(1, keepdims=True) * along)
        out = unit(blur(out, 6))
        across = unit(np.cross(along, out))
        width = np.broadcast_to(np.asarray(width, float), n)
        rise = np.broadcast_to(np.asarray(rise, float), n)
        lanes, loads = [], []

        for side in (-1, 0, 1):
            points = line + across * (width * side)[:, None]
            height, load = surface(bodies, points, out, 0.06)

            if loose is not None:
                height = np.where(np.isfinite(height), np.minimum(height, 0.06 * (1 - loose) + 0.003), np.nan)

            known = np.isfinite(height)

            if known.sum() < 4:
                height = np.zeros(n)
            else:
                height = fill_gaps(height)
                load = np.stack([np.interp(np.arange(n), np.flatnonzero(known), load[known, j]) for j in range(load.shape[1])], 1)

            lanes.append(height)
            loads.append(load)

        middle = drape(lanes[1], sigma, 0.0)
        self.lanes = []

        for lane in (lanes[0], lanes[2]):
            edge = np.maximum(drape(lane, sigma, 0.0), middle - 0.010)
            self.lanes.append(edge)

        lift = np.maximum(0, middle - (self.lanes[0] + self.lanes[1]) / 2 - 0.002)
        self.lanes = [lane + lift for lane in self.lanes]

        if puff is not None:
            self.lanes = [lane + puff for lane in self.lanes]

        if taut:
            for lane in self.lanes:
                hull(line, across, out, lane)

        self.width, self.rise, self.along, self.out, self.across = width, rise, along, out, across
        self.edges = [line + across * (width * s)[:, None] + out * lane[:, None] for s, lane in zip((-1, 1), self.lanes)]
        middle = sum(loads)
        whole = np.flatnonzero(middle.sum(1) > 0.5)
        middle = np.stack([np.interp(np.arange(n), whole, middle[whole, j]) for j in range(middle.shape[1])], 1)
        middle /= middle.sum(1, keepdims=True)
        loads = [np.where(load.sum(1, keepdims=True) > 0.5, load, middle) for load in loads]
        self.loads = [blur(loads[0], 5), blur(loads[2], 5)]

        if seat is not None:
            for end, reach in enumerate(ends):
                k = int(round(reach / STEP))

                if k == 0:
                    continue

                ramp = np.clip(1 - np.arange(n) / k, 0, 1)
                ramp = ramp * ramp * (3 - 2 * ramp)
                ramp = ramp if end == 0 else ramp[::-1]
                self.edges = [e * (1 - ramp[:, None]) + (line + across * (width * s)[:, None]) * ramp[:, None] for s, e in zip((-1, 1), self.edges)]
                self.loads = [load * (1 - ramp[:, None]) + seat.load * ramp[:, None] for load in self.loads]

        self.loads = [np.clip(load, 0, None) for load in self.loads]
        self.loads = [load / np.maximum(load.sum(1, keepdims=True), 1e-9) for load in self.loads]
        self.run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]

    def center(self, k):
        return (self.edges[0][k] + self.edges[1][k]) / 2 + self.out[k] * self.rise[k]

    def rings(self, count, must=()):
        data = np.hstack((self.edges[0], self.edges[1], self.rise[:, None] * 3))
        keep = sorted({0, len(data) - 1, *must})

        while len(keep) < count:
            worst, where = -1, None

            for a, b in zip(keep, keep[1:]):
                if b - a < 3:
                    continue

                t = np.linspace(0, 1, b - a + 1)[:, None]
                off = np.linalg.norm(data[a : b + 1] - (data[a] * (1 - t) + data[b] * t), axis=1) + 0.00004 * (b - a)
                k = int(off.argmax()) if off.max() > 0.0008 * 0 else (b - a) // 2
                k = min(max(k, 1), b - a - 1)

                if off[k] > worst:
                    worst, where = off[k], a + k

            if where is None:
                break

            keep = sorted({*keep, where})

        return keep

    def lifted(self, keep):
        raised = []

        for edge in self.edges:
            points = edge[keep].copy()

            for _ in range(3):
                need = np.zeros(len(keep))

                for i, (a, b) in enumerate(zip(keep, keep[1:])):
                    t = np.linspace(0, 1, b - a + 1)[:, None]
                    chord = points[i] * (1 - t) + points[i + 1] * t
                    short = float(((edge[a : b + 1] - chord) * self.out[a : b + 1]).sum(1).max()) - 0.0005
                    need[i] = max(need[i], short)
                    need[i + 1] = max(need[i + 1], short)

                need[[0, -1]] = 0
                points += self.out[keep] * np.maximum(need, 0)[:, None] * 0.7

            raised.append(points)

        return raised


def hull(line, across, out, lane):
    n = len(line)
    keep = [0]

    for i in range(1, n):
        keep.append(i)

        while len(keep) > 2:
            a, b, c = keep[-3:]
            if lane[a] + (lane[c] - lane[a]) * (b - a) / (c - a) >= lane[b]:
                keep.pop(-2)
            else:
                break

    lane[:] = np.interp(np.arange(n), keep, lane[keep])


class Sheet:
    def __init__(self):
        self.pos, self.nrm, self.uv, self.tone, self.load, self.idx = [], [], [], [], [], []
        self.count = 0

    def add(self, pos, nrm, uv, tone, load, idx):
        self.pos.append(pos)
        self.nrm.append(unit(nrm))
        self.uv.append(uv)
        self.tone.append(np.broadcast_to(np.asarray(tone, float), (len(pos), 2)))
        self.load.append(load)
        self.idx.append(np.asarray(idx) + self.count)
        self.count += len(pos)

    def done(self):
        return {k: np.concatenate(getattr(self, k)) for k in ("pos", "nrm", "uv", "tone", "load", "idx")}


STRIP = 992
LENGTH = 0.6
SPANS = {"web": (0, 384), "lock": (400, 432), "loop": (448, 464), "buckle": (480, 528)}
TILE = {k: (STRIP / 1024 + 0.0005, a / 1024 + 0.0005, 0.9995, b / 1024 - 0.0005) for k, (a, b) in SPANS.items()}


def ribbon(sheet, band, rings, tile, flat=False):
    raised = band.lifted(rings)
    u0, v0, u1, v1 = TILE[tile]
    turns = np.array([fold(band.run[k] / LENGTH) for k in rings])
    sides = [(0, "low"), (0, "top"), (1, "top"), (1, "low")] if not flat else [(0, "top"), (1, "top")]
    pos, nrm, uv, tone, load = [], [], [], [], []

    for r, (k, turn) in enumerate(zip(rings, turns)):
        for side, kind in sides:
            sign = 1 if side else -1
            edge = raised[side][r]
            inset = 0.0022 if kind == "top" and not flat else 0
            high = band.rise[k] if kind == "top" else -0.005
            pos.append(edge - band.across[k] * inset * sign + band.out[k] * high)
            nrm.append(band.out[k] * (1 if kind == "top" else 0.6) + band.across[k] * sign * (0.16 if kind == "top" else 0.8))
            slot = {("low", 0): 0.0, ("top", 0): 0.12, ("top", 1): 0.88, ("low", 1): 1.0}[(kind, side)]
            uv.append((u0 + (u1 - u0) * slot, v0 + (v1 - v0) * turn))
            dim = 1 if flat else np.interp(min(k, len(band.line) - 1 - k) * STEP, (0, 0.045), (0.5, 1))
            dim *= 1 - 0.42 * max(0.0, float(band.out[k][1]))
            tone.append((dim if kind == "top" else 0.45 * dim, ROUGH["web"]))
            load.append(band.loads[side][k])

    wide = len(sides)
    idx = []

    for r in range(len(rings) - 1):
        for c in range(wide - 1):
            a, b = r * wide + c, r * wide + c + 1
            idx += [a, b, a + wide, b, b + wide, a + wide]

    sheet.add(np.array(pos), np.array(nrm), np.array(uv), np.array(tone), np.array(load), idx)


def fold(v):
    v = v % 2

    return v if v <= 1 else 2 - v


def clip(sheet, band, k, size, high, tile):
    along, out, across = band.along[k], band.out[k], band.across[k]
    base = (band.edges[0][k] + band.edges[1][k]) / 2
    a, c = size
    pos, nrm, uv, tone = [], [], [], []
    u0, v0, u1, v1 = TILE[tile]

    for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        for level in (0, 1):
            grow = 1.0 if level == 0 else 0.86
            pos.append(base + along * a * s * grow + across * c * t * grow + out * (high if level else -0.004))
            nrm.append(out * (1.2 if level else 0.2) + along * s * 0.6 + across * t * 0.6)
            q, w = (s * grow * 0.5 + 0.5, t * grow * 0.5 + 0.5)
            uv.append((u0 + (u1 - u0) * w, v0 + (v1 - v0) * q))
            tone.append((1.0 if level else 0.4, ROUGH["clip"]))

    idx = [1, 3, 5, 1, 5, 7]

    for i in range(4):
        j = (i + 1) % 4
        idx += [i * 2, j * 2, i * 2 + 1, j * 2, j * 2 + 1, i * 2 + 1]

    load = (band.loads[0][k] + band.loads[1][k]) / 2
    sheet.add(np.array(pos), np.array(nrm), np.array(uv), tone, np.tile(load, (8, 1)), idx)


class Straps:
    def __init__(self, bodies, seat, name):
        tune = TWEAK[name]
        self.bands = []
        self.chest = None
        middle = seat.middle
        body = bodies[0]
        level = seat.shoulder - 0.16
        over = tune.get("over", 0.135)
        front = tune.get("front", 0.125)
        fits = []

        for side in (-1, 1):
            x0 = STUB[0] * seat.size
            keys = [
                (x0 + 0.01, level, 118, 0),
                (over - 0.006, level, 104, 0),
                (over, level, 90, 0),
                (over + 0.002, level, 74, 0),
                (over, level, 55, 0),
                (front + 0.004, level, 36, 0),
                (front, level, 16, 0),
                (front, level - 0.02, 0, 0),
                (front + 0.004, level - 0.06, 0, 4),
                (front + 0.006, level - 0.10, 0, 18),
                (0.115, level - 0.13, 0, 42),
                (0.09, level - 0.145, 0, 68),
                (0.06, level - 0.15, 0, 92),
                (0.06, level - 0.15, 0, 112),
            ]
            table = curve(keys, 260)
            tilt, swing = np.radians(table[:, 2]), np.radians(table[:, 3])
            start = np.stack((table[:, 0], table[:, 1], np.full(len(table), middle)), 1)
            rays = np.stack((np.sin(swing) * np.cos(tilt), np.sin(tilt), np.cos(swing) * np.cos(tilt)), 1)
            start[:, 0] *= side
            rays[:, 0] *= side
            hit, away, bary = cast(start, rays, body.P, body.torso, True)
            under = cast(start, rays, body.P, body.torso, False)
            low = table[:, 3] > 30
            hit[low], away[low], bary[low] = under[0][low], under[1][low], under[2][low]
            good = hit >= 0
            tri = body.torso[hit]
            share = np.stack((1 - bary.sum(1), bary[:, 0], bary[:, 1]), 1)[..., None]
            facing = unit((body.N[tri] * share).sum(1))
            facing[~good] = rays[~good]
            facing *= np.sign((facing * rays).sum(1, keepdims=True))
            loose = np.zeros(len(table))

            if "tuck" in tune:
                side_on = start.copy()
                side_on[:, 0] = side * tune["tuck"]
                bare = np.flatnonzero((table[:, 2] > 30) & (table[:, 2] < 125))
                _, reach, _ = cast(side_on[bare], rays[bare], body.P, body.torso, True)
                cap = blur(fill_gaps(reach), 8) + 0.45 * np.maximum(0, tune["tuck"] - table[bare, 0])
                ease = np.clip((table[bare, 2] - 30) / 14, 0, 1)
                keep = np.minimum(fill_gaps(away)[bare], cap)
                away[bare] = fill_gaps(away)[bare] * (1 - ease) + keep * ease
                loose[bare] = ease
                facing[bare] = facing[bare] * (1 - ease[:, None]) + unit(rays[bare] + (side * 0.35, 0, 0)) * ease[:, None]

            line = start + rays * drape(fill_gaps(away), tune.get("slack", 9), 0.004)[:, None]
            facing = unit(blur(unit(facing + rays * tune.get("square", 1.0)), tune.get("even", 14)))
            head = seat.place(STUB * (side, 1, 1))
            tail = seat.place(CORNER * (side, 1, 1))
            line = np.vstack((head, line, tail))
            loose = np.r_[loose[0], loose, 0]
            facing = np.vstack((seat.turn[:, 1], facing, unit(np.array((side, 0, -0.6)))))
            both = even(np.hstack((line, facing * 1e-6, loose[:, None] * 1e-6)), STEP)
            line, facing, loose = blur(both[:, :3], 3), both[:, 3:6] * 1e6, both[:, 6] * 1e6
            lock = int(np.argmin(np.abs(line[:, 1] - (level - tune.get("lock", 0.075))) + (line[:, 2] < middle + 0.03) * 9))
            n = len(line)
            pad = np.arange(n) <= lock
            grow = np.clip(np.arange(n) * STEP / 0.07, 0, 1)
            width = np.where(pad, 0.019 + 0.006 * grow, 0.0125)
            rise = np.where(pad, 0.006 + 0.004 * grow, 0.0045)
            soft = np.clip((lock - np.arange(n)) * STEP / 0.03, 0, 1)
            width = np.where(pad, 0.016 + (width - 0.016) * soft, width)
            rise = np.where(pad, 0.006 + (rise - 0.006) * soft, rise)
            high, mid, spread = tune.get("puff", (0, 0, 1))
            puff = high * np.exp(-(((line[:, 1] - level - mid) / spread) ** 4)) * np.clip((line[:, 2] - middle) / 0.03, 0, 1)
            band = Band(bodies, line, facing, width, rise, 4, seat, (0.05, 0.06), loose=loose, puff=puff)
            band.lock = lock
            self.bands.append(band)

        height = level + tune.get("chest", 0.015)
        anchors = []

        for band in self.bands:
            k = int(np.argmin(np.abs(band.line[:, 1] - height) + (band.line[:, 2] < middle + 0.03) * 9))
            band.tie = k
            anchors.append(band.center(k) - band.out[k] * band.rise[k])

        a, b = anchors
        xs = np.linspace(a[0], b[0], int((b[0] - a[0]) / STEP))
        start = np.stack((xs, np.interp(xs, (a[0], b[0]), (a[1], b[1])), np.full(len(xs), middle)), 1)
        _, away, _ = cast(start, np.tile((0.0, 0.0, 1.0), (len(xs), 1)), body.P, body.torso, True)
        line = start.copy()
        line[:, 2] = middle + drape(fill_gaps(away), 6, 0.004)
        line[0], line[-1] = a, b
        hull(line, None, None, line[:, 2])
        line = blur(line, 2)
        facing = np.tile((0.0, 0.0, 1.0), (len(xs), 1))
        slope = np.gradient(line[:, 2], line[:, 0])
        facing[:, 0] = -slope
        self.chest = Band(bodies, line, facing, 0.0105, 0.004, 4, taut=True)

    def near(self):
        sheet = Sheet()

        for band in self.bands:
            ribbon(sheet, band, band.rings(24, (band.lock, band.tie)), "web")
            clip(sheet, band, band.lock, (0.017, 0.019), 0.0125, "lock")
            clip(sheet, band, band.tie, (0.0075, 0.0262), 0.0125, "loop")

        ribbon(sheet, self.chest, self.chest.rings(9), "web")
        clip(sheet, self.chest, len(self.chest.line) // 2, (0.026, 0.0155), 0.012, "buckle")

        return sheet.done()

    def far(self):
        sheet = Sheet()

        for band in self.bands:
            ribbon(sheet, band, band.rings(15), "web", True)

        ribbon(sheet, self.chest, self.chest.rings(5), "web", True)

        return sheet.done()


def seen(body, seat, points, tris, slack=0.004, views=220, size=560):
    turn = np.pi * (3 - np.sqrt(5))
    found = np.zeros(len(tris))
    shifted = seat.place(points) - seat.turn[:, 2] * slack
    both = np.vstack((shifted, body.P))
    mesh = np.vstack((tris, body.T + len(points)))
    center = shifted.mean(0)

    for i in range(views):
        h = 1 - 2 * (i + 0.5) / views
        r = np.sqrt(1 - h * h)
        away = np.array((r * np.cos(i * turn), h, r * np.sin(i * turn)))
        right = unit(np.cross((0.0, 1.0, 0.0), away))
        up = np.cross(away, right)
        q = both - center
        S = np.stack((size / 2 + q @ right * size / 0.62, size / 2 - q @ up * size / 0.62, q @ away), 1)
        Z = np.full((size, size), -1e9)
        I = np.full((size, size), -1)
        fill(S, Z, I, mesh, 0)
        hits = np.bincount(I[I >= 0], minlength=len(mesh))[: len(tris)]
        found = np.maximum(found, hits)

    return found


def library():
    lib = ctypes.CDLL(os.environ.get("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so")))
    lib.meshopt_simplifyWithAttributes.restype = ctypes.c_size_t

    return lib


def reduce(pos, nrm, uv, tris, target):
    idx = tris.astype(np.uint32).ravel()

    if len(idx) <= target * 3:
        return tris

    lib = library()
    pos = np.ascontiguousarray(pos, np.float32)
    attrs = np.ascontiguousarray(np.hstack((nrm, uv)), np.float32)
    weights = np.array((0.4, 0.4, 0.4, 16, 16), np.float32)
    out = np.zeros(len(idx), np.uint32)
    err = ctypes.c_float(0)
    u32, f32 = ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_float)

    for options in (0, 1 << 5):
        n = lib.meshopt_simplifyWithAttributes(out.ctypes.data_as(u32), idx.ctypes.data_as(u32), ctypes.c_size_t(len(idx)), pos.ctypes.data_as(f32), ctypes.c_size_t(len(pos)), ctypes.c_size_t(12), attrs.ctypes.data_as(f32), ctypes.c_size_t(20), weights.ctypes.data_as(f32), ctypes.c_size_t(5), None, ctypes.c_size_t(target * 3), ctypes.c_float(1.0), ctypes.c_uint(options), ctypes.byref(err))

        if n <= target * 3:
            break

    print("simplify", len(idx) // 3, "->", n // 3, "error", err.value)

    return out[:n].reshape(-1, 3).astype(np.int64)


class Pack:
    def __init__(self, path):
        self.doc, self.blob = read(path)
        prim = self.doc["meshes"][0]["primitives"][0]
        at = prim["attributes"]
        self.P, self.N, self.U = (raw(self.doc, self.blob, at[k]).astype(float) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
        self.T = raw(self.doc, self.blob, prim["indices"]).astype(np.int64).reshape(-1, 3)
        images = self.doc.get("images")
        self.image = view_bytes(self.doc, self.blob, images[0]["bufferView"]) if images else None


def trim(source, target, faint):
    pack = Pack(source)
    best = np.zeros(len(pack.T))

    for name in NAMES:
        body = Body(CAST / f"{name}.glb")
        best = np.maximum(best, seen(body, Seat(body, name), pack.P, pack.T))

    found = best > faint
    print(source, len(pack.T), "seen", int(found.sum()))
    pack.T = reduce(pack.P, pack.N, pack.U, pack.T[found], target)

    return pack


def grain(rng, h, w, size):
    coarse = rng.random((h // size + 3, w // size + 3))
    im = Image.fromarray(np.uint8(coarse * 255)).resize((w, h), Image.BICUBIC)

    return np.asarray(im, float) / 255 - 0.5


def web_art():
    rng = np.random.default_rng(7)
    a, b = SPANS["web"]
    h, w = b - a, 32
    y, x = np.mgrid[0:h, 0:w]
    d = np.minimum(x, w - 1 - x)
    tone = np.full((h, w), 58.0)
    tone[d <= 2] = 34
    tone[d == 3] = 46
    tone[d == 4] = 86
    tone[d == 5] = 62
    pad = (d >= 6) & (d <= 9)
    tone[pad] = 50 + 7 * ((x + y) % 2)[pad]
    stitch = (d == 7) & (y % 6 < 4)
    tone[stitch] = 118
    tone[(d == 7) & (y % 6 >= 4)] = 36
    tone[d == 10] = 27
    band = d >= 11
    ribs = np.where((y + np.abs(x - 15.5).astype(int)) % 4 < 2, 80, 60)
    tone[band] = ribs[band]
    tone[d == 11] = 94
    tone *= 0.86 + 0.30 * grain(rng, h, w, 24) + 0.22 * grain(rng, h, w, 7)
    tint = np.array((1.0, 0.955, 0.985))

    return np.clip(tone[..., None] * tint, 0, 255)


def clip_art(kind):
    rng = np.random.default_rng(11)
    a, b = SPANS[kind]
    h, w, k = b - a, 32, 4
    im = Image.new("RGB", (w * k, h * k), (30, 27, 30))
    d = ImageDraw.Draw(im)
    metal, dark, edge = (150, 138, 134), (24, 22, 25), (205, 194, 188)

    def box(x0, y0, x1, y1, fill, r=1.0):
        d.rounded_rectangle((x0 * k, y0 * k, x1 * k - 1, y1 * k - 1), r * k, fill)

    if kind == "lock":
        box(0, 0, w, h, (92, 84, 83), 3)
        box(1, 1, w - 1, h - 2, metal, 3)
        box(1.5, 1, w - 1.5, 2.2, edge, 1)
        for y0, y1 in ((6, 12), (19, 25)):
            box(4, y0, w - 4, y1, dark, 1.5)
            box(5, y0 + 2, w - 5, y1, (66, 62, 65), 1)
            box(4, y1, w - 4, y1 + 0.8, edge, 0.4)
    elif kind == "loop":
        box(0, 0, w, h, (40, 37, 41), 2)
        box(1, 1.5, w - 1, h - 1.5, (74, 69, 73), 2)
        box(2, 1.5, w - 2, 2.7, (140, 131, 130), 0.5)
        box(6, 7, w - 6, 9, (34, 31, 35), 0.8)
    else:
        box(0, 0, w, h, (36, 33, 37), 4)
        box(1, 1, w - 1, h - 1, (72, 67, 71), 4)
        box(2.5, 1, w - 2.5, 2.2, (150, 140, 138), 0.6)
        box(1, 21.5, w - 1, 23, dark, 0.3)
        box(1, 23, w - 1, 24, (138, 129, 128), 0.3)
        box(9, 26, w - 9, 43, (48, 44, 48), 2)
        box(10, 27, w - 10, 28, (128, 120, 119), 0.4)
        for x0 in (2, w - 6):
            box(x0, 7, x0 + 4, 19, dark, 1)
            box(x0, 19, x0 + 4, 19.8, (128, 120, 119), 0.3)
        box(12, 6, w - 12, 17, (92, 86, 89), 1)

    art = np.asarray(im.resize((w, h), Image.BOX), float)

    return np.clip(art * (1 + 0.16 * grain(rng, h, w, 6))[..., None], 0, 255)


def paint(jpeg):
    base = Image.open(io.BytesIO(jpeg))
    strip = np.asarray(base.convert("RGB"), float)[:, STRIP:].copy()
    strip[:] = (40, 37, 41)

    for kind, (a, b) in SPANS.items():
        art = web_art() if kind == "web" else clip_art(kind)
        strip[a:b] = art
        strip[max(0, a - 8) : a] = art[:1]
        strip[b : b + 8] = art[-1:]

    with tempfile.TemporaryDirectory(dir=os.environ.get("HARNESS_TMP")) as folder:
        whole, patch, out = (os.path.join(folder, n) for n in ("a.jpg", "b.jpg", "c.jpg"))
        Path(whole).write_bytes(jpeg)
        Image.fromarray(np.uint8(np.round(strip))).save(patch, "JPEG", qtables=base.quantization, subsampling=subsampling(base))
        subprocess.run(["jpegtran", "-optimize", "-copy", "none", "-drop", f"+{STRIP}+0", patch, "-outfile", out, whole], check=True)

        return Path(out).read_bytes()


def subsampling(image):
    first = image.layer[0]

    return {(1, 1): 0, (2, 1): 1, (2, 2): 2}[(first[1], first[2])]


def write_pack(path, pack, name, image=None):
    lib = library()
    idx = pack.T.astype(np.uint32).ravel()
    out = np.zeros_like(idx)
    u32 = ctypes.POINTER(ctypes.c_uint32)
    lib.meshopt_optimizeVertexCache(out.ctypes.data_as(u32), idx.ctypes.data_as(u32), ctypes.c_size_t(len(idx)), ctypes.c_size_t(len(pack.P)))
    used, first, remap = np.unique(out, return_index=True, return_inverse=True)
    order = np.argsort(first)
    place = np.empty(len(order), int)
    place[order] = np.arange(len(order))
    used = used[order]
    idx = place[remap.ravel()].astype(np.uint16)
    parts = [pack.P[used].astype("<f4"), pack.N[used].astype("<f4"), pack.U[used].astype("<f4"), idx]
    blob, views = b"", []

    for i, part in enumerate(parts):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": part.nbytes, "target": 34963 if i == 3 else 34962})
        blob += part.tobytes()
        blob += b"\0" * (-len(blob) % 4)

    count = len(used)
    acc = [{"bufferView": i, "componentType": 5126, "count": count, "type": t} for i, t in enumerate(("VEC3", "VEC3", "VEC2"))]
    acc[0] |= {"min": parts[0].min(0).tolist(), "max": parts[0].max(0).tolist()}
    acc.append({"bufferView": 3, "componentType": 5123, "count": len(idx), "type": "SCALAR"})
    skin = {"metallicFactor": 0.28, "roughnessFactor": 0.66}
    prim = {"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}
    doc = {"asset": {"version": "2.0", "generator": "ironflare harness.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}], "meshes": [{"primitives": [prim]}], "accessors": acc, "bufferViews": views, "materials": [{"pbrMetallicRoughness": skin}]}

    if image is not None:
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(image)})
        blob += image + b"\0" * (-len(image) % 4)
        skin["baseColorTexture"] = {"index": 0}
        doc |= {"images": [{"bufferView": 4, "mimeType": "image/jpeg"}], "samplers": [{"magFilter": 9729, "minFilter": 9987}], "textures": [{"sampler": 0, "source": 0}]}

    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    head = struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob))
    Path(path).write_bytes(head + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)

    return len(idx) // 3


def four(load):
    joints = np.argsort(-load, axis=1)[:, :4]
    share = np.take_along_axis(load, joints, 1)
    share = share / share.sum(1, keepdims=True) * 255
    whole = np.floor(share)

    for row, left in zip(whole, share - whole):
        for i in np.argsort(-left)[: int(round(255 - row.sum()))]:
            row[i] += 1

    return joints.astype(np.uint8), whole.astype(np.uint8)


def pack_part(part):
    joints, weights = four(part["load"])
    out = struct.pack("<HH", len(part["pos"]), len(part["idx"]))

    for values, kind in (
        (part["pos"] * 8192, "<i2"),
        (part["nrm"] * 127, "i1"),
        (part["uv"] * 65535, "<u2"),
        (part["tone"] * 255, "u1"),
        (joints, "u1"),
        (weights, "u1"),
        (part["idx"], "<u2"),
    ):
        out += np.round(values).astype(kind).tobytes()

    return out


def fitted(name):
    bodies = [Body(CAST / f"{name}{kind}.glb") for kind in ("", ".phone")]
    seat = Seat(bodies[0], name)

    return bodies, seat, Straps(bodies, seat, name)


def write_straps(path, shade, rough):
    out = b"DFH1" + struct.pack("<ff", shade, rough)

    for name in NAMES:
        _, seat, straps = fitted(name)
        frame = seat.frame()
        joints, weights = four(seat.load[None])
        near, far = straps.near(), straps.far()
        print(f"{name}: near {len(near['idx']) // 3} far {len(far['idx']) // 3}")
        out += frame.astype("<f4").tobytes() + joints.tobytes() + weights.tobytes() + pack_part(near) + pack_part(far)

    Path(path).write_bytes(out)
    print(path, len(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path)
    ap.add_argument("--out", type=Path, default=CAST)
    ap.add_argument("--shade", type=float, default=1.0)
    ap.add_argument("--rough", type=float, default=ROUGH["pack"])
    args = ap.parse_args()

    if args.source:
        near = trim(args.source / "jetpack.glb", NEAR - STRAPS[0], 2)
        far = trim(args.source / "jetpack.lod.glb", FAR - STRAPS[1], 12)
        print("pack near", write_pack(args.out / "jetpack.glb", near, "Jetpack", paint(near.image)))
        print("pack far", write_pack(args.out / "jetpack.lod.glb", far, "Jetpack LOD"))

    write_straps(args.out / "harness.bin", args.shade, args.rough)


if __name__ == "__main__":
    main()
