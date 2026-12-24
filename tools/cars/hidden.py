import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

source, dest = sys.argv[sys.argv.index("--") + 1:]
corners = np.load(source)
count = len(corners)
tree = BVHTree.FromPolygons(corners.reshape(-1, 3).tolist(), np.arange(count * 3).reshape(-1, 3).tolist())
turn = np.pi * (3 - 5**0.5)
steps = np.arange(96)
high = 1 - 2 * (steps + 0.5) / 96
ways = np.stack((np.cos(turn * steps) * np.sqrt(1 - high**2), high, np.sin(turn * steps) * np.sqrt(1 - high**2)), 1)
size = float(np.linalg.norm(np.ptp(corners.reshape(-1, 3), 0)))
normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
spots = np.array(((1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)), float)
spots /= spots.sum(1, keepdims=True)
seen = np.zeros(count, bool)
rays = [Vector(w) for w in ways]

for t in range(count):
    lean = ways @ normals[t]
    order = np.argsort(-np.abs(lean))
    points = spots @ corners[t]

    for p in points:
        for k in order:
            if abs(lean[k]) < 0.08:
                break

            start = p + normals[t] * np.sign(lean[k]) * size * 2e-5

            if tree.ray_cast(Vector(start), rays[k])[0] is None:
                seen[t] = True
                break

        if seen[t]:
            break

np.save(dest, seen)
