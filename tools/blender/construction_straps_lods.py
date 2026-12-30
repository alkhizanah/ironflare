"""Seat construction lifting loops and synchronize reduced sand charts.

Run after construction_bag_sand.py. Arguments are the original pre-repair
props root, current desktop props root and a separate output props root.
Requires numpy. Vertex/AO order, material bytes and bounds are retained.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

from construction_bag_sand import original, untangle


LAYOUT = {
    'bag.hd.glb': 'f4764a6dbeef681333e9039b77737da88717b91a3ebb58b9bf17bb5301f4a4c6',
    'bag.hd.lod.glb': '4e51f7334713895ae30e2a5d2a16c3be3498c291970b8bf599bdd2c9dfac0a1a',
    'bag.hd.lod1.glb': '388b5293f880143cb9773cda8884c11c1e956b4ee9854975026dc0db5c5b9bd9',
    'bag.hd.lod2.glb': '321fe7318bc6d9e5daf5bdf1ed06c0ad118458a3f76020da44daefad5b095dd2',
    'sand.hd.glb': '14e65e72031ff375e0e136e8941d68aaf307a68db2f4a7223efe36df540d0fd2',
    'sand.hd.lod.glb': 'd1c552f9ac240b331b5bda45c54de7c3ade5aa6cf72b3b79e70fa86a42737b36',
    'sand.hd.lod1.glb': '0761ddc01607d06ad4f7a0b7d7c0416459edd253ba573bc62b02ef0f5339570b',
    'sand.hd.lod2.glb': 'b2cfa6e3364380795af9dedb7dbbc4205c8dd1fc305ba943b55a0ac413d6f680',
}


def load(path, expected):
    raw = bytearray(path.read_bytes())
    size = struct.unpack_from('<I', raw, 12)[0]
    info = json.loads(raw[20:20 + size])
    def stream(i, dtype, width):
        view = info['bufferViews'][i]
        return np.frombuffer(raw, dtype, view['byteLength'] // np.dtype(dtype).itemsize,
                             size + 28 + view['byteOffset']).reshape(-1, width)
    pos = stream(0, '<f4', 3)
    uv = stream(2, '<f4', 2)
    tri = stream(4, '<u2', 3)
    digest = hashlib.sha256(pos.tobytes() + uv.tobytes() + tri.tobytes()).hexdigest()
    if digest != expected:
        raise ValueError(f'Unexpected mesh layout in {path}')
    return pos, uv, tri, info, raw


def project(p, faces, anchors, axis):
    """Outermost cloth panel along the local axis, below the open rim."""
    axes = [i for i in range(3) if i != axis]
    a, b, c = p[faces][:, :, axes].transpose(1, 0, 2)
    matrices = np.stack([b - a, c - a], axis=2)
    valid = abs(np.linalg.det(matrices)) > 1e-12
    inverse = np.linalg.inv(matrices[valid])
    result = []
    for i in anchors:
        query = p[i].copy()
        query[1] = min(query[1], .868)
        q = np.einsum('ijk,ik->ij', inverse, query[axes] - a[valid])
        bary = np.column_stack([1 - q.sum(1), q])
        inside = (bary >= -1e-7).all(1)
        face = faces[valid][inside]
        z = np.sign(p[i, axis]) * (p[face, axis] * bary[inside]).sum(1)
        result.append(z.max())
    return np.asarray(result)


def preserve_winding(before, after, faces):
    """Protect nearly edge-on slivers along simplified seam borders."""
    def cross(x):
        a, b, c = x[faces].transpose(1, 0, 2)
        return np.cross(b - a, c - a)
    ref = cross(before)
    changeable = (before != after).any(1)
    for _ in range(100):
        deficit = (.18 * (ref * ref).sum(1) - (ref * cross(after)).sum(1))
        mask = deficit > 1e-15
        if not mask.any():
            break
        ids = faces[mask]
        x = after[ids]
        grad = np.cross(np.roll(x, -1, 1) - np.roll(x, 1, 1), ref[mask, None])
        grad *= changeable[ids, None]
        scale = deficit[mask] / np.maximum(1e-25, (grad * grad).sum((1, 2)))
        np.add.at(after, ids, .7 * scale[:, None, None] * grad)
    if ((cross(after) * ref).sum(1) <= 0).any():
        raise ValueError('Inverted seam')
    return after


def seat(v, uv, t, level):
    p, inv = np.unique(v.astype(float), axis=0, return_inverse=True)
    inv = inv.ravel()
    before = p.copy()
    u, w = (uv.astype(float) * 1024).T
    # Reduced meshes predate the G0 lining repair. Apply the same inward
    # fold at welded cloth seams so the liner cannot poke through the canvas.
    if level != 'bag.hd.glb':
        lining = (u < 566) & (w >= 870) & (w < 981)
        ids = inv[lining]
        a = np.clip((w[lining] - 870.5) / 12, 0, 1)
        gain = a * a * (3 - 2 * a) * np.clip((1006 - w[lining]) / 45, .33, 1)
        p[ids[:, None], [0, 2]] -= .017 * gain[:, None] * (p[ids][:, [0, 2]] / .45)**5
        rim = np.unique(inv[(w >= 870) & (w < 880) & (u < 566)])
        x, y, z = p[rim].T
        p[rim, 1] += .75 * np.clip((np.minimum(abs(x), abs(z)) - .306) / .076, 0, 1) * np.clip(.902 - y, 0, .012)

    mid = uv[t].mean(1) * 1024
    shell = inv[t[(mid[:, 0] < 878) & (mid[:, 1] < 865)]]
    handles = np.unique(inv[t[mid[:, 0] >= 878]])
    front = np.zeros(len(p), dtype=bool)
    front[inv[((w < 904) & (u >= 885) & (u <= 960)) | ((u >= 890) & (u <= 960))]] = True
    # Tuck the cut ends of the backing under the hem. Otherwise the
    # unbacked stretch shows sky through each rear loop from inside the bag.
    backing = np.unique(inv[(u >= 961) & ((abs(w - 182) < 1) | (abs(w - 722) < 1))])
    inner = np.unique(inv[(w >= 905) & (u > 880) & (u < 890)])
    inner = inner[(p[inner, 1] > .884) & (p[inner, 1] < .904)]
    p[inner, 1] -= .015
    p[backing, 1] = .892
    outside = p.copy()
    for axis in [0, 2]:
        k = handles[(abs(p[handles, axis]) > abs(p[handles, 2 - axis])) &
                    (p[handles, 1] < .971)]
        depth = project(p, shell, k, axis)
        h = p[k, 1]
        # Sink the underside of each stitched end slightly inside the panel.
        # The low LOD has just one ribbon with no backing.
        lift = np.where(front[k], .010, -.003)
        if level == 'bag.hd.lod.glb':
            lift[:] = -.0015
        a = np.clip((h - .850) / .102, 0, 1)
        blend = a * a * (3 - 2 * a)
        blend[np.isin(k, backing)] = .53
        target = (depth + lift) * np.sign(p[k, axis])
        outside[k, axis] = (1 - blend) * target + blend * p[k, axis]
    outside = preserve_winding(before, outside, inv[t])
    return outside[inv].astype('<f4')


def sand(v, uv, t, chart):
    # The simplifier retains exact UV pairs but introduces new vertex splits.
    # Weld only within a chart, then transfer the corrected full-size chart.
    _, ii, inv = np.unique(np.column_stack([v, uv]), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    mapped = np.array([chart[x.tobytes()] for x in uv[ii]])
    faces = inv[t]
    # Remove paired opposite faces on zero-volume spikes. Each pair has
    # a free tip and sits on a four-way edge of an otherwise intact surface.
    _, reverse, count = np.unique(np.sort(faces, axis=1), axis=0, return_inverse=True, return_counts=True)
    mask = count[reverse.ravel()] == 1
    for key in np.where(count > 1)[0]:
        a, b = faces[reverse.ravel() == key]
        if not any(np.array_equal(np.roll(a[::-1], k), b) for k in range(3)):
            raise ValueError('Unexpected duplicate face')
    active = faces[mask]
    edges = np.sort(np.stack([active, np.roll(active, 1, axis=1)], axis=2).reshape(-1, 2), axis=1)
    if np.unique(edges, axis=0, return_counts=True)[1].max() > 2:
        raise ValueError('Nonmanifold sand')
    fixed = untangle(v[ii], mapped, active).astype('<f4')
    top = active[(mapped[active, 1] < 960/1024).all(1)]
    a, b, c = fixed[top].transpose(1, 0, 2)
    area = (b-a)[:, 0] * (c-a)[:, 1] - (b-a)[:, 1] * (c-a)[:, 0]
    if (area >= 0).any() or not ((fixed >= 0) & (fixed <= 1)).all():
        raise ValueError('Invalid sand UV chart')
    uv[:] = fixed[inv]
    return t[mask].copy()


def main(base, source, output):
    if output.resolve() in [base.resolve(), source.resolve()]:
        raise ValueError('Use a separate output directory')
    key = 'sand.hd.glb'
    src = load(base / 'construction' / key, original[key])[1]
    dst = load(source / 'construction' / key, LAYOUT[key])[1]
    chart = {x.tobytes(): y for x, y in zip(src, dst)}
    if len(chart) != len(src):
        raise ValueError('Ambiguous sand chart')
    for name, digest in LAYOUT.items():
        if name == key:
            continue
        asset = Path('construction') / name
        v, uv, tri, j, raw = load(source / asset, digest)
        if name.startswith('bag.'):
            fixed = seat(v, uv, tri, name)
            if not np.array_equal(v.min(0), fixed.min(0)) or not np.array_equal(v.max(0), fixed.max(0)):
                raise ValueError('Bag bounds changed')
            v[:] = fixed
        else:
            kept = sand(v, uv, tri, chart)
            tri[:len(kept)] = kept
            # Retain the original chunk layout, with unused bytes as padding.
            j['accessors'][4]['count'] = int(kept.size)
            j['bufferViews'][4]['byteLength'] = int(kept.nbytes)
            length = struct.unpack_from('<I', raw, 12)[0]
            header = json.dumps(j, separators=(',', ':')).encode()
            if len(header) > length:
                raise ValueError('GLB header exceeds padding')
            raw[20:20 + length] = header.ljust(length)
        dest = output / asset
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
