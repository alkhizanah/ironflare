"""Final form and surface pass on the baked Alpine kit.

python3 winterfit.py SOURCE/props/alpine STAGE/props/alpine --atlas-source SOURCE/textures --atlas-output STAGE/textures
The overlay includes the individual GLBs and their matching AO sidecars. Keep
the current LOD errors, tree spritemaps, texture sidecars and collision files.

Run after wear, workshop and tree bakes. Inputs and destination must be
different directories. The terrain, physical instances and collision meshes
are never rewritten. Packed kit charts use scan.RECT in the atlas's 1024 grid.
"""

import argparse
import json
import math
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageFilter

import eaves
import scan

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components

KIT = """aframe akja barn base bench boards boulders cabin cairn chair chalet cordwood drum fence finger firepit flood fort larch logcabin logs lookout mast outcrop patrol picnic pine probe pylon ranger refuge rope skirack skis slab spruce starthut toboggan top trough washhouse wayfinder""".split()
TREES = {"larch", "pine", "spruce"}
STAMP = "alpinekit winterfit"


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def clip(a):
    return np.clip(a, 0, 1)


def phase(x):
    return math.sin(x * 47.79 + 1.11) * 0.5 + 0.5


def group_ids(pos, tri):
    # Weld coincident seam points for the duration of deformation only.
    _, weld = np.unique(pos, axis=0, return_inverse=True)
    weld = weld.ravel()
    labels = np.empty(weld.max() + 1, int)
    for i, g in enumerate(components(weld[tri], len(labels))):
        labels[g] = i
    labels = labels[weld]
    ids = np.argsort(labels)
    return np.split(ids, np.flatnonzero(np.diff(labels[ids])) + 1)


def load(path):
    m = eaves.M(path)
    if m.doc["asset"].get("generator") == STAMP:
        raise ValueError(f"Already finished {path}")
    # The ranger booth is an older kit export with UV/index views reversed.
    prim = m.doc["meshes"][0]["primitives"][0]
    if prim["indices"] == 4:
        for kind in ("accessors", "bufferViews"):
            views = m.doc[kind]
            views[3], views[4] = views[4], views[3]
        for j in (3, 4):
            m.doc["accessors"][j]["bufferView"] = j
        prim["attributes"]["TEXCOORD_0"] = 4
        prim["indices"] = 3
    m.name = path.name.split(".")[0]
    m.lod = 2 if ".lod2" in path.name else 1 if ".lod1" in path.name else 0
    m.p = m.pt.copy()
    m.rgb = m.col[:, :3].astype(float)
    m.x, m.y, m.z = m.p.T
    m.tile = np.empty(len(m.p), "U10")
    m.tile[:] = ""
    u, v = m.uv.astype(float).T * (1024 / 65535)
    for tile, (x, y, w, h) in scan.RECT.items():
        m.tile[(u >= x) & (v >= y) & (u < x + w) & (v < y + h)] = tile
    m.snow = np.isin(m.tile, ["snow", "lip", "firn"]) | ((m.tile == "block") & (m.rgb.mean(1) > 140))
    m.end = np.isin(m.tile, ["end", "cut"])
    m.parts = []
    for ids in group_ids(m.pos, m.tri):
        q = m.p[ids]
        lo = q.min(0)
        hi = q.max(0)
        tags, count = np.unique(m.tile[ids], return_counts=True)
        if len(ids) < 3:
            continue
        m.parts.append(
            SimpleNamespace(i=ids, lo=lo, hi=hi, c=(lo + hi) / 2, d=hi - lo, t=tags[count.argmax()], tags=tags)
        )
    return m


class Patch:
    """Exchange redundant faces for local detail. Each donor is a complete
    connected component, including UV/normal splits and its AO sidecar."""

    def __init__(self, m):
        self.m = m
        self.removed = np.zeros(len(m.tri), bool)
        self.p = []
        self.c = []
        self.n = []
        self.t = []
        self.uv = []
        self.ao = []

    def donate(self, g, cost):
        mask = np.isin(self.m.tri[:, 0], g.i)
        if np.count_nonzero(mask & ~self.removed) < cost:
            return False
        self.removed |= mask
        return True

    def face(self, pts, tile, rgb, up=None):
        q = np.asarray(pts, float)
        n = unit(np.cross(q[1] - q[0], q[2] - q[0]))
        if up is not None and n @ up < 0:
            q = q[::-1]
            n = -n
        a, b, w, h = scan.RECT[tile]
        # Clamp to padded tile interiors, including narrow wood charts.
        plane = np.delete(q, np.argmax(abs(n)), axis=1)
        if np.ptp(plane[:, 0]) < np.ptp(plane[:, 1]):
            plane = plane[:, ::-1]
        uv = (plane - plane.min(0)) / np.maximum(1e-5, np.ptp(plane, axis=0))
        uv = ([a + 5, b + 5] + uv * [w - 10, h - 10]) * (65535 / 1024)
        offset = len(self.p)
        for j in range(len(q) - 2):
            self.t.append([offset, offset + j + 1, offset + j + 2])
        self.p.extend(q)
        self.uv.extend(uv)
        self.n.extend([127 * n] * len(q))
        self.c.extend([list(rgb) + [255]] * len(q))
        self.ao.extend([0xEE if n[1] > 0.35 else 0xBC if n[1] > -0.4 else 0x99] * len(q))

    def box(self, center, size, tile, rgb, skip=()):
        for i in range(3):
            for sign in (-1, 1):
                if (i, sign) in skip:
                    continue
                up = np.eye(3)[i] * sign
                sides = np.roll(np.array([[0, -1, -1], [0, 1, -1], [0, 1, 1], [0, -1, 1]]), i, axis=1)
                self.face(center + (sides + up) * size * 0.5, tile, rgb, up)

    def drift(self, x, y, z, w, h, d, seed, n=10):
        # A feathered rim with its perimeter tucked into the supporting face.
        rim = []
        for j in range(n):
            a = 2 * math.pi * j / n
            u, v = math.cos(a), math.sin(a)
            rim.append(
                [
                    x + w * 0.5 * math.copysign(abs(u) ** 0.72, u) * (0.83 + 0.19 * phase(seed + j)),
                    y - 0.002,
                    z + d * 0.5 * math.copysign(abs(v) ** 0.65, v) * (0.80 + 0.22 * phase(2 * seed - j)),
                ]
            )
        apex = [x + w * 0.14 * (phase(seed) - 0.5), y + h, z - d * 0.08]
        for j in range(n):
            self.face([rim[j - 1], apex, rim[j]], "snow", (231, 237, 243), [0, 1, 0])
            self.n[-2] = [0, 127, 0]

    def apply(self):
        if not self.p:
            return
        m = self.m
        assert len(self.t) <= np.count_nonzero(self.removed), (m.name, len(self.t), self.removed.sum())
        keep = m.tri[~self.removed]
        used, idx = np.unique(keep.ravel(), return_inverse=True)
        m.pt = np.vstack((m.pt[used], self.p))
        m.col = np.vstack((m.col[used], np.rint(self.c).astype(np.uint8)))
        m.nrm = np.vstack((m.nrm[used], np.rint(self.n).astype(np.int8)))
        m.uv = np.vstack((m.uv[used], np.rint(self.uv).astype(np.uint16)))
        m.tri = np.vstack((idx.reshape(-1, 3), len(used) + np.array(self.t)))
        if m.ao is not None:
            m.ao = np.r_[m.ao[:1], m.ao[1:][used], np.array(self.ao, np.uint8)]


def reform(m):
    # Protect small chamfers from quantization when moving roof lips, etc.
    a, b, c = m.tri.T

    def area(q):
        return np.cross(q[b] - q[a], q[c] - q[a])

    orig = area(m.p)
    _, seam = np.unique(m.pos, axis=0, return_inverse=True)
    seam = seam.ravel()
    for attempt in range(16):
        step = max(m.k, np.max(abs(m.pt)) / 32767)
        new = area(np.rint(m.pt / step) * step)
        bad = ((new * orig).sum(1) < 0.035 * (orig * orig).sum(1)) & ~m.patch.removed
        if not bad.any():
            break
        ids = np.isin(seam, seam[m.tri[bad]])
        m.pt[ids] = 0.5 * (m.pt[ids] + m.p[ids]) if attempt < 10 else m.p[ids]
    if bad.any():
        raise ValueError(f"{m.name} {bad.sum()} faces flipped")

    # Rotate the authored split normals by the change of tangent plane.
    def vn(ar):
        out = np.zeros_like(m.pt)
        for ids in m.tri.T:
            np.add.at(out, ids, ar)
        return unit(out)

    m.nrm = np.rint(127 * unit(m.nrm.astype(float) / 127 + vn(new) - vn(orig))).astype(np.int8)
    m.col[:, :3] = np.rint(np.clip(m.rgb, 0, 255))
    m.patch.apply()
    m.doc["asset"]["generator"] = STAMP
    assert len(m.pt) < 65536
    if m.ao is not None:
        assert len(m.ao) == len(m.pt) + 1


def scale(m, g, xyz, offset=(0, 0, 0), pivot=None):
    p = g.c if pivot is None else np.asarray(pivot)
    m.pt[g.i] = p + (m.pt[g.i] - p) * xyz + offset


def seats(m):
    patch = m.patch
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        if g.t != "snow":
            continue
        if m.name == "bench" and 0.45 < y < 0.66:
            if patch.donate(g, 20):
                patch.drift(-0.68, 0.484, 0.07, 0.60, 0.078, 0.53, 3, 9)
                patch.drift(-0.04, 0.484, -0.12, 1.04, 0.044, 0.185, 8, 6)
                patch.drift(0.74, 0.484, 0.19, 0.36, 0.022, 0.215, 4, 5)
            else:
                scale(m, g, (0.78, 0.61, 0.82), (-0.14, 0, -0.035), g.lo)
        elif m.name == "picnic" and y > 0.47:
            if patch.donate(g, 18):
                if y > 0.7:
                    for j in range(3):
                        patch.drift(
                            x + 0.08 * (phase(z + x + j) - 0.5),
                            0.84,
                            (j - 1) * 0.209,
                            w * (0.61 + 0.46 * phase(j + x)),
                            h * (0.53 + 0.24 * phase(j - x)),
                            0.275,
                            j + x,
                            6,
                        )
                else:
                    patch.drift(np.sign(x) * 0.78, 0.498, z, 0.47, 0.043, 0.315, x, 10)
                    patch.drift(x * 0.59, 0.498, z - 0.063, 0.49, 0.023, 0.12, z, 8)
            else:
                scale(m, g, (0.88, 0.63, 0.83), pivot=[x, g.lo[1], z])
        elif y > 0.9:
            scale(m, g, (0.98, 0.67, 0.95), pivot=[x, g.lo[1], z])
            m.pt[g.i, 1] += 0.011 * np.sin(m.x[g.i] * 9)
        else:
            scale(m, g, (1.13, 0.75, 0.87), pivot=[x, g.lo[1], z])


def ski_gear(m):
    patch = m.patch
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if m.name == "boards":
            if g.t == "paint" and h > 1.2:
                tip = clip((m.y[i] - 1.43) / 0.34)
                m.pt[i, 2] += (0.17 + 0.05 * phase(x)) * tip**2
                m.pt[i, 1] -= 0.035 * tip**2
                m.pt[i, 0] += (m.x[i] - x) * (0.14 * tip - 0.09 * np.exp(-(((m.y[i] - 0.95) / 0.39) ** 2)))
            elif g.t.startswith("beam") and 0.5 < y < 1.37 and z > 0.02:
                scale(m, g, (0.81, 1.09, 1.65), (0, 0.01, 0.024))
                m.rgb[i] *= 0.58 if d > 0.05 else 1.25
            elif g.t == "beam0" and w > 1.8 and y < 0.2 and z > 0.3 and patch.donate(g, 44):
                # Seat the tails on a deeper bearer. Its old bevel budget pays for
                # three folded retainers. Only the buried undersides are omitted.
                patch.box([0, 0.142, 0.3], [1.90, 0.076, 0.203], "beam0", (105, 96, 87))
                for bx in (-0.50, 0.02, 0.52):
                    patch.box([bx, 0.219, 0.293], [0.306, 0.092, 0.046], "plate", (117, 124, 130), skip=((1, -1),))
                patch.face([[-0.84, 0.133, 0.407], [0.84, 0.133, 0.407],
                            [0.84, 0.157, 0.4015], [-0.84, 0.157, 0.4015]], "plate", (84, 88, 93))
            elif g.t == "snow" and y < 0.14:
                scale(m, g, (0.95, 0.74, 0.85), pivot=[x, 0, z])
        elif m.name == "skis":
            if g.t in ("paint", "log") and h > 0.24:
                t = clip((m.y[i] - 1.375) / 0.345)
                m.pt[i, 2] += 0.13 * t * t
                m.pt[i, 1] -= 0.041 * t * t
                if h > 1:
                    # Sidecut follows the tilted ski's own longitudinal axis.
                    slope = np.linalg.lstsq(np.c_[m.y[i], np.ones(len(i))], m.x[i], rcond=None)[0]
                    side = m.x[i] - m.y[i] * slope[0] - slope[1]
                    m.pt[i, 0] += side * (0.09 + 0.23 * t - 0.17 * np.exp(-(((m.y[i] - 0.7) / 0.27) ** 2)))
            elif g.t.startswith("beam") and 0.45 < y < 0.9 and h < 0.21:
                scale(m, g, (1.07, 1.02, 1.6), (0, 0.003, 0.009))
                m.rgb[i] *= 0.66
        else:
            if w < 0.098 and 1.25 < y < 1.39:
                scale(m, g, (0.78, 1.39, 1.20), (0, -0.012, 0.012 * np.sign(z)))
                m.rgb[i] *= 0.65 + 0.13 * phase(x)
            elif h > 1.14:
                m.pt[i, 2] += np.sign(z) * 0.077 * clip((0.61 - m.y[i]) / 0.59)
                m.pt[i, 1] -= 0.035 * clip((0.35 - m.y[i]) / 0.33)
            elif g.t == "snow" and y > 1.42:
                scale(m, g, (0.96, 0.51, 0.8), pivot=[x, g.lo[1], z])
            elif g.t == "snow" and y < 0.25:
                scale(m, g, (1.12, 0.71, 1.23), pivot=[x, 0, z])


def sleds(m):
    patch = m.patch
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if m.name == "akja":
            if g.t == "canvas" and w > 0.59:
                if patch.donate(g, 12):
                    knots = [
                        (-0.41, 0.302),
                        (-0.35, 0.323),
                        (-0.22, 0.349),
                        (-0.05, 0.354),
                        (0.15, 0.349),
                        (0.33, 0.327),
                        (0.41, 0.3),
                    ]
                    for (a, ya), (b, yb) in zip(knots, knots[1:]):
                        patch.face(
                            [[a, ya, z - 0.042], [a, ya, z + 0.042], [b, yb, z + 0.042], [b, yb, z - 0.042]],
                            "canvas",
                            (92, 94, 90),
                            [0, 1, 0],
                        )
                else:
                    scale(m, g, (0.98, 0.66, 0.77))
            elif w > 0.7 and d > 1.4:
                rim = clip((m.y[i] - 0.243 - 0.10 * clip((m.z[i] - 0.45) / 0.35)) / 0.061)
                m.pt[i, 0] *= 1 - 0.028 * rim
                m.pt[i, 1] -= 0.013 * rim
                m.rgb[i] *= 1 - rim[:, None] * [0.09, 0.23, 0.28]
            elif x > 0.085 and 0.329 < y < 0.39 and w < 0.17:
                scale(m, g, (0.88, 0.76, 0.9), (0, 0.007, 0))
                m.rgb[i] = [154, 147, 136]
            elif z > 0.54 and y < 0.19:
                m.pt[i, 2] -= 0.062 * clip((m.y[i] - 0.102) / 0.085) ** 2
                m.pt[i, 1] += 0.015 * clip((m.y[i] - 0.09) / 0.10)
        elif g.t == "snow":
            if patch.donate(g, 20):
                patch.drift(-0.16, 0.194, -0.17, 0.069, 0.016, 0.38, 4, 7)
                patch.drift(0.20, 0.222, 0.118, 0.046, 0.021, 0.35, 2, 7)
                patch.drift(0.044, 0.223, -0.309, 0.28, 0.017, 0.044, 7, 6)
            else:
                scale(m, g, (0.72, 0.45, 0.61), pivot=[x, g.lo[1], z])
        elif np.any(m.snow[i]) and y > 0.161:
            # The original narrow beams had white top faces baked into the
            # atlas. Expose the wood below the three swept snow fragments.
            ids = i[m.snow[i]]
            r = m.p[ids]
            u = r[:, 2] if d > w else r[:, 0]
            v = r[:, 0] if d > w else r[:, 2]
            m.uv[ids] = np.rint(
                np.c_[
                    80 + 724 * (u - u.min()) / max(0.01, np.ptp(u)),
                    805 + 22 * (v - v.min()) / max(0.01, np.ptp(v)),
                ]
                * (65535 / 1024)
            )
            m.rgb[ids] = [222, 197, 157]
        elif abs(x) > 0.14 and z > 0.29 and w < 0.08:
            f = clip((m.y[i] - 0.125) / 0.17)
            m.pt[i, 2] += 0.015 * np.sin(f * math.pi) - 0.087 * f**2
            m.pt[i, 1] -= 0.024 * f
        elif g.t == "canvas":
            m.pt[i, 2] -= 0.013 * clip((m.y[i] - 0.09) / 0.15)


def tools(m):
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if m.name == "trough":
            if g.t == "snow" and h > 0.2:
                scale(m, g, (0.89, 0.39, 0.61), (0.0, -0.028, -0.07), [x, g.lo[1], z])
            elif g.t == "snow" and d > 0.95:
                scale(m, g, (0.67, 0.55, 0.81), pivot=[x, g.lo[1], z])
            elif g.t == "lime" and w > 0.18:
                m.pt[i, 1] -= 0.083
                m.rgb[i] *= [0.45, 0.65, 0.7]
            elif g.t == "end" or w > 0.58 and d > 1:
                m.rgb[i] *= [0.61, 0.68, 0.7]
                m.pt[i, 1] -= 0.015 * np.cos(2 * m.z[i])
        else:
            if g.t == "snow" and w > 0.75:
                face = clip((m.z[i] - 0.04) / 0.43) * clip((m.x[i] + 0.22) / 0.41)
                m.pt[i, 2] -= 0.168 * face
                m.pt[i, 1] -= 0.091 * face
                m.rgb[i] *= 1 - face[:, None] * [0.14, 0.09, 0.055]
            elif g.t == "snow":
                scale(m, g, (1.16, 1.12, 0.82), (0.04, 0.0, -0.03), [x, 0, z])
                m.pt[i, 0] += 0.35 * m.y[i]
            elif g.t == "plate":
                m.pt[i, 1] -= 0.053 * clip((0.54 - m.y[i]) / 0.30)
                m.pt[i, 2] -= 0.065 * clip((0.54 - m.y[i]) / 0.30)


def geology(m):
    # Strata have shared strike through snow and stone. Only the weather
    # facing ledges are swept clear, sheltered benches get a deeper drift.
    X, Y, Z = m.p.T
    for g in m.parts:
        i = g.i
        x, y, z = g.c
        w, h, d = g.d
        snowy = g.t in ("lip", "snow", "firn")
        if m.name == "boulders":
            if snowy and y > 0.14 and w < 0.20 and x < -0.9 and m.patch.donate(g, 26):
                m.patch.drift(-0.945, 0.183, 0.056, 0.16, 0.064, 0.17, 7, 8)
                m.patch.drift(-0.307, 0.331, 0.35, 0.532, 0.144, 0.56, 5, 9)
                m.patch.drift(0.217, 0.445, 0.321, 0.547, 0.116, 0.595, 3, 9)
            elif snowy and y > 0.14:
                full = clip((0.94 - y) * 1.6)
                scale(
                    m,
                    g,
                    (0.81 + 0.34 * full, 0.91 + 0.13 * full, 1 + 0.08 * full),
                    (-0.029 * min(1, w * 3), 0.005, 0.012),
                    [x, g.lo[1], z],
                )
                m.pt[i, 1] -= 0.028 * clip((X[i] - x) / max(0.1, w) * 2)
            elif snowy:
                scale(m, g, (0.94, 1.47, 0.87), pivot=[x, 0, z])
            else:
                m.pt[i, 0] += 0.052 * (Y[i] - y) * math.sin(6 * x + 2)
                m.rgb[i] *= 1 - 0.13 * clip((0.36 - Y[i]) * 3)[:, None]
        elif m.name == "cairn":
            if snowy and y > 0.85:
                scale(m, g, (0.69, 0.56, 0.68), (-0.047, -0.02, 0.03), [x, g.lo[1], z])
                m.pt[i, 1] += 0.024 * np.sin(13 * X[i] + 6 * Z[i])
            elif g.t == "rock" and w > 0.39:
                row = round((y - 0.08) / 0.158)
                scale(
                    m,
                    g,
                    (0.95 + 0.10 * phase(row), 1.07, 0.86 + 0.10 * phase(row + 1)),
                    (0.055 * math.sin(row * 4 + 0.7), -0.006, 0.049 * math.cos(row * 4)),
                )
                m.pt[i, 1] += (X[i] - x) * 0.044 * math.sin(row)
                m.rgb[i] *= 0.83 + 0.17 * phase(row)
        elif m.name == "outcrop":
            if g.t == "rock" and h > 1.5:
                joint = clip(1 - abs(X[i] - 0.37 - 0.21 * (Y[i] - 1)) / 0.284) * clip((Z[i] + 0.16) * 2.3)
                m.pt[i, 2] -= 0.224 * joint
                m.pt[i, 0] += 0.08 * joint
                m.rgb[i] *= 1 - 0.36 * joint[:, None]
            elif snowy and y > 1.5:
                scale(m, g, (0.73, 0.79, 0.93), (-0.112, -0.039, 0.034), [x, g.lo[1], z])
            elif snowy and 0.46 < y < 0.86:
                scale(m, g, (1.13, 1.31, 1.12), (-0.092, -0.018, -0.036), [x, g.lo[1], z])
        elif m.name == "slab":
            m.pt[i, 1] += 0.07 * X[i] * clip(Y[i] / 0.27)
            if snowy and w > 1:
                clear = clip((Z[i] - 0.13 + 0.33 * X[i]) * 2.2)
                m.pt[i, 2] -= 0.19 * clear
                m.pt[i, 0] -= 0.16 * clear
                m.pt[i, 1] -= 0.048 * clear + 0.013 * np.sin(8 * X[i] + 7 * Z[i])
            elif not snowy:
                wet = clip((Z[i] - 0.24) * 3) * clip(1 - abs(X[i] + 0.21 * Y[i] - 0.39) / 0.24)
                m.rgb[i] *= 1 - wet[:, None] * [0.24, 0.21, 0.17]
                m.pt[i, 2] -= 0.052 * wet


def timber(m):
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if g.t == "snow":
            if m.name == "logs" and w > 0.8:
                if m.patch.donate(g, 20):
                    m.patch.drift(-0.323, 1.004, 0.084, 0.297, 0.087, 1.09, 1, 7)
                    m.patch.drift(-0.01, 0.992, -0.07, 0.31, 0.079, 1.21, 3, 7)
                    m.patch.drift(0.319, 1.004, -0.017, 0.27, 0.069, 0.98, 9, 6)
                else:
                    scale(m, g, (0.78, 0.73, 0.81), (0, -0.03, 0), [x, g.lo[1], z])
            elif m.name == "logs":
                scale(
                    m,
                    g,
                    (0.73, 0.59, 0.74),
                    (-0.096 * np.sign(x), -0.052, 0.08 * math.sin(x * 4)),
                    [x, g.lo[1], z],
                )
            else:
                m.pt[i, 1] += 0.023 * np.sin(m.x[i] * 12 + 0.56)
                scale(m, g, (0.96, 0.77, 0.94), (0, -0.009, 0), [x, g.lo[1], z])
            continue
        if m.name == "logs":
            if w > 1 or y < 0.16:
                continue
            # End cap inlays are separate surfaces and must move with their log.
            cx, cy = round(x / 0.16) * 0.16, round((y - 0.30) / 0.285) * 0.285 + 0.30
            dz = 0.079 * math.sin(16 * cx + 10 * cy)
            diam = 0.936 + 0.077 * phase(cx + cy)
            scale(m, g, (diam, diam, 1), (0, -0.006, dz), [cx, cy, 0])
        else:
            if g.t == "end" and w > 0.32:
                scale(m, g, (0.96, 0.89, 1), (0.0, 0.012 * math.sin(y * 12), 0.008 + 0.014 * phase(x + y)))
                m.rgb[i] *= [0.68, 0.66, 0.63]
                continue
            if d < 0.30 or w > 0.32 or h > 0.32 or abs(x) > 0.9:
                continue
            dz = 0.044 * math.sin(x * 19.5 + y * 14.2)
            diam = 0.933 + 0.086 * phase(x + 1.3 * y)
            scale(m, g, (diam, diam, 0.98 + 0.08 * phase(x - y)), (0, -0.008, dz))
        m.rgb[i] *= 0.84 + 0.09 * phase(x + y)
        ends = m.end[i]
        m.rgb[i[ends]] *= [0.80, 0.76, 0.71]
        if not ends.any() and g.t == "bark":
            m.rgb[i] *= [0.84, 0.8, 0.75]


def winterworks(m):
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if m.name == "fort":
            if h < 0.12:
                if m.patch.donate(g, 21):
                    m.patch.drift(0, 0.028, -0.58, 1.981, 0.392, 0.82, 3, 9)
                    for side in (-1, 1):
                        m.patch.drift(0.879 * side, 0.043, 0.01, 0.74, 0.264, 1.33, 6 + side, 6)
                else:
                    scale(m, g, (1.23, 1.65, 1.32), (0, 0, -0.24), [x, 0, z])
                continue
            row = round((y - 0.18) / 0.36)
            scale(
                m,
                g,
                (1.07 if row == 0 else 1.025, 1.09 if row == 0 else 1.06, 1.043),
                (0.041 * math.sin(3 * z + row), -0.028 - 0.008 * row, 0.034 * math.sin(6 * x)),
            )
            m.pt[i, 1] += (m.x[i] - x) * 0.027 * math.sin(x * 6 + z)
            m.rgb[i] *= 1 - 0.15 * clip((y - m.y[i] + 0.06) * 4)[:, None]
        elif m.name == "firepit":
            r = math.hypot(x, z)
            if r > 0.76 and h < 0.27:
                scale(m, g, (1, 0.76 + 0.4 * phase(x + z * 1.8), 1), pivot=[x, 0, z])
                inner = clip((0.94 - np.hypot(m.x[i], m.z[i])) / 0.17)
                m.pt[i, 1] -= 0.037 * inner * clip(m.y[i] * 6)
                m.rgb[i] *= 1 - inner[:, None] * [0.34, 0.36, 0.39]
            elif w > 1.1:
                m.pt[i, 1] *= 0.63
                m.rgb[i] *= [0.77, 0.75, 0.73]
        elif m.name == "fence":
            if g.t == "snow":
                if y > 1.39:
                    scale(m, g, (0.89, 0.16 + 0.68 * phase(x * 3), 0.88), (0, -0.007, 0), [x, g.lo[1], z])
                elif y > 0.5:
                    scale(m, g, (0.97, 1.28, 1.53), pivot=[x, g.lo[1], z])
                    m.pt[i, 1] += 0.013 * np.sin(m.x[i] * 11 + 4 * y)
                elif d > 0.44:
                    m.pt[i, 1] *= 0.76 + 0.27 * np.sin(m.x[i] * 3.2 + 0.43)
                    m.pt[i, 2] -= 0.063
        elif m.name == "drum":
            if g.t == "tank":
                radius = np.hypot(m.y[i] - 0.6, m.z[i])
                m.pt[i, 0] += np.sign(m.x[i]) * 0.029 * clip(1 - (radius / 0.33) ** 2)
                m.rgb[i] *= 1 - 0.16 * clip((0.45 - m.y[i]) / 0.17)[:, None]
            elif g.t == "tin":
                if abs(x) > 0.36 and m.patch.donate(g, 36):
                    side = np.sign(x)
                    top = side * 0.477
                    bottom = side * 0.428
                    a = np.arange(12) * math.pi / 6 + math.pi / 12
                    ring = np.c_[np.full(12, top), y + 0.353 * np.cos(a), 0.353 * np.sin(a)]
                    for j in range(12):
                        p = ring[j - 1]
                        q = ring[j]
                        shift = [bottom - top, 0, 0]
                        m.patch.face([p, q, q + shift, p + shift], "tin", (107, 115, 123), [0, p[1] - y, p[2]])
                        m.patch.face([p, q, [side * 0.534, y, 0]], "plate", (138, 143, 145), [side, 0, 0])
                    continue
                scale(m, g, (0.72, 1.01, 1.01))
                m.rgb[i] *= [0.82, 0.86, 0.88]
            elif g.t == "snow" and y > 0.8:
                scale(m, g, (0.87, 0.53, 0.65), (0.14, -0.009, -0.096), [x, g.lo[1], z])
            elif d > 0.75 and y > 0.17:
                scale(m, g, (1.35, 1.29, 1.01))
            elif x > 0.45 and 0.5 < y < 0.7:
                scale(m, g, (1.25, 1.15, 1.15), (0.054, 0, 0))


def trailmarkers(m):
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if w < 0.35 or y < 1.2:
            continue
        if m.name == "wayfinder":
            row = round((y - (1.75 if g.t == "snow" else 1.58)) / 0.36)
            length = (0.84, 1.14, 0.95)[max(0, min(2, row))]
            if g.t == "snow" and m.patch.donate(g, 36):
                m.patch.drift(x, y - 0.052, z, 0.825 * length, 0.037, 0.105, 3 + row, 12)
                for cx in (-0.114, 0.114):
                    m.patch.box([cx, y - 0.17, 0.107], [0.05, 0.055, 0.108], "plate", (112, 115, 119))
            elif g.t == "snow":
                scale(m, g, (length, 0.59, 0.81), (0, -0.047, 0))
            else:
                scale(m, g, (length, 0.76, 0.81), (0, 0, -0.003))
                m.rgb[i] *= 0.85 + 0.1 * phase(row)
        else:
            dy = 0.025 if y > 2.04 else -0.046 if x < 0 else -0.104 if z < 0 else -0.029
            if g.t == "snow":
                scale(m, g, (0.96, 0.58, 0.97), (0, dy - 0.026, 0))
            else:
                scale(m, g, (1.02, 0.84, 1.02), (0, dy, 0))
                far = clip((np.hypot(m.x[i], m.z[i]) - 0.6) / 0.1)
                m.pt[i, 1] -= 0.037 * far * clip((m.y[i] - y + 0.012) / 0.066)
                m.rgb[i] *= 1 - 0.35 * clip((y - m.y[i]) / 0.077)[:, None]


def lift(m):
    if m.name == "rope":
        # See alpinelift.zig for the matching span transform. The nominal span
        # is twelve metres long. Its endpoint rings slightly overlap the next.
        for g in m.parts:
            i = g.i
            z = m.z[i]
            if g.d[2] > 8:
                m.pt[i, 2] *= 6.012 / 5.994
                m.pt[i, 0] = g.c[0] + (m.x[i] - g.c[0]) * (1.12 + 0.23 * m.lod)
            m.pt[i, 1] -= 0.025 + 0.09 * z
            m.rgb[i] = m.rgb[i] * 0.63 + [23, 26, 28]
        return
    for g in m.parts:
        x, y, z = g.c
        w, h, d = g.d
        i = g.i
        if m.name == "chair":
            if y > 3.55:
                scale(m, g, (1.35, 1.06, 1.21), (0.466, 0, 0))
                m.rgb[i] *= 0.68 if y < 3.8 else 1.14
            elif y > 2 and h > 1.3:
                t = clip((m.y[i] - 2.15) / 1.52)
                m.pt[i, 0] += 0.466 * t * t * (3 - 2 * t)
                m.pt[i, 2] += 0.107 * np.sin(np.pi * t)
                m.rgb[i] *= 1.37
            elif y < 1.36 and h > 0.9 and abs(x) > 0.68:
                m.pt[i, 2] += 0.072 * clip((m.y[i] - 0.42) / 0.38)
            elif y < 0.45 and z > 0.49:
                scale(m, g, (1, 1.08, 1.2))
                m.rgb[i] *= 1.2
        elif m.name == "pylon":
            if g.t == "snow" and y > 8.9:
                scale(m, g, (0.9, 0.44, 0.79), pivot=[x, g.lo[1], z])
            elif abs(x) > 1.6 and 0.3 < h < 0.56 and d > 0.3:
                scale(m, g, (1.32, 1, 1))
                # The existing rings have an oversized open bore around a
                # 36 mm axle. Dishing the cheeks down to it keeps the
                # outer running radius and avoids a second spoke mesh.
                hub_z = min((-0.72, -0.25, 0.25, 0.72), key=lambda v: abs(v - z))
                radius = np.hypot(m.y[i] - 8.9, m.z[i] - hub_z)
                bore = i[radius < 0.189]
                m.pt[bore, 0] = x + 0.66 * (m.x[bore] - x)
                m.pt[bore, 1] = 8.9 + 0.23 * (m.y[bore] - 8.9)
                m.pt[bore, 2] = hub_z + 0.23 * (m.z[bore] - hub_z)
                m.rgb[i] *= [0.90, 0.83, 0.88]
                m.rgb[bore] *= [0.55, 0.54, 0.47]
            elif abs(x) > 1.6 and w > 0.18 and h < 0.12:
                scale(m, g, (1.38, 1.61, 1.56))
                m.rgb[i] = [152, 158, 159]
            elif 0.15 < abs(x) < 0.28 and h > 6:
                scale(m, g, (1.11, 1.021, 1.06), pivot=[x, g.lo[1], z])
            elif y > 9 and w > 3:
                scale(m, g, (1, 0.84, 1.18))
        elif m.name == "mast":
            if x * x + z * z > 0.77 and y < 0.18:
                scale(m, g, (2.25, 1.81, 2.25), pivot=[x, 0, z])
            elif h > 3 and 0.48 < abs(z) + abs(x) < 1.05:
                frac = (m.y[i] - g.lo[1]) / h
                a = g.lo + frac[:, None] * g.d
                for k in (0, 2):
                    if np.corrcoef(m.p[i, k], m.y[i])[0, 1] < 0:
                        a[:, k] = g.hi[k] - frac * g.d[k]
                    m.pt[i, k] += 0.47 * (m.p[i, k] - a[:, k])
                m.rgb[i] *= 1.43
            elif y > 4.12 and h < 0.2:
                scale(m, g, (1.23, 1.06, 1.23))
                if g.t == "paint":
                    m.rgb[i] *= [0.79, 0.84, 0.91]
        elif m.name == "flood" and y > 5:
            if g.t == "snow":
                if m.patch.donate(g, 28):
                    for cx in (-0.47, 0.47):
                        m.patch.drift(cx, 5.889, 0.105, 0.83, 0.087, 0.47, cx, 14)
                else:
                    scale(m, g, (0.91, 0.48, 0.87), pivot=[x, g.lo[1], z])
            elif g.t == "lime":
                scale(m, g, (0.92, 0.92, 1), (0, 0, 0.008))
                m.rgb[i] *= [1.17, 1.12, 1.09]
            elif g.t.startswith("beam") and z > 0.4:
                scale(m, g, (1.06, 0.65, 1.53), (0, 0.011, 0.012))
                m.rgb[i] *= 0.72
            elif g.t.startswith("beam") and z > 0.3:
                scale(m, g, (1.04, 1.04, 0.98))
                m.rgb[i] *= 0.64
            elif g.t == "plate":
                scale(m, g, (0.93, 1, 1))
            elif y < 5.38:
                scale(m, g, (1.52, 1.12, 1.22), (0.17, 0, 0))


def stations(m, g):
    x, y, z = g.c
    w, h, d = g.d
    i = g.i
    base = m.name == "base"
    center = 1.75 if base else 3.24
    alt = 1.94 if base else 9.60
    if abs(y - alt) < 0.12 and abs(x) < 2.18 and abs(z - center) < 1.6:
        if w > 3.8:
            # The inner flange stays proud over a shadowed steel web.
            r = np.hypot(m.x[i], m.z[i] - center)
            rim = r > (2.23 if base else 2.16)
            m.rgb[i] *= [0.68, 0.61, 0.56]
            m.rgb[i[rim]] *= [1.2, 1.30, 1.38]
            m.pt[i[~rim], 1] = alt + (m.y[i[~rim]] - alt) * 0.71
        elif g.t == "paint":
            scale(m, g, (1, 0.78, 1))
            m.rgb[i] *= [1.25, 1.17, 1.08]
        elif max(w, d) < 1:
            scale(m, g, (1.07, 1.32, 1.07))
            m.rgb[i] *= 1.6
    elif base and abs(y - 1.98) < 0.08 and abs(x) > 2.3 and d > 5.5 and w < 0.1:
        m.pt[i, 0] += np.sign(x) * 2.35 - x
        m.rgb[i] *= 1.4
    elif base and abs(y - 8.97) < 0.13 and g.t == "snow" and w > 4:
        # Redistribute the large old crosshead cap into a short run of line
        # tangent to each pilot roller, plus a narrow strip of settled snow.
        if m.patch.donate(g, 24):
            for cx in (-2.366, 2.366):
                m.patch.box(
                    [cx, 10.08, -5.625], [0.064, 0.056, 0.79], "plate", (101, 106, 111), skip=((2, -1), (2, 1))
                )
            m.patch.drift(0, 8.896, -5.25, 4.63, 0.095, 0.48, 6, 8)
    elif not base:
        if abs(y - 9.59) < 0.07 and w < 0.11 and d > 2:
            # The original return legs pointed away from the arriving line.
            t = 1 - clip((m.z[i] - 3.24) / 2.16)
            m.pt[i, 2] = 3.24 - 9.25 * t
            m.pt[i, 0] += (np.sign(x) * 2.285 - x) + np.sign(x) * 0.081 * t
            m.pt[i, 1] += 0.05 + 1.16 * t
            m.rgb[i] *= 0.88
        elif abs(y - 9.89) < 0.10 and 0.8 < w < 1.2:
            if m.patch.donate(g, 40):
                m.patch.box([0, 9.9, 3.07], [1, 0.27, 1.34], "plate", (100, 127, 135))
                m.patch.box([0, 10.18, 2.76], [6.69, 0.32, 0.42], "beam0", (99, 108, 105))
                m.patch.box([0, 10.04, 3.18], [0.34, 0.23, 0.43], "plate", (77, 87, 91))
                m.patch.face(
                    [[-2.47, 10.75, -6.01], [-2.47, 10.79, -6.01], [2.47, 10.79, -6.01], [2.47, 10.75, -6.01]],
                    "beam1",
                    (69, 78, 83),
                )
        elif 3 < y < 3.5 and z > 5.8:
            scale(m, g, (1, 1.25, 1.6), (0, -0.012, 0))


def balcony(m):
    cap = next((g for g in m.parts if g.t == "snow" and g.c[2] > 5 and g.d[0] > 9), None)
    back = next((g for g in m.parts if g.t == "rail" and g.d[0] > 9), None)
    if cap is None or back is None or not m.patch.donate(cap, 120):
        return
    # Pair the open sawn stiles with the workdetail.zig shadow rails.
    scale(m, back, (1, 0.14, 2.2), (0, -0.514, 0))
    m.rgb[back.i] *= 0.72
    for j in range(24):
        cx = -5.1 + 0.425 * (j + 0.5)
        c = (209, 186, 137) if j % 3 else (221, 197, 151)
        # Two broad shoulders taper to the waist, exposing the wall behind.
        for ya, yb, wa, wb in [(3.66, 4.16, 0.146, 0.054), (4.16, 4.72, 0.054, 0.146)]:
            m.patch.face(
                [[cx - wa, ya, 5.214], [cx + wa, ya, 5.214], [cx + wb, yb, 5.214], [cx - wb, yb, 5.214]],
                "board1",
                c,
                [0, 0, 1],
            )
    for j in range(3):
        m.patch.drift((j - 1) * 3.46, 4.918, 5.23, 3.61, 0.11 + 0.035 * phase(j), 0.33, j, 8)


def buildings(m):
    patch = m.patch
    if m.name == "chalet":
        balcony(m)
    for g in m.parts:
        i = g.i
        x, y, z = g.c
        w, h, d = g.d
        if m.name in ("top", "base"):
            stations(m, g)
        if g.t == "snow" and y > 2.72 and min(w, d) > 1.6:
            # Wind loading varies along the exposed eave. Keep bottom edges
            # in the roof, rather than translating the entire sheet uphill.
            u = m.z[i] if m.name not in ("washhouse", "cabin") else m.x[i]
            pulse = 0.5 + 0.31 * np.sin(u * 1.71 + x) + 0.17 * np.cos(u * 3.72 - z)
            if m.name == "aframe":
                run = abs(m.x[i])
                width = 0.951 + 0.114 * pulse
                m.pt[i, 0] *= width
                m.pt[i, 1] += 2.44 * run * (1 - width) - 0.015
                m.pt[i, 2] = z + (m.z[i] - z) * 0.975
            elif m.name == "patrol":
                scale(m, g, (0.97, 0.64, 0.976), pivot=[x, g.lo[1], z])
                m.pt[i, 1] += 0.049 * (pulse - 0.45)
            elif m.name == "cabin":
                if z > 2.5:
                    m.pt[i, 1] -= 0.142 - 0.055 * pulse
                    m.pt[i, 2] -= 0.084 + 0.086 * pulse
                else:
                    m.pt[i, 1] -= 0.055 + 0.069 * pulse
                    m.pt[i, 2] -= 0.042 * clip(m.z[i])
                m.pt[i, 0] *= 0.982
            else:
                m.pt[i, 0] *= 0.996 if m.name in ("starthut", "logcabin") else 0.977
                m.pt[i, 1] -= (
                    (0.013 + 0.056 * pulse)
                    if m.name in ("starthut", "logcabin", "barn")
                    else (0.038 + 0.107 * pulse)
                )
                m.pt[i, 2] = z + (m.z[i] - z) * (0.995 if m.name == "starthut" else 0.978)
            m.rgb[i] *= 0.94 + 0.059 * pulse[:, None]
        if m.name in ("cabin", "barn") and g.t == "log":
            m.rgb[i[m.end[i]]] *= [0.78, 0.74, 0.71]
        if m.name == "aframe":
            if h > 5 and d < 0.32 and w > 2:
                scale(m, g, (1.012, 1, 1.32))
                m.rgb[i] *= [1, 1.04, 1.12]
            elif g.t == "tin" and d > 7:
                m.rgb[i] *= [0.87, 0.91, 0.96]
                m.pt[i, 0] += np.sign(x) * 0.019 * clip((y - m.y[i] + 1) / 2)
            elif g.t == "snow" and d > 7 and y < 1:
                # Exchange the high-poly wall drift for a shorter ground
                # bank and several tapered patches resting on the roof seams.
                if patch.donate(g, 54):
                    patch.drift(x, 0.004, z, 0.57, 0.52, 8.2, x, 18)
                    s = np.sign(x)
                    for j, (cy, cz) in enumerate(((2.13, -2.7), (2.13, 0.31), (4.29, 1.28))):
                        cz += s * 0.37

                        def roof(dy, dz, rise):
                            return [s * (2.581 - (cy + dy) * 0.395 + rise), cy + dy, cz + dz]

                        rim = [
                            roof(dy, dz, -0.017)
                            for dy, dz in (
                                (-0.15, -0.8),
                                (-0.18, 0.2),
                                (-0.08, 1.15),
                                (0.12, 1.25),
                                (0.28, 0.92),
                                (0.35, 0.55),
                                (0.28, -0.25),
                                (0.23, -1.02),
                                (0.03, -1.18),
                            )
                        ]
                        for k in range(9):
                            patch.face(
                                [rim[k - 1], rim[k], roof(0.055, 0.12, 0.096)],
                                "snow",
                                (225, 231, 238),
                                [s, 0.39, 0],
                            )
        elif m.name == "barn":
            if g.t == "snow" and y < 0.45 and w > 2.4:
                scale(m, g, (1.28, 1.08, 1.12), pivot=[x, 0, z])
                m.pt[i, 1] *= 0.73 + 0.32 * clip(abs(m.x[i]) / 1.8)
            elif abs(x) > 3.7 and d > 9 and h < 0.25:
                scale(m, g, (1.36, 1.4, 1.016))
                m.rgb[i] *= 1.27
            elif d < 1.65 and 3.37 < y < 4.96 and abs(z) > 4 and h < 0.4:
                scale(m, g, (1, 1, 1.23))
        elif m.name == "cabin" and x > 4 and g.t == "snow" and y > 7:
            if patch.donate(g, 20):
                patch.box([4.43, 6.73, -1.26], [1.103, 0.24, 1.36], "plate", (112, 117, 120), skip=((1, -1),))
                patch.drift(4.43, 7.46, -1.26, 0.88, 0.083, 1.1, 1, 10)
        elif m.name == "logcabin":
            if g.t in ("log", "bark", "end", "cut") and y < 3.2:
                outer = abs(m.x[i]) > 2.89
                depth = abs(m.z[i]) > 3.34
                # Courses are a half-log out of phase on adjacent walls.
                alt = 0.104 * math.cos(6.54 * (y - 0.39)) + 0.042
                if w > d:
                    m.pt[i[outer], 0] += np.sign(m.x[i[outer]]) * alt
                else:
                    m.pt[i[depth], 2] -= np.sign(m.z[i[depth]]) * alt
                m.rgb[i[m.end[i]]] *= [0.62, 0.68, 0.72]
                m.rgb[i[outer & depth]] *= [0.78, 0.74, 0.73]
            elif y > 3.25 and abs(z) > 3.15 and w < 5:
                m.rgb[i] *= 0.78
        elif m.name == "lookout":
            if w > 5 and d > 5 and 7.5 < y < 7.8 and patch.donate(g, 44):
                patch.box([0, 7.64, 0], [5.2, 0.34, 5.2], "board1", (223, 197, 152))
                for side in (-1, 1):
                    patch.box(
                        [0, 7.35, 1.876 * side], [4.87, 0.29, 0.24], "board2", (155, 132, 103), skip=((1, 1),)
                    )
                    for col in (-1, 1):
                        q = np.array([1.865 * col, 7.35, 2.041 * side])
                        patch.face(
                            q + [[-0.195, -0.198, 0], [0.195, -0.198, 0], [0.195, 0.144, 0], [-0.195, 0.144, 0]],
                            "plate",
                            (97, 105, 103),
                            [0, 0, side],
                        )
            elif h > 7 and w < 1:
                m.pt[i, 0] += 0.026 * np.sign(m.x[i] - x)
                m.pt[i, 2] += 0.026 * np.sign(m.z[i] - z)
            elif 5.9 < y < 6.6 and h > 2:
                scale(m, g, (1, 1.064, 1))
        elif m.name == "patrol":
            if g.t == "paint" and z > 1.95:
                scale(m, g, (1, 1, 0.77), (0, 0, -0.031))
                m.rgb[i] *= [1.14, 0.95, 0.94]
            elif g.t == "snow" and z > 2 and y < 0.45:
                if patch.donate(g, 16):
                    patch.drift(-0.91, 0.012, 2.07, 1.88, 0.28, 0.445, 7, 8)
                    patch.box(
                        [1.03, 0.092, 2.186],
                        [1.23, 0.194, 0.525],
                        "board2",
                        (182, 158, 121),
                        skip=((1, -1), (2, -1)),
                    )
        elif m.name == "ranger":
            if g.t == "canvas":
                f = clip((-m.x[i] - 3.49) / 1.28)
                m.pt[i, 1] = y + (m.y[i] - y) * (1 - 0.39 * f) - 0.12 * f * f
                m.pt[i, 2] += 0.113 * np.sin(8 * f) * f
                m.rgb[i] *= [1.28, 1.06, 1.01]
            elif abs(x + 3.44) < 0.04 and y > 7:
                scale(m, g, (1.32, 1.14, 1.33))
            elif 1.2 < y < 1.29 and w > 2.6:
                scale(m, g, (1.05, 1.71, 1.19), (0, -0.013, 0.037))
                m.rgb[i] *= 0.7
            elif 1.7 < y < 1.85 and w > 2.4 and z > 1:
                scale(m, g, (0.97, 0.94, 0.82), (0, 0, -0.016))
        elif m.name == "refuge":
            if x > 2.6 and g.t == "snow" and y > 1.4:
                scale(m, g, (1.47, 0.83, 1.27), (0.063, -0.771, 0.173))
            elif x > 2.6 and g.t == "snow" and y < 1.4:
                m.pt[i, 0] += 0.37 * clip(1 - m.y[i] / 1.36)
                m.pt[i, 1] *= 0.63 - 0.23 * clip((m.x[i] - 3) / 0.71)
                m.pt[i, 1] -= 0.036
                m.pt[i, 2] = z + (m.z[i] - z) * 1.09
            elif g.t == "plate" and 4.48 < y < 5 and abs(x - 1.25) < 0.21:
                scale(m, g, (1.44, 1.27, 1.47), (0, 0.083, 0))
                m.pt[i, 1] -= 0.54 * (m.x[i] - x)
                m.rgb[i] *= 0.77
        elif m.name == "starthut":
            if z > 1.5 and 0.19 < y < 0.35 and w > 1.5:
                m.pt[i, 1] -= 0.018 * clip((m.z[i] - 1.81) / 0.43)
                m.rgb[i] *= 1 - 0.21 * clip(1 - abs(m.x[i]) / 0.84)[:, None]
            elif z > 1.74 and g.t == "paint":
                scale(m, g, (1, 1.32, 1.38))
                m.rgb[i] *= [1.12, 1.09, 0.92]
            elif g.t == "masonry" and z > 1.82 and y < 0:
                scale(m, g, (0.94, 0.98, 0.78), (0, 0, -0.071))
        elif m.name == "washhouse":
            if z > 2 and 2.36 < h < 2.55 and w < 0.21:
                scale(m, g, (1.08, 1, 0.84), (0, 0, -0.036))
                m.rgb[i] *= 0.67
            elif z > 2 and 2.36 < h < 2.55:
                m.rgb[i] *= 0.83 + 0.15 * phase(round(x / 2.1 + 0.5))
                m.pt[i, 2] -= 0.022
            elif z > 2 and g.t.startswith("beam") and 1.2 < y < 1.54:
                scale(m, g, (1.43, 1.11, 1.47), (0, 0, -0.011))
                m.rgb[i] *= 1.93
            elif z > 1.75 and g.t == "snow" and y > 3 and w > 2 and patch.donate(g, 28):
                patch.drift(2.2, 3.464, 1.82, 2.53, 0.088, 0.75, 7, 10)
                for j in range(3):
                    patch.drift(2.1 * (j - 1), 0.004, 2.37, 0.84, 0.071, 0.68, j, 6)


def conifer(path, dest):
    data = bytearray(path.read_bytes())
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    offset = 28 + n
    if doc["asset"].get("generator") == STAMP:
        raise ValueError(f"Already finished {path}")
    key = path.name.split(".")[0]
    count = 0
    for prim in doc["meshes"][0]["primitives"]:
        attrs = {k: accessor(doc, data, offset, v) for k, v in prim["attributes"].items()}
        q = attrs["POSITION"]
        norm = attrs["NORMAL"]
        col = attrs["COLOR_0"]
        tri = accessor(doc, data, offset, prim["indices"]).reshape(-1, 3)
        count += len(tri)
        p = q.astype(float)
        x, y, z = p.T
        r = np.hypot(x, z)
        a = np.arctan2(z, x)
        f = clip((r - 0.085) / 0.68) * clip(y / 0.72)
        bark = prim.get("material", 0) == 0
        if key == "larch":
            ext = 0.14 * f + 0.13 * f * clip((y - 3.55) / 2.2)
            q[:, 1] += f * (0.044 + 0.062 * np.sin(3 * a + 1.2 * y))
            if bark:
                # Expand the cross section of lateral branch tubes about
                # their own centerline. Trunk and tuft pivots stay put.
                for g in group_ids(q, tri):
                    if len(g) < 6 or np.ptp(y[g]) > 1.95 or np.max(r[g]) < 0.31:
                        continue
                    c = p[g].mean(0)
                    along = np.linalg.svd(p[g] - c, full_matrices=False)[2][0]
                    delta = p[g] - c
                    radial = delta - np.outer(delta @ along, along)
                    q[g] += radial * 0.48
        elif key == "pine":
            window = clip((np.cos(3 * a + 0.25 * y) + 0.41 * np.sin(5 * a - 1.28 * y) - 0.41) * 1.7)
            ext = f * (0.085 - 0.25 * window + 0.081 * np.sin(4 * a + 2.09 * y))
            q[:, 1] += f * (0.135 * np.sin(3.6 * y + a) + 0.10 * window)
        else:
            # Hanging outer tips, compact leader, and thinner mid-height bays.
            crown = clip((y - 2.6) / 2.6)
            window = clip((np.cos(3 * a - 0.89 * y) - 0.48) * 2)
            ext = f * (0.135 - 0.23 * crown - 0.2 * window)
            q[:, 1] -= f * clip(y / 0.98) * (0.12 + 0.26 * clip((r - 0.7) / 1.16)) * (1 - 0.59 * crown)
            q[:, 1] += 0.093 * f * np.sin(4.1 * y - 2 * a)
        q[:, 0] += x * ext
        q[:, 2] += z * ext
        if bark and key == "larch":
            # Hide the raised knife edges at the ends of the root fins.
            root = clip((0.46 - y) / 0.42) * clip((r - 0.083) / 0.235)
            q[:, 1] -= 0.075 * root
            q[:, 0] -= x * 0.128 * root
            q[:, 2] -= z * 0.128 * root

        # Avoid twisting alpha cards through themselves at sector transitions.
        def cross(t):
            return np.cross(t[tri[:, 1]] - t[tri[:, 0]], t[tri[:, 2]] - t[tri[:, 0]])

        old = cross(p)
        _, weld = np.unique(p, axis=0, return_inverse=True)
        weld = weld.ravel()
        for _ in range(14):
            new = cross(q.astype(float))
            bad = (old * new).sum(1) < 0.07 * (old * old).sum(1)
            if not bad.any():
                break
            i = np.isin(weld, weld[tri[bad]])
            q[i] = (q[i] + p[i]) * 0.5
        assert not bad.any()

        def vn(ar):
            out = np.zeros_like(p)
            for ids in tri.T:
                np.add.at(out, ids, ar)
            return unit(out)

        norm[:] = unit(norm + vn(new) - vn(old))
        rgb = col[:, :3].astype(float)
        if bark:
            rgb *= [1.02, 0.96, 0.93]
            rgb *= 1 - 0.14 * clip((0.55 - y) / 0.53)[:, None]
        elif key != "larch":
            deposition = (
                clip(norm[:, 1] + 0.08) * clip((y - 0.55) * 0.5) * clip(0.53 + 0.43 * np.cos(2 * a + 0.7 * y))
            )
            amount = deposition[:, None] * (0.42 if key == "pine" else 0.29)
            rgb += amount * ([222, 232, 240] - rgb)
        else:
            rgb *= (0.91 + 0.08 * clip(0.4 + norm[:, 1]))[:, None]
        col[:, :3] = np.rint(np.clip(rgb, 0, 255))
        for attr in ("NORMAL", "POSITION", "COLOR_0"):
            acc = doc["accessors"][prim["attributes"][attr]]
            if "min" in acc:
                acc["min"] = attrs[attr].min(0).tolist()
            if "max" in acc:
                acc["max"] = attrs[attr].max(0).tolist()
    doc["asset"]["generator"] = STAMP
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    dest.write_bytes(
        struct.pack("<5I", 1179937895, 2, 20 + len(j) + len(data) - offset + 8, len(j), 1313821514)
        + j
        + data[offset - 8 :]
    )
    if path.with_suffix(".ao").exists():
        dest.with_suffix(".ao").write_bytes(path.with_suffix(".ao").read_bytes())
    return count, count


def zero_area_faces(mesh):
    a, b, c = mesh.pos[mesh.tri].astype(float).transpose(1, 0, 2)
    return np.count_nonzero(~np.cross(b - a, c - a).any(axis=1))


def process(path, dest):
    if path.name.split(".")[0] in TREES:
        return conifer(path, dest)
    m = load(path)
    m.patch = Patch(m)
    before = len(m.tri)
    degenerate = zero_area_faces(m)
    timber_mask = np.isin(m.tile, ["board0", "board1", "board2", "board3", "log", "cut"])
    m.rgb[timber_mask] *= [0.959, 0.927, 0.991]
    if m.name in ("bench", "picnic"):
        seats(m)
    elif m.name in ("skis", "skirack", "boards"):
        ski_gear(m)
    elif m.name in ("toboggan", "akja"):
        sleds(m)
    elif m.name in ("probe", "trough"):
        tools(m)
    elif m.name in ("boulders", "slab", "outcrop", "cairn"):
        geology(m)
    elif m.name in ("logs", "cordwood"):
        timber(m)
    elif m.name in ("fort", "firepit", "fence", "drum"):
        winterworks(m)
    elif m.name in ("finger", "wayfinder"):
        trailmarkers(m)
    elif m.name in ("rope", "chair", "pylon", "mast", "flood"):
        lift(m)
    else:
        buildings(m)
    reform(m)
    m.save(dest)
    check = eaves.M(dest)
    assert check.tri.max() < len(check.pt) and len(check.tri) <= before
    assert zero_area_faces(check) <= degenerate, f"New degenerate triangle in {path.name}"
    assert np.isfinite(check.pt).all()
    return before, len(m.tri)


def grade_timber(source, output):
    """Compress the orange highlights and broad black streaks of the Alpine
    plank scans without filtering the snow, signs, rough stone or metal."""
    from finish import write_etc

    if source.resolve() == output.resolve():
        raise ValueError("Choose separate texture directories")
    output.mkdir(parents=True, exist_ok=True)
    image = np.asarray(Image.open(source / "alpine.jpg").convert("RGB")).copy()
    assert image.shape == (2048, 2048, 3)
    for tile in ("board0", "board1", "board2", "board3", "board6", "board7", "panel", "cut", "log"):
        x, y, w, h = [2 * k for k in scan.RECT[tile]]
        area = image[y : y + h, x : x + w]
        rgb = area.astype(np.float32)
        # Preserve fine grain and nail heads while reducing the large
        # black-to-gold jump that repeats as every adjacent post turns.
        low = np.asarray(Image.fromarray(area).filter(ImageFilter.GaussianBlur(2.2)), np.float32)
        gray = tile in ("board6", "board7")
        mix = 0.17 if gray else 0.27 if tile in ("panel", "cut") else 0.44
        middle = rgb[h // 5 : 4 * h // 5].mean((0, 1))
        middle = np.clip(middle, [96, 74, 58], [155, 145, 127])
        body = rgb * (1 - mix) + mix * (middle + 0.25 * (rgb - low))
        if not gray:
            body = body * 0.89 + 0.11 * body.mean(2, keepdims=True)
            body *= [1.018, 1.03, 1.082]
        # Keep the deepest two-pixel edge gutters slightly darker.
        weight = 0.84 + 0.16 * clip(np.minimum(np.arange(h), np.arange(h)[::-1]) / 5.0)
        area[:] = np.rint(np.clip(body * weight[:, None, None], 0, 255))
    atlas = Image.fromarray(image)
    atlas.save(output / "alpine.jpg", quality=86, optimize=True)
    write_etc(output / "alpine.etc", atlas)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("names", nargs="*")
    p.add_argument("--atlas-source", type=Path)
    p.add_argument("--atlas-output", type=Path)
    args = p.parse_args()
    if bool(args.atlas_source) != bool(args.atlas_output):
        p.error("Specify both atlas directories or neither")
    if args.source.resolve() == args.output.resolve():
        p.error("Use a separate output directory")
    if args.atlas_source:
        grade_timber(args.atlas_source, args.atlas_output)
    args.output.mkdir(exist_ok=True, parents=True)
    for key in args.names or KIT:
        if key not in KIT:
            p.error(f"unknown Alpine asset {key}")
        for suffix in (".glb", ".lod1.glb", ".lod2.glb"):
            src = args.source / (key + suffix)
            if suffix != ".glb" and not src.exists():
                continue
            print(src.name, *process(src, args.output / src.name), flush=True)


if __name__ == "__main__":
    main()
