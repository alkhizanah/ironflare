"""Rebuild the log tubes of forest_nature.py and forest_camp.py as labelled rings.

Every tube gives its ring points, side count and vertices, in the axes of the GLB files.
"""
import math
import random
from dataclasses import dataclass

import numpy as np


@dataclass
class Tube:
    name: str
    path: np.ndarray
    radii: list
    sides: int
    points: np.ndarray


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def tube(name, path, radii, sides, jitter=0.0, seed=0):
    path = np.array(path, float)
    rng = random.Random(seed)
    last = len(path) - 1
    rings = []

    for j, p in enumerate(path):
        along = unit(path[min(j + 1, last)] - path[max(j - 1, 0)])
        u = unit(np.cross(along, (0, 0, 1) if abs(along[2]) < .95 else (1, 0, 0)))
        v = unit(np.cross(along, u))
        ring = []

        for i in range(sides):
            turn = 2 * math.pi * i / sides
            reach = radii[j] * (1 + jitter * (rng.random() - .5))
            ring.append(p + u * math.cos(turn) * reach + v * math.sin(turn) * reach)

        rings.append(ring)

    return Tube(name, turned(path), list(radii), sides, turned(np.array(rings)))


def turned(points):
    return np.stack([points[..., 0], points[..., 2], -points[..., 1]], -1)


def refine(path, radii, per):
    out, reach = [], []

    for a, b, r, s in zip(path, path[1:], radii, radii[1:]):
        for k in range(per):
            out.append(tuple(np.add(a, np.subtract(b, a) * k / per)))
            reach.append(r + (s - r) * k / per)

    return out + [path[-1]], reach + [radii[-1]]


def fallen():
    path, radii = refine([(-2.2, 0, .5), (-1.0, .04, .5), (.3, -.03, .5), (1.5, .05, .48), (2.25, 0, .46)], [.56, .5, .48, .44, .4], 3)
    out = [tube('trunk', path, radii, 10, .12, 34)]
    out.append(tube('ring', [(2.245, 0, .46), (2.262, 0, .46)], [.26, .26], 8))
    out.append(tube('ring', [(-2.195, 0, .5), (-2.212, 0, .5)], [.3, .3], 8))

    for x, side, long in ((-1.1, 1, .6), (.2, -1, .5), (1.2, 1, .45)):
        out.append(tube('stub', [(x, side * .3, .7), (x + .1, side * (.3 + long * .5), .7 + long * .8), (x + .15, side * (.3 + long * .6), .5 + long * 1.2)], [.1, .07, .045], 5))

    for a, long in ((.9, .7), (-.7, .8), (2.4, .6), (-2.1, .7)):
        out.append(tube('root', [(-2.1, math.sin(a) * .2, .5), (-2.3 - long * .3, math.sin(a) * long * .6, .4 + .2 * math.cos(a)), (-2.25 - long * .6, math.sin(a) * long, .1)], [.2, .12, .05], 5))

    return out


def stump():
    out = [tube('body', [(0, 0, 0), (0, 0, .12), (0, 0, .4), (0, 0, .78)], [.72, .58, .5, .48], 10, .12, 24)]
    out.append(tube('ring', [(0, 0, .778), (0, 0, .8)], [.34, .34], 10))
    out.append(tube('ring', [(0, 0, .798), (0, 0, .812)], [.14, .14], 8))
    rng = random.Random(24)

    for i in range(6):
        a = 2 * math.pi * i / 6 + rng.uniform(-.3, .3)
        long = rng.uniform(.72, .84)
        out.append(tube('root', [(math.cos(a) * .3, math.sin(a) * .3, .5), (math.cos(a) * long * .6, math.sin(a) * long * .6, .18), (math.cos(a) * long, math.sin(a) * long, -.02)], [.2, .14, .06], 5))

    return out


def roots():
    out, rng = [], random.Random(25)

    for i in range(8):
        a = 2 * math.pi * i / 8 + rng.uniform(-.25, .25)
        long = rng.uniform(1.4, 2.0)
        ex, ey = math.cos(a) * long, math.sin(a) * long * .66
        h = rng.uniform(.75, 1.0)
        out.append(tube('limb', [(ex * .05, ey * .05, h), (ex * .3, ey * .3, h * .92), (ex * .6, ey * .6, h * .5), (ex, ey, -.03)], [.26, .2, .13, .05], 6, .2, i))

    return out


def pile(cols, rows, long, r, seed, sides):
    rng, out, step = random.Random(seed), [], r * 2.05

    for j in range(rows):
        for i in range(cols - j % 2):
            x = -(cols - 1) * step / 2 + (step / 2 if j % 2 else 0) + i * step + rng.uniform(-.015, .015)
            z = r + j * step * .9
            reach = r * rng.uniform(.88, 1.05)
            out.append(tube('billet', [(x, -long / 2 + rng.uniform(-.04, .04), z), (x, long / 2, z)], [reach, reach], sides))

    return out


def tripod():
    out = []

    for i in range(3):
        a = 2 * math.pi * i / 3 + .5
        out.append(tube('pole', [(math.cos(a) * .9, math.sin(a) * .9, 0), (math.cos(a) * .08, math.sin(a) * .08, 1.65)], [.05, .04], 5))

    return out


LOGS = {
    'fallen': fallen,
    'stump': stump,
    'roots': roots,
    'tripod': tripod,
    'cordwood': lambda: pile(9, 4, .55, .14, 41, 5),
    'firewood': lambda: pile(6, 4, .8, .14, 40, 6),
}
