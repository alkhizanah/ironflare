import json
import os
import struct
import sys

sys.path.insert(0, os.environ.get("BPYLIB", os.path.expanduser("~/.cache/battle/bpylib")))

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "client", "assets", "props", "japan")
NAMES = ["apartment", "barhut", "corner", "konbini", "parlour", "shop2", "shop3", "tower", "wide", "shed", "toolshed"]
TYPES = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}
WIDTH = {"SCALAR": 1, "VEC3": 3}
STEP = float(os.environ.get("OCC_STEP", "0.2"))
MAX_BOXES = int(os.environ.get("OCC_BOXES", "8"))
MIN_SPAN = 1.0


def load(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    blob = data[20 + size + 8:]
    prim = doc["meshes"][0]["primitives"][0]

    def acc(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]

        return np.frombuffer(blob, dtype=TYPES[a["componentType"]], count=a["count"] * WIDTH[a["type"]], offset=v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(a["count"], WIDTH[a["type"]])

    return acc(prim["attributes"]["POSITION"]).astype(np.float64), acc(prim["indices"]).reshape(-1, 3).astype(np.int64)


def sphere(n):
    k = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * k / n)
    theta = np.pi * (1 + 5 ** 0.5) * k

    return [Vector(d) for d in np.stack([np.cos(theta) * np.sin(phi), np.cos(phi), np.sin(theta) * np.sin(phi)], 1)]


DIRS = sphere(64)


def enclosed(tree, p):
    for d in DIRS:
        if tree.ray_cast(p, d)[0] is None:
            return False

    return True


def largest(solid):
    n = solid.shape
    pre = np.zeros((n[0] + 1, n[1] + 1, n[2] + 1), np.int64)
    pre[1:, 1:, 1:] = solid.astype(np.int64).cumsum(0).cumsum(1).cumsum(2)

    def full(a, b):
        s = pre[b[0], b[1], b[2]] - pre[a[0], b[1], b[2]] - pre[b[0], a[1], b[2]] - pre[b[0], b[1], a[2]] + pre[a[0], a[1], b[2]] + pre[a[0], b[1], a[2]] + pre[b[0], a[1], a[2]] - pre[a[0], a[1], a[2]]

        return s == (b[0] - a[0]) * (b[1] - a[1]) * (b[2] - a[2])

    best = None
    best_score = 0
    seeds = np.argwhere(solid)

    if len(seeds) == 0:
        return None

    for seed in seeds[:: max(1, len(seeds) // 800)]:
        for order in ((1, 0, 2), (0, 2, 1), (2, 0, 1)):
            lo = list(seed)
            hi = [v + 1 for v in seed]
            grown = True

            while grown:
                grown = False

                for k in order:
                    if hi[k] < n[k]:
                        h2 = hi.copy()
                        h2[k] += 1

                        if full(lo, h2):
                            hi = h2
                            grown = True

                    if lo[k] > 0:
                        l2 = lo.copy()
                        l2[k] -= 1

                        if full(l2, hi):
                            lo = l2
                            grown = True

            w, h, d = ((hi[k] - lo[k] - 1) * STEP for k in range(3))
            score = w * h + h * d + w * d

            if min(w, h, d) > 0 and h >= MIN_SPAN * 0.5 and max(w, d) >= MIN_SPAN and score > best_score:
                best_score = score
                best = (tuple(lo), tuple(hi))

    return best


def boxes(path):
    pos, tri = load(path)
    tree = BVHTree.FromPolygons([tuple(p) for p in pos], [tuple(map(int, t)) for t in tri], all_triangles=True)
    lo = pos.min(0)
    hi = pos.max(0)
    n = np.maximum(1, np.floor((hi - lo) / STEP).astype(int))
    inside = np.zeros(n, bool)

    for i in range(n[0]):
        for j in range(n[1]):
            for k in range(n[2]):
                c = lo + (np.array([i, j, k]) + 0.5) * STEP
                inside[i, j, k] = enclosed(tree, Vector(c))

    out = []
    free = inside.copy()

    for _ in range(MAX_BOXES):
        b = largest(free)

        if b is None:
            break

        (x0, y0, z0), (x1, y1, z1) = b
        free[x0:x1, y0:y1, z0:z1] = False
        a = lo + (np.array([x0, y0, z0]) + 0.5) * STEP
        c = lo + (np.array([x1, y1, z1]) - 0.5) * STEP
        out.append((a, c))

    return out, inside.mean(), (hi - lo)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    root = os.environ.get("ROOT_DIR", ROOT)

    for name in args or NAMES:
        path = os.path.join(root, name + ".glb")
        found, frac, size = boxes(path)

        with open(os.path.join(root, name + ".occ"), "w") as f:
            for a, c in found:
                f.write(" ".join(f"{v:.3f}" for v in (*a, *c)) + "\n")

        vol = sum(float(np.prod(c - a)) for a, c in found)
        print(f"OCC {name} boxes {len(found)} fill {vol / float(np.prod(size)):.2f} enclosed {frac:.2f}", flush=True)


main()
