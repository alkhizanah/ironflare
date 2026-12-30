"""Repair Forest caps, dock and lily forms, plus the Volcano landscape and observatory.

Use a pristine props directory as input with a separate output root. Reuse
the existing LOD vertices and all UVs. The lily impostor is left unchanged.
"""
import argparse
from pathlib import Path

import numpy as np

from islands_finish import GLASS, METAL, STONE, get, read, split


def pieces(v, t):
    _, remap = np.unique(v.round(5), axis=0, return_inverse=True)
    groups = split(remap.ravel()[t])
    for group in np.unique(groups):
        k = np.unique(t[groups == group])
        low, high = v[k].min(0), v[k].max(0)
        yield k, (low + high) * 0.5, high - low


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-10)


def adjust(v, n, t, old):
    # Rotate the old smooth normals through the change in area-weighted
    # geometric normal, retaining separate hard-edge and UV seam normals.
    def face(p):
        a, b, c = p[t].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    def average(f):
        summed = np.zeros_like(v)
        for k in t.T:
            np.add.at(summed, k, f)
        return unit(summed)

    before, after = face(old), face(v)
    score = np.sum(before * after, axis=1)
    threshold = np.sum(before**2, axis=1)
    if (score < 0.25 * threshold).any():
        # A long thin triangle can span the crown of the board from end
        # to end. Bound the displacement on that plank as a single unit.
        fraction = np.ones(len(v), np.float64)
        wanted = np.clip((0.69 * threshold) / np.maximum(threshold - score, 1e-16), 0, 1)
        np.minimum.at(fraction, t[score < 0.25 * threshold], wanted[score < 0.25 * threshold, None])
        for k, _, _ in pieces(old, t):
            v[k] = old[k] + (v[k] - old[k]) * fraction[k].min()
        after = face(v)
    assert np.all(np.sum(before * after, axis=1) >= 0.25 * threshold)
    a, b = average(before), average(after)
    axis = np.cross(a, b)
    dot = np.sum(a * b, axis=1, keepdims=True)
    use = (dot[:, 0] > 0.5) & (np.linalg.norm(axis, axis=1) > 1e-6)
    turn = np.cross(axis, n)
    normals = n + turn + np.cross(axis, turn) / np.maximum(1 + dot, 1e-6)
    n[use] = unit(normals[use])


def fit(name, material, v, n, uv, colors, t):
    if name == "toadstool":
        # The top three atlas quarters contain cap skin and gills. They
        # were inside out together, so a normals-versus-winding test passes.
        # The bottom-right quarter is the correctly wound stem assembly.
        cap = (uv[:, 0] < 0.5) | (uv[:, 1] < 0.5)
        selected = cap[t].all(1)
        assert np.array_equal(selected, cap[t].any(1))
        crown = (uv[:, 1] < 0.5) & (v[:, 1] > 0.68)
        assert n[crown, 1].mean() < -0.65
        t[selected] = t[selected][:, [0, 2, 1]]
        n[cap] *= -1
        print("outward", int(selected.sum()), end=" ")
        return

    old = v.copy()
    x, y, z = old.T
    rgb = colors[:, :3]
    if name == "dock":
        for k, (cx, cy, cz), (width, height, depth) in pieces(old, t):
            if depth > 2.45 and width < 0.19 and 0.87 < cy < 1.04:
                # Camber between bearers, with subtle board-to-board variation.
                phase = np.sin(cx * 39.7)
                span = np.clip(1 - ((z[k] - cz) / 1.19)**2, 0, 1)
                v[k, 1] += (0.003 + 0.008 * phase) * span
                ends = np.clip((abs(z[k] - cz) - 1.1) / 0.15, 0, 1)
                rgb[k] = np.rint(rgb[k] * (0.932 + 0.066 * phase - 0.11 * ends[:, None]))
            if height > 0.7 and width < 0.25 and depth < 0.25:
                rgb[k] = np.rint(rgb[k] * (0.7 + 0.3 * np.clip(y[k, None] / 0.86, 0, 1)))
    elif name == "lily":
        if material == 1:
            # Lift the outer whorl while keeping the flower seated.
            r = np.hypot(x - 0.16, z - 0.028)
            v[:, 1] += 0.015 * (np.minimum(r / 0.134, 1)**2)
        else:
            for k, (cx, cy, cz), (w, h, d) in pieces(old, t):
                if min(w, d) < 0.14:
                    continue
                dx, dz = (x[k] - cx) / (w / 2), (z[k] - cz) / (d / 2)
                rim = np.clip((np.hypot(dx, dz) - 0.50) * 2, 0, 1)
                wave = np.sin(4 * np.arctan2(dx, dz) + cx * 13)
                v[k, 1] += (rim * (0.003 + 0.003 * wave) + 0.002 if w < 0.85 else -0.003 * rim)
    elif name == "dome":
        # Keep the aluminium shell separate from the concrete curb,
        # galvanized rails and central optical glass.
        for k, (cx, cy, cz), (w, h, d) in pieces(old, t):
            if w > 15 and h < 1.35:
                colors[k, 3] = STONE
                rgb[k] = np.rint(rgb[k] * (0.72 + 0.19 * np.clip(y[k, None] / 1.15, 0, 1)))
            elif (w < 0.44 and h > 6.0) or (w < 0.5 and h < 0.52):
                colors[k, 3] = METAL
            elif abs(cx) < 0.05 and 1.5 < w < 1.8 and 5.8 < cy < 7.4:
                colors[k, 3] = METAL
            elif abs(cx) < 0.05 and 1.1 < w < 1.4 and 6.5 < cy < 7.1:
                colors[k, 3] = GLASS
                rgb[k] = np.rint(rgb[k] * [0.69, 0.84, 0.98])
    elif name == "columns_b":
        # Give the upper joint faces individual fracture pitches without
        # separating any of the shared vertical seams at a hard normal.
        crown = np.clip((y - 5.2) / 1.8, 0, 1)
        roll = np.sin(2.97*x + 2.01*z) * np.cos(2.32*z - 0.77*x)
        v[:, 1] += 0.126 * roll * crown
        rgb[:] = np.rint(rgb * (0.85 + 0.13 * np.clip((y[:, None] - 3.0) / 7.0, 0, 1)))
    elif name == "crust_b":
        # U=0 follows the molten line. Sink the glowing core between
        # raised banks, fading out before joins with adjacent segments.
        across, along = abs(uv).T
        taper = np.clip((1.30 - along) / 0.29, 0, 1) * np.clip(y / 0.35, 0, 1)
        core = np.clip(1 - across / 0.082, 0, 1)
        bank = np.clip(1 - abs(across - 0.087) / 0.062, 0, 1)
        v[:, 1] += taper * (bank * (0.063 + 0.023 * np.sin(6.5*x)) - 0.091 * core)
    low, high = old.min(0), old.max(0)
    # Avoid pulling a seam apart on very thin bevel triangles.
    v[:, 1] = y + (v[:, 1] - y) * np.clip(np.minimum(y - low[1], high[1] - y) / (0.19 if name == "columns_b" else 0.012), 0, 1)
    np.clip(v, low, high, out=v)
    extreme = (old == low) | (old == high)
    v[extreme] = old[extreme]
    assert not np.ptp(colors[t, 3], axis=1).any()
    if np.any(v != old):
        adjust(v, n, t, old)


def bake(path, dest):
    doc, data, raw = read(path)
    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            a = pr["attributes"]
            v, n, uv, c = [get(doc, data, a[s]) for s in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
            t = get(doc, data, pr["indices"]).reshape(-1, 3)
            assert v.dtype == np.float32 and n.dtype == np.float32 and c.dtype == np.uint8
            fit(path.name.split(".")[0], pr.get("material", 0), v, n, uv, c, t)
    if raw != path.read_bytes():
        dest.write_bytes(raw)
        print(path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.dest.resolve():
        parser.error("Choose a separate output root")
    for kit, names in (("forest", ("toadstool", "lily", "dock")), ("volcano", ("dome", "columns_b", "crust_b"))):
        out = args.dest / kit
        out.mkdir(parents=True, exist_ok=True)
        for name in names:
            for p in sorted((args.source / kit).glob(name + ".hd*.glb")):
                if ".impostor." not in p.name:
                    bake(p, out / p.name)
