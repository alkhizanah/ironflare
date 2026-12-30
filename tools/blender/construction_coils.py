"""Restore circular cable runs on the Construction reel, including all HD LODs.

Run with an unmodified props root and a separate output props root. Requires
NumPy. The existing vertex order, UVs, material and triangle streams are kept.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys

import numpy as np


LAYOUT = {
    'spool.hd.glb': 'abb66ab0d26bdcbc4e5f8b80ae94206bc1e0faebde9290883508104b37362873',
    'spool.hd.lod.glb': '721d9f2fc3d166dd29017bcc6f96f4a0fc117dcd181e9b62b61d82ea717fe6a9',
    'spool.hd.lod1.glb': 'b13c7c9a00e0a98c06674bb020e0ef321fd8ed72d5a57505630cbb837cc27ef1',
    'spool.hd.lod2.glb': '4dd081a1a5d65bac03e3bb8661a72450136d7be2c5330028a0d4308a20850d01',
}


def winding(pos, indices):
    """Select only the connected seven-turn winding, welding UV seams."""
    xyz, inv = np.unique(pos, axis=0, return_inverse=True)
    inv = inv.ravel()
    tri = inv[indices]
    labels = np.arange(len(xyz))
    while True:
        previous = labels.copy()
        smallest = np.min(labels[tri], axis=1)
        np.minimum.at(labels, tri, smallest[:, None])
        labels = labels[labels]
        if np.array_equal(labels, previous):
            break
    ids = labels[inv]
    return np.where(ids == np.bincount(ids).argmax())[0]


def round_turns(pos, normals, indices):
    ids = winding(pos, indices)
    curve = pos[ids].astype(float)
    x, y, z = curve.T
    y -= .87
    radius = np.hypot(y, z)
    if radius.min() < .53 or radius.max() > .66 or np.ptp(x) < 1.0:
        raise ValueError('Unexpected winding geometry')
    # The old cable was subdivided on flat chords. The lower four chords
    # span 37.5 degrees each. On the top fourteen the span is 15 degrees.
    # Undo the chord compression in cylindrical coordinates, keeping the
    # radius differences between ribs and valleys and the baked cable wear.
    angle = np.abs(np.arctan2(z, y))
    span = np.deg2rad(np.where(angle > np.deg2rad(105), 37.5, 15.0))
    offset = (np.pi - angle) % span - span / 2
    scale = np.cos(offset) / np.cos(span / 2)
    pos[ids, 1] = .87 + y * scale
    pos[ids, 2] = z * scale
    # Remove the faceted component of the circumferential shading, retaining
    # the axial response across each winding and the original fine variation.
    axis = np.column_stack([y / radius, z / radius])
    n = normals[ids].astype(float)
    radial = (n[:, 1:] * axis).sum(1)
    n[:, 1:] += .78 * (radial[:, None] * axis - n[:, 1:])
    normals[ids] = n / np.linalg.norm(n, axis=1, keepdims=True)
    return ids


def protect_slivers(original, deformed, tri):
    """Project thin triangles onto a safe signed-area constraint across welded seams."""
    src, ids, inv = np.unique(original, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    faces = inv[tri]
    out = deformed[ids].astype(float)
    a, b, c = src[faces].astype(float).transpose(1, 0, 2)
    ref = np.cross(b - a, c - a)
    size = np.linalg.norm(ref, axis=1)
    unit = ref / np.maximum(size[:, None], 1e-30)
    for _ in range(70):
        a, b, c = out[faces].transpose(1, 0, 2)
        remaining = np.where(size > 0, np.maximum(size * .23, 6e-8), 0) - (np.cross(b - a, c - a) * unit).sum(1)
        mask = remaining > 1e-13
        if not mask.any():
            break
        k = faces[mask]
        p = out[k]
        grad = np.cross(np.roll(p, -1, 1) - np.roll(p, 1, 1), unit[mask, None])
        step = remaining[mask] / np.maximum((grad * grad).sum((1, 2)), 1e-25)
        np.add.at(out, k, .7 * step[:, None, None] * grad)
    deformed[:] = out[inv]


def repair(path, out):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + length])

    def stream(index, dtype):
        view = doc['bufferViews'][index]
        begin = length + 28 + view['byteOffset']
        size = view['byteLength'] // np.dtype(dtype).itemsize
        return np.frombuffer(data, dtype, size, begin).reshape(-1, 3)

    pos = stream(0, '<f4')
    normals = stream(1, '<f4')
    tri = stream(4, '<u2')
    if hashlib.sha256(pos.tobytes() + tri.tobytes()).hexdigest() != LAYOUT[path.name]:
        raise ValueError(f'Unexpected mesh in {path}')
    before = pos.copy()
    cable = round_turns(pos, normals, tri)
    protect_slivers(before, pos, tri[np.isin(tri[:, 0], cable)])

    def face_normals(v):
        a, b, c = v[tri].astype(float).transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    a = face_normals(before)
    b = face_normals(pos)
    if not np.isfinite(pos).all() or not np.isfinite(normals).all():
        raise ValueError("Non-finite cable data")
    if np.any(np.sum(a * b, axis=1) < .1 * np.sum(a * a, axis=1)):
        raise ValueError('Cable face inversion')
    if not np.array_equal(before.min(0), pos.min(0)) or not np.array_equal(before.max(0), pos.max(0)):
        raise ValueError('Reel bounds changed')
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_bytes(data)


if __name__ == '__main__':
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError('Keep source assets intact')
    for name in LAYOUT:
        relative = Path('construction') / name
        repair(source / relative, output / relative)
