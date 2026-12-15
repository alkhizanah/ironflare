"""Build the Suburb vegetation kit from the finished street assets.

Run with numpy, Pillow and etcpak. Source and destination are separate
props/japan directories. The original pots, plant anchors, palette layers
and all LOD budgets are read from the source kit. Start from a fresh
street_finish.py output. Copy the generated GLBs and AO, the three tree atlases
and four impostor ETCs into the finished kit. The latter four are also
reproducible from the embedded impostor images via tools/etcgen.py.
"""

import argparse
import json
import random
import struct
import sys
from math import cos, pi, sin
from pathlib import Path

import foliage
import orchard
import gltf
import numpy as np
from PIL import Image, ImageDraw
from forest_canopy import save, with_mask

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import etcgen

UP = np.array([0.0, 1.0, 0.0])
V = np.array


def unit(v):
    return v / max(1e-8, np.linalg.norm(v))


def polar(a):
    return V([cos(a), 0.0, sin(a)])


def read(file):
    g = gltf.Source.__new__(gltf.Source)
    g.doc, g.blob = etcgen.read_glb(file)
    (m,) = g.doc["meshes"][0]["primitives"]
    a = {k: g.accessor(v) for k, v in m["attributes"].items()}
    return {
        "pos": a["POSITION"],
        "nrm": a["NORMAL"],
        "col": a["COLOR_0"],
        "uv": a.get("TEXCOORD_0"),
        "material": 0,
        "idx": g.accessor(m["indices"]).astype(int).reshape(-1, 3),
    }


class Plant:
    def __init__(self, name, level):
        self.name, self.level = name, level
        self.pos, self.nrm, self.uv, self.col, self.idx, self.ao = [], [], [], [], [], []

    def vert(self, p, n, uv, c, layer, ao):
        self.pos.append(p)
        self.nrm.append(unit(n))
        self.uv.append(uv)
        self.col.append([*c, layer * 4])
        self.ao.append(16 * round(ao))
        return len(self.pos) - 1

    def mesh(self):
        return {
            "pos": V(self.pos),
            "nrm": V(self.nrm),
            "uv": V(self.uv),
            "col": V(self.col) / 255.0,
            "idx": V(self.idx),
            "material": 0,
        }

    def limb(self, points, radii, sides):
        """Parallel transport the cross section. Grain follows the branch."""
        path = V(points, float)
        u = V([0.83, 0.04, -0.56])
        length = 0.0
        for j, (p, radius) in enumerate(zip(path, radii)):
            tangent = unit(path[min(len(path) - 1, j + 1)] - path[max(j - 1, 0)])
            u = unit(u - tangent * (u @ tangent))
            v = np.cross(tangent, u)
            if j:
                length += np.linalg.norm(p - path[j - 1])
            at = len(self.pos)
            for k in range(sides + 1):
                a = 2 * pi * k / sides
                n = cos(a) * u + sin(a) * v
                flute = cos(3 * a + 0.45 * length) * 0.055 + 0.035 * sin(5 * a + 0.35 * length)
                q = p + radius * (1 + flute) * n
                if p[1] == 0:
                    q[1] = 0
                tone = (0.98 + 1.87 * flute + 0.054 * sin(2 * a) + 0.046 * cos(4 * a + length * 6)) * (
                    0.78 if p[1] == 0 else 1.0
                )
                color = V([105, 83, 67]) * tone
                uv = (length * 1.7, (k / sides) * max(0.40, 14 * radii[0]))
                self.vert(q, n, uv, color, 22, 12 if j == 0 else 14)
                if j and k:
                    b = at + k
                    a0 = b - sides - 1
                    self.idx.extend([(a0 - 1, a0, b), (a0 - 1, b, b - 1)])

    def twig(self, a, b, w, side):
        """A dark tapered twig, ending inside a blossom spray."""
        normal = unit(side + UP * 0.6)
        start = len(self.pos)
        for i, p in enumerate((a - w * side, a + w * side, b)):
            self.vert(p, normal, (0, 0.5 * i), V([91, 62, 53]), 22, 14)
        self.idx.append((start, start + 1, start + 2))

    def spray(self, start, direction, length, half_width, roll, light, count, rng):
        """An irregular folded fan. Every flower run grows from a woody axis."""
        forward = unit(direction)
        tangent = unit(np.cross(forward, UP))
        side = tangent * cos(roll) + np.cross(forward, tangent) * sin(roll)
        normal = np.cross(forward, side)
        reverse = normal[1] < 0
        if reverse:
            normal *= -1
        axis = unit(normal * 0.45 + forward * 0.47 + tangent * 0.22)
        base, sun = PALETTE[self.name]

        def bud(p, vec, t, ao):
            tone = np.clip(t, 0.0, 1.0)
            color = base + (sun - base) * tone
            uv = (3.4 * ((p - start) @ forward) + start[0], 3.4 * ((p - start) @ side) + start[1])
            return self.vert(p, vec, uv, color, 1, ao)

        root = bud(start, axis * 0.87 - UP * 0.65 - forward * 0.1, light - 0.32, 13)
        for i in range(count + 1):
            s = 2 * i / count - 1
            # Rounded outer run with a shallower, alternate notch. Bend
            # the margins down from the rib and stagger them in depth.
            angle = s * rng.uniform(1.39, 1.96)
            scallop = rng.uniform(0.77, 1.15) * (0.80 if i % 2 and count > 3 else 1.0)
            r = 0.53 + 0.47 * cos(angle) * scallop
            if count == 1:
                r = rng.uniform(0.48, 0.89) if i == 0 else rng.uniform(0.84, 1.16)
            rise = rng.uniform(-0.14, 0.16) - 0.29 * abs(s)
            p = start + length * forward * r + side * sin(angle) * scallop * half_width + normal * length * rise
            n = axis * 0.87 + side * s * 0.31 + UP * (0.22 + 0.62 * r) + forward * 0.12
            end = bud(p, n, light + 0.20 * r + rng.uniform(-0.12, 0.10), 15 if i % 2 == 0 else 14)
            if i:
                self.idx.append((root, end, end - 1) if reverse else (root, end - 1, end))


PALETTE = {
    "cherry": (V([186, 104, 126]), V([255, 216, 226])),
    "tree": (V([39, 66, 42]), V([162, 184, 87])),
    "maple": (V([119, 40, 25]), V([247, 133, 48])),
    "bush": (V([44, 67, 40]), V([146, 177, 87])),
}

# First establish the bearing limbs. The crooked leader has an elongated
# left arm, a shorter raised counterweight, and a gap below its upper fork.
# Coordinates are relative to the actual centre of the exported bole.
CHERRY = [
    (
        -1,
        0,
        [
            (-0.23028, 0, -0.01617),
            (-0.218, 0.20, -0.03),
            (-0.185, 0.52, -0.075),
            (-0.16, 1.16, -0.1),
            (-0.28, 1.72, -0.035),
            (-0.42, 2.11, 0.06),
            (-0.36, 2.44, 0.11),
            (-0.06, 2.79, 0.095),
            (0.16, 3.08, 0.03),
            (0.21, 3.48, -0.045),
            (0.09, 3.83, 0.04),
            (0.16, 4.26, 0.08),
            (0.36, 4.63, 0.17),
        ],
        [0.226, 0.184, 0.161, 0.153, 0.151, 0.153, 0.147, 0.123, 0.103, 0.087, 0.07, 0.042, 0.022],
    ),
    (
        0,
        5,
        [(-0.78, 2.37, 0.12), (-1.10, 2.47, 0.32), (-1.43, 2.76, 0.41), (-1.62, 3.04, 0.44)],
        [0.083, 0.072, 0.054, 0.033, 0.016],
    ),
    (
        0,
        6,
        [(-0.67, 2.84, -0.11), (-1.03, 3.07, -0.18), (-1.31, 3.16, -0.33), (-1.59, 3.46, -0.39)],
        [0.114, 0.088, 0.067, 0.043, 0.02],
    ),
    (
        0,
        5,
        [(-0.16, 2.42, -0.43), (0.08, 2.65, -0.9), (0.53, 2.88, -1.13), (0.74, 3.13, -1.33)],
        [0.086, 0.067, 0.054, 0.033, 0.015],
    ),
    (
        0,
        7,
        [(0.18, 3.01, 0.53), (0.47, 3.18, 1.02), (0.78, 3.36, 1.18), (0.99, 3.68, 1.34)],
        [0.081, 0.066, 0.053, 0.04, 0.022],
    ),
    (
        0,
        8,
        [(0.54, 3.31, -0.14), (0.97, 3.54, -0.27), (1.20, 3.81, -0.22), (1.56, 4.04, -0.21)],
        [0.086, 0.07, 0.053, 0.035, 0.017],
    ),
    (0, 10, [(-0.27, 4.09, 0.07), (-0.73, 4.22, 0.13), (-0.95, 4.54, 0.06)], [0.056, 0.044, 0.033, 0.015]),
    (1, 2, [(-1.26, 2.73, 0.83), (-1.41, 2.84, 1.05)], [0.038, 0.024, 0.013]),
    (2, 2, [(-1.01, 3.31, -0.7), (-1.18, 3.63, -0.97)], [0.045, 0.031, 0.015]),
    (2, 3, [(-1.4, 3.48, 0.04), (-1.53, 3.77, 0.28)], [0.035, 0.028, 0.013]),
    (3, 2, [(-0.18, 2.93, -1.17), (-0.42, 3.22, -1.39)], [0.041, 0.024, 0.013]),
    (4, 2, [(0.23, 3.46, 1.29), (-0.08, 3.63, 1.49)], [0.043, 0.025, 0.014]),
    (4, 1, [(-0.24, 3.26, 0.88), (-0.45, 3.42, 1.15), (-0.63, 3.74, 1.32)], [0.059, 0.044, 0.03, 0.013]),
    (5, 2, [(1.19, 3.67, -0.71), (1.31, 3.92, -0.97)], [0.043, 0.025, 0.013]),
    (5, 1, [(0.85, 3.47, 0.28), (1.11, 3.50, 0.66), (1.39, 3.81, 0.83)], [0.051, 0.039, 0.023, 0.012]),
    (0, 9, [(0.13, 3.69, -0.48), (0.34, 3.97, -0.9), (0.36, 4.16, -1.23)], [0.062, 0.043, 0.03, 0.015]),
    (0, 11, [(0.23, 4.53, 0.52), (0.02, 4.74, 0.81)], [0.041, 0.028, 0.014]),
    (0, 11, [(0.51, 4.47, -0.18), (0.86, 4.7, -0.35)], [0.04, 0.027, 0.012]),
    (6, 2, [(-0.73, 4.49, 0.59), (-0.65, 4.76, 0.82)], [0.031, 0.022, 0.012]),
    (0, 12, [(0.33, 4.92, -0.07), (0.14, 5.18, -0.19)], [0.029, 0.021, 0.012]),
    (6, 1, [(-0.46, 4.46, -0.46), (-0.46, 4.72, -0.77)], [0.033, 0.024, 0.012]),
]


ROOTS = {
    "cherry": V(CHERRY[0][2][0]),
    "maple": V([0.01452, 0.0, -0.00424]),
    "tree": V([0.08086, 0.0, 0.02554]),
    "bush": V([0.0, 0.0, 0.0]),
}


def scaffold(name):
    """Broad shade tree with spreading limbs, or narrow upright maple."""
    if name == "cherry":
        return CHERRY
    maple = name == "maple"
    base = ROOTS[name]
    rng = random.Random(907 if maple else 622)
    reach = 1.24 if maple else 2.12
    # Offsets describe independent changes of direction in the leader.
    spine = (
        [
            (0.02, 0.17, 0.01),
            (0.06, 0.74, 0.02),
            (0.07, 1.62, -0.07),
            (-0.05, 2.09, -0.09),
            (-0.14, 2.49, 0.02),
            (-0.08, 2.91, 0.13),
            (0.15, 3.36, 0.09),
            (0.2, 3.74, -0.08),
            (0.09, 4.22, -0.2),
            (0.17, 4.73, -0.1),
            (0.05, 5.15, 0.17),
        ]
        if maple
        else [
            (-0.05, 0.24, 0.02),
            (-0.10, 0.71, 0.04),
            (-0.04, 1.6, 0.11),
            (0.08, 2.63, 0.08),
            (0.27, 3.06, -0.07),
            (0.22, 3.56, -0.14),
            (0.04, 3.9, -0.06),
            (-0.24, 4.12, 0.11),
            (-0.3, 4.63, 0.24),
            (-0.15, 5.13, 0.32),
            (0.25, 5.54, 0.19),
        ]
    )
    path = [base] + [base + point for point in spine]
    arms = [
        (
            -1,
            0,
            path,
            V([0.182, 0.146, 0.136, 0.127, 0.12, 0.116, 0.105, 0.091, 0.075, 0.056, 0.034, 0.016])
            * (0.84 if maple else 1),
        )
    ]
    turns = [0.2, 3.14, 1.95, 4.43, 0.85, 3.38] if maple else [2.07, -0.1, 4.18, 1.35, 3.05, 5.22]
    offshoots = []
    for i, angle in enumerate(turns):
        start = path[4 + i]
        forward, side = polar(angle), polar(angle + pi / 2)
        width = reach * rng.uniform(0.81, 1.1) * (1.0 - 0.08 * max(i - 2, 0))
        rise = rng.uniform(1.0, 1.58) if maple else rng.uniform(0.72, 1.48)
        q = [start]
        for t in (0.29, 0.55, 0.78, 1.0):
            q.append(
                start
                + forward * t * width
                + side * rng.uniform(-0.16, 0.16)
                + UP * rise * (t + 0.10 * sin(6.28 * t))
            )
        arms.append((0, 4 + i, q[1:], [0.071, 0.059, 0.042, 0.029, 0.015]))
        for sign in (-1, 1):
            if maple and i == 5 and sign > 0:
                continue
            joint = 1 if sign < 0 else 2
            bend = side * sign * rng.uniform(0.40, 0.61) * reach + forward * 0.25 * width
            lift = rng.uniform(0.51, 1.08) if maple else rng.uniform(0.36, 0.94)
            tip = q[joint] + bend + UP * lift
            mid = q[joint] + bend * 0.64 + UP * lift * 0.39
            offshoots.append((i + 1, joint, [mid, tip], [0.041, 0.025, 0.012]))
    return arms + offshoots


def bush(level):
    plant = Plant("bush", level)
    for i in range(24):
        rng = random.Random(712 + i)
        angle = 2.4 * i
        d, side = polar(angle), polar(angle + pi / 2)
        radius = 0.50 * ((i + 0.12) / 24) ** 0.56
        base = d * radius * 0.31
        end = d * radius + UP * (0.56 - 0.54 * radius + rng.uniform(-0.05, 0.07))
        elbow = base * 0.54 + end * 0.46 + side * rng.uniform(-0.06, 0.06)
        if level == 0:
            plant.limb([base, elbow, end], [0.011, 0.007, 0.004], 3)
        else:
            plant.twig(base, elbow, 0.014, side)
            plant.twig(elbow, end, 0.009, side)
        for j in range(13):
            t = 0.13 + 0.87 * j / 12
            start = elbow + (end - elbow) * (2 * t - 1) if t > 0.5 else base + (elbow - base) * (2 * t)
            r = random.Random(2701 + i * 150 + j)
            direction = polar(i * 1.23 + j * 2.4) + 0.78 * d + UP * r.uniform(-0.3, 1.6)
            length = r.uniform(0.12, 0.24) * (1, 1.31, 1.46)[level]
            if j in (range(13), (0, 3, 6, 8, 10, 12), (0, 4, 9, 12))[level]:
                plant.spray(
                    start,
                    direction,
                    length,
                    length * 0.49,
                    r.uniform(-1.4, 1.4),
                    0.27 + 0.67 * t + r.uniform(-0.15, 0.06),
                    2,
                    r,
                )
    return plant


S = 4


def botanical(seed):
    # One terminal inflorescence with a curved axis and staggered lateral shoots.
    rng = random.Random(2708 + seed * 863)
    canvas = Image.new("RGBA", (64 * S, 128 * S), (0, 0, 0, 0))
    pen = ImageDraw.Draw(canvas)

    def stroke(path, color, width):
        pen.line([(x * S, (128 - y) * S) for x, y in path], fill=color, width=round(width * S), joint="curve")

    def dot(x, y, rx, ry, c):
        pen.ellipse(
            ((x - rx) * S, (128 - y - ry) * S, (x + rx) * S, (128 - y + ry) * S),
            fill=tuple(int(min(255, v)) for v in c),
        )

    lean = rng.uniform(-6, 6)

    def axis(t):
        return (32 + t * lean + 2 * sin(t * 6.28), 1 + 115 * t)

    stroke([axis(t / 15) for t in range(16)], (112, 68, 54), 3.1)
    stroke([axis(0), axis(0.22)], (122, 75, 60), 5)
    buds = []
    for i in range(11):
        t = 0.065 + 0.079 * i
        x, y = axis(t)
        side = (-1 if i % 2 else 1) * (-1 if seed % 2 else 1)
        tx = 32 + side * rng.uniform(13, 24) * min(0.43 + t * 2, 1, 1.55 - t)
        ty = min(116, y + rng.uniform(18, 31))
        mx, my = (x + tx) * 0.5, (y + ty) * 0.5 - rng.uniform(0, 7)
        stroke([(x, y), (mx, my), (tx, ty)], (119, 73, 60), 1.65)
        for j in range(2 + (i % 3 == 0)):
            p = j * 0.31
            u, v = tx * (1 - p) + p * mx, ty * (1 - p) + p * my
            qx, qy = u + rng.uniform(-3, 3), v + rng.uniform(1, 6)
            stroke([(u, v), (qx, qy)], (133, 78, 64), 1)
            buds.append((qx, qy, rng.uniform(0.6, 1.1), rng.uniform(0.67, 0.97)))
    for i in range(9):
        x, y = axis(0.17 + i * 0.103)
        buds.append((x, y, rng.uniform(0.76, 1.04), rng.uniform(0.77, 1.0)))
    rng.shuffle(buds)
    for x, y, k, val in buds:
        for i in range(8):
            a = rng.uniform(0, 6.28)
            rad = rng.uniform(0.05, 1) * k
            bx = x + cos(a) * rad * 7.5
            by = y + sin(a) * rad * 10
            if not 4.4 < bx < 59.5 or not 10 < by < 123:
                continue
            if by < 29 and abs(bx - 32) > by * 0.69:
                continue
            r = rng.uniform(1.65, 3.68) * k
            lit = min(1.0, (0.47 + 0.36 * val + 0.13 * i / 10 + 0.08 * by / 128) * rng.uniform(0.89, 1.14))
            color = V([255, 196 + 45 * lit, 206 + 40 * lit]) * lit
            dot(bx, by - 0.55, r, r * 0.97, color * V([0.76, 0.57, 0.65]))
            for j in range(4):
                theta = a + pi * 0.5 * j
                dot(
                    bx + cos(theta) * r * 0.49,
                    by + sin(theta) * r * 0.49,
                    r * 0.62,
                    r * 0.57,
                    color * (0.94 + 0.025 * j),
                )
            dot(bx, by, r * 0.24, r * 0.25, color * V([0.93, 0.55, 0.63]))
    return canvas.resize((64, 128), Image.Resampling.LANCZOS)


class StreetTree(Plant):
    """Wood and shoots share a single material, including the smaller LODs."""

    def limb(self, points, radii, sides):
        trunk = points[0][1] == 0
        path = V(points, float)
        radii = V(radii, float)
        branch = not trunk and radii[0] > .048
        phase = float(path[0] @ [2.16, .94, -2.44])
        if trunk and self.level == 0:
            # Subdivide the bottom interval so the buttresses grow out of the
            # continuous bark surface. Reuse the original ground contact.
            t = V([.11, .29, .58])[:, None]
            path = np.vstack((path[0], path[0] + t*(path[1]-path[0]), path[1:]))
            radii = np.r_[radii[0], radii[0] + t[:,0]*(radii[1]-radii[0]), radii[1:]]
        if branch and self.level < 2:
            # Grow a collar just outside the parent rather than ending the
            # constant-width tube at the first crotch. Keep the tip fixed.
            path = np.insert(path, 1, .63 * path[0] + .37 * path[1] - UP * .014, axis=0)
            radii = np.insert(radii, 1, radii[0] * 1.08)
            radii[0] *= 1.30
        length = 0
        u = V([.83, .04, -.56])
        for j, (p, radius) in enumerate(zip(path, radii)):
            tangent = unit(path[min(len(path)-1, j+1)] - path[max(j-1, 0)])
            u = unit(u - tangent * (u @ tangent))
            v = np.cross(tangent, u)
            if j:
                length += np.linalg.norm(p - path[j-1])
            at = len(self.pos)
            foot = max(0, 1 - p[1] / .55)
            knuckle = trunk and abs(p[1]-2.2) < .35
            for k in range(sides+1):
                a = 2*pi*k/sides
                twist = a + .092*sin(1.9*length + phase)
                normal = cos(twist)*u + sin(twist)*v
                ridge = cos(3*a + phase + .48*length)
                flute = .051*ridge + .038*sin(5*a - length) + .021*cos(2*a + 4*length)
                scale = 1 + flute + foot*(.025+.128*ridge) + .078*knuckle
                if trunk:
                    buttress = (.5 + .5*cos(4*a + phase + p[1]*2.4))**2
                    scale += (.095 + .30*buttress) * np.exp(-p[1]/.062)
                q = p + radius*scale*normal
                if j == 0 and trunk:
                    q[1] = 0
                # Gently round over the raised edge of each load-bearing fork.
                bevel = .24*foot + (.22 if branch and j == 1 else 0)
                n = normal + bevel*tangent + .12*ridge*np.cross(normal, tangent)
                tone = (1 + 1.17*flute + .07*cos(4*a + phase + 3*length)) * (1 - .25*foot)
                tone *= .79 if branch and j == 0 else .92 if knuckle else 1
                colour = V([149, 122, 115] if self.name == 'cherry' else
                           [144, 124, 101] if self.name == 'tree' else [169, 144, 119])
                # Each half of the trunk gets the full strip width. Smaller
                # limbs read a narrower region with their own grain offset.
                across = 1 - abs(2*k/sides - 1)
                span = min(1, .16 + 6.4*radii[0])
                off = (.5 + .45*sin(phase*4)) * (1-span)
                along = .91*length + .31*phase + .042*sin(a + 2*phase) + .015*cos(3*a-length)
                uv = (.033 + (.37 if self.name == 'cherry' else .414)*(off+span*across), along)
                self.vert(q, n, uv, colour*tone, 63.75, 11 if not j else 13 if knuckle else 14)
                if j and k:
                    b = at + k
                    c = b - sides - 1
                    self.idx.extend([(c-1, c, b), (c-1, b, b-1)])
        if trunk and self.level == 0:
            # Unequal healed pruning scars, sunk into the bole around the fork.
            for joint, angle, radius in ((3, .86, .037), (4, 2.37, .047), (5, 4.63, .052), (6, .11, .029)):
                joint += 3
                outward = polar(angle)
                side = polar(angle + pi/2)
                up = unit(path[joint+1] - path[joint-1])
                center = path[joint] + outward * radii[joint]
                outer = len(self.pos)
                for i, (width, depth) in enumerate(((1.54,-.044),(.88,.017),(.56,.011))):
                    for k in range(7):
                        a = 2*pi*k/7
                        edge = side*cos(a) + up*1.33*sin(a)
                        pos = center + depth*outward + radius*width*edge*(1+.09*cos(3*a))
                        tone = ([124,103,94],[164,134,111],[79,58,47])[i]
                        self.vert(pos, outward + (.84-.5*i)*edge, (.21+.06*cos(a),.3+.074*sin(a)),
                                  tone,63.75,12 if i!=1 else 15)
                        if i:
                            b = outer + i*7+k
                            c = outer + i*7+(k+1)%7
                            self.idx.extend([(b-7,b,c),(b-7,c,c-7)])
                for k in range(1,6):
                    self.idx.append((outer+14, outer+15+k, outer+14+k))

    def twig(self, a, b, w, side):
        start = len(self.pos)
        normal = unit(side + UP*.6)
        for i, p in enumerate((a-w*side, a+w*side, b)):
            self.vert(p, normal, (.08 + .02*i, .18 + .25*(i==2)), V([122,86,72]), 63.75, 14)
        self.idx.append((start, start+1, start+2))

    def spray(self, start, direction, length, half_width, roll, light, count, rng):
        f = unit(direction)
        q = unit(np.cross(f, UP))
        side = q * cos(roll) + np.cross(f, q) * sin(roll)
        normal = np.cross(f, side)
        cherry = self.name == "cherry"
        columns = 3 if cherry else 2
        atlas = rng.randrange(2 * columns)
        at = len(self.pos)
        flip = rng.choice([-1, 1])
        # Fold the two margins below the central rib. Taper the bottom around the stem.
        shape = [(0.5, 0.012), (0.006, 0.21), (0.006, 0.987), (0.5, 0.995), (0.994, 0.987), (0.994, 0.21)]
        if self.level == 2:
            shape = [(0.5, 0.012), (0.006, 0.21), (0.006, 0.987), (0.994, 0.987), (0.994, 0.21)]
        for col, row in shape:
            x = 2 * col - 1
            pos = (
                start
                if row < 0.02
                else start
                + f * row * length
                + side * (x * half_width)
                + normal * length * (0.145 * sin(pi * row) - 0.16 * abs(x))
            )
            uv = (
                (112 + 48*((atlas % columns) + .5 + .5*flip*x))/256 if cherry else
                (64 + 32*((atlas % columns) + .5 + .5*flip*x))/128,
                (128 * (atlas // columns) + 128 * (1 - row)) / 256,
            )
            axis = unit(normal * 0.55 + f * 0.37 + UP * (row - 0.42) + side * x * 0.45)
            val = np.clip(light - 0.23 + row * 0.41, 0.0, 1.0)
            if cherry:
                tint = V([212, 109, 151]) + V([43, 108, 87]) * val
            else:
                tint = V([131, 132, 117]) + V([115, 100, 123]) * val
            self.vert(pos, axis, uv, tint, 63.75, 14 if row < 0.4 else 15)
        for j in range(1, len(shape) - 1):
            self.idx.append((at, at + j, at + j + 1))


def tree(name, level):
    cherry = name == "cherry"
    plant = StreetTree(name, level)
    paths = []
    scale = {"maple": 0.83, "tree": 1.23, "cherry": 1.0}[name]
    for index, (parent, joint, line, radii) in enumerate(scaffold(name)):
        path = V(([paths[parent][joint]] if parent >= 0 else []) + line)
        if len(path) > 3:
            path[1:-1] += 0.12 * (path[:-2] + path[2:] - 2 * path[1:-1])
        paths.append(path)
        sides = ((10, 7, 5) if not index else (6, 4, 3) if index < 7 else (3, 3, 3))[level]
        plant.limb(path, radii, sides)
    for i, path in enumerate(paths):
        rng = random.Random(4103 + i * 19 + {"cherry": 0, "tree": 310, "maple": 911}[name])
        direction = unit(path[-1] - path[-2])
        across = unit(np.cross(direction, UP))
        for k in range(4):
            root = path[-1] if k in (0, 2) else path[-2] * 0.64 + path[-1] * 0.36
            tilt = (0.0, -1.55, 1.07, 0.6)[k] + rng.uniform(-0.38, 0.38)
            d = unit(direction * 0.76 + across * tilt + UP * rng.uniform(-0.56, 0.71) + polar(i + k) * 0.29)
            end = root + d * rng.uniform(0.44, 0.72) * scale
            mid = (root + end) * 0.5 + polar(k * 1.71 + i) * 0.079 - UP * 0.046
            if not level and k == 0:
                plant.limb([root, mid, end], [0.016, 0.011, 0.004], 3)
            else:
                plant.twig(root, mid, 0.017, across)
                plant.twig(mid, end, 0.011, across)
            for j in range(17):
                axis = unit(d * 0.64 + polar(2.39 * j + i * 4.22 + k * 0.94) + UP * rng.uniform(-0.34, 1))
                t = 0.14 + j * 0.05375
                a = mid + (end - mid) * (2 * t - 1) if t > 0.5 else root + (mid - root) * 2 * t
                if j == 16:
                    axis = d
                light = 0.675 + 0.18 * (a[1] - 3.4) / 2 + rng.uniform(-0.14, 0.16)
                r = random.Random(i * 9107 + k * 100 + j)
                # Draw from the same seeded branch stream even when omitting
                # a spray, so retained axes coincide across the three levels.
                length = rng.uniform(.235, .49) * (1., 1.29, 1.64)[level]
                length *= (1.16 if a[1] > 3.85 else 1) * (.94 + .17*(a[1] > 3.55))
                selected = ((1, 5, 9, 13, 16), (3, 9, 16), (7, 16))[level]
                if not cherry:
                    length *= scale * (1.1 if name == 'tree' else 1.22)
                    if level == 1 and (i+k)%2:
                        selected = (5, 16)
                    if level == 2 and (i+k)%3 == 1:
                        selected = (16,)
                width = length * r.uniform(.31, .48)
                count = 4 if level < 2 else 3
                if j in selected:
                    plant.spray(a, axis, length, width, r.uniform(-1.5, 1.5), light, count, r)
    return plant


GARDENS = {
    "planter": [(-0.33, 0.014), (-0.11, -0.005), (0.11, -0.021), (0.33, -0.031)],
    "bed": [
        (-0.28, 0.26),
        (0.02, 0.30),
        (0.29, 0.24),
        (-0.30, -0.02),
        (0.0, 0.0),
        (0.28, -0.04),
        (-0.25, -0.28),
        (0.04, -0.29),
        (0.30, -0.30),
    ],
}
POTS = {"olive": V([-0.044, 0.49, 0.018]), "potted": V([0.0, 0.49, 0.024])}
SOIL = {"planter": 0.38, "bed": 0.28}
RIM = {"planter": 0.385, "bed": 0.34, "olive": 0.54, "potted": 0.5}
PALETTE.update(
    {
        "olive": (V([48, 68, 39]), V([156, 174, 103])),
        "potted": (V([33, 68, 37]), V([145, 184, 91])),
        "planter": PALETTE["bush"],
        "bed": PALETTE["bush"],
    }
)


def flower(plant, root, tip, radius, color, sides, seed):
    rng = random.Random(seed)
    if sides >= 5:
        plant.twig(root, tip, 0.004, polar(seed))
    center = plant.vert(tip, UP, (0.5, 0.5), color * 0.73, 1, 14)
    for i in range(sides):
        a = i * 2 * pi / sides
        n = polar(a)
        q = tip + radius * (n * rng.uniform(0.70, 1.15) + UP * rng.uniform(0.12, 0.4))
        rim = plant.vert(q, UP + n * 0.67, (0.5 + 0.4 * cos(a), 0.5 + 0.4 * sin(a)), color, 1, 15)
        if i:
            plant.idx.append((center, rim, rim - 1))
    plant.idx.append((center, center + 1, rim))


def garden(plant, budget):
    """Splayed basal leaves and a few tilted cups instead of the old cubes."""
    name = plant.name
    anchors = GARDENS[name]
    each = budget // len(anchors)
    for i, (x, z) in enumerate(anchors):
        offset = i * 1.87 + 0.33
        root = V([x, SOIL[name], z])
        start = len(plant.idx)
        flowers = 3 if each >= 48 else 2 if each >= 24 else 1
        for k in range(flowers):
            direction = polar(offset + k * 2.4)
            tip = root + direction * (0.032 + 0.012 * k) + UP * (0.086 + 0.009 * sin(i + k))
            color = V([(249, 162, 173), (253, 222, 128), (247, 233, 225), (226, 107, 117)][(i + k) % 4])
            flower(
                plant,
                root,
                tip,
                0.030 if name == "planter" else 0.039,
                color,
                8 if each >= 42 else 5 if each >= 14 else 3,
                i * 91 + k,
            )
        available = each - (len(plant.idx) - start)
        for j in range(available // 2):
            r = random.Random(73 * i + j)
            d = polar(offset + 2.4 * j)
            tip = unit(d + UP * r.uniform(0.18, 1.46))
            length = r.uniform(0.085, 0.144)
            plant.spray(root, tip, length, length * 0.38, r.uniform(-0.85, 0.85), r.uniform(0.4, 0.86), 2, r)


def potted(plant, budget):
    name = plant.name
    olive = name == "olive"
    base = POTS[name]
    h = 1.50 if olive else 0.92
    width = 0.64 if olive else 0.43
    elbow = base + V([0.042, 0.29 * h, 0.025])
    joint = elbow + V([-0.072, 0.21 * h, -0.052])
    plant.limb([base, elbow, joint], [0.048, 0.034, 0.021], 4 if budget >= 150 else 3)
    arms = 9 if budget >= 140 else 7
    for i in range(arms):
        r = random.Random(908 + i)
        angle = i * 2.40
        d, side = polar(angle), polar(angle + pi / 2)
        a = elbow if i < 4 else joint
        end = (
            base + d * width * (0.67 if i < 6 else 0.29) + UP * h * (0.60 + 0.037 * i + r.uniform(-0.08, 0.06))
        )
        mid = 0.55 * a + 0.45 * end + side * 0.046
        if budget >= 220:
            plant.limb([a, mid, end], [0.021, 0.014, 0.004], 3)
        else:
            plant.twig(a, mid, 0.016, side)
            plant.twig(mid, end, 0.012, side)
        count = (budget - (16 if budget >= 150 else 12)) // arms
        leaves = (count - (12 if budget >= 220 else 2)) // 2
        for j in range(leaves):
            t = (j + 0.6) / leaves
            p = mid + (end - mid) * t
            direction = polar(angle + 2.4 * j) + UP * r.uniform(-0.38, 1.34) + d * 0.35
            length = width * r.uniform(0.24, 0.51) * (1.20 if leaves <= 7 else 1.0)
            plant.spray(
                p,
                direction,
                length,
                length * (0.37 if olive else 0.48),
                r.uniform(-1.3, 1.3),
                0.46 + t * 0.27 + r.uniform(-0.15, 0.11),
                2,
                r,
            )


def small(source, target, name):
    # Far steps which already contain only the planter stay byte-identical.
    bounds = np.abs(read(source / (name + ".glb"))["pos"]).max(0)
    for file in sorted(source.glob(name + ".*glb")):
        old = read(file)
        triangles = old["idx"]
        leaf = np.rint(old["col"][:, 3] * 64) == 1
        keep = (old["pos"][triangles, 1].max(1) < RIM[name] + 0.002) & ~leaf[triangles].all(1)
        budget = len(keep) - keep.sum()
        if not budget:
            continue
        indices, ids = np.unique(triangles[keep], return_inverse=True)
        plant = Plant(name, 0)
        if name in POTS:
            potted(plant, budget)
        else:
            garden(plant, budget)
        part = plant.mesh()
        pos = part["pos"]
        if name in POTS:
            base = POTS[name]
            q = pos - base
            scale = np.where(
                q >= 0,
                (bounds - base) / np.maximum(q.max(0), 0.001),
                (bounds + base) / np.maximum(-q.min(0), 0.001),
            )
            scale[:, 1] = (bounds[1] - base[1]) / max(0.001, q[:, 1].max())
            pos[:] = base + q * scale
        else:
            pos[:, 1] = np.maximum(pos[:, 1], SOIL[name])
        pos[:] = np.clip(pos, -bounds, bounds)
        for key in ("pos", "nrm", "uv", "col"):
            part[key] = np.vstack((old[key][indices], part[key]))
        part["idx"] = np.vstack((ids.reshape(-1, 3), part["idx"] + len(indices)))
        ao = np.frombuffer(file.with_suffix(".ao").read_bytes(), np.uint8, offset=1)
        visibility = list(ao[indices]) + plant.ao
        print(file.stem, len(part["idx"]), "/", len(triangles), len(part["pos"]), "/", len(old["pos"]))
        assert len(part["idx"]) <= len(triangles) and len(part["pos"]) <= len(old["pos"])
        doc, _ = etcgen.read_glb(file)
        gltf.write_glb(str(target / file.name), [part], doc["materials"], [])
        (target / file.name).with_suffix(".ao").write_bytes(bytes([2] + visibility))


def sunflower(source, target):
    """Cup the rays of the three existing flower heads. Keep their UV-less layout."""
    for file in sorted(source.glob("sunflower.*glb")):
        data = bytearray(file.read_bytes())
        (size,) = struct.unpack_from("<I", data, 12)
        g = gltf.Source.__new__(gltf.Source)
        g.doc = json.loads(data[20 : 20 + size])
        g.blob = memoryview(data)[28 + size :]
        attr = g.doc["meshes"][0]["primitives"][0]["attributes"]

        def stream(key, g=g, attr=attr):
            a = g.doc["accessors"][attr[key]]
            view = g.doc["bufferViews"][a["bufferView"]]
            dtype = np.dtype(gltf.COMPONENT[a["componentType"]])
            offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
            width = gltf.WIDTH[a["type"]]
            stride = view.get("byteStride", width * dtype.itemsize)
            return np.ndarray((a["count"], width), dtype, g.blob, offset, (stride, dtype.itemsize))

        pos, col, nrm = (stream(key) for key in ("POSITION", "COLOR_0", "NORMAL"))
        rgb = g.accessor(attr["COLOR_0"])[:, :3]
        old = pos.copy()
        for x, y, r in ((-0.175, 1.58, 0.2), (0.205, 1.32, 0.17), (-0.015, 1.0, 0.14)):
            dx, dy = (old[:, 0] - x) / r, (old[:, 1] - y) / r
            dist = np.hypot(dx, dy)
            ang = np.arctan2(dy, dx)
            rays = (dist <= 1.03) & (rgb[:, 0] > rgb[:, 2] * 1.34) & (rgb[:, 0] > rgb[:, 1])
            strength = np.clip((dist - 0.46) * 1.85, 0, 1) * rays
            curl = 0.09 * np.sin(5 * ang) + 0.06 * np.sin(11 * ang + 0.4)
            pos[:, 2] += r * strength * (curl - 0.065)
            nrm[:, 0] += (0.12 - curl) * strength * dx
            nrm[:, 1] += (0.12 - curl) * strength * dy
            rgb[rays] *= V([1.09, 1.01, 0.72])
        green = rgb[:, 1] > rgb[:, 0] * 1.03
        rgb[green] *= V([0.83, 0.97, 0.77])
        nrm[:] /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1.0e-8)
        pos[:] = np.clip(pos, old.min(0), old.max(0))
        col[:, :3] = np.clip(rgb, 0, 1) * (65535 if col.dtype == np.uint16 else 1)
        (target / file.name).write_bytes(data)


def export(source, target, name):
    target.mkdir(exist_ok=True, parents=True)
    if name == "sunflower":
        return sunflower(source, target)
    if name in RIM:
        return small(source, target, name)
    textured = name in ("cherry", "maple", "tree")
    if textured:
        texture = orchard.atlas(name, botanical)
        foliage.write_etc(str(target / (name + ".m1.etc")), texture, True)
    for level, ext in enumerate(("", ".lod1", ".lod2")):
        file = name + ext + ".glb"
        old = read(source / file)
        plant = bush(level) if name == "bush" else tree(name, level)
        m = plant.mesh()
        p = m["pos"]
        if level == 0:
            bounds = np.abs(old["pos"]).max(0)
        root = ROOTS[name]
        # Preserve the planted bole. Fit only the crown to the original
        # asymmetric distance from the anchor to each side of the box.
        delta = p - root
        factor = np.where(
            delta >= 0,
            (bounds - root) / np.maximum(delta.max(0), 0.001),
            (bounds + root) / np.maximum(-delta.min(0), 0.001),
        )
        falloff = 1.0 if name == "bush" else np.clip((p[:, 1:2] - 0.3) / 1.9, 0, 1)
        p[:] += delta * (factor - 1) * falloff
        p[:, 1] = np.maximum(0.0, p[:, 1])
        # Submillimetre positions retain small twig junctions. Keep the
        # standard float streams, round away unused precision for packing.
        for field, scale in (("pos", 4096), ("uv", 2048 if textured else 256), ("nrm", 128)):
            m[field][:] = np.rint(m[field] * scale) / scale
        p[:] = np.clip(p, -bounds, bounds)
        assert len(p) <= len(old["pos"]) and len(m["idx"]) <= len(old["idx"]), (
            file, len(p), len(old["pos"]), len(m["idx"]), len(old["idx"]))
        print(
            name,
            level,
            "tris",
            len(m["idx"]),
            "/",
            len(old["idx"]),
            "vertices",
            len(p),
            "/",
            len(old["pos"]),
            p.min(0),
            p.max(0),
        )
        doc, _ = etcgen.read_glb(source / file)
        materials = doc["materials"]
        images = []
        if textured:
            material = {
                "doubleSided": True,
                "name": name,
                "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1},
            }
            # Steps borrow the base texture via propart.borrowTextures.
            if not level:
                material.update(alphaMode="MASK", alphaCutoff=foliage.CUT)
                material["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
                images = [gltf.png_bytes(texture)]
            materials = [material]
        gltf.write_glb(str(target / file), [m], materials, images)
        (target / file).with_suffix(".ao").write_bytes(bytes([2] + plant.ao))
        if not level:
            if textured:
                hero = dict(
                    m,
                    tex=np.asarray(texture).astype(float) / 255,
                    shade=0.83 + 0.17 * m["nrm"][:, 1].clip(0, 1),
                )
            else:
                hero = dict(m, tex=np.ones((1, 1, 4)), shade=0.75 + 0.24 * m["nrm"][:, 1].clip(0, 1))
    foliage.impostor([hero], str(target / name), 1.06 if textured else 1.04)
    if textured:
        # Discarded pixels outside the colour apron do not need a copy of
        # every leaf's RGB. Preserve alpha exactly through the entire chain.
        far = target / (name + ".impostor.glb")
        doc, blob = etcgen.read_glb(far)
        pixels = np.asarray(etcgen.glb_image(far, 0))
        rgb = np.rint(pixels[:, :, :3].astype(float) / 5) * 5
        compact = with_mask(rgb, pixels, 2)
        save(far, doc, blob, compact)
        foliage.write_etc(str(target / (name + ".impostor.m1.etc")), compact, True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("names", nargs="*", default=[*ROOTS, *RIM, "sunflower"])
    a = p.parse_args()
    if a.source.resolve() == a.out.resolve():
        p.error("Use a separate staging directory")
    for name in a.names:
        export(a.source, a.out, name)


if __name__ == "__main__":
    main()
