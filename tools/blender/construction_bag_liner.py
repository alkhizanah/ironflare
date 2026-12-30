"""Separate the overlapping canvas and liner on the reduced Construction bags.

Run after construction_straps_lods.py with an input and a separate output props
root. Requires NumPy. Only existing POSITION values change, keeping all UV and
normal splits, AO vertex order, textures, indices and total byte counts intact.
"""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

LAYOUT = {
    "bag.hd.lod.glb": "91194853c886128079eac7c363e2770f346016a5d6f3a5c5bfe4853374e5c77b",
    "bag.hd.lod1.glb": "feb675c7a4e16054e599496adb192c31d7d56a45ea84a1ee11b433ae78300db9",
    "bag.hd.lod2.glb": "bcfb902a03754fa8a161f7b2b333230d461c38dee5752a9dbb8a0f383e506c8e",
}


def hits(p, outer, liner):
    """Return strict edge/face intersections, excluding welded seam contacts."""
    a = p[outer]
    b = p[liner]
    i, j = np.nonzero(
        ((a.min(1)[:, None] <= b.max(1)) & (a.max(1)[:, None] >= b.min(1))).all(2)
    )

    def probe(a, b):
        v, w, c = b.transpose(1, 0, 2)
        ab = w - v
        ac = c - v
        dx = np.roll(a, -1, 1) - a
        q = np.cross(dx, ac[:, None])
        det = (ab[:, None] * q).sum(2)
        det[abs(det) < 1.0e-13] = np.inf
        h = a - v[:, None]
        t = np.cross(h, ab[:, None])
        x = (h * q).sum(2) / det
        y = (dx * t).sum(2) / det
        r = (ac[:, None] * t).sum(2) / det
        eps = 0.000001
        return (
            (x > eps) & (y > eps) & (x + y < 1 - eps) & (r > eps) & (r < 1 - eps)
        ).any(1)

    mask = probe(a[i], b[j]) | probe(b[j], a[i])
    return np.column_stack([i[mask], j[mask]])


def constraints(p, outer, liner, ii, jj):
    """Depth constraints at every vertex of the projected overlap polygon."""
    # The bag is centred on Y. Project each local patch along its own radial
    # direction so this also works at corners. Keep both original index sets
    # to distribute the displacement across the shared seam only once.
    a = outer[ii]
    b = liner[jj]
    both = np.r_[a, b]
    x = p[a]
    y = p[b]
    axis = x.mean(0) + y.mean(0)
    axis[1] = 0
    axis /= np.linalg.norm(axis)
    basis = np.array([[-axis[2], 0, axis[0]], [0, 1, 0]])
    xa = x @ basis.T
    yb = y @ basis.T
    for first, second, rev in [(xa, yb, False), (yb, xa, True)]:
        mat = np.c_[second, np.ones(3)]
        if abs(np.linalg.det(mat)) < 1e-12:
            continue
        weights = np.c_[first, np.ones(3)] @ np.linalg.inv(mat)
        for q, w in enumerate(weights):
            if w.min() >= -1e-7:
                g = np.r_[w, -np.eye(3)[q]] if rev else np.r_[np.eye(3)[q], -w]
                yield both, g, axis
    for i in range(3):
        for j in range(3):
            u = xa[i - 2] - xa[i]
            w = yb[j - 2] - yb[j]
            mat = np.c_[u, -w]
            if abs(np.linalg.det(mat)) < 1e-12:
                continue
            g, h = np.linalg.solve(mat, yb[j] - xa[i])
            if min(g, h) > -1e-8 and max(g, h) < 1 + 1e-8:
                aa = np.zeros(3)
                bb = np.zeros(3)
                aa[i] = 1 - g
                aa[i - 2] = g
                bb[j] = 1 - h
                bb[j - 2] = h
                yield both, np.r_[aa, -bb], axis


def separating(p, a, b):
    """Find the widest separating axis of a previously disjoint face pair."""
    x = p[a]
    y = p[b]
    u = np.roll(x, 1, 0) - x
    v = np.roll(y, 1, 0) - y
    axes = np.vstack(
        [
            np.cross(u[0], u[1]),
            np.cross(v[0], v[1]),
            np.cross(u[:, None], v).reshape(-1, 3),
        ]
    )
    axes = axes / np.maximum(np.linalg.norm(axes, axis=1)[:, None], 1e-15)
    axes = np.r_[axes, -axes]
    g = (x @ axes.T).min(0) - (y @ axes.T).max(0)
    return axes[g.argmax()], g.max()


def modify(p, outer, liner, handles, sand, faces):
    """Separate layers locally while keeping the rim, straps and fill stable."""
    q = p.copy()
    joints = np.intersect1d(outer, liner)
    weight = np.ones(len(p))
    weight[outer] = 0.1
    weight[joints] = 0.06
    weight[handles] = 0
    weight[sand] = 0
    # The lowest level shares one long liner edge with the sand contact.
    # Pin its endpoint so the correction goes into the nearby outer fold.
    if len(p) == 284:
        weight[159] = 0
    a, b, c = p[faces].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)
    n /= np.maximum(area, 1e-12)[:, None]
    groups = [
        (liner, handles),
        (outer, handles),
        (liner, sand),
        (outer, sand),
        (outer, outer),
        (liner, liner),
    ]
    known = [set(map(tuple, hits(p, a, b))) for a, b in groups]
    extra = {}
    for it in range(100):
        pairs = hits(q, outer, liner)
        for ii, jj in pairs:
            for both, g, axis in constraints(q, outer, liner, ii, jj):
                score = (q[both] @ axis) @ g
                ids, inv = np.unique(both, return_inverse=True)
                grad = np.bincount(inv.ravel(), g)
                deficit = 0.0005 * np.abs(grad).sum() * 0.5 - score
                if deficit <= 1e-8:
                    continue
                den = (weight[ids] * grad**2).sum()
                if den < 1e-9:
                    continue
                step = grad * weight[ids] * min(deficit / den, 0.005)
                q[ids] += step[:, None] * axis * 0.85
        # Prevent collisions with unrelated faces. Existing contact where the
        # handles are stitched or the sand meets the lining is intentional.
        if it % 5 == 0 or not len(pairs):
            for gi, (a, b) in enumerate(groups):
                for i, j in sorted(set(map(tuple, hits(q, a, b))) - known[gi]):
                    if (gi, i, j) not in extra:
                        axis, gap = separating(p, a[i], b[j])
                        extra[gi, i, j] = (axis, max(0, min(0.00012, gap * 0.5)))
        correction = 0
        for (gi, i, j), (axis, gap) in extra.items():
            a, b = groups[gi]
            x = a[i]
            y = b[j]
            for a1 in x:
                for b1 in y:
                    deficit = gap - (q[a1] - q[b1]) @ axis
                    if deficit > 1e-8 and weight[a1] + weight[b1] > 0:
                        step = axis * deficit / (weight[a1] + weight[b1])
                        q[a1] += step * weight[a1]
                        q[b1] -= step * weight[b1]
                        correction += 1
        # Avoid inverting very thin triangles around the top stitched border.
        for _ in range(6):
            a, b, c = q[faces].transpose(1, 0, 2)
            deficit = area * 0.25 - (np.cross(b - a, c - a) * n).sum(1)
            bad = deficit > 1e-12
            if not bad.any():
                break
            ids = faces[bad]
            x = q[ids]
            grad = np.cross(np.roll(x, -1, 1) - np.roll(x, 1, 1), n[bad, None])
            step = deficit[bad] / np.maximum((grad**2).sum((1, 2)), 1e-24)
            np.add.at(q, ids, 0.95 * step[:, None, None] * grad)
        if not len(pairs) and not correction:
            break
    # Tuck one folded-back corner of the fine liner behind its own edge.
    if len(p) == 1675:
        q[377, 2] -= 0.0006
    return q


def repair(source, out):
    raw = bytearray(source.read_bytes())
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])

    def stream(index, kind, width):
        view = doc["bufferViews"][index]
        start = size + 28 + view["byteOffset"]
        count = view["byteLength"] // np.dtype(kind).itemsize
        return np.frombuffer(raw, kind, count, start).reshape(-1, width)

    pos = stream(0, "<f4", 3)
    uv = stream(2, "<f4", 2)
    tri = stream(4, "<u2", 3)
    digest = hashlib.sha256(pos.tobytes() + uv.tobytes() + tri.tobytes()).hexdigest()
    if digest != LAYOUT[source.name]:
        raise ValueError(f"Unexpected bag layout in {source}")

    # Classify by the authored atlas islands. Work on coincident positions,
    # then apply the same offset to every copy split by its normal or UV.
    points, inv = np.unique(pos.astype(float), axis=0, return_inverse=True)
    inv = inv.ravel()
    faces = inv[tri]
    u, v = (uv[tri].mean(1) * 1024).T
    y = pos[tri, 1].mean(1)
    outer = faces[(v < 865) & (u < 878) & (y > 0.58)]
    liner = faces[(v > 869) & (u < 565)]
    handles = faces[(u >= 878) & (y < 0.97)]
    sand = faces[(v >= 865) & (u >= 565) & (u < 878)]
    target = modify(points, outer, liner, handles, sand, faces)
    target = target.astype("<f4").astype(float)

    def normal(p):
        a, b, c = p[faces].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    first, last = normal(points), normal(target)
    if np.any((first * last).sum(1) < 0.2 * (first * first).sum(1)):
        raise ValueError("Inverted canvas face")
    if (
        not np.isfinite(target).all()
        or np.linalg.norm(points - target, axis=1).max() > 0.007
    ):
        raise ValueError("Invalid correction")
    if not np.array_equal(points.min(0), target.min(0)) or not np.array_equal(
        points.max(0), target.max(0)
    ):
        raise ValueError("Bag bounds changed")
    if (
        len(hits(target, outer, liner))
        or len(hits(target, liner, liner))
        or len(hits(target, outer, outer))
    ):
        raise ValueError("Unresolved cloth intersection")
    changed = np.where((points != target).any(1))[0]
    local = faces[np.isin(faces, changed).any(1)]
    if set(map(tuple, hits(target, local, faces))) - set(
        map(tuple, hits(points, local, faces))
    ):
        raise ValueError("New contact with neighbouring geometry")
    pos[:] = target[inv]
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_bytes(raw)


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Use a separate output props root")
    for name in LAYOUT:
        path = Path("construction") / name
        repair(source / path, output / path)
