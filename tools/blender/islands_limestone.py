"""Repair the desktop Islands limestone atlas, steps and dry wall.

Run with clean and output props roots. Requires NumPy and Pillow, plus
the other Ironflare tools/blender modules. All indices and vertex slots
remain unchanged so baked AO and collision stay attached to their mesh.
"""
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from camp_volcano_form import adjust, pieces
from coastal_relief import texture
from construction_relief import bevel
from islands_finish import METAL, STONE, get, read, split


def steps(v, n, uv, color, t):
    u, w = uv.T
    rail = (u > .834) & (u < .861) & (w > .721) & (w < .736)
    assert np.array_equal(rail[t].any(1), rail[t].all(1))
    assert (color[:, 3] == 255).all()
    color[:, 3] = np.where(rail, METAL, STONE)
    old = v.copy()
    count = 0
    for k, center, size in pieces(old, t):
        if size[0] < 2 or size[1] > .08:
            continue
        count += 1
        x, y, z = old[k].T
        step = int(round(y.max() / .275))
        # Feet wear the central strip and roll over the leading arris.
        # The rear of each slab seats against a vertical riser.
        edge = np.clip((z.max() - z) / .33, 0, 1)
        lane = np.clip(1 - (x / 1.3)**2, 0, 1)
        wear = (.013 + .004 * np.sin(step * 1.9 + x * 2.2)) * edge * lane
        v[k, 1] -= wear
        if step > 1:
            v[k, 2] += wear * .84
        # Grit collects at the walls and in the heel of the tread.
        end = (1 - lane) * .115 if lane.max() > .5 else .045
        gain = .958 + .032 * np.sin(step * 2.4) - end - .115 * (1 - edge)
        color[k, :3] = np.rint(255 * gain[:, None])
    assert count == 12
    adjust(v, n, t, old)
    assert np.array_equal(v.min(0), old.min(0)) and np.array_equal(v.max(0), old.max(0))


def wall(v, n, uv, color, t):
    # Crown triangles cross unrelated atlas strips, including blank
    # padding at the right end. Reproject each UV island as a unit so
    # adjacent triangles still share exactly the same corner samples.
    labels = split(t)
    for label in np.unique(labels):
        faces = t[labels == label]
        k = np.unique(faces)
        a, b, c = v[faces].transpose(1, 0, 2)
        axis = np.abs(np.cross(b - a, c - a).sum(0)).argmax()
        x, y, z = v[k].T
        # Confine all projections to the continuous 1040x720 masonry field.
        if axis == 1:
            uv[k] = np.c_[.255 + .123 * x, .287 + .137 * z]
        elif axis == 0:
            uv[k] = np.c_[.25 + .13 * z, .207 - .124 * y]
        elif z.mean() < 0:
            uv[k] = np.c_[.255 - .123 * x, .332 - .125 * y]
        else:
            uv[k] = np.c_[.255 + .123 * x, .164 - .125 * y]
    assert (uv > 0).all() and (uv.max(0) < [.51, .356]).all()
    # Retain pale exposed stone above a darker band of ground moisture.
    x, y, z = v.T
    damp = np.clip((.47 + .055 * np.sin(x * 4 + z) - y) / .51, 0, 1)
    color[:, :3] = np.rint(255 * (1 - damp[:, None] * [.21, .18, .20]))


def paving(doc, data):
    # Reproduce the original wall finish outside the courtyard chart.
    base, detail = [doc['bufferViews'][im['bufferView']] for im in doc['images']]
    start = base['byteOffset']
    image = Image.open(io.BytesIO(data[start:start + base['byteLength']]))
    image = image.convert('RGB').resize((768, 768), Image.Resampling.LANCZOS)
    normal = texture(image, 'wall', 'block')
    pad = Image.new('RGB', image.size, (128, 128, 255))
    bevel(doc, data, (image, pad), 2.2)
    # The bed of lime between flagstones is light, unlike the dark
    # mortar at the sides. Isolate the connected seams from pale flecks.
    field = image.convert('L').crop((0, 0, 284, 284))

    def blur(radius):
        return np.asarray(field.filter(ImageFilter.GaussianBlur(radius)), dtype='f')

    fine, wide = blur(.68), blur(5)
    candidate = (fine > 178) & (fine > wide + 4)
    ids = np.arange(candidate.size).reshape(candidate.shape)
    edges = []
    for shift in (1, 283, 284, 285):
        a = ids.ravel()[:-shift]
        b = a + shift
        valid = candidate.ravel()[a] & candidate.ravel()[b] & (abs(a % 284 - b % 284) <= 1)
        edges.append(np.c_[a[valid], b[valid]])
    links = np.concatenate(edges)
    labels = split(links[:, [0, 1, 1]])
    bed = np.zeros(candidate.size, 'u1')
    bed[links[np.bincount(labels)[labels] > 205]] = 255
    mortar = Image.fromarray(bed.reshape(candidate.shape))
    recessed = np.asarray(mortar.filter(ImageFilter.GaussianBlur(1.0)), dtype='f') / 255
    height = 1.55 * (fine - blur(2.1)) / 255 - 1.45 * recessed
    dy, dx = np.gradient(height)
    normal[:284, :284] = np.stack((-dx, -dy), axis=-1)
    normal += (np.asarray(pad, dtype='f')[:, :, :2] - 128) / 127
    nz = np.sqrt(1 + np.sum(normal * normal, axis=2))
    packed = np.dstack((normal, np.ones_like(nz))) / nz[:, :, None]
    jpg = io.BytesIO()
    Image.fromarray(np.rint((packed + 1) * 127.5).astype('u1')).save(
        jpg, 'JPEG', quality=88, subsampling=0, optimize=True)
    assert detail['byteOffset'] + detail['byteLength'] == doc['buffers'][0]['byteLength']
    payload = bytes(data[:detail['byteOffset']]) + jpg.getvalue()
    detail['byteLength'] = len(jpg.getvalue())
    doc['buffers'][0]['byteLength'] = len(payload)
    payload += bytes(-len(payload) % 4)
    meta = json.dumps(doc, separators=(',', ':')).encode()
    meta += b' ' * (-len(meta) % 4)
    total = 28 + len(payload) + len(meta)
    return (struct.pack('<4sIII4s', b'glTF', 2, total, len(meta), b'JSON') + meta
            + struct.pack('<I4s', len(payload), b'BIN\0') + payload)


def main(source, dest):
    assert source.resolve() != dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    for name in ('stair', 'swall', 'block'):
        for file in sorted(source.glob(name + '.hd*.glb')):
            if name == 'block' and file.name != 'block.hd.glb':
                continue
            doc, data, raw = read(file)
            part, = doc['meshes'][0]['primitives']
            attrs = part['attributes']
            v, n, uv, color = [get(doc, data, attrs[key]) for key in
                                ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0')]
            t = get(doc, data, part['indices']).reshape(-1, 3)
            if name == 'block':
                raw = paving(doc, data)
            else:
                (steps if name == 'stair' else wall)(v, n, uv, color, t)
                assert np.ptp(color[t, 3], axis=1).max() == 0
            (dest / file.name).write_bytes(raw)
            print(file.name, len(t), len(raw) - file.stat().st_size)


if __name__ == '__main__':
    main(*(Path(arg) / 'islands' for arg in sys.argv[1:]))
