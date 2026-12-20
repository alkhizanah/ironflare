"""Check the two-way surface error of static GLB detail levels in model units.

Run with MESHOPT_LIB set as for meshlod.py. A pass covers the full triangle
surfaces, including thin tips and disconnected parts. This does not compare
shading, transparency, sidedness or animation. Check those in gameplay.
"""

import argparse
import os
from pathlib import Path

import numpy as np


def triangles(path):
    os.environ.setdefault("MESHOPT_LIB", str(Path.home() / ".cache/battle/libmeshopt.so"))
    import meshlod as mesh

    doc, blob = mesh.read_glb(path)
    if doc.get("skins") or any("targets" in p or p.get("mode", 4) != 4
                               for m in doc["meshes"] for p in m["primitives"]):
        raise ValueError(f"{path} must contain only static triangle meshes")
    pos, _, _, indices = mesh.gather(doc, blob)
    if not len(indices) or not np.isfinite(pos).all():
        raise ValueError(f"{path} has empty or non-finite geometry")
    return pos.astype(np.float64)[indices.reshape(-1, 3)]


def dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def distance_squared(points, faces):
    """Squared distance from every point to every closed triangle in a block."""
    a, b, c = faces.transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    norm2 = dot(normal, normal)
    points = points[:, None, :]
    inside = np.broadcast_to(norm2 > 0, (len(points), len(faces))).copy()
    best = np.full(inside.shape, np.inf)
    for start, end in ((a, b), (b, c), (c, a)):
        edge = end - start
        offset = points - start
        inside &= dot(offset, np.cross(normal, edge)) >= 0
        t = np.clip(dot(edge, offset) / np.maximum(dot(edge, edge), 1e-300), 0, 1)
        delta = offset - edge * t[..., None]
        best = np.minimum(best, dot(delta, delta))
    height = dot(points - a, normal)
    return np.where(inside, height * height / np.maximum(norm2, 1e-300), best)


def check(source, target, limit, depth=7):
    """Bound the directed distance by covering each face with convex regions."""
    for start in range(0, len(source), 64):
        block = source[start:start + 64]
        points = block.reshape(-1, 3)
        nearest = np.full(len(points), np.inf)
        covered = np.zeros(len(block), dtype=bool)
        for index in range(0, len(target), 512):
            distances = distance_squared(points, target[index:index + 512])
            nearest = np.minimum(nearest, distances.min(axis=1))
            # Distance to one target triangle is convex. If that same triangle
            # covers all three corners within the limit, it covers their hull.
            close = distances.reshape(len(block), 3, -1) <= limit * limit
            covered |= close.all(axis=1).any(axis=1)
            if covered.all():
                break
        if covered.all():
            continue
        if nearest.max() > limit * limit:
            return f"outside tolerance, sampled distance {np.sqrt(nearest.max()):.7g}"
        if not depth:
            return "inconclusive at subdivision limit"
        a, b, c = block[~covered].transpose(1, 0, 2)
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        pieces = np.concatenate([np.stack(t, axis=1) for t in
                                 ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        issue = check(pieces, target, limit, depth - 1)
        if issue:
            return issue
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("lod", type=Path)
    parser.add_argument("tolerance", type=float, help="maximum distance in model units")
    args = parser.parse_args()
    if not np.isfinite(args.tolerance) or args.tolerance <= 0:
        parser.error("tolerance must be finite and positive")
    base, lod = triangles(args.original), triangles(args.lod)
    print(f"{args.original.name} {len(base)} triangles, {args.lod.name} {len(lod)} triangles")
    failed = False
    for label, a, b in (("original to LOD", base, lod), ("LOD to original", lod, base)):
        issue = check(a, b, args.tolerance)
        print(label, issue or f"within {args.tolerance:g}")
        failed |= issue is not None
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
