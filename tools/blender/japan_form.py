"""Shape Japan's garden flowers and roadside joinery within the original vertex budgets.

Run with the original japan directory and a separate output directory. The same
world-space profiles apply to every LOD. No vertices are added or reordered.
"""

import argparse
from pathlib import Path
import numpy as np
from islands_finish import read, get, split


def shape(name, v, n, uv, t, material):
    x, y, z = v.T.copy()
    if name in ("bed", "planter"):
        if material != 1:
            return
        # Warp the two sides together. Keep the lowest leaves rooted, break
        # up the uniform height of neighbouring blooms and bow the petals.
        if name == "planter":
            flower = (y > 0.415) & (uv[:, 0] > 0.4)
            phase = 19 * x + 11 * z
            travel = np.maximum(0, 0.53 - y)
            relief = 0.014 * np.sin(phase) * np.clip(travel / 0.033, 0, 1)
            v[flower, 1] += relief[flower]
            v[flower, 0] += (0.013 * np.cos(phase))[flower]
        else:
            flower = (y > 0.35) & (uv[:, 0] > 0.35) & (uv[:, 1] > 0.33)
            phase = x * 18 + z * 15
            v[flower, 1] += (0.014 * np.sin(phase) * np.clip((0.4404 - y) / 0.017, 0, 1))[flower]
            v[flower, 0] += (0.011 * np.cos(z * 17))[flower]
    elif name == "blockwall":
        # Give the block faces a deeper reveal against the mortar bed. Cap,
        # footings and interior web stay fixed. Slight stagger by course.
        side = np.clip((abs(z) - 0.13) / 0.008, 0, 1)
        course = np.clip((y - 0.17) / 0.025, 0, 1) * np.clip((1.493 - y) / 0.023, 0, 1)
        v[:, 2] += np.sign(z) * side * course * (0.005 + 0.0015 * np.sin(32.9 * y + x * 4))
    elif name == "stonefence":
        # Retain flat end caps and posts. Smooth the cast rail barrel around
        # its axis, with a slight crown along the upper edge.
        for centre in (0.612, 0.841):
            dy = y - centre
            radius = np.hypot(dy, z)
            rail = (radius > 0.051) & (radius < 0.073) & (abs(x) > 1.8)
            radial = np.column_stack([x * 0, dy, z]) / np.maximum(radius[:, None], 1e-6)
            side = rail & (np.sum(radial * n, axis=1) > 0.82) & (abs(n[:, 0]) < 0.16)
            n[side] = radial[side]
            scale = 0.34 * (0.065 - radius)
            v[rail] += radial[rail] * scale[rail, None]
    elif name == "firewood":
        # Vary the projection of each split log in the stack, keeping both
        # ends of a piece rigid. Each cut slopes slightly across the grain.
        _, inverse = np.unique(v.round(5), axis=0, return_inverse=True)
        ids = split(inverse.ravel()[t])
        for i in np.unique(ids):
            k = np.unique(t[ids == i])
            lo, hi = v[k].min(0), v[k].max(0)
            width, height, length = hi - lo
            if not (0.08 < length < 0.21 and 0.055 < width < 0.28 and 0.04 < height < 0.26):
                continue
            if max(abs(lo[0]), abs(hi[0])) > 0.84 or lo[1] < 0.14 or hi[1] > 0.90:
                continue
            a, b, depth = (lo + hi) / 2
            phase = 71 * a + 37 * b
            slope = 0.125 * np.sin(phase)
            v[k, 2] += np.sign(depth) * (0.026 * np.cos(phase) + slope * (x[k] - a))
            n[k, 0] -= n[k, 2] * slope * np.sign(depth)
            n[k] /= np.maximum(np.linalg.norm(n[k], axis=1, keepdims=True), 1e-8)
    elif name == "crate":
        # Scallop the top of each end board over the existing carrying hole.
        end = np.clip((abs(x) - 0.164) / 0.015, 0, 1)
        notch = np.maximum(0, 1 - (z / 0.143) ** 2) ** 2
        v[:, 1] -= end * notch * np.clip((y - 0.312) / 0.041, 0, 1) * 0.014


def bake(path, target):
    doc, data, raw = read(path)
    for pr in doc["meshes"][0]["primitives"]:
        a = pr["attributes"]
        v, n, uv = [get(doc, data, a[key]) for key in ("POSITION", "NORMAL", "TEXCOORD_0")]
        assert v.dtype == np.float32 and n.dtype == np.float32
        t = get(doc, data, pr["indices"]).reshape(-1, 3)

        def area():
            p, q, r = v[t].transpose(1, 0, 2)
            return np.cross(q - p, r - p)

        old, normals = v.copy(), n.copy()
        before = area()
        shape(path.name.split(".")[0], v, n, uv, t, pr.get("material", 0))
        # Pin all original extrema. Reject folds and collapsed triangles.
        low, high = old.min(0), old.max(0)
        np.clip(v, low, high, out=v)
        edges = (old == low) | (old == high)
        v[edges] = old[edges]
        after = area()
        bad = np.sum(before * after, axis=1) < 0.25 * np.sum(before**2, axis=1)
        if bad.any():
            # A collapsed LOD can span the entire relief in one sliver.
            # Keep the original connected piece, including split UV seams.
            _, inverse = np.unique(old.round(6), axis=0, return_inverse=True)
            group = split(inverse.ravel()[t])
            keep = np.isin(group, group[bad])
            indices = np.unique(t[keep])
            v[indices] = old[indices]
            n[indices] = normals[indices]
            assert np.all(np.sum(before * area(), axis=1) >= 0.25 * np.sum(before**2, axis=1))
        assert np.isfinite(v).all() and np.isfinite(n).all()
        print(path.name, int(np.any(v != old, axis=1).sum()), np.max(abs(v - old)))
    if raw != path.read_bytes():
        target.write_bytes(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    assert args.source.resolve() != args.dest.resolve()
    args.dest.mkdir(parents=True, exist_ok=True)
    for name in ("crate", "firewood", "blockwall", "stonefence", "bed", "planter"):
        for p in sorted(args.source.glob(name + ".hd*.glb")):
            bake(p, args.dest / p.name)
