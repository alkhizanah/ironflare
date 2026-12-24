"""Lay the bark tile of forest_bark.py along the grain of the Forest Camp logs.

Usage: python forest_unwrap.py source_directory output_directory
Every log tube is found by its ring and side numbers from forest_logs.py. Only TEXCOORD_0 and
COLOR_0 change, and the thin discs on the cut faces, whose rims showed as grey lines, sink into the log.
Moss faces carry the relief class of the bark cell (finish.zig, rust) in their colour alpha, because ferns
use the same corner of their own sheet.
"""
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'islandkit')]

import forest_bark
from forest_logs import LOGS
from forest_settle import Prop, cell
from forest_surfaces import CELLS

SHIFT = {'fallen': (.245, .058, .026), 'stump': (-.015, .069, .027), 'roots': (-.085, .069, .141), 'tripod': (-.01, .021, -.213)}
LONG, ROUND = forest_bark.W / 2, forest_bark.H / 2
BARK = np.array(CELLS['bark'][:2]) + 4
MOSS = np.array(CELLS['moss'][:2]) + 4
END = np.array(CELLS['end'][:2]) + 64
GROUPS = {
    ('fallen', 'trunk'): ((0, 3, 6, 9), (3, 6, 9, 12, 13)),
    ('fallen', 'stub'): ((0,), (0, 5)),
    ('fallen', 'root'): ((0,), (0, 3, 5)),
    ('stump', 'body'): ((0,), (0, 3, 6, 10)),
    ('stump', 'root'): ((0,), (0, 3, 5)),
    ('roots', 'limb'): ((0, 2), (0, 3, 6)),
    ('tripod', 'pole'): ((0,), (0, 5)),
}
TONE = {'fallen': 168, 'stump': 166, 'roots': 166, 'tripod': 150, 'cordwood': 166, 'firewood': 166}
COOL = np.array([.96, .99, 1.05])
FACE = np.array([190, 184, 176.])
RELIEF = 253
TUFTS = {(1, 6), (1, 7), (4, 6), (4, 7), (7, 6), (11, 7), (1, 9), (4, 9), (8, 9), (11, 9)}


def welded(prop):
    _, key = np.unique(np.round(prop.points / .004).astype(int), axis=0, return_inverse=True)
    key = key.ravel()
    parent = np.arange(key.max() + 1)

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]

        return a

    for a, b, c in key[prop.index.reshape(-1, 3)]:
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)

    return np.array([root(k) for k in key])


def runs(tube, name):
    steps = np.linalg.norm(np.diff(tube.path, axis=0), axis=1)
    starts, turns = GROUPS[name, tube.name]
    reach = [(a + b) / 2 for a, b in zip(tube.radii, tube.radii[1:])]
    laps = tube.sides / 3 if tube.name == 'trunk' else len(turns) - 1
    rate = [ROUND * laps / (2 * np.pi * r) for r in reach] if tube.name != 'pole' else [LONG / 1.9] * len(steps)
    out = []

    for a, b in zip(starts, starts[1:] + (len(steps),)):
        size = steps[a:b] * rate[a:b]
        total = size.sum()
        full = b < len(steps) or total > LONG
        size = size * (LONG / total) if full else size
        out.append((a, b, np.concatenate(([0], np.cumsum(size)))))

    return out, turns


def along(prop, tube, name, group):
    rows, turns = runs(tube, name)
    count = len(tube.path)
    grid = tube.points.reshape(-1, 3)
    label = ((prop.points[group][:, None] - grid[None]) ** 2).sum(-1).argmin(1)
    ring, side = label // tube.sides, label % tube.sides

    if np.ptp(ring) == 0:
        return False

    if np.ptp(side) > tube.sides / 2:
        side = np.where(side < tube.sides / 2, side + tube.sides, side)

    if side.mean() < turns[0]:
        side = side + tube.sides

    a, b, reach = next((r for r in rows if r[0] <= ring.mean() <= r[1] and ring.min() >= r[0] and ring.max() <= r[1]), next(r for r in rows if r[0] <= ring.mean() <= r[1]))
    u = np.interp(ring, np.arange(a, b + 1), reach)
    c, d = next((x, y) for x, y in zip(turns, turns[1:]) if x <= side.mean() <= y or y == turns[-1])
    v = np.clip((side - c) / max(d - c, 1), 0, 1) * ROUND

    if (name, tube.name) == ('fallen', 'trunk') and d - c == 1:
        v = v / 3

    if tube.name == 'pole':
        v = v / 2

    at = BARK + np.column_stack((u, v))

    if (name, tube.name) == ('fallen', 'trunk') and (ring.min(), side.min()) in TUFTS:
        inside = np.array([u - forest_bark.CUT[0] / 2, v - forest_bark.CUT[1] / 2]).T

        if inside.min() >= -1 and inside.max() <= forest_bark.MOSSY / 2 + 1:
            at = MOSS + inside
            prop.color[group, 3] = RELIEF

    prop.texel[group] = at
    middle = np.array([np.interp(r, range(count), tube.path[:, k]) for k in range(3) for r in ring]).reshape(3, -1).T
    out = prop.points[group] - middle
    up = out[:, 1] / np.maximum(np.linalg.norm(out, axis=1), 1e-6)
    ground = np.clip(prop.points[group][:, 1] / .16, 0, 1)
    prop.paint[group] = (TONE[name] * np.interp(up, [-1, -.3, .3, 1], [.62, .84, 1, 1.1]) * (.72 + .28 * ground))[:, None] * COOL

    return True


def billets(prop, joined):
    for k in np.unique(joined):
        mine = np.flatnonzero(joined == k)
        p = prop.points[mine]

        if np.ptp(p[:, 2]) < .4 or np.ptp(p[:, 0]) > .4 or np.ptp(p[:, 1]) > .4:
            continue

        seed = zlib.crc32(np.round(p.mean(0) * 20).astype(np.int64).tobytes())
        middle = (p.min(0) + p.max(0)) / 2
        sides = 5 if prop.name == 'cordwood' else 6
        front = p[p[:, 2] > middle[2]]
        turn = np.arctan2(front[:, 1] - middle[1], front[:, 0] - middle[0])
        start = turn[0]
        rate = 2 * ROUND / (2 * np.pi * .137) / 2
        long = np.ptp(p[:, 2]) * rate
        begin = seed % 97 / 97 * (LONG - long)

        for g in prop.islands:
            if joined[g[0]] != k or np.ptp(prop.points[g][:, 2]) < .1:
                continue

            q = prop.points[g]
            side = (np.arctan2(q[:, 1] - middle[1], q[:, 0] - middle[0]) - start) / (2 * np.pi) * sides % sides
            side = np.round(side)
            side = side % sides

            if np.ptp(side) > sides / 2:
                side = np.where(side < sides / 2, side + sides, side)

            prop.texel[g] = BARK + np.column_stack((begin + (q[:, 2] - p[:, 2].min()) * rate, side / sides * ROUND))
            up = (q[:, 1] - middle[1]) / .137
            prop.paint[g] = (TONE[prop.name] * (.86 + .28 * (seed // 97 % 89) / 89) * np.interp(up, [-1, -.3, .5, 1], [.55, .8, 1, 1.08]))[:, None] * COOL


def lump(prop, mine):
    for g in prop.islands:
        if not mine[g[0]]:
            continue

        p, n = prop.points[g], np.abs(prop.normals[g].mean(0))
        flat = p[:, [0, 2]] if n[1] > .75 else np.column_stack((p[:, 1], p[:, 2] if n[0] > n[2] else p[:, 0]))
        at = flat * 170
        room = np.array([LONG, ROUND])
        at -= np.floor(at.mean(0) / room) * room
        at -= np.maximum(at.max(0) - room, 0)
        prop.texel[g] = BARK + np.maximum(at, 0)


def faces(prop, discs):
    for axis, plane, middle, reach in discs:
        for g in prop.islands:
            q, n = prop.points[g], prop.normals[g].mean(0)

            if np.abs(q[:, axis] - plane).max() > .04:
                continue

            flat = [k for k in range(3) if k != axis]
            arm = (q[:, flat] - middle) / reach

            if np.hypot(*arm.T).max() > 1.25:
                continue

            prop.texel[g] = END + arm * 46
            prop.paint[g] = FACE


def finish(path, output):
    prop = Prop(path)
    name = prop.name
    joined = welded(prop)

    if name in ('cordwood', 'firewood'):
        billets(prop, joined)
        prop.save(output / path.name)

        return

    tubes = LOGS[name]()

    for t in tubes:
        t.points = t.points + SHIFT[name]
        t.path = t.path + SHIFT[name]

    for k in np.unique(joined):
        mine = joined == k
        p = prop.points[mine]
        fit = [np.sqrt(((p[:, None] - t.points.reshape(-1, 3)[None]) ** 2).sum(-1)).min(1).max() for t in tubes]

        if min(fit) > .02:
            lump(prop, mine)
            continue

        tube = tubes[int(np.argmin(fit))]

        if tube.name == 'ring':
            out = tube.path[-1] - tube.path[0]
            prop.sink(mine, -out / np.linalg.norm(out) * .05)
            continue

        for g in prop.islands:
            if mine[g[0]]:
                along(prop, tube, name, g)

    if name in ('fallen', 'stump'):
        ends = [(0, tubes[0].points[0]), (0, tubes[0].points[-1])] if name == 'fallen' else [(1, tubes[0].points[-1])]
        discs = []

        for axis, ring in ends:
            flat = [k for k in range(3) if k != axis]
            middle = ring[:, flat].mean(0)
            discs.append((axis, ring[:, axis].mean(), middle, np.hypot(*(ring[:, flat] - middle).T).max()))

        faces(prop, discs)

    prop.save(output / path.name)


if __name__ == '__main__':
    source, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)

    for path in sorted(source.glob('*.glb')):
        if path.name.split('.')[0] in LOGS:
            finish(path, output)
