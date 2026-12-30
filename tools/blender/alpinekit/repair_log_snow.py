"""Fit Alpine log snow against the upper row of timber at every HD LOD.

Run after generating HD and LODs, for example from the repository root.

    python tools/blender/alpinekit/repair_log_snow.py \
        src/client/assets/props/alpine ~/ssd/tmp/repaired-logs

Requires NumPy. The AO files index vertices in
their existing order, so repair positions and corresponding normals in place.
"""
import argparse
import json
from pathlib import Path
import struct

import numpy as np


def positive(x, radius):
    """C1 rounded positive part, exactly zero away from the edge."""
    return np.where(np.abs(x) < radius, (x + radius) ** 2 / (4 * radius),
                    np.maximum(x, 0))


def fit(points):
    # The snow sampler fell through a split in the upper logs, connecting the
    # cap to a drift on the next row. Fit the unsupported curtain inside the
    # bark of the rightmost upper log (center .492, .873, radius .170 m).
    x, y, z = points.T
    side = np.clip((x - .44) / .12, 0, 1)
    side = side * side * (3 - 2 * side)
    # Let the snow roll farther over the bark in two sheltered pockets,
    # tapering the extra thickness before it reaches the buried perimeter.
    bulge = (.026 * np.exp(-((z + .32) / .126) ** 2)
             + .032 * np.exp(-((z - .115) / .147) ** 2)
             + .013 * np.exp(-((z - .466) / .097) ** 2))
    lip = side * bulge * np.exp(-((y - 1.045) / .066) ** 2)
    xx = x - .66 * positive(x - .534, .073) + lip
    yy = y + .61 * positive(.982 - y, .055) * side - .39 * lip
    return np.column_stack((xx, yy, z))


def deform(pos, normal):
    old = pos.astype(np.float64)
    new = fit(old)
    active = np.any(new != old, axis=1)
    # Transport the authored shading across the smooth bend. Recomputing
    # per-face normals would introduce seams at the duplicate UV vertices.
    p = old[active]
    eps = 1.e-5
    jacobian = np.stack([(fit(p + step) - fit(p - step)) / (2 * eps)
                         for step in np.eye(3) * eps], axis=1)
    if not np.all(np.linalg.det(jacobian) > 0):
        raise ValueError("fold in fitted surface")
    ns = np.linalg.solve(jacobian, normal[active, :, None])[:, :, 0]
    normal[active] = ns / np.linalg.norm(ns, axis=1, keepdims=True)
    pos[active] = new[active]
    return int(active.sum())


def repair(source, output):
    raw = source.read_bytes()
    magic, version, size, length, kind = struct.unpack_from('<4sIII4s', raw)
    if (magic, version, size, kind) != (b'glTF', 2, len(raw), b'JSON'):
        raise ValueError(source)
    doc = json.loads(raw[20:20 + length])
    binary = bytearray(raw[28 + length:])
    primitives = doc['meshes'][0]['primitives']
    snow, = [p for p in primitives if doc['materials'][p['material']]['name'] == 'snow']

    def attribute(key):
        a = doc['accessors'][snow['attributes'][key]]
        view = doc['bufferViews'][a['bufferView']]
        if (a['componentType'], a['type'], view.get('byteStride', 12)) != (5126, 'VEC3', 12):
            raise ValueError(f"unexpected {key} layout")
        offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.ndarray((a['count'], 3), '<f4', buffer=binary, offset=offset), a

    pos, bounds = attribute('POSITION')
    normal, _ = attribute('NORMAL')
    if pos[:, 0].max() < .68 and pos[:, 1].min() > .86:
        output.write_bytes(raw)
        return
    if not (.79 < pos[:, 0].max() < .82 and .69 < pos[:, 1].min() < .73):
        raise ValueError(f"unexpected log drift bounds in {source}")
    count = deform(pos, normal)
    bounds.update(min=pos.min(0).tolist(), max=pos.max(0).tolist())
    text = json.dumps(doc, separators=(',', ':')).encode()
    # Preserve the original binary offset whenever the updated JSON fits.
    text = text.ljust(max(length, (len(text) + 3) & ~3), b' ')
    header = struct.pack('<4sIII4s', magic, version, 28 + len(text) + len(binary), len(text), kind)
    output.write_bytes(header + text + raw[20 + length:28 + length] + binary)
    print(source.name, count, 'snow vertices fitted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Alpine prop folder')
    parser.add_argument('destination', type=Path, help='output directory for the four GLBs')
    args = parser.parse_args()
    args.destination.mkdir(exist_ok=True, parents=True)
    for suffix in ('', '.lod1', '.lod2', '.lod'):
        filename = f'logs.hd{suffix}.glb'
        repair(args.source / filename, args.destination / filename)
