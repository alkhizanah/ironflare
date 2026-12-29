"""Rebuild Alpine's A-frame in isolation with the kit's existing atlas and mesh format.

From the repository root:
    TMPDIR=/home/siduck/ssd/tmp taskset -c 0,1 blender -b -t 2 --factory-startup \
        --python-exit-code 1 -P tools/blender/alpinekit/aframe_studio.py -- \
        /home/siduck/ssd/tmp/ironflare-studio/001 --render

The original glazed entrance and deck face -Y in Blender. The reference shows
the boarded rear, +Y. Keep the original footprint, flue and opening centres
so the game can still add its static Medium/High joinery at load time.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ak
import eaves
import scan

ASSETS = HERE.parents[2] / "src/client/assets"
SOURCE = ASSETS / "props/alpine"
WOOD = (253, 231, 211)
OAK = (246, 229, 205)
PINE = (223, 210, 195)
SHADOW = (133, 119, 104)
IRON = (82, 90, 98)
STEEL = (130, 137, 144)
SNOW = (236, 240, 247)
ICE = (207, 219, 238)


def game(p):
    return p[0], p[2], -p[1]


def xyz(p):
    return p[0], -p[2], p[1]


class Cabin:
    def __init__(self, lod):
        self.lod = lod
        self.pos, self.norm, self.uv, self.tint, self.tri = [], [], [], [], []
        self.parts = {}

    def face(self, pts, tile, tint, outward=None, st=None, normals=None):
        pts = list(map(V, pts))
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
        if st is None:
            u = max((p - q for p, q in zip(pts, pts[1:] + pts[:1])), key=lambda d: d.length)
            u.normalize()
            v = n.cross(u)
            uv = np.array([(p.dot(u), p.dot(v)) for p in pts])
            st = (uv - uv.min(0)) / np.maximum(np.ptp(uv, axis=0), 1.e-8)
            if tile.startswith("board"):
                span = min(.97, np.ptp(uv[:, 0]) / 6.8)
                st[:, 0] = span * st[:, 0] + (1 - span) * ak.hash01(*pts[0])
        if outward and n.dot(V(outward)) < 0:
            pts, st, n = pts[::-1], st[::-1], -n
            if normals is not None:
                normals = normals[::-1]
        x, y, w, h = scan.RECT[tile]
        pad = scan.GUTTER[tile] + 1
        uv = ([x + pad, y + pad] + np.asarray(st) * [w - 2 * pad, h - 2 * pad]) / 1024
        assert np.all(uv > 0) and np.all(uv < 1)
        base = len(self.pos)
        self.uv.extend(uv)
        self.pos.extend(pts)
        self.norm.extend(map(V, normals) if normals is not None else [n] * len(pts))
        self.tint.extend([tint] * len(pts))
        for j in range(1, len(pts) - 1):
            self.tri.append((base, base + j, base + j + 1))

    def block(self, a, b, tile, tint, skip=""):
        for f in ak.box(*a, *b, tint, skip=skip):
            self.face(f.pts, tile, tint)

    def footings(self):
        self.block((-2.5, -5, -1), (2.5, 4.95, .43), 'masonry', (138, 139, 142), 'd')
        self.block((2.4, -5.48, -1), (2.98, -4.2, 0), 'masonry', (143, 137, 133), 'd')
        self.block((2.5, -4.9, 0), (2.96, -3.4, .48), 'board3', PINE, 'dl')
        self.block((-2.42, -5, .32), (2.42, -2.56, .456), 'board1', PINE, 'dbt')
        # Separate deck boards run along the direction of travel.
        count = (11, 6, 1)[self.lod]
        for j in range(count):
            a, b = -2.42 + 4.84 * j / count, -2.42 + 4.84 * (j + 1) / count
            h = .464 + .007 * ak.hash01(j)
            p = [(a, -5, h), (b, -5, h), (b, -2.55, h), (a, -2.55, h)]
            self.face(p, 'board' + str(j % 4) if count > 1 else 'panel', OAK, (0, 0, 1))
        if not self.lod:
            self.block((-2.42, -5.015, .38), (2.42, -4.97, .47), 'board1', OAK, 'bdlr')
        if self.lod < 2:
            for i, (x, y, w, d) in enumerate([(-1.96, -4.8, .5, .21), (1.93, -4.68, .49, .28),
                                              (2.74, -4.16, .23, .72)]):
                self.mound((x, y, .46), (w, 0, 0), (0, d, 0), (0, 0, .19), 9 - 3 * self.lod, i)

    def entrance(self):
        self.face([(-2.42, -2.56, .36), (2.42, -2.56, .36), (0, -2.56, 6.36)],
                  'liftglass', (167, 178, 191), (0, -1, 0), [(0, 1), (1, 1), (.5, 0)])
        skip = ('btd', 'btd', 'btdlr')[self.lod]
        for s in (-1, 1):
            for x, h, t, y in [(.74, 4.31, .135, -2.68), (1.50, 2.36, .13, -2.68), (.63, 2.90, .14, -2.79)]:
                if self.lod == 2 and x == .63:
                    continue
                self.block((s*x-t/2, y, .44), (s*x+t/2, -2.55, h), 'board2', OAK, skip)
        for h, w, t, y in [(.49, 2.29, .16, -2.7), (2.95, .73, .15, -2.8),
                           (3.14, 1.19, .17, -2.7), (4.29, .76, .14, -2.7)]:
            if self.lod == 2 and h in (.49, 2.95):
                continue
            self.block((-w, y, h-t/2), (w, -2.55, h+t/2), 'board1', WOOD, 'blr' if self.lod < 2 else 'blrtd')
        self.block((-.055, -2.66, 3.18), (.055, -2.55, 6.06), 'board1', PINE, skip)
        self.face([(-.59, -2.714, .46), (.59, -2.714, .46), (.59, -2.714, 2.91), (-.59, -2.714, 2.91)],
                  'panel', (236, 211, 179), (0, -1, 0), [(.04, 1), (.33, 1), (.33, 0), (.04, 0)])
        if self.lod < 2:
            for h in (.92, 2.32):
                self.block((-.56, -2.739, h-.068), (.56, -2.70, h+.068), 'board3', OAK, 'blr')
            self.block((.30, -2.78, 1.52), (.36, -2.71, 1.77), 'beam1', IRON, 'b')

    def rear(self):
        # In the reference the opening including trim spans 108/500 of the
        # gable width. Keep the 0.8 m glazing and the 2.59 m centreline.
        self.face([(-2.48, 4.62, .32), (2.48, 4.62, .32), (0, 4.62, 6.48)],
                  'panel', SHADOW if not self.lod else WOOD, (0, 1, 0), [(0, 1), (1, 1), (.5, 0)])
        if not self.lod:
            # Individual sawn boards. Dark gaps show the recessed sheathing.
            for i in range(26):
                a = -2.34 + .18 * i + .0035
                b = a + .173
                y = 4.631 + .009 * ak.hash01(i, 17)
                ha, hb = 6.32 - 2.52 * abs(a), 6.32 - 2.52 * abs(b)
                q = [(a, y-.008, .38), (b, y, .38), (b, y, hb), (a, y-.008, ha)]
                off = .06 * ak.hash01(i, 25)
                self.face(q, f'board{(1, 0, 3, 2, 1, 2, 3)[i % 7]}', OAK, (0, 1, 0),
                          [(off, 0), (off, 1), (off + hb/7, 1), (off + ha/7, 0)])
        self.face([(-.407, 4.728, 2.175), (.407, 4.728, 2.175), (.407, 4.728, 3.004), (-.407, 4.728, 3.004)],
                  'glass', (161, 165, 174), (0, 1, 0), [(1, .95), (0, .95), (0, .06), (1, .06)])
        for s in (-1, 1):
            self.block((s*.403, 4.60, 2.169), (s*.512, 4.805, 3.006), 'board0', WOOD,
                       'ftd' if self.lod < 2 else 'ftdlr')
        for h, w, y in [(2.107, .60, 4.947), (3.054, .565, 4.87)]:
            self.block((-w, 4.60, h-.061), (w, y, h+.061), 'board1', WOOD, 'f' if self.lod < 2 else 'ftdlr')
        if not self.lod:
            # Narrow pleats pulled in at the meeting rail. The woven chart
            # carries the thread detail below the geometry resolution.
            for side in (-1, 1):
                pleats = [(2.17, .224), (2.54, .302), (2.99, .198)]
                for (z0, w0), (z1, w1) in zip(pleats, pleats[1:]):
                    for i in range(3):
                        def pleat(z, w, j):
                            return (side*(w+(.407-w)*j/3), 4.748+.023*(j%2), z)
                        self.face([pleat(z0, w0, i), pleat(z0, w0, i+1), pleat(z1, w1, i+1),
                                   pleat(z1, w1, i)], 'canvas', [(241, 234, 222), (180, 180, 189),
                                   (226, 222, 221)][i], (0, 1, 0))
            self.block((-.018, 4.727, 2.16), (.018, 4.79, 3.0), 'board1', WOOD, 'ftd')
            self.block((-.41, 4.73, 2.565), (.41, 4.80, 2.606), 'board1', WOOD, 'flr')
        if self.lod < 2:
            self.mound((0, 4.847, 2.175), (.590, 0, 0), (0, .128, 0), (0, 0, .11), 10, 9)

    def verge(self, s, y, o):
        # Cut the two bargeboards on the vertical centre plane. Additional
        # rebates expose a narrow dark line and the inner reveal in the shadow.
        def pt(x, d, top):
            return (0 if top else s*x, y + o*d, x / .395 if top else .018)
        profile = [(2.29, -.51), (2.29, .095), (2.335, .131), (2.54, .131),
                   (2.565, .099), (2.582, .099), (2.594, .068), (2.594, -.13)]
        if self.lod:
            profile = [profile[j] for j in ([0, 1, 3, 6, 7] if self.lod == 1 else [0, 1, 6])]
        for j, (a, b) in enumerate(zip(profile, profile[1:])):
            u, v = b[0]-a[0], b[1]-a[1]
            points = [pt(*a, False), pt(*a, True), pt(*b, True), pt(*b, False)]
            self.face(points, 'beam0' if j >= 5 else ('board2' if j == 2 else 'board1'),
                      (PINE, WOOD, OAK, PINE, IRON, STEEL, IRON)[j], (-s*v, o*u, -.395*v),
                      [(0, 0), (1, 0), (1, 1), (0, 1)])

    def mound(self, center, u, v, h, count, seed):
        # Irregular, closed perimeter tucked into the supporting surface.
        c, u, v, h = map(V, (center, u, v, h))
        n = h.normalized()
        ring = []
        for j in range(count):
            t = math.tau*j/count
            a = math.cos(t) * (.87 + .21 * ak.hash01(seed, j))
            b = math.sin(t) * (.88 + .20 * ak.hash01(j, seed))
            ring.append((c + a*u + b*v - .09*h, (n + u.normalized()*a*.43 + v.normalized()*b*.74).normalized(),
                         (.5+.45*a, .5+.45*b)))
        for a, b in zip(ring, ring[1:] + ring[:1]):
            self.face([a[0], b[0], c+h], 'snow', SNOW, n, [a[2], b[2], (.5, .5)], [a[1], b[1], n])

    def roof(self, s):
        def p(y, z, d=0):
            return (s*(2.595 - .395*z + d), y, z)
        for y, o in ((-3.12, -1), (4.98, 1)):
            self.verge(s, y, o)
        # Standing seam pans with their long corrugations down the slope.
        count = (6, 3, 1)[self.lod]
        for i in range(count):
            a, b = -3.12 + 8.1*i/count, -3.12 + 8.1*(i+1)/count
            self.face([p(a, .13), p(b, .13), p(b, 6.57), p(a, 6.57)], 'tin',
                      [(87, 94, 103), (93, 100, 111), (85, 91, 99)][i % 3], (s, 0, .395),
                      [(.12, 1), (.64 if count == 6 else .97, 1), (.64 if count == 6 else .97, 0), (.12, 0)])
            if i and not self.lod:
                for o in (-1, 1):
                    self.face([p(a, .13, .038), p(a, 5.4, .038), p(a+o*.027, 5.4), p(a+o*.027, .13)],
                              'beam0', STEEL if o > 0 else IRON, (s, o, .395))
        if self.lod < 2:
            # Rolled drip-edge with an undercut lip.
            fold = [(2.534, .16), (2.568, .138), (2.574, .081), (2.542, .069)]
            for j, (a, b) in enumerate(zip(fold, fold[1:])):
                self.face([(s*x, y, h) for x, h, y in [(*a, -3.12), (*a, 4.98), (*b, 4.98), (*b, -3.12)]],
                          'beam1', [STEEL, IRON, IRON][j], (s, 0, 0))
        # A continuous cap over the ridge merges into deep and shallow loads
        # above individual standing seams. Both ends wrap the outer flashing.
        # Snow rests high on the open pans and hangs lower on the lap
        # seams. Use a single continuous rolled edge, including the lobes,
        # so no loose tongues can intersect the main snow surface.
        stations = [
            (-3.205, 3.36), (-2.96, 3.84), (-2.66, 4.12), (-2.23, 4.26),
            (-2.14, 3.77), (-1.93, 3.54), (-1.69, 3.58), (-1.38, 3.79),
            (-1.18, 4.32), (-.79, 4.54), (-.27, 4.67), (.17, 4.54),
            (.38, 4.09), (.68, 3.83), (.82, 3.33), (1.07, 3.23), (1.34, 3.69),
            (1.78, 3.94), (2.36, 4.14), (2.81, 4.06), (3.05, 3.68),
            (3.32, 3.47), (3.57, 3.16), (3.85, 3.26), (4.17, 3.91),
            (4.69, 3.74), (5.065, 2.83),
        ]
        if not self.lod:
            stations = [v for i, v in enumerate(stations) if i not in (1, 7, 11, 21)]
        else:
            selected = [0, 5, 10, 15, 18, 22, 26] if self.lod == 1 else [0, 10, 18, 26]
            stations = [stations[i] for i in selected]
        cols = []
        for i, (y, h) in enumerate(stations):
            h += .18*math.sin(y*2.13+s) + .125*math.cos(y*3.8-s)
            r = .117 + .064*ak.hash01(i, s)
            ridge = (s*.108, y, 6.67) if not self.lod else (0, y, 6.775 + .032*math.cos(i*1.12))
            col = [(ridge, (s, 0, .75)), (p(y, h+.14, r), (s, .11*math.sin(y*4), .42)),
                   (p(y, h, -.012), (s, 0, -.42))]
            if self.lod == 2:
                col.pop(1)
            cols.append(col)
        for i, (a, b) in enumerate(zip(cols, cols[1:])):
            for j in range(len(a)-1):
                pts, normals = zip(a[j], b[j], b[j+1], a[j+1])
                self.face(pts, 'snow', SNOW if j == 0 else ICE, (s, 0, .395),
                          [(0, 0), (.29, 0), (.29, 1), (0, 1)], [V(n).normalized() for n in normals])
        if not self.lod:
            self.face([(s*.108, -3.205, 6.67), (s*.108, 5.065, 6.67), (0, 5.065, 6.75), (0, -3.205, 6.75)],
                      'snow', SNOW, (s, 0, 1))
        for o, col in [(-1, cols[0]), (1, cols[-1])]:
            y = col[0][0][1]
            self.face([n[0] for n in col] + [(0, y, 6.54)], 'snow', ICE, (0, o, 0))
            if not self.lod:
                self.face([col[0][0], (0, y, 6.54), (0, y, 6.75)], 'snow', ICE, (0, o, 0))
        if self.lod < 2:
            # Two sloughed ledges. Each cross-section is the lower and
            # upper extent of accumulated snow at a given pan coordinate.
            drifts = [
                [(1.32, 2.08, 2.21), (1.54, 1.92, 2.26), (1.88, 1.88, 2.42),
                 (2.25, 1.68, 2.74), (2.48, 1.78, 2.43), (2.91, 2.01, 2.16)],
                [(-1.08, 2.14, 2.19), (-.73, 1.94, 2.25), (-.45, 1.82, 2.44),
                 (-.19, 1.96, 2.36), (.29, 2.04, 2.12)],
            ]
            for j, steps in enumerate(drifts):
                if self.lod:
                    steps = [steps[0], steps[2], steps[-1]]
                rows = []
                for i, (y, a, b) in enumerate(steps):
                    z = s*.09 + .05*math.sin(i+s+j)
                    lift = -.006 if i in (0, len(steps)-1) else .087 + .047*ak.hash01(i, j)
                    rows.append([p(y, z+a, -.006), p(y, z+a+.34*(b-a), lift), p(y, z+b, -.006)])
                normals = [V((s, 0, t)).normalized() for t in (-.34, .28, .79)]
                for a, b in zip(rows, rows[1:]):
                    for k in (0, 1):
                        self.face([a[k], a[k+1], b[k+1], b[k]], 'snow', SNOW, (s, 0, .395),
                                  [(0, .64), (.24, .64), (.24, 0), (0, 0)],
                                  [normals[k], normals[k+1], normals[k+1], normals[k]])

    def banks(self):
        # The rear drift collects over the plinth and in front of both feet.
        for s in (0, 1, -1):
            count = (11 if s == 0 else 6, 4, 4)[self.lod]
            rows = []
            for i in range(count+1):
                t = i/count
                height = .38 + .22 * math.sin(6.42*t + .34 + s) + .25*ak.hash01(s, i)
                if s == 0:
                    height = .675 + .145*math.sin(5.1*t+.45) + .135*ak.hash01(i, 41)
                    if i in (0, count):
                        height = .48
                    row = [((2*t-1)*w, y, z) for w, y, z in [(2.53, 4.57, height), (2.53, 5.125, height*.87),
                                                             (2.625, 5.433 - .19*abs(math.sin(6*math.pi*t)), -.018)]]
                else:
                    if i in (0, count):
                        height = .16 if i == 0 else .59
                    row = [(s*x, -3.17+8.31*t, z) for x, z in [(2.25, height*.74), (2.536, height*.86),
                                                               (2.625, -.026)]]
                rows.append(row)
            for sign, row in [(-1, rows[0]), (1, rows[-1])]:
                out = (0, sign, 0) if s else (sign, 0, 0)
                self.face([*row, (*row[0][:2], -.03)], 'snow', ICE, out)
            for a, b in zip(rows, rows[1:]):
                for j in (0, 1):
                    normal = V((s, 1-abs(s), .42)).normalized()
                    top = V((0, 0, 1))
                    middle = top.lerp(normal, .42).normalized()
                    na, nb = (top, middle) if not j else (middle, normal)
                    self.face([a[j], b[j], b[j+1], a[j+1]], 'snow', SNOW if not j else ICE,
                              (s, 1-abs(s), 1), [(0, 0), (.39, 0), (.39, 1), (0, 1)], [na, na, nb, nb])

    def chimney(self):
        # Double-wall flue, narrowed smoke outlet and a shallow rain hat.
        sides = (7, 6, 5)[self.lod]
        rings = [(4.01, .142), (7.47, .142), (7.47, .10), (7.605, .10), (7.605, .205), (7.70, .054)]
        if self.lod:
            rings = [rings[j] for j in ([0, 1, 4, 5] if self.lod == 1 else [0, 1, 5])]
        # A solid, dark crown closes the cap when viewed from the ski slope.
        if not self.lod:
            self.face([(.82+.054*math.cos(math.tau*i/sides), 3.05+.054*math.sin(math.tau*i/sides), 7.70)
                       for i in range(sides)], 'plate', IRON, (0, 0, 1))
        for j, ((h, r), (k, t)) in enumerate(zip(rings, rings[1:])):
            for i in range(sides):
                def radial(index):
                    a = math.tau * index / sides
                    return V((math.cos(a), math.sin(a), 0))
                u, v = radial(i), radial(i+1)
                a, b = V((.82, 3.05, h)), V((.82, 3.05, k))
                self.face([a+r*u, a+r*v, b+t*v, b+t*u], 'plate' if not j else 'beam0',
                          (53, 54, 56) if not j else (101, 98, 92), st=[(.21, 1), (.45, 1), (.45, 0), (.21, 0)],
                          normals=[u, v, v, u] if not j else None)

    def make(self):
        for name in ('footings', 'entrance', 'rear', 'roof', 'banks', 'chimney'):
            start = len(self.tri)
            if name == 'roof':
                for s in (-1, 1):
                    self.roof(s)
            else:
                getattr(self, name)()
            self.parts[name] = len(self.tri)-start
        print('LOD', self.lod, self.parts, 'total', len(self.tri))

    def save(self, path):
        # Reuse the game's quantized, indexed one-material layout, including
        # version 2 per-vertex visibility and grime in the two AO nibbles.
        m = eaves.M(SOURCE / path.name)
        m.doc['asset']['generator'] = 'alpinekit aframe_studio'
        tree = BVHTree.FromPolygons(self.pos, self.tri, all_triangles=True)
        baker = ak.Baker(tree, dict(reach=1.4))
        unique = {}
        remap = []
        for i, (p, n, uv, col) in enumerate(zip(self.pos, self.norm, self.uv, self.tint)):
            key = (tuple(p), tuple(n), tuple(uv), col)
            remap.append(unique.setdefault(key, (len(unique), i))[0])
        used = [v[1] for v in unique.values()]
        m.pt = np.array([game(self.pos[i]) for i in used])
        m.nrm = np.rint(np.array([game(self.norm[i]) for i in used])*127).astype(np.int8)
        m.uv = np.rint(np.array(self.uv)[used]*65535).astype(np.uint16)
        m.col = np.array([(*self.tint[i], 255) for i in used], np.uint8)
        m.tri = np.asarray(remap)[self.tri]
        ao = [2]
        for i in used:
            p, n = self.pos[i], self.norm[i]
            occ = baker.occlusion(p, n)
            grime = max(0, min(1, 1-p.z/.8))
            ao.append((round(15*(1-.82*occ)) << 4) + round(15*grime))
        m.ao = np.array(ao, np.uint8)
        m.save(path)
        packed = eaves.M(path)
        a, b, c = packed.pt[packed.tri].transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        assert np.all(np.linalg.norm(cross, axis=1) > 1.e-8)
        assert np.all((cross*packed.nrm[packed.tri].mean(1)).sum(1) > 0)
        assert packed.ao[0] == 2 and len(packed.pt)+1 == len(packed.ao)
        a, b, c = packed.uv[packed.tri].astype(float).transpose(1, 0, 2)
        assert np.all(np.abs(np.linalg.det(np.stack((b-a, c-a), axis=1))) > .5)
        # Map kit bounds are rounded to millimetres in alpine_kit.zig.
        assert np.allclose(packed.pt.min(0), (-2.625, -1, -5.433), atol=.0005)
        assert np.allclose(packed.pt.max(0), (2.98, 7.7, 5.48), atol=.0005)
        print('RELOAD', path, len(packed.pt), len(packed.tri), packed.pt.min(0), packed.pt.max(0))


def import_packed(path, mat):
    # Use the same source atlas for both views, with propao.zig's two-nibble
    # modulation. Read the actual export including quantization and UV splits.
    m = eaves.M(path)
    mesh = bpy.data.meshes.new(path.stem)
    mesh.from_pydata([xyz(p) for p in m.pt], [], m.tri.tolist())
    mesh.update()
    obj = bpy.data.objects.new(path.stem, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(mat)
    uv = mesh.uv_layers.new(name='Alpine atlas')
    for loop in mesh.loops:
        u, v = m.uv[loop.vertex_index] / 65535.
        uv.data[loop.index].uv = u, 1-v
    col = mesh.color_attributes.new(name='Tint', type='FLOAT_COLOR', domain='POINT')
    for j, value in enumerate(m.ao[1:]):
        c = m.col[j, :3]/255.
        grime = (int(value) & 15)/15*.30*(1-.5*c.mean())
        vis = (int(value) >> 4)/15
        shade = (1-.72*(1-vis)) * (1+grime*np.array([-.24, -.23, -.2]))
        col.data[j].color_srgb = (*np.maximum(.52, shade)*c, 1.)
    mesh.polygons.foreach_set('use_smooth', [True]*len(mesh.polygons))
    mesh.normals_split_custom_set_from_vertices([xyz(n/127.) for n in m.nrm])
    return obj


def studio(stage, dest, args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 2
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = args.size
    scene.render.resolution_y = round(args.size*.86)
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .12
    world = bpy.data.worlds.new('Snow bounce')
    world.use_nodes = True
    sky = world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value = (.71, .81, 1., 1)
    sky.inputs['Strength'].default_value = 1.03
    # A slate backdrop separates the snow silhouette from the sky bounce.
    rays = world.node_tree.nodes.new('ShaderNodeLightPath')
    mix = world.node_tree.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (.71, .81, 1., 1)
    mix.inputs[2].default_value = (.20, .30, .45, 1)
    world.node_tree.links.new(rays.outputs['Is Camera Ray'], mix.inputs[0])
    world.node_tree.links.new(mix.outputs[0], sky.inputs['Color'])
    scene.world = world
    bpy.ops.object.light_add(type='SUN', location=(-4, 9, 8))
    sun = bpy.context.object
    sun.data.energy = 3.1
    sun.data.angle = .13
    sun.data.color = (1, .91, .80)
    sun.rotation_euler = (-sun.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=500, location=(0, 0, -.007))
    ground = bpy.context.object
    ground.name = 'Studio ground at gameplay zero'
    ground_mat = bpy.data.materials.new('Matte ground')
    ground_mat.diffuse_color = (.48, .55, .64, 1)
    ground.data.materials.append(ground_mat)
    mat = bpy.data.materials.new('Alpine atlas with baked prop AO')
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(ASSETS / 'textures/alpine.jpg'))
    tex.image.pack()
    tint = nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    blend = nodes.new('ShaderNodeMixRGB')
    blend.blend_type = 'MULTIPLY'
    blend.inputs[0].default_value = 1
    links = mat.node_tree.links
    links.new(tex.outputs[0], blend.inputs[1])
    links.new(tint.outputs[0], blend.inputs[2])
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = .8
    links.new(blend.outputs[0], bsdf.inputs['Base Color'])
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    views = {'rear': ((.16, 18.3, 3.01), (0, 4.67, 3.84), 44),
             'roof': ((13.6, 9.4, 6.18), (0, .20, 3.46), 42),
             'entry': ((-10, -15.4, 5.46), (0, -.44, 3.39), 46),
             'side': ((-17, 1.2, 3.7), (0, -.15, 3.52), 47)}

    objects = {'before': import_packed(SOURCE / 'aframe.glb', mat),
               'after': import_packed(dest / 'aframe.glb', mat)}
    for tag, obj in objects.items():
        obj.name = 'A-frame ' + tag
        obj.hide_render = obj.hide_viewport = tag == 'before'
    bpy.context.preferences.filepaths.save_version = 0
    def frame(view):
        loc, target, lens = views[view]
        cam.location = loc
        cam.data.lens = lens
        cam.rotation_euler = (V(target)-V(loc)).to_track_quat('-Z', 'Y').to_euler()

    for view in args.views:
        frame(view)
        for tag in args.render:
            for label, obj in objects.items():
                obj.hide_render = obj.hide_viewport = label != tag
            scene.render.filepath = str(stage / f'{tag}-{view}.png')
            bpy.ops.render.render(write_still=True)
    for label, obj in objects.items():
        obj.hide_render = obj.hide_viewport = label != 'after'
    frame('rear')
    bpy.ops.wm.save_as_mainfile(filepath=str(stage / 'aframe.blend'), compress=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('stage', type=Path)
    p.add_argument('--render', nargs='*', choices=['before', 'after'])
    p.add_argument('--size', type=int, default=1280)
    p.add_argument('--samples', type=int, default=8)
    p.add_argument('--views', nargs='+', default=['rear', 'roof', 'entry', 'side'])
    args = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    dest = args.stage.resolve() / 'props/alpine'
    if dest.resolve() == SOURCE.resolve():
        p.error('Use a separate staging directory')
    dest.mkdir(parents=True, exist_ok=True)
    for lod, budget in enumerate((925, 446, 189)):
        cabin = Cabin(lod)
        cabin.make()
        assert len(cabin.tri) <= budget
        name = 'aframe.glb' if lod == 0 else f'aframe.lod{lod}.glb'
        cabin.save(dest / name)
    (dest / 'aframe.lods').write_bytes((SOURCE / 'aframe.lods').read_bytes())
    if args.render is not None:
        args.render = args.render or ['before', 'after']
        studio(args.stage, dest, args)


if __name__ == '__main__':
    main()
