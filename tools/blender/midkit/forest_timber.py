"""Recolour the Forest Camp timber props in place: warm bark, moss where it settles, dark feet.

Usage: python forest_timber.py source_directory output_directory
Only COLOR_0 bytes change. Positions, indices, texture coordinates and file sizes stay as they are.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from forest_surfaces import CELLS

NAMES = ('fallen', 'stump', 'roots', 'cordwood', 'firewood', 'tripod', 'logcabin', 'lookout')
KIND = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5126: 'f4'}
WIDTH = {'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
MOSS = {'fallen': .45, 'stump': .45, 'roots': .45, 'cordwood': .3, 'firewood': .3, 'tripod': .3, 'logcabin': .25, 'lookout': 0}
BARK = np.array([1.0, .90, .79])
CUT = np.array([1.04, .98, .90])
BOARD = np.array([1.0, .95, .88])


def view(doc, blob, index):
    entry = doc['accessors'][index]
    span = doc['bufferViews'][entry['bufferView']]
    kind, wide = np.dtype(KIND[entry['componentType']]), WIDTH[entry['type']]
    at = span.get('byteOffset', 0) + entry.get('byteOffset', 0)
    step = span.get('byteStride') or kind.itemsize * wide

    return np.ndarray((entry['count'], wide), kind, blob, at, (step, kind.itemsize))


def real(values, entry):
    if not entry.get('normalized'):
        return values.astype(float)

    return values / float(np.iinfo(values.dtype).max)


def drift(points, scale, seed):
    p = points * scale + seed

    return .5 + .25 * np.sin(p[:, 0] * 1.7 + 1.3 * np.sin(p[:, 2] * 1.1)) + .25 * np.sin(p[:, 2] * 2.1 + p[:, 1] * 1.3 + 1.7 * np.sin(p[:, 0] * .9))


def cell(texel):
    at = np.full(len(texel), '', object)

    for name, (x, y, w, h) in CELLS.items():
        inside = (texel[:, 0] * 1024 >= x) & (texel[:, 0] * 1024 < x + w) & (texel[:, 1] * 512 >= y) & (texel[:, 1] * 512 < y + h)
        at[inside] = name

    return at


def recolour(source, output):
    data = bytearray(source.read_bytes())
    size = struct.unpack('<I', data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    blob = memoryview(data)[28 + size:]
    name = source.name.split('.')[0]

    for mesh in doc['meshes']:
        for part in mesh['primitives']:
            slots = part['attributes']
            read = {k: real(view(doc, blob, slots[k]), doc['accessors'][slots[k]]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0')}
            color = view(doc, blob, slots['COLOR_0'])
            points, normals = read['POSITION'], read['NORMAL']
            scale = 1.0

            if doc['accessors'][slots['POSITION']].get('normalized') or np.abs(points).max() > 1000:
                raise SystemExit(f'{source.name}: quantised positions')

            points = points * scale
            up = normals[:, 1] / np.maximum(np.linalg.norm(normals, axis=1), 1e-6)
            kinds = cell(read['TEXCOORD_0'])
            floor = points[:, 1].min() if name not in ('logcabin', 'lookout') else 0
            high = points[:, 1] - floor
            paint = color[:, :3].astype(float)
            bark, cut = kinds == 'bark', kinds == 'end'
            board = np.isin(kinds, ('log0', 'log1', 'beam', 'wall', 'deck'))
            paint[bark] *= BARK
            paint[cut] *= CUT
            paint[board] *= BOARD
            settle = np.clip(up * 1.3 - .25, 0, 1) * np.clip((drift(points, 1.6, len(name)) - .42) * 3.2, 0, 1) * MOSS[name]
            damp = np.clip(1 - high / .55, 0, 1) * np.clip(1 - np.abs(up) * .8, 0, 1) * np.clip((drift(points, 1.1, 9) - .35) * 2, 0, 1) * MOSS[name] * .7
            moss = np.maximum(settle, damp) * (bark | np.isin(kinds, ('log0', 'log1')))
            level = paint @ [.27, .6, .13]
            paint += (level[:, None] * np.array([.70, .94, .52]) - paint) * moss[:, None]
            solid = (np.char.not_equal(kinds.astype(str), 'moss')) & (high < .5)
            foot = np.exp(-np.clip(high, 0, None) / .11) * .42 * solid
            paint *= (1 - foot)[:, None] * np.array([1, .98, .94]) ** foot[:, None]
            color[:, :3] = np.clip(np.round(paint), 0, 255).astype(np.uint8)

    output.write_bytes(data)
    tally = {k: int((kinds == k).sum()) for k in sorted(set(kinds))}
    print(output.name, tally)


def main():
    source, output = Path(sys.argv[1]), Path(sys.argv[2])

    for name in NAMES:
        for path in sorted(source.glob(f'{name}.glb')) + sorted(source.glob(f'{name}.lod?.glb')):
            recolour(path, output / path.name)


if __name__ == '__main__':
    main()
