import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import zlib

import numpy as np
from PIL import Image

import fr_atlas
import fr_laps
from fr_atlas import BASE, GUTTER, LANES, OLD, RECT, SIZE
from harbour import accessor, components

ROOT = fr_atlas.ROOT
PROPS = fr_laps.PROPS
SKIP = ("sage", "tumbleweed")
FIXED = ("strata", "rock", "ore", "ribs", "pear", "bark", "endgrain", "lantern", "neutral", "pane", *fr_atlas.SIGNS)
COLOURED = ("wood", "cream", "red")
PLAIN = ("teal", "pig", "timber", "deck", "shutter")
ACROSS = 300.
ALONG = 208.
NATURE = ("cactus", "saguaro", "pear", "deadtree", "drift", "gravel", "mesa_0", "mesa_1", "mesa_2", "pillar", "rock_0", "rock_1", "rock_2", "rock_3", "rock_4", "spoil")
STILL = ("neutral", "shake", "tin", "lantern", *fr_atlas.SIGNS)
STEP = {"wood": .09, "teal": .08, "cream": .06, "red": .08, "pig": .1, "timber": .08, "masonry": .08, "ashlar": .07, "adobe": .02}
ROUND = ("pole", "lantern", "deadtree")
STAVED = ("barrel",)


def shipped(path):
    return subprocess.run(["git", "show", f"{BASE}:{path}"], cwd=ROOT, check=True, capture_output=True).stdout


def inner(cell):
    x, y, w, h = RECT[cell]

    return x + GUTTER, y + GUTTER, w - 2 * GUTTER, h - 2 * GUTTER


def lanes(cell):
    x, y, w, _ = inner(cell)
    tops = np.cumsum((0, *LANES[cell][:-1]))

    return [(cell, x, y + top, w, high) for top, high in zip(tops, LANES[cell])]


POOL = lanes("pig")[:2] + lanes("deck") + lanes("timber")
FOOT = lanes("pig")[2:]
LONG, SPAN = ([lane] for lane in lanes("siding"))
LAPS, LAP_FOOT = lanes("teal")[:3], lanes("teal")[3:]
CLEAN = {cell: [lanes(cell)[k] for k in (0, 3, 4, 5, 6)] for cell in COLOURED}


def owner(uv):
    for name, (x, y, w, h) in OLD.items():
        if x <= uv[0] < x + w and y <= uv[1] < y + h:
            return name

    raise ValueError(f"no cell at {uv}")


class Dice:
    def __init__(self, point, salt):
        self.state = zlib.crc32(np.int32(np.rint(np.asarray(point) * 25)).tobytes() + salt.encode())

    def number(self):
        self.state = (self.state * 1103515245 + 12345) & 0x7fffffff

        return (self.state >> 8) / (0x7fffff + 1)

    def pick(self, items):
        return items[int(self.number() * len(items))]


class Sheet:
    def __init__(self, page):
        self.page = page
        self.old = {name: fr_atlas.old_mean(fr_atlas.shipped(), name) for name in OLD}

    def mean(self, x, y, w, h):
        x, y, w, h = (int(round(v)) for v in (x, y, w, h))

        return self.page[y:y + max(h, 1), x:x + max(w, 1)].reshape(-1, 3).mean(0)


def plane(points):
    middle = points.mean(0)
    _, _, axes = np.linalg.svd(points - middle, full_matrices=False)

    return middle, axes[:2]


def rectangle(flat, grain):
    rays = np.arange(0, np.pi, np.pi / 60)
    rays = np.column_stack((np.cos(rays), np.sin(rays)))
    hull = flat[np.unique(np.concatenate((np.argmax(flat @ rays.T, 0), np.argmin(flat @ rays.T, 0))))]
    edges = hull[:, None] - hull[None]
    angles = np.append(np.arctan2(edges[..., 1], edges[..., 0]).ravel(), np.arctan2(grain[1], grain[0]))
    angles = np.unique(np.round(angles % (np.pi / 2), 4))
    boxes = np.array([np.ptp(hull @ [np.cos(a), np.sin(a)]) * np.ptp(hull @ [-np.sin(a), np.cos(a)]) for a in angles])
    lean = np.array([max(abs(np.cos(a) * grain[0] + np.sin(a) * grain[1]), abs(np.cos(a) * grain[1] - np.sin(a) * grain[0])) for a in angles])
    tight = boxes < boxes.min() * 1.05 + 1e-9
    best = angles[tight][np.argmax(lean[tight])]

    return np.array([[np.cos(best), np.sin(best)], [-np.sin(best), np.cos(best)]])


class Part:
    def __init__(self, points, uv, cell):
        self.points = points
        middle, axes = plane(points)
        flat = (points - middle) @ axes.T
        design = np.column_stack((flat, np.ones(len(flat))))
        fit, *_ = np.linalg.lstsq(design, uv, rcond=None)
        grain = fit[:2, 0] / max(np.linalg.norm(fit[:2, 0]), 1e-9)
        turn = rectangle(flat, grain)
        spread = np.ptp(flat @ turn.T, axis=0)
        pull = np.abs(turn @ grain)
        first = int(np.argmax(pull))
        aspect = max(spread) / max(min(spread), 1e-6)

        if cell in COLOURED + ("timber", "deck", "strap") and aspect > 1.5:
            first = int(np.argmax(spread))

        along, across = turn[first], turn[1 - first]
        world = across @ axes

        if abs(world[1]) > .1:
            across = -across if world[1] > 0 else across
        elif fit[:2, 1] @ across < 0:
            across = -across

        if fit[:2, 0] @ along < 0:
            along = -along

        self.along, self.across = along @ axes, across @ axes
        s, t = points @ self.along, points @ self.across
        self.s, self.t = s - s.min(), t - t.min()
        self.length, self.width = max(np.ptp(s), 1e-5), max(np.ptp(t), 1e-5)
        self.centre = (points.max(0) + points.min(0)) / 2


def board(part, choices, dice, plain, bare=False, foot=0):
    need = part.width * ACROSS
    length = part.length * ALONG * (.5 if choices is SPAN else 1)

    if part.width > .29 and len(choices) > 1 and choices is not LAPS:
        rows = choices if choices is not POOL else dice.pick((POOL[:2], POOL[2:5]))
        target = part.width * ACROSS
        spans = []

        for a in range(len(rows)):
            for b in range(a + 1, len(rows)):
                high = rows[b][2] + rows[b][4] - rows[a][2]
                spans.append((abs(np.log(high / target)), a, b))

        close = min(spans)[0]
        _, a, b = dice.pick([x for x in spans if x[0] < close + .12])
        cell, x, top, wide, _ = rows[a]
        high = rows[b][2] + rows[b][4] - top
        inset = .6
    else:
        ranked = sorted(choices, key=lambda lane: abs(np.log(lane[4] / max(need, 24))))
        near = abs(np.log(ranked[0][4] / max(need, 24)))
        cell, x, top, wide, high = dice.pick([lane for lane in ranked if abs(np.log(lane[4] / max(need, 24))) < near + .3])
        inset = .6

        if plain or need < .5 * high:
            room = high - 13 - need
            top += 6 + max(room, 0) * dice.number()
            high = min(need, high - 13)
            inset = 0

    if choices in (LAPS, LAP_FOOT):
        length = part.length * 110

    if length >= wide * .97 or wide < 600 and length > wide * .8:
        start, reach = 0, wide
    else:
        spare = wide - length
        reach = length
        start = dice.pick((0, spare)) if wide < 600 and not plain else spare * dice.number()
        start = np.clip(start, 34, max(spare - 34, 34)) if bare else start

    u = part.s / part.length
    turn = dice.number() < .5

    if foot:
        start, turn = 0, foot < 0

    u = 1 - u if turn else u
    v = part.t / part.width

    return x + start + u * reach, top + inset + v * (high - 2 * inset), (x, top, wide, high)


def pane_of(cell, part, dice, along, across, flip=True):
    x, y, w, h = inner(cell)
    reach, high = min(part.length * along, w), min(part.width * across, h)
    left, top = x + (w - reach) * dice.number(), y + (h - high) * dice.number()
    u = part.s / part.length
    u = 1 - u if flip and dice.number() < .5 else u

    return left + u * reach, top + part.t / part.width * high, (x, y, w, h)


COURSES = (62, 56, 62, 60, 58, 62)
CUTS = ((0, 104, 232, 330, 488), (0, 72, 178, 304, 410, 488), (0, 128, 226, 356, 488),
        (0, 92, 204, 300, 404, 488), (0, 142, 258, 372, 488), (0, 82, 196, 292, 392, 488))
STONES = [(low, sum(COURSES[:row]), high - low, COURSES[row]) for row, cuts in enumerate(CUTS) for low, high in zip(cuts[:-1], cuts[1:])]


def stone(part, dice):
    x, y, w, h = inner("masonry")
    aspect = part.length / part.width

    if part.width < .13 and part.length < 3 or part.width < .3 and 1.25 <= part.length < 3 or aspect >= 4 and part.length < 1.25:
        left, top, wide, high = dice.pick(fr_atlas.STONES[:2])
        reach, need = min(part.length * 170, wide - 14), min(part.width * 230, high - 16)
        x, y, w, h = inner("ashlar")
        left += 7 + (wide - 14 - reach) * dice.number()
        top += 7 + (high - 16 - need) * dice.number()

        return x + left + part.s / part.length * reach, y + top + part.t / part.width * need, (x, y, w, h)

    if part.width < .13:
        return pane_of("masonry", part, dice, 170, 170)

    if part.length < 1.25 and .7 < aspect < 4:
        ranked = sorted(STONES, key=lambda s: abs(np.log(s[2] / s[3] / aspect)))
        left, top, wide, high = dice.pick(ranked[:7])
        u = part.s / part.length
        u = 1 - u if dice.number() < .5 else u

        return x + left + u * wide, y + top + part.t / part.width * high, (x, y, w, h)

    rows = int(np.clip(round(part.width / .27), 1, 6))
    first = int(dice.number() * (7 - rows))
    top, high = sum(COURSES[:first]), sum(COURSES[first:first + rows])
    reach = min(part.length * 200, w)
    left = (w - reach) * dice.number()
    u = part.s / part.length

    return x + left + u * reach, y + top + part.t / part.width * high, (x, y, w, h)


def ashlar(part, dice):
    x, y, w, h = inner("ashlar")
    aspect = part.length / part.width
    faces = [(x + a, y + b, c, d) for a, b, c, d in fr_atlas.STONES] + [inner("block")]

    if aspect > 5 and part.width > .1:
        left, top, wide, high = x, y + 116 * int(dice.number() * 2), w, 116
    else:
        ranked = sorted(faces, key=lambda f: abs(np.log(f[2] / f[3] / aspect)))
        left, top, wide, high = dice.pick(ranked[:3 if aspect < 1.75 else 2])

    if part.width < .1:
        need = max(part.width * 230, 3)
        top, high = top + 14 + (high - 28 - need) * dice.number(), need
        left, wide = left + 8, wide - 16

    u = part.s / part.length
    u = 1 - u if dice.number() < .5 else u
    lane = inner("block") if left < x or left >= x + w or top > y + h else (x, y, w, h)

    return left + u * wide, top + part.t / part.width * high, lane


def shingle(part, dice):
    x, y, w, h = inner("shake")
    lane = h // 5

    if part.width < .12:
        need = max(part.width * 210, 3)
        top, high = y + lane * int(dice.number() * 3) + lane - 8 - need, need
        left, wide = x, w
    else:
        row = int(round(part.centre[1] / .11)) + int(part.across[0] > 0) * 2 + int(part.across[2] > 0)
        dense = part.length > 5.4
        top, high = y + lane * (row % 3 if dense else 3 + row % 2), lane
        wide = min(w, w * part.length / (9.8 if dense else 4.6))
        left = x + (w - wide) * (row * .37 % 1)

    u = part.s / part.length
    u = 1 - u if int(round(part.centre[1] / .11)) % 5 in (1, 2) else u

    return left + u * wide, top + part.t / part.width * high, (x, y, w, h)


def sheetmetal(part, dice):
    x, y, w, h = inner("tin")
    tilt = abs(part.along[1])

    if part.length < 1.5 or tilt < .12:
        return pane_of("tin", part, dice, 130, 170)

    down = -np.sign(part.along[1]) * part.along
    side = np.cross(down, [0, 1, 0])
    side = side / max(np.linalg.norm(side), 1e-6)
    drop = part.points @ down
    drop = (drop - drop.min()) / part.length
    reach = part.points @ side * 108
    middle = (reach.max() + reach.min()) / 2
    fold = np.floor(middle / w)
    local = reach - fold * w
    local = w - local if int(fold) % 2 else local
    local = np.clip(local, -6, w + 6)

    return x + local, y + drop * h, (x, y, w, h)


def rib(part_points, dice):
    x, y, w, h = inner("ribs")
    middle, axes = plane(part_points)
    flat = part_points - middle
    first = int(abs(axes[1][1]) >= abs(axes[0][1]))
    down, side = axes[first], axes[1 - first]
    down = -down if down[1] > 0 else down
    s, t = flat @ side, flat @ down
    s, t = (s - s.min()) / max(np.ptp(s), 1e-6), (t - t.min()) / max(np.ptp(t), 1e-6)
    wide = w // 4
    drop = np.ptp(part_points[:, 1])
    reach = 1 if drop > .3 else max(drop / .5, .12)
    steep = drop > .5 * max(np.ptp(flat, axis=0).max(), 1e-6)
    low, span = (.02, .96) if steep else (.2, .6)

    return x + wide * (int(dice.number() * 4) + low + s * span), y + h * t * reach, (x, y, w, h)


VIEWS = ("sky_b", "sky_a", "dark_a", "sky_c", "sky_a", "dark_a", "sky_d", "dark_b", "sky_b")


def window(points, dice):
    x, y, w, h = inner("pane")
    wide, high = w // 3, h // 2
    index = fr_atlas.PANES.index(dice.pick(VIEWS))
    side = points[:, 0] if np.ptp(points[:, 0]) > np.ptp(points[:, 2]) else points[:, 2]
    s = (side - side.min()) / max(np.ptp(side), 1e-6)
    t = (points[:, 1].max() - points[:, 1]) / max(np.ptp(points[:, 1]), 1e-6)
    s = 1 - s if dice.number() < .5 else s

    return x + index % 3 * wide + 1.5 + s * (wide - 3), y + index // 3 * high + 1.5 + t * (high - 3), (x, y, w, h)


def fixed(uv, cell):
    ox, oy, ow, oh = OLD[cell]
    x, y, w, h = inner(cell)
    u = np.clip((uv[:, 0] - ox - 6) / (ow - 12), -.02, 1.02)
    v = np.clip((uv[:, 1] - oy - 6) / (oh - 12), -.02, 1.02)

    return x + u * w, y + v * h, (x, y, w, h)


def footing(part):
    if abs(part.along[1]) < .85 or part.points[:, 1].min() > .42 or part.length < .7:
        return 0

    return 1 if part.along[1] > 0 else -1


def lapped(name, part):
    return name.startswith("house_") and abs(part.along[1]) < .05 and abs(part.across[1]) > .9 and .2 < part.width < .5 and part.length > .3 and np.ptp(part.points @ np.cross(part.along, [0, 1, 0])) > .02


def lay(name, points, uv, cell, sheet):
    if cell == "pane":
        return *window(points, Dice((points.max(0) + points.min(0)) / 2, name.split(".")[0])), cell

    if cell == "ribs":
        return *rib(points, Dice((points.max(0) + points.min(0)) / 2, "ribs")), cell

    if cell in FIXED or cell == "adobe" and name.startswith("drift"):
        return *fixed(uv, cell), cell

    part = Part(points, uv, cell)
    dice = Dice(part.centre, f"{name.split('.')[0]}{cell}")
    foot = footing(part)

    if cell in PLAIN or cell == "wood" and part.length > 4.2 and part.width < .4:
        if cell == "shutter" and part.width > .3:
            x, y, w, h = inner("shutter")
            u = part.s / part.length

            return x + u * w, y + part.t / part.width * h, (x, y, w, h), "shutter"

        if cell != "wood" and lapped(name, part):
            return *board(part, LAP_FOOT if part.points[:, 1].min() < .3 else LAPS, dice, False), "lap"

        if part.width > .29 and part.length < 4.2:
            choices = FOOT if foot else POOL
        elif part.length > 2.5 and part.width < .6:
            choices = SPAN if part.length > 7.4 else LONG
        else:
            choices = FOOT if foot else POOL

        return *board(part, choices, dice, name.startswith(ROUND), name.startswith(STAVED), foot), "pool"

    if cell in COLOURED:
        level = abs(part.along[1]) < .3 and abs(part.across[1]) > .5
        low = part.points[:, 1].min()
        choices = CLEAN[cell]

        if level and name.startswith("house_") and part.length > .5 and low < .75:
            grimy = lanes(cell)
            choices = grimy[1:3] if part.width > .29 and low < .3 else grimy[2:3] if low < .3 else grimy[1:2]

        return *board(part, choices, dice, name.startswith(ROUND)), cell

    if cell in ("masonry", "ashlar") and name.startswith(("house_0", "house_4")) and part.length > 3 and .36 < part.width < .6:
        return *pane_of("adobe", part, dice, 150, 150), "mortar"

    if cell == "masonry":
        u, v, lane = stone(part, dice)

        return u, v, lane, "ashlar" if lane == inner("ashlar") else cell

    if cell == "ashlar":
        return *ashlar(part, dice), cell

    if cell == "shake":
        return *shingle(part, dice), cell

    if cell == "tin":
        return *sheetmetal(part, dice), cell

    scale = {"iron": (190, 190), "adobe": (150, 150), "canvas": (500, 500), "strap": (200, 300)}[cell]

    return *pane_of(cell, part, dice, *scale), cell


def quiet(rgba, chosen, keep=.07):
    if not chosen.any():
        return

    paint = rgba[chosen, :3].astype(float)
    level = np.maximum(paint @ fr_atlas.LUMA, 1)[:, None]
    hue = paint.sum(0) / level.sum()
    mixed = level * (hue * (1 - keep) + paint / level * keep)
    rgba[chosen, :3] = np.rint(mixed * np.minimum(1, 255 / mixed.max(1))[:, None])


def rays(count=26):
    k = np.arange(count) + .5
    up = np.sqrt(1 - k / count)
    turn = k * np.pi * (3 - 5 ** .5)
    flat = np.sqrt(1 - up * up)

    return np.column_stack((np.cos(turn) * flat, np.sin(turn) * flat, up))


RAYS = rays()


def contact(pos, normal, indices, groups, reach=.75):
    tri = pos[indices.reshape(-1, 3)]
    low, high = tri.min(1), tri.max(1)
    shade = np.zeros(len(pos))

    for ids in groups:
        middle = pos[ids].mean(0)
        near = ((low < pos[ids].max(0) + reach) & (high > pos[ids].min(0) - reach)).all(1)
        close, lows, highs = tri[near], low[near], high[near]

        for k in ids:
            n = normal[k] / max(np.linalg.norm(normal[k]), 1e-6)
            helper = np.array([0., 1, 0]) if abs(n[1]) < .9 else np.array([1., 0, 0])
            a = np.cross(helper, n)
            a /= np.linalg.norm(a)
            b = np.cross(n, a)
            away = middle - pos[k]
            origin = pos[k] + away * min(.04 / max(np.linalg.norm(away), 1e-6), .3) + n * .012
            hit = ((lows < origin + reach) & (highs > origin - reach)).all(1)

            if not hit.any():
                continue

            v0, v1, v2 = close[hit].transpose(1, 0, 2)
            beam = RAYS @ np.stack((a, b, n))
            e1, e2, s = v1 - v0, v2 - v0, origin - v0
            p = np.cross(beam[:, None], e2[None])
            det = (p * e1).sum(2)
            inv = np.where(np.abs(det) > 1e-10, 1 / np.where(np.abs(det) > 1e-10, det, 1), 0)
            u = (p * s).sum(2) * inv
            q = np.cross(s, e1)
            v = (beam @ q.T) * inv
            t = (q * e2).sum(1) * inv
            t = np.where((u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4) & (inv != 0), t, reach)
            shade[k] = np.clip(1 - t.min(1) / reach, 0, 1).mean()

    return shade


def close(pos, normal, groups, cells):
    boards = []

    for ids in groups:
        q, n = pos[ids], normal[ids].mean(0)
        size = np.ptp(q, axis=0)
        deep = 0 if abs(n[0]) > .99 else 2 if abs(n[2]) > .99 else None

        if deep is None or cells[ids[0]] not in ("pig", "timber", "wood", "shutter") or size[deep] > .002 or size[1] < .25:
            continue

        wide = 2 - deep

        if .08 < size[wide] < .62:
            boards.append((ids, deep, wide, np.sign(n[deep]), q[:, deep].mean(), q[:, wide].min(), q[:, wide].max(), q[:, 1].min(), q[:, 1].max()))

    moves = []

    for a, first in enumerate(boards):
        for second in boards[a + 1:]:
            step = (first[4] - second[4]) * first[3]

            if first[1] != second[1] or first[3] != second[3] or not .004 < abs(step) < .03 or min(first[8], second[8]) - max(first[7], second[7]) < .15:
                continue

            for one, two in ((first, second), (second, first)):
                if abs(one[6] - two[5]) < .003:
                    moves += [(one, one[6], .03 if one is (first if step > 0 else second) else .07), (two, two[5], -.03 if two is (first if step > 0 else second) else -.07)]

    for (ids, _, wide, *_), edge, shift in moves:
        at = ids[np.abs(pos[ids, wide] - edge) < .001]
        pos[at, wide] = edge + shift

    return len(moves)


WELDS = {
    "house_0": (
        ((-4.47, 6.169, -5.57), (-4.24, 6.171, 5.22), 1, 6.148), ((4.24, 6.169, -5.57), (4.47, 6.171, 5.22), 1, 6.148),
        ((2.29, 6.169, -3.31), (2.91, 6.171, -2.69), 1, 6.13),
    ),
    "house_1": (((-2.501, 4.34, 3.84), (-2.499, 5.51, 3.90), 0, -2.33), ((2.499, 4.34, 3.84), (2.501, 5.51, 3.90), 0, 2.33)),
    "house_4": (
        ((3.619, 2.94, 4.057), (3.621, 4.16, 4.059), 0, 3.63), ((-3.621, 2.94, 4.057), (-3.619, 4.16, 4.059), 0, -3.63),
        ((3.627, 2.94, 4.049), (3.629, 4.16, 4.051), 2, 4.06), ((-3.629, 2.94, 4.049), (-3.627, 4.16, 4.051), 2, 4.06),
        ((3.619, 2.94, -4.859), (3.621, 4.16, -4.857), 0, 3.63), ((-3.621, 2.94, -4.859), (-3.619, 4.16, -4.857), 0, -3.63),
        ((3.627, 2.94, -4.851), (3.629, 4.16, -4.849), 2, -4.86), ((-3.629, 2.94, -4.851), (-3.627, 4.16, -4.849), 2, -4.86),
        ((-2.51, 4.14, 4.037), (2.51, 5.41, 4.039), 2, 4.056),
    ),
}


def weld(pos, name):
    count = 0

    for low, high, axis, value in WELDS.get(name.split(".")[0], ()):
        hit = ((pos >= np.array(low) - 1e-3) & (pos <= np.array(high) + 1e-3)).all(1)
        pos[hit, axis] = value
        count += int(hit.sum())

    return count


def rework(name, data, sheet):
    house = name.startswith("house_")

    if house:
        fr_laps.laps(data)
    elif name.split(".")[0] in fr_laps.STREET:
        fr_laps.weathered(data)

    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    primitive, = doc["meshes"][0]["primitives"]
    attrs = primitive["attributes"]
    pos, normal, rgba, tex = (accessor(doc, data, length + 28, attrs[key]) for key in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
    indices = accessor(doc, data, length + 28, primitive["indices"])
    full = 65535 if tex.dtype == np.uint16 else 1
    uv = tex.astype(float) * 1024 / full
    fresh = np.zeros_like(uv)
    means = {}
    cells = np.array([owner(point) for point in uv])
    groups = [np.asarray(ids) for ids in components(indices, len(pos))]
    points, facing = pos.astype(float), normal.astype(float)
    built = name.split(".")[0] not in NATURE
    shade = contact(points, facing, np.asarray(indices).ravel(), groups) if built else np.zeros(len(pos))

    if house:
        for cell in ("ashlar", "masonry"):
            quiet(rgba, cells == cell)

    for cell in np.unique(cells):
        shade[cells == cell] = np.clip(shade[cells == cell] - np.median(shade[cells == cell]) * .85, 0, 1)

    moved = close(pos, facing, groups, cells) + weld(pos, name) if house else 0

    for ids in groups:
        cell = owner(uv[ids].mean(0))
        u, v, lane, kind = lay(name, points[ids], uv[ids], cell, sheet)
        fresh[ids] = np.column_stack((u, v))
        tint = rgba[ids, :3].astype(float)

        if kind in ("pool", "shutter", "ashlar", "mortar", "lap"):
            key = tuple(np.rint(lane).astype(int))
            means[key] = means[key] if key in means else sheet.mean(*key)
            tint = tint * sheet.old[cell] / means[key] * (.9 if kind == "mortar" else 1)

        if cell == "pane":
            tint[:] = 255
        elif built and cell not in STILL:
            size = np.ptp(points[ids], axis=0)

            if kind == "lap":
                rise = (points[ids, 1] - points[ids, 1].min()) / max(size[1], 1e-6)
                tint = tint * ((1.14 - .16 * rise) / (1.08 - .44 * rise))[:, None]

            step = Dice((points[ids].max(0) + points[ids].min(0)) / 2, "value").number() * 2 - 1
            tint = tint * (1 + STEP.get(cell, .06) * step) * (1 - .5 * shade[ids])[:, None]
            grounded = points[ids, 1].min() < .4 and size[1] < 1.2

            if grounded:
                cover = (.8 if kind == "lap" else .5) * np.clip(1.1 - points[ids, 1] / .6, 0, 1)[:, None]
                base = sheet.old[cell] if cell in COLOURED + ("masonry", "adobe", "canvas", "iron", "strap") else means.get(tuple(np.rint(lane).astype(int)), sheet.old[cell])
                settled = np.clip(fr_atlas.DUST / base, 0, 1.15) * 205 * (1 - .5 * shade[ids])[:, None]
                tint = tint * (1 - cover) + settled * cover

        rgba[ids, :3] = np.rint(np.clip(tint * np.minimum(1, 255 / np.maximum(tint.max(1), 1))[:, None], 0, 255))

    fresh = np.clip(fresh / SIZE, 0, 1) * full
    tex[:] = np.rint(fresh) if full > 1 else fresh

    return len(pos), len(indices.ravel()) // 3, moved


def main():
    parser = argparse.ArgumentParser(description="Lay every Frontier kit part on the 2048 px sheet at an even density.")
    parser.add_argument("atlas", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sheet = Sheet(np.asarray(Image.open(args.atlas).convert("RGB"), float))

    for path in sorted((ROOT / PROPS).glob("*.glb")):
        if path.name.split(".")[0] in SKIP:
            continue

        data = bytearray(shipped(f"{PROPS}/{path.name}"))
        size = len(data)
        vertices, triangles, moved = rework(path.name[:-4], data, sheet)
        assert len(data) == size
        (args.output / path.name).write_bytes(data)
        print(f"{path.name:24} {vertices:6} vertices {triangles:6} triangles {moved:4} edges closed")


if __name__ == "__main__":
    main()
