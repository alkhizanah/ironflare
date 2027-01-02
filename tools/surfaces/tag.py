import json
import struct
import sys
from pathlib import Path

import numpy as np

from atlas import charts, geometry, read, sheets
from islands_finish import get

NAMES = ['matte', 'metal', 'rust', 'painted_metal', 'painted_wood', 'wood', 'stone', 'glass', 'plaster', 'concrete', 'clay', 'cloth', 'straw', 'snow']
ACROSS = {5: 14, 4: 15}


def feel(rgb):
    hi, lo = rgb.max(-1), rgb.min(-1)
    r, g, b = np.moveaxis(rgb, -1, 0)
    span = np.maximum(hi - lo, 1e-4)
    hue = np.where(hi == r, ((g - b) / span) % 6, np.where(hi == g, (b - r) / span + 2, (r - g) / span + 4)) * 60

    return hi, (hi - lo) / np.maximum(hi, .02), hue


def told(rule, hi, sat, hue):
    tests = {
        'dark': hi < .24, 'dim': hi < .40, 'pale': hi > .62, 'grey': sat < .14, 'vivid': sat > .34,
        'blue': (sat > .22) & (hue > 165) & (hue < 260), 'green': (sat > .16) & (hue > 75) & (hue <= 165),
        'red': (sat > .42) & ((hue < 18) | (hue > 340)), 'orange': (sat > .55) & (hue >= 18) & (hue < 42),
        'yellow': (sat > .35) & (hue >= 42) & (hue < 65), 'brown': (sat > .22) & (hue > 10) & (hue < 48) & (hi < .62),
    }
    out = np.ones_like(hi, bool)

    for word in rule.split('+'):
        out &= ~tests[word[1:]] if word[0] == '!' else tests[word]

    return out


def tags(sheet, image, rules):
    label = charts(sheet)
    n = label.max() + 1
    h, w = image.shape[:2]
    corner = sheet.uv[sheet.tri]
    a, b, c = (sheet.pos[sheet.tri[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) + 1e-9
    spots = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [3, 3, 1], [1, 3, 3], [3, 1, 3]], 'f8')
    spots /= spots.sum(1, keepdims=True)
    uv = np.einsum('sk,tkd->std', spots, corner) % 1
    x, y = np.minimum((uv[..., 0] * w).astype(int), w - 1), np.minimum((uv[..., 1] * h).astype(int), h - 1)
    seen = image[y, x]
    mean = np.stack([np.bincount(label, area * seen[..., k].mean(0), n) for k in range(3)], -1) / np.bincount(label, area, n)[:, None]
    hi, sat, hue = feel(mean)
    kind = np.full(n, NAMES.index(rules['is']))

    for rule, name in rules.get('but', {}).items():
        kind[told(rule, hi, sat, hue)] = NAMES.index(name)

    light = image @ np.array([.3, .59, .11])

    for l in np.flatnonzero(np.isin(kind, list(ACROSS))):
        box = corner[label == l].reshape(-1, 2) % 1
        x0, y0 = (box.min(0) * (w, h)).astype(int)
        x1, y1 = (box.max(0) * (w, h)).astype(int) + 1
        part = light[y0:y1, x0:x1]

        if min(part.shape) < 4:
            turned = x1 - x0 > y1 - y0
        else:
            dy, dx = np.gradient(part)
            ratio = (dy * dy).sum() / max((dx * dx).sum(), 1e-9)
            turned = ratio > 1.15 or (ratio > .87 and x1 - x0 > y1 - y0)

        if turned:
            kind[l] = ACROSS[kind[l]]

    return kind[label]


def stain(sheet, kind, rules):
    if 'stain' not in rules:
        return None

    shade = np.ones((len(sheet.pos), 3))
    middle = sheet.pos[sheet.tri][..., 1].mean(1)

    for name, floor, ceiling, colour in rules['stain']:
        picked = (kind == NAMES.index(name)) & (middle >= floor) & (middle < ceiling)
        shade[sheet.tri[picked].reshape(-1)] = colour

    return shade


def write(path, out, images, rules):
    doc, data, _ = read(path)
    data = bytearray(data)
    found = {}

    for sheet in every(doc, data):
        image = images.get(sheet.material, next(iter(images.values())))
        kind = tags(sheet, image, rules)
        found.update({NAMES[k] if k < 14 else NAMES[k - 9 if k == 14 else 4] + ' across': int((kind == k).sum()) for k in np.unique(kind)})
        vertex = np.zeros(len(sheet.pos), 'u1')
        vertex[sheet.tri.reshape(-1)] = np.repeat(kind, 3)
        shade = stain(sheet, kind, rules)
        base = 0

        for mesh in doc['meshes']:
            for part in mesh['primitives']:
                if part.get('material', 0) != sheet.material:
                    continue

                a = part['attributes']
                info = doc['accessors'][a['COLOR_0']]
                view = doc['bufferViews'][info['bufferView']]
                wide = {5121: 1, 5123: 2}[info['componentType']]
                assert info['type'] == 'VEC4'
                step = view.get('byteStride', 4 * wide)
                start = view.get('byteOffset', 0) + info.get('byteOffset', 0) + 3 * wide
                alpha = 255 - vertex[base:base + info['count']]

                for i, v in enumerate(alpha):
                    struct.pack_into('<B' if wide == 1 else '<H', data, start + i * step, int(v) * (1 if wide == 1 else 257))

                    if shade is not None:
                        for k in range(3):
                            at = start + i * step + (k - 3) * wide
                            old = struct.unpack_from('<B' if wide == 1 else '<H', data, at)[0]
                            struct.pack_into('<B' if wide == 1 else '<H', data, at, round(old * shade[base + i, k]))

                base += info['count']

    meta = json.dumps(doc, separators=(',', ':')).encode()
    meta += b' ' * (-len(meta) % 4)
    data += bytes(-len(data) % 4)
    out.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(data) + len(meta), len(meta), b'JSON') + meta + struct.pack('<I4s', len(data), b'BIN\0') + bytes(data))

    return found


def every(doc, data):
    for m, info in enumerate(doc['materials']):
        if info.get('alphaMode', 'OPAQUE') != 'OPAQUE':
            continue

        sheet = Bare(doc, data, m)

        if len(sheet.tri):
            yield sheet


class Bare:
    def __init__(self, doc, data, material):
        self.material = material
        self.uv, self.pos, self.tri = geometry(doc, data, material)


def main(source, target, table, only):
    target.mkdir(parents=True, exist_ok=True)

    for name, rules in table.items():
        if only and name not in only:
            continue

        rules = {'is': rules} if isinstance(rules, str) else rules
        doc, data, _ = read(source / f'{name}.hd.glb')
        images = {s.material: np.asarray(s.colour, 'f4') / 255 for s in sheets(doc, data)}

        for tail in ('', '.lod1', '.lod2', '.lod3', '.lod4', '.lod5', '.lod'):
            path = source / f'{name}.hd{tail}.glb'

            if path.exists():
                found = write(path, target / path.name, images, rules)

                if not tail:
                    print(name, found, flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text()), sys.argv[4:])
