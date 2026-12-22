"""Fit the Forest Camp models to the forest_surfaces.py atlas.

Usage: python forest_realism.py source_model_directory output_model_directory
The source is the kit as committed in 888d5542 (git archive 888d5542 src/client/assets/props/forest).
Never feed the output back in: the material of a face is read from its old atlas cell.
Triangles, positions, vertex order and the AO sidecars stay as they are.
"""
import argparse
import json
import struct
import sys
import zlib
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'islandkit'))
from harbour import accessor, components
from forest_surfaces import CELLS, CHARTS, SIZE
from forest_canvas import tent
from forest_wear import WORN, settle, wear

OLD = ('cedar', 'silver', 'bark', 'end', 'shake', 'hardware', 'granite', 'stone',
       'linen', 'olive', 'rust', 'pane', 'leaf', 'fern', 'deck', 'boards')
BOARDED = {'ranger', 'hiproof', 'washhouse', 'woodshed', 'outhouse'}
LOGGED = {'logcabin', 'porch', 'leanto', 'woodshed', 'cordwood', 'firewood'}
GRAY = {'dock', 'bridge', 'fence', 'rack', 'sign', 'lantern', 'kiosk', 'lights'}
ROCKS = {'rock', 'boulder', 'spire', 'stone'}
TIMBER = {'cedar', 'silver', 'post', 'slat', 'shake', 'deck', 'boards', 'linen'}
MODELS = ('aframe', 'barrel', 'bench', 'boulder', 'bridge', 'cooler', 'cordwood', 'dock', 'dome', 'fallen',
          'fence', 'fern', 'firepit', 'firewood', 'hiproof', 'kiosk', 'lantern', 'leanto', 'lights', 'lily',
          'logcabin', 'lookout', 'outhouse', 'porch', 'rack', 'ranger', 'rock', 'roots', 'sign', 'spire',
          'stone', 'stump', 'table', 'toadstool', 'tripod', 'washhouse', 'well', 'woodshed')


def old_material(texel):
    u, v = texel.mean(0)

    if u >= 512:
        return 'roof_cedar' if v < 256 else 'roof_metal'

    name = OLD[int(u // 128) + 4 * int(v // 128)]

    if name == 'deck':
        return 'white' if abs(v - 448) < 5 and abs(u - 320) < 3 else 'post' if 430 < v < 446 else 'deck'

    if name == 'hardware':
        return 'cooler' if v < 182 else 'slat' if v < 206 else 'steel' if v < 220 else 'seam'

    return name


def welded(points, indices):
    key = np.round(points * 1000).astype(np.int64)
    _, weld = np.unique(key, axis=0, return_inverse=True)
    weld = weld.ravel()
    label = np.empty(weld.max() + 1, int)

    for i, group in enumerate(components(weld[indices], weld.max() + 1)):
        label[group] = i

    return weld, label[weld]


def chance(*values):
    return zlib.crc32(np.asarray(values, float).round(3).tobytes()) / 2 ** 32


def place(chart, s, t):
    x, y, w, h = CHARTS[chart]

    return np.column_stack((x + .5 + np.clip(s, 0, 1) * (w - 1), y + .5 + np.clip(t, 0, 1) * (h - 1)))


def strip(chart, row, s, t, rows=4):
    x, y, w, h = CELLS[chart]
    size = h / rows

    return np.column_stack((x + 4.5 + np.clip(s, 0, 1) * (w - 9), y + size * row + .6 + np.clip(t, 0, 1) * (size - 1.2)))


def window(values, length, seed):
    span = np.ptp(values)
    share = min(span / length, 1)

    return (values - values.min()) / max(span, 1e-6) * share + (1 - share) * seed


def unit(values):
    return (values - values.min()) / max(np.ptp(values), 1e-6)


def fold(groups, values, length):
    best, phase = 1e9, 0

    for trial in np.linspace(0, length, 24, endpoint=False):
        lost = 0

        for g in groups:
            low, high = values[g].min() + trial, values[g].max() + trial
            cell = np.floor((low + high) / 2 / length) * length
            lost += (max(cell - low, 0) + max(high - cell - length, 0)) * (high - low)

        if lost < best:
            best, phase = lost, trial

    out = np.zeros(len(values))

    for g in groups:
        v = values[g] + phase
        cell = np.floor((v.min() + v.max()) / 2 / length)
        local = v - cell * length

        if cell % 2:
            local = length - local

        if np.ptp(local) > length:
            local = unit(local) * length
        elif local.min() < 0:
            local -= local.min()
        elif local.max() > length:
            local -= local.max() - length

        out[g] = local / length

    return out


class Part:
    def __init__(self, points, normals):
        self.center = (points.min(0) + points.max(0)) / 2
        spread = np.ptp(points, axis=0)
        axes = np.eye(3)
        aligned = (np.abs(normals).max(1) > .985).mean()

        if aligned < .5 and len(points) > 6:
            offset = points - points.mean(0)
            _, vectors = np.linalg.eigh(offset.T @ offset)
            axes = vectors[:, ::-1].T
            level = np.array([0, 1.0, 0])
            side = np.cross(axes[0], level)

            if np.linalg.norm(side) > .2:
                side /= np.linalg.norm(side)
                axes = np.array([axes[0], side, np.cross(side, axes[0])])

            spread = np.ptp(points @ axes.T, axis=0)

        order = np.argsort(-spread, kind='stable')
        self.axes, self.size = axes[order], spread[order]
        self.vertical = abs(self.axes[0][1]) > .7

    def local(self, points):
        return (points - self.center) @ self.axes.T


def tone(color, strength=.24, lift=.80, tint=(1, 1, 1)):
    rgb = color / 255
    level = rgb @ [.27, .6, .13]
    hue = rgb / np.maximum(level, .03)[:, None]

    return np.clip(level[:, None] ** lift * (1 + strength * (np.clip(hue, .5, 1.6) - 1)) * tint, 0, 1) * 255


def soften(points, normals, weld, triangles, blend):
    face = points[triangles]
    cross = np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0])
    total = np.zeros((weld.max() + 1, 3))

    for corner in range(3):
        np.add.at(total, weld[triangles[:, corner]], cross)

    smooth = total[weld] / np.maximum(np.linalg.norm(total[weld], axis=1, keepdims=True), 1e-9)
    mixed = normals * (1 - blend) + smooth * blend

    return mixed / np.maximum(np.linalg.norm(mixed, axis=1, keepdims=True), 1e-9)


def rock_uv(points, normals, groups, scale):
    tex = np.zeros((len(points), 2))
    sides = [[], [], []]

    for g in groups:
        n = np.abs(normals[g].mean(0)) * [1, .82, 1]
        sides[int(np.argmax(n))].append(g)

    for axis, (a, b) in enumerate(((2, 1), (0, 2), (0, 1))):
        if not sides[axis]:
            continue

        s = fold(sides[axis], points[:, a] + axis * .37, scale)
        t = fold(sides[axis], -points[:, b] + axis * .61, scale)

        for g in sides[axis]:
            tex[g] = place('rock', s[g], t[g])

    return tex


def around(local, groups):
    angle = np.arctan2(local[:, 2], local[:, 1])
    radius = np.median(np.hypot(local[:, 1], local[:, 2]))
    out = np.zeros(len(local))

    for g in groups:
        middle = np.arctan2(np.sin(angle[g]).mean(), np.cos(angle[g]).mean())
        out[g] = middle + (angle[g] - middle + np.pi) % (2 * np.pi) - np.pi

    return out, radius


def bark_uv(part, points, normals, groups, along=1.9, wide=1.15):
    local = part.local(points)
    angle, radius = around(local, groups)
    s = fold(groups, local[:, 0], along)
    t = fold(groups, angle * max(radius, .09), wide)
    tex = np.zeros((len(points), 2))

    for g in groups:
        tex[g] = place('bark', s[g], t[g])

    return tex


def cap_uv(points, normal, center=None, radius=None, turn=0.0):
    axis = np.eye(3)[int(np.argmin(np.abs(normal)))]
    a = np.cross(normal, axis)
    a /= max(np.linalg.norm(a), 1e-6)
    b = np.cross(normal, a)
    middle = points.mean(0) if center is None else center
    x, y = (points - middle) @ a, (points - middle) @ b
    reach = radius or max(np.hypot(x, y).max(), 1e-4)
    c, s = np.cos(turn), np.sin(turn)
    tx, ty, w, h = CHARTS['end']

    return np.column_stack((tx + w / 2 + (x * c - y * s) / reach * (w / 2 - 1), ty + h / 2 + (x * s + y * c) / reach * (h / 2 - 1)))


def facet_axes(p, n):
    flat = p - p.mean(0)
    flat = flat - np.outer(flat @ n, n)
    _, vectors = np.linalg.eigh(flat.T @ flat)
    long = vectors[:, 2]

    return flat @ long, flat @ np.cross(n, long)


def timber(name, part, p, n, seed, old):
    local = part.local(p)
    facing = np.abs(part.axes @ n)
    L, W, T = part.size
    side = int(np.argmax(facing))
    chart = 'silver' if name in GRAY else 'beam'

    if side == 0 and L > 2.2 * W:
        if min(W, T) < .02:
            return strip(chart, int(seed * 4), local[:, 1] * 0, unit(local[:, 2])), 1

        s, t = window(local[:, 1], .5, .5), window(local[:, 2], .5, .5)

        return place('end', .30 + s * .4, .30 + t * .4), .78

    cross = 2 if side == 1 else 1
    across = local[:, cross]
    run = local[:, 0] if side != 0 else local[:, 1 if cross == 2 else 2]
    long, short = facet_axes(p, n)

    if np.ptp(long) > .7 and np.ptp(long) > 2.2 * np.ptp(short) and np.ptp(run) < .9 * np.ptp(long):
        run, across, L = long, short, np.ptp(long)

    span = np.ptp(across)
    height = p[:, 1]

    if name in BOARDED and T < .3 and W > .24 and L > .3 and abs(n[1]) < .4 and p[:, 1].max() < 3.6:
        flat = np.array([np.ptp(p[:, 0]), np.ptp(p[:, 2])])
        wide = p[:, 0] if flat[0] > flat[1] else p[:, 2]

        if .2 < np.ptp(wide) < .52 and np.ptp(height) > .15:
            return strip('wall', int(seed * 4), (height - .3) / 3.1, unit(wide)), 1

    if name in BOARDED | LOGGED | {'aframe', 'lookout'} and T < .1 and part.vertical and W > .28 and side == 2:
        boards = 4 if W > .8 else 2
        first = 0 if boards == 4 else 2 * int(seed * 2)
        x, y, w, h = CELLS['wall']

        return np.column_stack((x + 5 + unit(height) * (w - 10), y + 32 * first + 1 + unit(wide_of(p)) * (32 * boards - 2))), 1

    if name in ('bridge', 'dock') and .15 < span < .9:
        aged = np.array([.90, .95, 1.06]) * (.80 + .30 * chance(seed, 5))
        end = unit(run) if chance(seed, 9) > .5 else 1 - unit(run)

        return strip('wall', int(chance(seed, 6) * 4), end, unit(across)), aged

    if span > .42:
        s = window(run, 5.2, seed)
        t = unit(across) * min(span / 1.9, 1)

        return place('deck', s, t), 1

    if old == 'deck' and span > .3:
        return place('deck', window(run, 5.2, seed), unit(across) * .3), 1

    reach = max(np.ptp(run) / max(L, 1e-6), 0)
    s = unit(run) if L > 1.0 and reach > .85 else window(run, 2.6, .15 + .7 * seed)
    s = 1 - s if chance(seed, 9) > .5 else s

    return strip(chart, int(chance(seed, side) * 4), s, unit(across) if span > .03 else across * 0 + .45), 1


def gore(p):
    x, y, w, h = CHARTS['olive']
    middle = p.mean(0)
    sector = np.floor(np.arctan2(middle[2], middle[0]) / (np.pi / 6))
    turn = np.arctan2(p[:, 2], p[:, 0]) / (np.pi / 6) - sector
    turn = (turn + 6) % 12 - 6
    turn = np.where(np.hypot(p[:, 0], p[:, 2]) < .05, .5, np.clip(turn, 0, 1))
    half = int(sector) % 2
    light = 232 - 118 * np.exp(-p[:, 1] / .16)

    return np.column_stack((x + half * 60 + 1 + turn * 57, y + np.clip(1 - p[:, 1] / 1.61, 0, 1) * (h - 1))), np.repeat(light[:, None], 3, 1)


def icebox(part, p, n):
    x, y, w, h = CHARTS['cooler']
    across = p[:, 0] if abs(n[2]) > .5 or abs(n[1]) > .5 else p[:, 2]
    face = np.abs(n).max() > .9

    if part.size[0] < .5:
        return place('steel', unit(across) * .1 + .16, unit(-p[:, 1]) * .5 + .3), np.full((len(p), 3), 120.0)

    if p[:, 1].min() > .38:
        if n[1] > .8:
            s, t = (p[:, 0] + .47) / .94, (p[:, 2] + .31) / .58
        else:
            s, t = unit(across), .02 + .10 * unit(-p[:, 1])

        light = 228 if n[1] > -.5 else 90

        return np.column_stack((x + 81 + np.clip(s, 0, 1) * (w - 82), y + np.clip(t, 0, 1) * (h - 1))), np.full((len(p), 3), light)

    half = .44 if abs(n[2]) > .5 else .26
    s = .5 + across / (2 * half) * .98 if face else np.full(len(p), .015)
    light = 236 - 105 * np.exp(-p[:, 1] / .05)

    return np.column_stack((x + np.clip(s, 0, 1) * 77, y + np.clip(1 - p[:, 1] / .41, 0, 1) * (h - 1))), np.repeat(light[:, None], 3, 1)


def wide_of(p):
    return p[:, 0] if np.ptp(p[:, 0]) > np.ptp(p[:, 2]) else p[:, 2]


def log_uv(part, p, n, seed):
    local = part.local(p)
    down = np.array([0, -1.0, 0])
    v = (p - part.center) - np.outer((p - part.center) @ part.axes[0], part.axes[0])
    v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)
    lift = np.arccos(np.clip(v @ down, -1, 1)) / np.pi

    if np.ptp(lift) < .08:
        lift = lift.mean() + (unit(local[:, 1] + local[:, 2]) - .5) * .30

    s = unit(local[:, 0]) if np.ptp(local[:, 0]) > 2 else window(local[:, 0], 3.4, seed)
    s = 1 - s if chance(seed, 2) > .5 else s

    return place('log0' if chance(seed, 1) < .5 else 'log1', s, .04 + .92 * lift)


def roof_uv(name, material, p, n, seed, slope):
    x, h, z = p.T
    cross_x = name == 'aframe' or (name in ('hiproof', 'lookout') and abs(n[0]) > abs(n[2]))
    along, across = (z, x) if cross_x else (x, z)

    if n[1] < -.3 and np.ptp(along) > 1 and np.ptp(across) > .6:
        return place('deck', window(along, 9.0, .5), unit(across) if np.ptp(across) > 2.6 else unit(across) * .7), .92

    if material == 'roof_metal':
        s = .5 + along / 10.9
        t = (slope[0] - h) / (slope[0] - slope[1])

        return place('metal', s, .02 + .96 * np.clip(t, 0, 1)), 1

    fall = np.hypot(np.ptp(h), np.ptp(across))
    s = .5 + along / 9.2

    if fall > .8:
        return place('shake', s, unit(-h) * min(fall / 3.5, 1)), 1

    row = int(np.round((h.max() * 7.3 + (across.mean() > 0) * 3))) % 6
    s = s if row % 2 else 1 - s
    edge = unit(-h) if np.ptp(h) > .02 else unit(np.abs(across))

    return place('shake', (s + chance(row) * .16) % 1 if np.ptp(s) < .8 else s, (row + .03 + .94 * edge * np.clip(fall / .4, .1, 1)) / 6), 1


def stone_uv(part, p, n, seed):
    side = int(np.argmax(np.abs(n)))
    a, b = ((2, 1), (0, 2), (0, 1))[side]
    s, t = p[:, a], -p[:, b]

    if max(np.ptp(s), np.ptp(t)) > 1.0:
        if side == 1:
            return place('block', window(s, 3.0, seed), window(t, 3.0, seed)), .95

        return place('fieldstone', window(s, 2.6, seed) if np.ptp(s) < 2.6 else unit(s), window(t, 1.9, .1)), 1

    s = window(s, .5, seed) if np.ptp(s) < .12 else unit(s) if np.ptp(s) > .3 else window(s, .55, seed)
    t = window(t, .5, chance(seed, 5)) if np.ptp(t) < .12 else unit(t) if np.ptp(t) > .22 else window(t, .5, chance(seed, 5))

    if chance(seed, 6) > .5:
        s = 1 - s

    return place('block', s, t), 1


def remap(texel, old, new):
    x, y = {'olive': (128, 256), 'rust': (256, 256), 'pane': (384, 256), 'linen': (0, 256), 'fern': (128, 384), 'leaf': (0, 384)}[old]

    return place(new, (texel[:, 0] - x - 4.5) / 119, (texel[:, 1] - y - 4.5) / 119)


def fit(name, points, normals, texel, color, indices):
    weld, label = welded(points, indices)
    triangles = indices.reshape(-1, 3)
    groups = components(indices, len(points))
    out, shade, turned = texel.copy(), color.copy(), normals.copy()
    owned = {}
    sheets = [points[g, 1] for g in groups if old_material(texel[g]) == 'roof_metal' and np.ptp(points[g, 1]) > .8]
    slope = (max(h.max() for h in sheets), min(h.min() for h in sheets)) if sheets else None

    for g in groups:
        owned.setdefault(label[g[0]], []).append(g)

    if name in ROCKS:
        turned = soften(points, normals, weld, triangles, .62)
    elif name == 'toadstool':
        turned = soften(points, normals, weld, triangles, .85)
    elif name in ('fallen', 'stump', 'roots', 'cordwood', 'firewood'):
        kept = np.zeros(len(points), bool)

        for g in groups:
            kept[g] = old_material(texel[g]) == 'end'

        turned = np.where(kept[:, None], normals, soften(points, normals, weld, triangles, .8))

    for key, members in owned.items():
        inside = np.concatenate(members)
        part = Part(points[inside], normals[inside])
        seed = chance(*part.center.round(1), *part.size.round(1))
        kinds = {id(g): old_material(texel[g]) for g in members}
        value = .90 + .20 * chance(seed, 7)
        cool = chance(seed, 8)
        tint = value * np.array([1.02 - .05 * cool, 1, .97 + .07 * cool])
        L, W, T = part.size
        round_log = name in LOGGED and T > .2 and T / max(W, 1e-6) > .8 and L > .3 and not part.vertical and 'end' in kinds.values()
        barks = [g for g in members if kinds[id(g)] == 'bark']

        if name == 'stump' and 'end' in kinds.values() and not part.vertical:
            part.axes = np.array([[0, 1.0, 0], [1.0, 0, 0], [0, 0, 1.0]])
            part.size = np.ptp(points[inside], axis=0)[[1, 0, 2]]

        if barks:
            mapped = bark_uv(part, points, normals, barks)

        if name in ROCKS:
            mapped = rock_uv(points, normals, members, float(np.clip(np.ptp(points[inside], axis=0).max() * 1.02, 1.2, 4.2)))

        for g in members:
            kind, p, n = kinds[id(g)], points[g], normals[g].mean(0)
            n = n / max(np.linalg.norm(n), 1e-6)
            level = color[g, :3].mean()

            if name in ROCKS:
                out[g] = mapped[g]
                shade[g, :3] = tone(color[g, :3], .55, .80, (1.0, 1.0, 1.0))
            elif kind == 'bark':
                out[g] = mapped[g]
                shade[g, :3] = tone(color[g, :3], .1, .75, tint)
            elif kind == 'end':
                turn = seed * 6.28

                if name == 'stump':
                    caps = [q for q in groups if old_material(texel[q]) == 'end']
                    ring = points[max(caps, key=lambda q: np.ptp(points[q][:, 0]))]
                    out[g] = cap_uv(p, np.array([0, 1.0, 0]), np.array([ring[:, 0].mean(), 0, ring[:, 2].mean()]) * [1, 0, 1] + [0, p[:, 1].mean(), 0], .5)
                elif max(np.ptp(p, axis=0)) < .05:
                    out[g] = place('end', np.full(len(g), .4), np.full(len(g), .42))
                else:
                    circle = part.center + part.axes[0] * ((p.mean(0) - part.center) @ part.axes[0])
                    centered = L > 1.4 * W and abs(part.axes[0] @ n) > .8
                    out[g] = cap_uv(p, n, circle if centered else None, None, turn)

                shade[g, :3] = tone(color[g, :3], .1, .7, tint)
            elif kind in ('roof_cedar', 'roof_metal'):
                out[g], dim = roof_uv(name, kind, p, n, seed, slope)
                shade[g, :3] = tone(color[g, :3], .1, .8) * dim
            elif kind in ('white', 'deck') and level < 62:
                out[g] = CHARTS['white'][0] + 3, CHARTS['white'][1] + 20

                if name == 'firepit' and L > .3:
                    local = part.local(p)
                    out[g] = place('char', unit(local[:, 0]), window(local[:, 1] + local[:, 2], .3, seed))
                    shade[g, :3] = tone(color[g, :3], .1, .35)
            elif kind == 'white' and name in ('fallen', 'stump', 'roots'):
                out[g] = place('moss', window(p[:, 0], 1.1, seed), window(p[:, 2] + p[:, 1], 1.1, seed))
                shade[g, :3] = tone(color[g, :3], .1, .45)
            elif kind == 'white':
                out[g] = CHARTS['white'][0] + 3, CHARTS['white'][1] + 20
            elif kind in ('granite', 'stone'):
                out[g], dim = stone_uv(part, p, n, seed)
                shade[g, :3] = tone(color[g, :3], .2, .8, value) * dim
            elif name == 'dome' and kind == 'olive':
                out[g], shade[g, :3] = gore(p)
            elif name == 'dome' and kind == 'rust':
                out[g] = remap(texel[g], 'rust', 'rust')
                shade[g, :3] = color[g, :3] * (1 - .55 * np.exp(-p[:, 1:2] / .10)) * [.84, .90, .94]
            elif kind in ('olive', 'rust', 'pane', 'leaf', 'fern'):
                out[g] = remap(texel[g], kind, kind)

                if kind == 'pane' and max(L, W) > .3:
                    out[g] = place('pane', unit(wide_of(p)), unit(-p[:, 1]))
            elif name == 'cooler':
                out[g], shade[g, :3] = icebox(part, p, n)
            elif kind == 'cooler':
                out[g] = place('cooler', (texel[g, 0] - 132.5) / 119, (texel[g, 1] - 132.5) / 47)
            elif kind == 'steel':
                out[g] = place('steel', (texel[g, 0] - 132.5) / 119, (texel[g, 1] - 212.5) / 7)
            elif kind == 'seam':
                out[g] = place('steel', (texel[g, 0] - 132.5) / 119, .35 + .2 * (texel[g, 1] - 228) / 24)
                shade[g, :3] = np.clip(color[g, :3] * [.50, .66, .58], 0, 255)
            elif name == 'toadstool':
                out[g] = remap(texel[g], 'linen', 'linen')
                shade[g, :3] = color[g, :3] * [.74, .66, .62]
            elif name == 'roots' and kind == 'linen':
                out[g] = place('bark', window(p[:, 0], 1.6, seed), window(p[:, 1] + p[:, 2], 1.0, seed))
                shade[g, :3] = tone(color[g, :3], .1, 1, (.80, .68, .56))
            elif name == 'rack' and kind == 'linen' and L > 2:
                run = (p[:, 0] - points[:, 0].min()) / np.ptp(points[:, 0])
                out[g] = strip('silver', int(chance(*p.mean(0)) * 4), run, unit(p[:, 1] + .3 * p[:, 2]))
                shade[g, :3] = tone(color[g, :3], .55, .62) * (.80 + .30 * chance(*p.mean(0).round(1), 3)) * (1.12 if n[1] > .5 else 1)
            elif kind == 'linen' and name in ('leanto', 'rack', 'cooler', 'lantern', 'lights', 'dome', 'kiosk'):
                out[g] = remap(texel[g], 'linen', 'linen')
            elif kind == 'boards' and name == 'kiosk' and p[:, 1].max() < 2.03:
                out[g] = place('map', .02 + .96 * (p[:, 0] + .72) / 1.44, .02 + .96 * (1.98 - p[:, 1]) / .90)
                shade[g, :3] = 238
            elif name == 'dome' and kind in TIMBER and W > .3:
                out[g] = CHARTS['white'][0] + 3, CHARTS['white'][1] + 20
                shade[g, :3] = 40, 39, 34
            elif name == 'tripod' and kind == 'linen':
                out[g] = place('char', window(p[:, 0] + p[:, 2], .5, seed), window(-p[:, 1], .5, .5))
                shade[g, :3] = tone(color[g, :3], .1, .30)
            elif name == 'sign' and W > .16 and T < .12:
                local = part.local(p)
                wide = np.ptp(local[:, 1]) > .1 and np.ptp(local[:, 0]) > .3
                out[g] = strip('wall', int(seed * 4), unit(local[:, 0]), unit(local[:, 1]) if wide else local[:, 1] * 0 + .3)
                shade[g, :3] = tone(color[g, :3], 0, .5, (1.0, 1.03, 1.10))
            elif kind == 'post':
                out[g], dim = timber(name, part, p, n, seed, kind)
                shade[g, :3] = tone(color[g, :3], 0, .32, tint)
            elif round_log:
                out[g] = log_uv(part, p, n, seed)
                shade[g, :3] = tone(color[g, :3], .1, .55, tint)
            elif kind in TIMBER:
                out[g], dim = timber(name, part, p, n, seed, kind)
                shade[g, :3] = tone(color[g, :3], .1, .55, tint) * dim * (.94 if name == 'fence' else 1)
            else:
                raise ValueError(f'{name}: no rule for {kind}')

    return out, shade, turned


def pieces(points, normals, texel, indices):
    _, label = welded(points, indices)
    owned, kinds = {}, {}

    for g in components(indices, len(points)):
        owned.setdefault(label[g[0]], []).append(g)
        kinds[g[0]] = old_material(texel[g])

    parts = []

    for members in owned.values():
        inside = np.concatenate(members)
        part = Part(points[inside], normals[inside])
        seed = chance(*part.center.round(1), *part.size.round(1))
        parts.append((part, inside, seed, {kinds[g[0]] for g in members}))

    return parts, list(owned.values()), kinds


def convert(source, output):
    name = source.name.split('.')[0]
    data = bytearray(source.read_bytes())
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + size])
    part, = doc['meshes'][0]['primitives']
    points, normals, uv, color = (accessor(doc, data, 28 + size, part['attributes'][k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'))
    indices = accessor(doc, data, 28 + size, part['indices']).ravel().astype(int)
    texel = uv.astype(float) / 65535 * SIZE
    placed, facing = points.astype(float), normals.astype(float)

    if name in WORN:
        parts, members, kinds = pieces(placed, facing, texel, indices)
        placed, facing = settle(name, placed, facing, parts, placed.min(0), placed.max(0))
        points[:] = placed

    tex, shade, turned = fit(name, placed, facing, texel, color.astype(float), indices)

    if name in WORN:
        shade = wear(name, shade, placed, facing, parts, members, kinds)

    assert np.all(tex >= 0) and np.all(tex <= SIZE), source
    uv[:] = np.rint(tex * 65535 / np.array(SIZE))
    color[:, :3] = np.minimum(np.rint(np.clip(shade[:, :3], 0, 255) / 4) * 4, 255)
    normals[:] = turned

    if name == 'hiproof':
        roof = 2.58 + 1.49 * np.minimum(4.87 - np.abs(points[:, 0]), np.minimum(2.38 - points[:, 2], 2.56 + points[:, 2])) - .05

        for g in components(indices, len(points)):
            if old_material(texel[g]) in ('cedar', 'shake') and points[g, 1].max() < 3.4:
                points[g, 1] = np.where(points[g, 1] > 2.9, np.minimum(points[g, 1], roof[g]), points[g, 1])

    output.write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)

    for arg in ('source', 'output'):
        parser.add_argument(arg, type=Path)

    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error('Choose a separate output directory')

    args.output.mkdir(parents=True, exist_ok=True)

    for name in MODELS:
        for path in sorted(args.source.glob(name + '.glb')) + sorted(args.source.glob(name + '.lod*.glb')):
            convert(path, args.output / path.name)

    for name in ('tent', 'walltent'):
        for path in sorted(args.source.glob(name + '.glb')) + sorted(args.source.glob(name + '.lod*.glb')):
            tent(path, args.output / path.name)
