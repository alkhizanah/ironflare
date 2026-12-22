"""Boulders, gravel chips and butte charts for fr_weather.py."""
import ast
from itertools import combinations
import math
from pathlib import Path

import numpy as np

from finish import RECT

BLOCKS = {
    "rock_0": (((0, 0, 0), (1.55, 1.5, 1.30), 53, 3, .10), ((.74, 0, -.38), (.42, .34, .38), 11, 5, 0)),
    "rock_1": (((0, 0, 0), (1.90, 2.1, 1.62), 52, 19, -.16), ((.92, 0, .55), (.50, .46, .46), 10, 13, 0), ((-.66, 0, -.70), (.42, .32, .36), 9, 14, 0)),
    "rock_2": (((-.52, 0, .02), (1.05, 2.75, 1.98), 41, 21, .05), ((.50, 0, -.06), (.98, 2.2, 1.82), 36, 23, -.07)),
    "rock_3": (((-.10, 0, .05), (1.62, 4.4, 1.36), 46, 31, -.06), ((.40, 0, .70), (.86, .92, .78), 14, 34, 0)),
    "rock_4": (((0, 0, 0), (.80, 1.18, 1.02), 58, 41, .08),),
}
MESA_TILE = 7.2


def corner_normals(points, faces, crease):
    a, b, c = (points[faces[:, i]] for i in range(3))
    area = np.cross(b - a, c - a)
    face = area / np.maximum(np.linalg.norm(area, axis=1), 1e-12)[:, None]
    _, weld = np.unique(np.round(points * 500).astype(int), axis=0, return_inverse=True)
    weld = weld.ravel()[faces]
    users = {}

    for index, corners in enumerate(weld):
        for key in corners:
            users.setdefault(key, []).append(index)

    limit = np.cos(np.radians(crease))
    result = np.zeros((*faces.shape, 3))

    for index, corners in enumerate(weld):
        for slot, key in enumerate(corners):
            near = np.array(users[key])
            near = near[face[near] @ face[index] > limit]
            result[index, slot] = area[near].sum(0)

    return result / np.maximum(np.linalg.norm(result, axis=2), 1e-12)[..., None], face


def hull(points):
    trio = np.array(list(combinations(range(len(points)), 3)))
    a, b, c = (points[trio[:, i]] for i in range(3))
    plane = np.cross(b - a, c - a)
    side = plane @ points.T - np.einsum("ij,ij->i", plane, a)[:, None]
    over, under = (side < 1e-10).all(1), (side > -1e-10).all(1)

    return np.concatenate((trio[over], trio[under][:, ::-1]))


def boulder(centre, size, count, seed, lean):
    rng = np.random.default_rng(seed)
    order = np.arange(count) + .5
    height = 1 - 2 * order / count
    angle = order * 2.399963 + rng.uniform(0, 6.28)
    ring = np.sqrt(1 - height ** 2)
    ball = np.column_stack((np.cos(angle) * ring, height, np.sin(angle) * ring))
    ball += rng.normal(0, .055, ball.shape)
    ball /= np.linalg.norm(ball, axis=1)[:, None]
    faces = hull(ball)
    radius = (np.abs(ball) ** 3.4).sum(1) ** (-1 / 3.4)

    for _ in range(9):
        plane = rng.normal(0, 1, 3) * [1, .55, 1]
        plane /= np.linalg.norm(plane)
        reach = ball @ plane
        cut = rng.uniform(.74, 1.0)
        radius = np.where(reach > .12, np.minimum(radius, cut / np.maximum(reach, .12)), radius)

    shape = ball * radius[:, None]
    shape *= 1 + .05 * np.sin(shape[:, [1]] * 5.1 + seed) + rng.normal(0, .018, (count, 1))
    shape[:, 1] = np.maximum(shape[:, 1], -.30)
    low, high = shape.min(0), shape.max(0)
    shape = (shape - low) / (high - low) - [.5, 0, .5]
    shape[:, [0, 2]] *= 1 - .20 * shape[:, [1]] ** 1.6
    shape[:, 0] += lean * shape[:, 1] * 1.4

    return shape * size + centre, faces


def boulders(name, bounds, budget):
    points, faces, owner, total = [], [], [], 0

    for index, (centre, size, count, seed, lean) in enumerate(BLOCKS[name]):
        p, f = boulder(np.array(centre, float), np.array(size, float), count, seed, lean)
        f = f[p[f][:, :, 1].max(1) > .035]
        points.append(p)
        faces.append(f + total)
        owner.extend([index] * len(f))
        total += len(p)

    points, faces = np.concatenate(points), np.concatenate(faces)
    used = points[np.unique(faces)]
    low, high = used.min(0), used.max(0)
    points = (points - low) / (high - low) * (bounds[1] - bounds[0]) + bounds[0]
    assert len(faces) <= budget, (name, len(faces), budget)

    return points, faces, np.array(owner)


def boulder_mesh(name, bounds, budget, tone):
    points, faces, owner = boulders(name, bounds, budget)
    normals, face = corner_normals(points, faces, 38)
    corners = points[faces]
    uv = np.zeros((*faces.shape, 2))
    left, top, w, h = RECT["rock"]

    for block in np.unique(owner):
        for axis in range(3):
            for sign in (-1, 1):
                pick = (owner == block) & (np.abs(face).argmax(1) == axis) & (np.sign(face[:, axis]) == sign)

                if not pick.any():
                    continue

                p = corners[pick]
                a, b = ((p[..., 1], p[..., 2]), (p[..., 0], p[..., 2]), (p[..., 1], -p[..., 0]))[axis]
                a, b = a - a.min(), b - b.min()
                scale = min(118, (w - 14) / a.max(), (h - 14) / b.max())
                room = np.array([w - 14 - a.max() * scale, h - 14 - b.max() * scale])
                shift = np.array([(block * .37 + axis * .29 + (sign > 0) * .53) % 1, (block * .61 + axis * .17) % 1]) * room
                uv[pick] = np.stack((a * scale, b * scale), 2) + shift + [left + 7, top + 7]

    p, n = corners.reshape(-1, 3), normals.reshape(-1, 3)
    rise = p[:, 1] / bounds[1][1]
    bed = np.sin(p[:, 1] * 6.1 + p[:, 0] * .8 - p[:, 2] * .6)
    value = 1.04 + .05 * bed + .12 * np.clip(n[:, 1], 0, 1) - .10 * np.clip(-n[:, 1], 0, 1)
    dust = .55 * np.clip(1 - p[:, 1] / .42, 0, 1) + .22 * np.clip(n[:, 1] - .55, 0, 1) * (rise > .4)
    colour = tone * value[:, None]
    colour = dusted(colour, dust)

    return p, n, uv.reshape(-1, 2), np.clip(np.rint(colour / 4) * 4, 0, 255)


def dusted(colour, amount):
    level = colour @ np.array([.24, .63, .13])
    sand = level[:, None] * [1.17, 1.0, .82] * 1.10

    return colour + (sand - colour) * np.asarray(amount)[:, None]


def pebbles(tone):
    rng = np.random.default_rng(77)
    corners, colours = [], []

    for index in range(8):
        angle = index * 2.399963
        reach = 1.02 * np.sqrt((index + .5) / 8)
        centre = np.array([np.cos(angle) * reach, 0, np.sin(angle) * reach])
        size = .055 + .115 * rng.random() ** 2 * (1.25 - reach / 1.4)
        turn = rng.uniform(0, 6.28)
        long = rng.uniform(1.05, 1.4)
        base = turn + np.arange(4) * np.pi / 2 + rng.uniform(-.28, .28, 4)
        foot = np.column_stack((np.cos(base), np.zeros(4), np.sin(base)))
        axis = np.array([np.cos(turn + .6), 0, np.sin(turn + .6)])
        foot += np.outer(foot @ axis, axis) * (long - 1)
        foot *= size * rng.uniform(.86, 1.12, (4, 1))
        crown = foot[[0, 1, 2]] * rng.uniform(.60, .84, (3, 1))
        crown[:, 1] = size * rng.uniform(.30, .52, 3)
        foot[:, 1] = -.012
        p = np.concatenate((foot, crown)) + centre
        faces = np.array([(0, 4, 1), (1, 4, 5), (1, 5, 2), (2, 5, 6), (2, 6, 3), (3, 6, 4), (3, 4, 0)])
        faces = np.vstack((faces, (4, 6, 5)))
        area = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]])
        middle = p[faces].mean(1) - (centre + [0, size * .1, 0])
        flip = np.einsum("ij,ij->i", area, middle) < 0
        faces[flip] = faces[flip][:, ::-1]
        corners.append(p[faces])
        colours.extend([tone * rng.uniform(.84, 1.06) * [1, rng.uniform(.97, 1.03), rng.uniform(.93, 1.08)]] * len(faces) * 3)

    corners = np.concatenate(corners)
    flat = corners.reshape(-1, 3)
    normals, face = corner_normals(flat, np.arange(len(flat)).reshape(-1, 3), 34)
    left, top, w, h = RECT["rock"]
    uv = np.zeros((*corners.shape[:2], 2))

    for index, p in enumerate(corners):
        axis = np.abs(face[index]).argmax()
        plane = p[:, [(2, 1), (0, 2), (0, 1)][axis]]
        plane = (plane - plane.min(0)) * 260
        chip = index // 8
        shift = np.array([(chip * .377 + axis * .21) % 1, (chip * .619 + index % 8 * .07) % 1])
        room = np.array([w - 14, h - 14]) - plane.max(0)
        uv[index] = plane + room * shift + [left + 7, top + 7]

    colour = np.array(colours) * (.92 + .12 * np.clip(normals.reshape(-1, 3)[:, [1]], 0, 1))

    return flat, normals.reshape(-1, 3), uv.reshape(-1, 2), np.clip(np.rint(colour / 4) * 4, 0, 255)


def recipe(name):
    code = ast.parse((Path(__file__).parent / "fr_props.py").read_text())
    kit = ast.parse((Path(__file__).parent / "fr_kit.py").read_text())
    wanted = {"mesa", "escarpment", "mesa_0", "mesa_1", "mesa_2", "hash01"}
    body = [node for node in kit.body + code.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    space = {"math": math, "Mesh": Rings, "rock": lambda *_, **__: None}
    exec(compile(ast.Module(body=body, type_ignores=[]), "fr_props.py", "exec"), space)

    return space[name]()


class Rings:
    def __init__(self, _):
        self.rings = None

    def loft(self, rings, *_, **__):
        self.rings = rings


def butte_rings(name):
    rings = np.array(recipe(name).rings)

    return np.stack((rings[..., 0], rings[..., 2], -rings[..., 1]), 2)


def walk_chart(lengths, size, seed):
    rng = np.random.default_rng(seed)
    at, way = rng.uniform(0, .3), 1
    spans = []

    for length in np.minimum(lengths / size, 1):
        if not 0 <= at + way * length <= 1:
            way = -way
        if not 0 <= at + way * length <= 1:
            at = 0. if way > 0 else 1.
        spans.append((at, at + way * length))
        at += way * length

    return np.array(spans)


def planar(points, corners, uv, index):
    p = points[corners]
    normal = np.abs(np.cross(p[1] - p[0], p[2] - p[0]))
    flat = normal[1] > .75 * np.linalg.norm(normal)
    left, top, w, h = RECT["rock" if flat or uv[corners, 0].min() > 256 else "strata"]
    side = p[:, 2] if normal[0] > normal[2] else p[:, 0]
    plane = np.column_stack((p[:, 0], p[:, 2]) if flat else (side, -p[:, 1]))
    plane -= plane.min(0)
    room = np.array([w - 14, h - 14])
    scale = min((w - 14) / MESA_TILE, *(room / np.maximum(plane.max(0), 1e-6)))
    spare = room - plane.max(0) * scale
    uv[corners] = plane * scale + spare * [index * .618 % 1, index * .377 % 1] + [left + 7, top + 7]


def butte(name, points, faces, uv):
    rings = butte_rings(name)
    rows, sectors = rings.shape[:2]
    gap = np.linalg.norm(points[:, None] - rings.reshape(-1, 3)[None], axis=2)
    nearest = gap.argmin(1)
    matched = gap[np.arange(len(points)), nearest] < .02
    row, sector = nearest // sectors, nearest % sectors
    widths = np.linalg.norm(np.roll(rings, -1, 1) - rings, axis=2)[2:].mean(0)
    heights = np.abs(np.diff(rings[..., 1].mean(1)))
    slopes = np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(1)
    across = walk_chart(widths, MESA_TILE, len(name) + rows)
    up = walk_chart(np.maximum(slopes, heights), MESA_TILE * .74, rows)
    left, top, w, h = RECT["strata"]
    done = 0

    for index, corners in enumerate(faces):
        if not matched[corners].all() or row[corners].min() == rows - 1:
            planar(points, corners, uv, index)
            continue

        r, s = row[corners], sector[corners]
        span = np.unique(s)
        low = int(span.min())

        if len(span) == 2 and span.max() - low == sectors - 1:
            low = sectors - 1
        elif len(span) != 2 or span.max() - low != 1:
            planar(points, corners, uv, index)
            continue
        if r.max() - r.min() != 1:
            planar(points, corners, uv, index)
            continue

        side = (s != low).astype(int)
        level = r - r.min()
        u = across[low][side]
        v = up[r.min()][level]
        uv[corners] = np.column_stack((left + 7 + u * (w - 14), top + 7 + (1 - v) * (h - 14)))
        done += 1

    return done
