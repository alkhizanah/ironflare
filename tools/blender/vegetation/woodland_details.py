"""Refit the five desktop woodland assets from the original HD prop export.

Run with the untouched props root and a separate output folder as arguments.
Requires the foliage tool dependencies and Pillow with libimagequant. Run the
Forest and Alpine prop AO passes after staging the GLBs.
"""

import argparse
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "foliage"))
sys.path.insert(0, str(Path.home() / ".cache/battle/pylib"))
import etcgen
import foliage
import gltf

HEIGHT = {"alpine/larch": 7.103, "forest/pine": 9.05, "forest/young": 3.04102}
SUFFIXES = (".glb", ".lod1.glb", ".lod2.glb", ".lod.glb")


def read(path):
    j, b = etcgen.read_glb(path)
    src = gltf.Source.__new__(gltf.Source)
    src.doc, src.blob = j, b
    meshes = []
    for p in j["meshes"][0]["primitives"]:
        x = p["attributes"]
        meshes.append(
            {
                "pos": src.accessor(x["POSITION"]),
                "nrm": src.accessor(x["NORMAL"]),
                "uv": src.accessor(x["TEXCOORD_0"]),
                "col": src.accessor(x["COLOR_0"]),
                "material": p["material"],
                "idx": src.accessor(p["indices"]).astype(int).reshape(-1, 3),
            }
        )
    images = []
    for im in j.get("images", []):
        v = j["bufferViews"][im["bufferView"]]
        start = v["byteOffset"]
        images.append(b[start : start + v["byteLength"]])
    return meshes, j["materials"], images


def packed(im):
    return gltf.png_bytes(im.convert("RGBA").quantize(256, method=Image.Quantize.LIBIMAGEQUANT))


def distant(stem, meshes, data):
    tex = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"), np.float32) / 255
    parts = [m | {"tex": tex, "shade": np.ones(len(m["pos"]))} for m in meshes]
    options = {"IMP_W": 256, "IMP_H": 512, "AA": 2, "png_bytes": packed, "write_etc": lambda *_: None}
    defaults = {k: getattr(foliage, k) for k in options}
    try:
        vars(foliage).update(options)
        foliage.impostor(parts, stem, 1.0)
    finally:
        vars(foliage).update(defaults)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def groups(m):
    p, t = m["pos"], m["idx"]
    label = np.arange(len(p))
    while True:
        prev = label.copy()
        low = prev[t].min(1)
        for k in range(3):
            np.minimum.at(label, t[:, k], low)
        label = label[label]
        if np.array_equal(label, prev):
            return np.unique(label, return_inverse=True)[1].ravel()


def mean(x, labels):
    return np.column_stack([np.bincount(labels, v) / np.bincount(labels) for v in x.T])[labels]


def larch(meshes, lod):
    H = HEIGHT["alpine/larch"]
    h = np.array([0, 0.35, 0.49, 0.66, 0.85, 1])
    z = np.array([0, 0.19, 0.35, 0.56, 0.81, 1])
    width = [1, 1.17, 1.11, 1.02, 0.85, 0.64]
    grow = 1.43
    for m in meshes:
        p, n = m["pos"], m["nrm"]
        is_leaf = m["material"] == 1
        if is_leaf:
            lab = groups(m)
            centre = mean(p, lab)
            scale = np.clip((0.98 - centre[:, 1] / H) * 12, 0, 1)
            g = 1 + (grow - 1) * scale * [1, 0.9, 0.91, 0.91][lod]
            p[:] = centre + (p - centre) * g[:, None]
        y = p[:, 1] / H
        span = np.searchsorted(h, y).clip(1, len(h) - 1)
        dy = h[span] - h[span - 1]
        slope = np.diff(z)[span - 1] / dy
        w = np.interp(y, h, width)
        dw = np.diff(width)[span - 1] / (dy * H)
        n[:, [0, 2]] /= w[:, None]
        n[:, 1] = (n[:, 1] - np.sum(n[:, [0, 2]] * p[:, [0, 2]], axis=1) * dw) / slope
        n[:] = unit(n)
        p[:, [0, 2]] *= w[:, None]
        p[:, 1] = (z[span - 1] + (y - h[span - 1]) * slope) * H
        if is_leaf:
            rad = np.hypot(p[:, 0], p[:, 2]) / H
            hgt = p[:, 1] / H
            tips = np.clip(rad / (0.26 - 0.17 * hgt), 0, 1)
            shade = 0.52 + 0.21 * tips + 0.073 * hgt + 0.03 * np.sin(5 * p[:, 2] + p[:, 1] * 6)
            m["col"][:, :3] = np.clip(shade[:, None] * [0.86, 1, 0.92], 0, 1)


def run(src, dest):
    for asset in [*HEIGHT, "forest/flower", "forest/dead"]:
        stem = dest / (asset + ".hd")
        stem.parent.mkdir(parents=True, exist_ok=True)
        for lod, suffix in enumerate(SUFFIXES):
            fname = asset + ".hd" + suffix
            meshes, mats, imgs = read(src / fname)
            cap = sum(len(m["idx"]) for m in meshes)
            if asset in ("forest/pine", "forest/young"):
                meshes = fir(asset, lod, cap)
            elif asset == "alpine/larch":
                larch(meshes, lod)
            elif asset == "forest/flower":
                meadow(meshes, imgs, lod)
            elif asset == "forest/dead":
                meshes = [snag(lod)]
            count = sum(len(m["idx"]) for m in meshes)
            print(asset, lod, count, cap, flush=True)
            assert count <= cap
            gltf.write_glb(dest / fname, meshes, mats, imgs)
            if lod == 0 and len(meshes) > 1:
                distant(stem, meshes, imgs[0])


UP = np.array([0.0, 1.0, 0.0])


def radial(a):
    return np.array([np.cos(a), 0.0, np.sin(a)])


class Model:
    def __init__(self):
        self.parts = []
        self.start = 0

    def add(self, pos, nrm, uv, idx, color=1):
        pos = np.asarray(pos)
        col = np.ones((len(pos), 4))
        col[:, :3] = color
        self.parts.append((pos, nrm, uv, col, np.asarray(idx) + self.start))
        self.start += len(pos)

    def mesh(self, material):
        return dict(zip(("pos", "nrm", "uv", "col", "idx"), map(np.vstack, zip(*self.parts))), material=material)

    def limb(self, line, radii, sides, cell, rough=0.02, along=False):
        line = np.array(line)
        tangent = unit(np.gradient(line, axis=0))
        side = unit(np.cross(tangent[0], np.eye(3)[np.argmin(abs(tangent[0]))]))
        theta = np.linspace(0, 2 * np.pi, sides + 1)
        angles = np.stack([np.cos(theta), np.sin(theta)], 1)
        rings = []
        for d in tangent:
            side = unit(side - d * (side @ d))
            rings.append(angles @ np.array([side, np.cross(d, side)]))
        n = np.asarray(rings)
        irregular = 1 + rough * (np.sin(5 * theta + np.arange(len(line))[:, None] * 0.33) + 0.62 * np.sin(3 * theta))
        p = line[:, None, :] + n * (np.asarray(radii)[:, None] * irregular)[:, :, None]
        v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        u, t = np.meshgrid(np.linspace(0, 1, len(theta)), v / v[-1])
        x0, y0, x1, y1 = cell
        x, y = (t, 1 - u) if along else (u, 1 - t)
        if cell == (3, 611, 253, 1021):
            levels = np.arange(len(line))
            y = (
                np.broadcast_to(
                    1 - np.abs((np.interp(levels, [0, 4, len(line) - 1], [0, 1, 6]) % 2) - 1)[:, None], x.shape
                )
                if len(line) > 10
                else 1 - t
            )
        uv = np.stack([x0 + (x1 - x0) * x, y0 + (y1 - y0) * y], 2) / 1024
        i = (np.arange(len(line) - 1)[:, None] * (sides + 1) + np.arange(sides)).ravel()
        faces = np.vstack([np.stack([i, i + 1, i + sides + 1], 1), np.stack([i + 1, i + sides + 2, i + sides + 1], 1)])
        self.add(p.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), faces)


def fir(asset, lod, cap):
    young = asset == "forest/young"
    height = HEIGHT[asset]
    rng = np.random.default_rng(784 if young else 192)
    trunk = Model()
    radius = 0.013 if young else 0.018

    def centre(h):
        return np.array([0.016 * (np.sin(6 * h - 0.5) + 0.48) * h, h, 0.013 * np.sin(9 * h) * h])

    hs = np.array([0, 0.014, 0.038, 0.085, 0.14, 0.20, 0.27, 0.34, 0.42, 0.51, 0.60, 0.69, 0.78, 0.89, 0.973])
    hs = np.r_[hs[: -1 : [1, 1, 2, 3][lod]], hs[-1]]
    rr = radius * (1 - 0.96 * hs**1.22 + 0.47 * np.exp(-80 * hs))
    trunk.limb([centre(h) for h in hs], rr, [14, 10, 7, 5][lod], (3, 611, 253, 1021), 0.045)
    if lod < 3:
        for a in np.arange(7) * np.pi * 2 / 7:
            d = radial(a)
            reach = 0.046 + 0.017 * np.sin(a * 4)
            pts = [
                UP * 0.053,
                d * 0.014 + UP * 0.021,
                d * reach * 0.62 + UP * 0.004,
                (d + 0.10 * radial(a + 1.53)) * reach + UP * 0.0016,
            ]
            trunk.limb(
                pts,
                [radius * 0.57, radius * 0.49, radius * 0.29, radius * 0.11],
                [6, 4, 3][lod],
                (514, 788, 1021, 957) if young else (3, 534, 820, 601),
                along=True,
            )
    foliage_cards = []
    n_levels = 10 if young else 12
    phase = 0
    for level in range(n_levels):
        h0 = np.interp(level, [0, n_levels - 1], [0.177 if young else 0.236, 0.942])
        phase += rng.uniform(1.7, 3.3)
        count = int(rng.integers(5, 8)) if level < n_levels - 2 else 4
        for k in range(count):
            angle = phase + 2 * np.pi * (k + rng.uniform(-0.19, 0.19)) / count
            d = radial(angle)
            side = radial(angle + np.pi / 2)
            h = h0 + rng.uniform(-0.025, 0.025)
            root = centre(h)
            length = np.interp(
                h, [0, 0.24, 0.4, 0.65, 0.86, 1], [0.19, 0.226, 0.196, 0.144, 0.075, 0.013]
            ) * rng.uniform(0.74, 1.15)
            bend = rng.uniform(-0.12, 0.14)
            sink = rng.uniform(0.09, 0.31) - 0.32 * h

            def point(t, root=root, length=length, d=d, sink=sink, side=side, bend=bend):
                return root + length * (
                    d * t + UP * (0.10 * np.sin(t * 4.9) - sink * t + 0.066 * t**8) + side * bend * t * t
                )

            if lod <= 1 or (lod == 2 and k % 2 == 0):
                ts = np.linspace(0, 0.90, [4, 3, 2][lod])
                trunk.limb(
                    [point(t) for t in ts], 0.024 * length * (1 - 0.9 * ts), 3, (260, 968, 1020, 1016), along=True
                )
            for j in range(34):
                t = 0.16 + 0.82 * ((j * 0.618033989 + 0.112) % 1)
                horiz = (-1 if j % 2 else 1) * rng.uniform(0.34, 1.03)
                vertical = rng.uniform(-0.68, 0.15) + 0.34 * h + 0.26 * t
                along = unit(0.8 * d + side * horiz + UP * vertical)
                roll = rng.uniform(-0.82, 0.82)
                width = unit(np.cross(along, UP) + UP * roll)
                normal = unit(np.cross(width, along) + UP * 0.52 + side * horiz * 0.35)
                extent = (0.030 + 0.32 * length) * rng.uniform(0.72, 1.25) * (1 - 0.36 * t)
                span = extent * rng.uniform(0.79, 1.12)
                tile = int(rng.choice([6, 7, 10, 11] if t < 0.34 else list(range(12))))
                tint = (0.52 + 0.22 * t + 0.135 * h + rng.uniform(-0.085, 0.07)) * np.array([0.88, 1, 0.92])
                priority = (j + rng.uniform(0, 1)) / (0.6 + length * 3)
                foliage_cards.append((priority, point(t), along * extent, width * span, normal, tile, tint))
    solid = trunk.mesh(0)
    solid["pos"][:, 1] = np.maximum(solid["pos"][:, 1], 0)
    for j in range(14):
        d = radial(j * 2.4)
        h = 0.89 + 0.04 * np.sin(j * 2.4)
        tip = centre(h)
        foliage_cards.append(
            (
                -0.5 + j * 0.15,
                tip,
                (1 - h) * (UP + d * (0.07 + 0.16 * (j % 3))),
                -radial(j * 2.4 + 1.57) * 0.035,
                unit(d + UP * 0.32),
                j % 8,
                [0.76, 0.87, 0.75],
            )
        )
    leaf = Model()
    budget = (cap - len(solid["idx"])) // 2
    for _, p, d, w, n, tile, tint in sorted(foliage_cards, key=lambda f: f[0])[:budget]:
        g = [1.0, 1.21, 1.47, 1.92][lod] if p[1] < 0.84 else [1.0, 1.06, 1.14, 1.28][lod]
        w = w * g * 0.5
        d = d * g
        x = 256 * (tile % 4)
        y = 176 * (tile // 4)
        uv = (np.array([[2, 2], [2, 174], [254, 174], [254, 2]]) + [x, y]) / 1024
        normals = unit(np.array([n - 0.17 * UP, n - 0.13 * UP, n + 0.21 * UP, n + 0.12 * UP]))
        leaf.add([p - w, p + w, p + d + w, p + d - w], normals, uv, [[0, 1, 2], [2, 3, 0]], tint)
    leaves = leaf.mesh(1)
    leaves["pos"][:, 1] /= leaves["pos"][:, 1].max()
    for obj in (leaves, solid):
        obj["pos"] *= height
        obj["pos"][:, [0, 2]] *= 0.92 if young else 0.88
    leaves["pos"][:, [0, 2]] *= [1, 0.96, 0.925, 0.89][lod]
    return [leaves, solid]


def snag(lod):
    wood = Model()
    branches = [
        [
            (0, 0, 0, 0.325),
            (-0.018, 0.14, 0.012, 0.287),
            (-0.03, 0.38, 0.02, 0.259),
            (-0.04, 0.74, 0.046, 0.226),
            (-0.02, 1.13, 0.067, 0.207),
            (0, 1.43, 0.064, 0.216),
            (0.066, 1.73, 0.041, 0.185),
            (0.134, 2.12, -0.012, 0.164),
            (0.24, 2.55, -0.085, 0.151),
            (0.36, 2.92, -0.132, 0.139),
            (0.57, 3.18, -0.183, 0.119),
            (0.78, 3.47, -0.245, 0.102),
            (1.02, 3.84, -0.28, 0.087),
            (1.21, 4.17, -0.255, 0.075),
            (1.36, 4.57, -0.177, 0.059),
            (1.39, 4.89, -0.08, 0.044),
            (1.55, 5.21, 0.04, 0.027),
            (1.62, 5.425, 0.16, 0.014),
        ],
        [
            (0.006, 1.28, 0.059, 0.168),
            (-0.18, 1.52, 0.102, 0.15),
            (-0.47, 1.74, 0.18, 0.12),
            (-0.82, 1.92, 0.31, 0.102),
            (-1.14, 2.12, 0.465, 0.080),
            (-1.35, 2.38, 0.51, 0.066),
            (-1.44, 2.69, 0.56, 0.049),
            (-1.415, 3.09, 0.65, 0.037),
            (-1.48, 3.43, 0.69, 0.025),
            (-1.44, 3.63, 0.73, 0.012),
        ],
        [
            (0.175, 2.39, -0.053, 0.137),
            (0.145, 2.85, -0.11, 0.107),
            (0.078, 3.19, -0.154, 0.091),
            (-0.014, 3.55, -0.25, 0.079),
            (-0.145, 3.79, -0.37, 0.068),
            (-0.084, 4.08, -0.48, 0.051),
            (-0.052, 4.43, -0.54, 0.04),
            (0.112, 4.74, -0.64, 0.024),
            (0.187, 4.93, -0.67, 0.013),
        ],
        [
            (0.43, 3.03, -0.17, 0.108),
            (0.81, 3.26, -0.035, 0.088),
            (1.23, 3.5, 0.13, 0.068),
            (1.57, 3.60, 0.245, 0.057),
            (1.87, 3.62, 0.31, 0.044),
            (2.07, 3.87, 0.34, 0.030),
            (2.11, 4.19, 0.45, 0.012),
        ],
        [
            (-0.079, 3.66, -0.32, 0.073),
            (-0.43, 3.80, -0.43, 0.061),
            (-0.80, 3.89, -0.485, 0.046),
            (-1.07, 4.14, -0.53, 0.036),
            (-1.40, 4.28, -0.625, 0.028),
            (-1.61, 4.45, -0.743, 0.014),
        ],
        [
            (0.12, 2.06, 0.007, 0.095),
            (0.18, 2.29, 0.313, 0.074),
            (0.27, 2.48, 0.67, 0.055),
            (0.30, 2.84, 0.88, 0.04),
            (0.23, 3.18, 1.04, 0.028),
            (0.08, 3.37, 1.18, 0.012),
        ],
        [
            (0.61, 3.22, -0.19, 0.082),
            (0.72, 3.36, -0.52, 0.062),
            (0.83, 3.59, -0.83, 0.044),
            (0.77, 3.79, -1.08, 0.029),
            (0.87, 3.95, -1.34, 0.014),
        ],
        [(-1.42, 2.76, 0.574, 0.042), (-1.65, 2.99, 0.62, 0.027), (-1.80, 3.07, 0.60, 0.012)],
        [(-1.424, 3.11, 0.63, 0.031), (-1.28, 3.26, 0.72, 0.024), (-1.215, 3.43, 0.76, 0.011)],
        [(-0.81, 3.91, -0.493, 0.036), (-0.75, 4.15, -0.44, 0.024), (-0.83, 4.41, -0.49, 0.012)],
        [
            (1.20, 4.135, -0.25, 0.047),
            (1.06, 4.39, -0.15, 0.032),
            (0.92, 4.61, 0.03, 0.021),
            (0.96, 4.86, 0.085, 0.010),
        ],
        [
            (1.36, 4.575, -0.17, 0.048),
            (1.66, 4.69, -0.10, 0.034),
            (1.85, 4.91, -0.16, 0.019),
            (2.02, 4.98, -0.06, 0.010),
        ],
        [(1.85, 3.611, 0.31, 0.036), (2.07, 3.69, 0.46, 0.024), (2.28, 3.83, 0.57, 0.009)],
        [
            (0.283, 2.48, 0.645, 0.043),
            (0.418, 2.57, 0.947, 0.031),
            (0.67, 2.54, 1.12, 0.017),
            (0.73, 2.63, 1.24, 0.010),
        ],
        [(-0.06, 4.45, -0.55, 0.030), (-0.21, 4.64, -0.65, 0.02), (-0.27, 4.81, -0.73, 0.010)],
        [(-1.079, 2.07, 0.425, 0.047), (-1.32, 2.14, 0.36, 0.032), (-1.48, 2.26, 0.30, 0.015)],
        [
            (-0.44, 1.74, 0.17, 0.069),
            (-0.54, 1.81, 0.459, 0.042),
            (-0.64, 1.84, 0.681, 0.024),
            (-0.73, 1.78, 0.763, 0.013),
        ],
        [(0.81, 3.555, -0.79, 0.034), (0.998, 3.826, -0.86, 0.022), (1.155, 3.96, -0.94, 0.011)],
        [(-0.015, 0.78, 0.165, 0.076), (-0.112, 0.959, 0.27, 0.049), (-0.19, 1.036, 0.33, 0.034)],
    ]
    for k, b in enumerate(branches[: [19, 19, 14, 7][lod]]):
        b = np.asarray(b)
        sides = ([16, 14, 10, 7] if k == 0 else [10, 10, 7, 5] if k <= 4 else [7, 7, 5, 4] if k <= 6 else [6, 5, 4, 3])[
            lod
        ]
        if lod >= 2:
            step = [1, 1, 2, 3][lod]
            b = np.vstack([b[:-1:step], b[-1]])
        if lod == 0 and k < 7:
            q = np.linspace(0, len(b) - 1, len(b) * 2 - 1)
            b = np.column_stack([np.interp(q, np.arange(len(c)), c) for c in b.T])
            offsets = np.random.default_rng(k).uniform(-1, 1, (len(b) // 2, 3)) * b[1::2, 3:] * 0.107
            if k == 0:
                offsets[0] = 0
            b[1::2, :3] += offsets
        cell = (414, 3, 818, 1020) if k % 2 else (4, 3, 405, 1020)
        if k >= 5:
            cell = (826 + 66 * (k % 3), 4, 888 + 66 * (k % 3), 508)
        wood.limb(b[:, :3], b[:, 3], sides, cell, 0.069)
        p, _n, _uv, _, _ = wood.parts[-1]
        end = unit(b[-1, :3] - b[-2, :3])
        q = np.linspace(0, 2 * np.pi, sides + 1)
        cap = p[-sides - 1 :]
        cap += end * (b[-1, 3] * (0.45 * np.sin(3 * q + 0.7) + 0.19 * np.cos(q)))[:, None]
        center = b[-1, :3] - 0.53 * b[-1, 3] * end
        disk = np.c_[926 + 83 * np.cos(q), 964 + 49 * np.sin(q)] / 1024
        i = np.arange(sides)
        wood.add(
            np.vstack([cap, center]),
            np.tile(end, (sides + 2, 1)),
            np.vstack([disk, [926 / 1024, 964 / 1024]]),
            np.c_[i, i + 1, i * 0 + sides + 1],
        )
    if lod < 3:
        for a in np.arange(8) * 2.40:
            d = radial(a)
            reach = 0.42 + 0.14 * np.sin(4 * a)
            wood.limb(
                [UP * 0.41, d * 0.202 + UP * 0.14, d * reach * 0.71 + UP * 0.046, d * reach - UP * 0.005],
                [0.13, 0.105, 0.065, 0.017],
                [7, 5, 3][lod],
                (828, 520, 1020, 892),
            )
    m = wood.mesh(0)
    m["pos"][:, 1] = np.maximum(m["pos"][:, 1], 0)
    return m


def petals(data):
    pic = Image.open(io.BytesIO(data)).convert("RGBA")
    for x0, count in [(0, 14), (168, 5)]:
        a, b = np.meshgrid((np.arange(164 * 3) + 0.5) / 246 - 1, (np.arange(164 * 3) + 0.5) / 246 - 1)
        rng = np.random.default_rng(count)
        rgb = np.zeros((*a.shape, 3))
        alpha = np.zeros(a.shape)
        white = count == 14
        for k in range(count):
            angle = k * np.pi * 2 / count + rng.uniform(-0.055, 0.055)
            u = a * np.cos(angle) + b * np.sin(angle)
            v = b * np.cos(angle) - a * np.sin(angle)
            length = rng.uniform(0.82, 0.94)
            width = rng.uniform(0.105, 0.139) if white else rng.uniform(0.28, 0.368)
            t = (u - 0.08) / (length - 0.08)
            s = (v + 0.03 * np.sin(5 * t + angle)) / width
            r = np.abs(s) / (np.maximum(0.0001, 4 * t * (1 - t)) ** 0.4 * (0.68 + 0.43 * t))
            mask = (r < 1) & (t > 0) & (t < 1)
            base = np.array([255, 253, 245]) if white else np.array([255, 211, 24])
            glow = (
                0.75 + 0.26 * t + 0.095 * np.cos(s * 3.8) + 0.024 * np.cos(16 * s) + 0.025 * np.sin(45 * s)
            ) * rng.uniform(0.94, 1.06)
            tint = base * glow[..., None]
            tint[..., 2] += 18 * (1 - t) if white else -8
            rgb[mask] = tint[mask]
            alpha[mask] = 255
        r = np.hypot(a, b)
        mask = r < (0.22 if white else 0.235) + rng.uniform(-0.01, 0.01, r.shape)
        seed = rng.uniform(0.72, 1.19, r.shape) + (a - b) * 0.57
        centre = np.array([255, 176, 23]) * seed[..., None]
        centre[..., 1] += np.where(r < 0.15, 19, -22)
        rgb[mask] = centre[mask]
        alpha[mask] = 255
        stamp = Image.fromarray(np.dstack([rgb, alpha]).clip(0, 255).astype("u1"))
        pic.paste(etcgen.dilate(stamp.resize((164, 164), Image.Resampling.LANCZOS)), (x0, 164))
    return packed(pic)


def meadow(meshes, imgs, lod):
    if imgs:
        imgs[0] = petals(imgs[0])
    cap = sum(len(m["idx"]) for m in meshes)
    leafy, stems = Model(), Model()
    plants = [
        (-0.112, 0.341, 0.045, 0.042, 0.18, 0.45),
        (0.024, 0.394, -0.085, 0.039, -0.06, -0.12),
        (0.139, 0.305, 0.047, 0.043, 0.38, 0.23),
        (-0.009, 0.273, 0.142, 0.036, -0.09, 0.65),
        (-0.166, 0.197, -0.092, 0.029, -0.33, 0.22),
        (-0.081, 0.163, 0.145, 0.027, -0.11, 0.32),
        (0.168, 0.208, -0.065, 0.032, 0.31, -0.17),
        (0.103, 0.149, 0.125, 0.023, 0.16, 0.53),
        (-0.012, 0.177, -0.144, 0.026, 0.11, -0.38),
    ]
    rng = np.random.default_rng(179)
    blades = []
    for k, (x, h, z, r, dx, dz) in enumerate(plants):
        c = np.array([x, h, z])
        base = c * [0.61, 0, 0.58]
        axis = unit([dx, 1, dz])
        right = unit(np.cross(axis, [0.0, 0.0, 1.0]))
        front = np.cross(axis, right)
        start = 0 if k < 4 else 168
        count = [14, 10, 7, 5][lod] if k < 4 else [10, 8, 6, 5][lod]
        ang = np.linspace(0.2 + k, 0.2 + k + 2 * np.pi, count + 1)
        direction = np.outer(np.cos(ang), right) + np.outer(np.sin(ang), front)
        ring = c + r * (direction + np.outer(0.16 + 0.071 * np.sin(3 * ang + k), axis))
        uv = np.c_[start + 82 + 80 * np.cos(ang), 246 + 80 * np.sin(ang)] / 512
        i = np.arange(count)
        leafy.add(
            np.vstack([ring, c]),
            np.vstack([unit(axis - 0.16 * direction), axis]),
            np.vstack([uv, [(start + 82) / 512, 246 / 512]]),
            np.c_[i, i + 1, i * 0 + count + 1],
        )
        if lod < 2:
            s = 6 if lod == 0 else 4
            theta = np.arange(s + 1) * 2 * np.pi / s
            rays = np.outer(np.cos(theta), right) + np.outer(np.sin(theta), front)
            i = np.arange(s)
            stems.add(
                np.vstack([c + 0.27 * r * rays, c - 0.29 * r * axis]),
                np.vstack([unit(rays - 0.5 * axis), -axis]),
                np.vstack([np.c_[196 + 54 * np.cos(theta), 444 + 54 * np.sin(theta)], [196, 444]]) / 512,
                np.c_[i + 1, i, i * 0 + s + 1],
            )
        steps = [4, 3, 3, 2][lod]
        ts = np.linspace(0, 1, steps)
        path = base + np.outer(ts, c - base) + np.outer(np.sin(np.pi * ts), radial(k * 2.4)) * 0.017
        if lod < 2:
            path[-1] -= axis * 0.19 * r
        stems.limb(path, np.linspace(0.0031, 0.00195, steps), 3, (4, 677, 1014, 737), along=True)
        for j in range(14):
            a = 2.4 * j + 1.731 * k
            t = 0.11 + 0.43 * ((j * 0.618) % 1) if j % 3 == 0 else 0.018
            q = base + t * (c - base) + 0.017 * np.sin(np.pi * t) * radial(k * 2.4)
            elev = rng.uniform(0.39, 1.35)
            length = rng.uniform(0.081, 0.186) * (1.0 - 0.5 * t)
            direction = (radial(a) * np.cos(elev) + UP * np.sin(elev)) * length
            side = unit(radial(a + 1.57) + UP * rng.uniform(-0.5, 0.5))
            width = rng.uniform(0.013, 0.031)
            nr = unit(UP - radial(a) * np.sin(elev))
            tile = int(rng.integers(4))
            tone = np.array([0.84, 0.94, 0.89]) * rng.uniform(0.74, 1.05)
            blades.append((j + rng.random(), q, direction, side * width, nr, tile, tone))
    limit = (cap - leafy.start + 2 * len(plants) - len(stems.mesh(0)["idx"])) // 2
    curved = [122, 58, 0, 0][lod]
    limit -= curved
    for number, (_, p, d, w, n, tile, tint) in enumerate(sorted(blades, key=lambda f: f[0])[:limit]):
        x = (tile % 2) * 256
        y = (tile // 2) * 80
        w = w * 0.5 * [1.0, 1.05, 1.22, 1.37][lod]
        uv = (np.array([[1, 1], [1, 79], [255, 79], [255, 1]]) + [x, y]) / 512
        if np.cross(w, d) @ n < 0:
            w = -w
        if number < curved:
            mid = p + 0.54 * d + 0.109 * np.linalg.norm(d) * UP
            verts = [p - w, p + w, mid + w, mid - w, p + d + w, p + d - w]
            normals = unit([n - 0.17 * UP, n - 0.17 * UP, n, n, n + 0.24 * UP, n + 0.24 * UP])
            coords = uv[[0, 1, 2, 3, 2, 3]]
            coords[2:4, 0] = (x + 137) / 512
            leafy.add(verts, normals, coords, [[0, 1, 2], [2, 3, 0], [3, 2, 4], [4, 5, 3]], tint)
            continue
        leafy.add(
            [p - w, p + w, p + d + w, p + d - w],
            unit(np.array([n - 0.1 * UP, n - 0.1 * UP, n + 0.2 * UP, n + 0.2 * UP])),
            uv,
            [[0, 1, 2], [2, 3, 0]],
            tint,
        )
    meshes[:] = [leafy.mesh(1), stems.mesh(0)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate staging directory.")
    run(args.source, args.output)
