import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'blender'))

from islands_finish import get, read, split


class Sheet:
    def __init__(self, doc, data, material):
        self.material = material
        info = doc['materials'][material]
        source = lambda t: doc['textures'][t['index']]['source']
        self.colour_image = source(info['pbrMetallicRoughness']['baseColorTexture'])
        self.normal_image = source(info['normalTexture']) if 'normalTexture' in info else None
        self.colour = picture(doc, data, self.colour_image)
        self.normal = picture(doc, data, self.normal_image) if self.normal_image is not None else None
        self.uv, self.pos, self.tri = geometry(doc, data, material)


def geometry(doc, data, material):
    uv, pos, tri = [], [], []
    base = 0

    for mesh in doc['meshes']:
        for part in mesh['primitives']:
            if part.get('material', 0) != material:
                continue

            a = part['attributes']
            v = get(doc, data, a['POSITION']).astype('f8')
            t = get(doc, data, a['TEXCOORD_0']).astype('f8')
            kind = doc['accessors'][a['TEXCOORD_0']]

            if kind.get('normalized'):
                t /= {5123: 65535, 5121: 255}[kind['componentType']]

            i = get(doc, data, part['indices']).astype('i8').reshape(-1, 3) if 'indices' in part else np.arange(len(v)).reshape(-1, 3)
            uv.append(t)
            pos.append(v)
            tri.append(i + base)
            base += len(v)

    if not tri:
        return np.zeros((0, 2)), np.zeros((0, 3)), np.zeros((0, 3), 'i8')

    return np.concatenate(uv), np.concatenate(pos), np.concatenate(tri)


def picture(doc, data, index):
    view = doc['bufferViews'][doc['images'][index]['bufferView']]
    start = view.get('byteOffset', 0)

    return Image.open(io.BytesIO(data[start:start + view['byteLength']])).convert('RGB')


def sheets(doc, data):
    out = []
    used = set()

    for m, info in enumerate(doc.get('materials', [])):
        t = info.get('pbrMetallicRoughness', {}).get('baseColorTexture')

        if t is None or info.get('alphaMode', 'OPAQUE') != 'OPAQUE':
            continue

        s = Sheet(doc, data, m)

        if len(s.tri) and s.colour_image not in used:
            used.add(s.colour_image)
            out.append(s)

    return out


def charts(sheet):
    q = np.unique(np.round(sheet.uv * 8192).astype('i8'), axis=0, return_inverse=True)[1].reshape(-1)

    return np.unique(split(q[sheet.tri]), return_inverse=True)[1].reshape(-1)


def raster(sheet, size):
    label = charts(sheet)
    out = np.full((size[1], size[0]), -1, 'i4')
    uv = sheet.uv * np.array(size) - .5

    for f, l in zip(sheet.tri, label):
        a, b, c = uv[f]
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1, 0)
        hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 2, size)

        if (hi <= lo).any():
            continue

        x = np.arange(lo[0], hi[0])[None]
        y = np.arange(lo[1], hi[1])[:, None]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

        if abs(area) < 1e-9:
            continue

        inside = np.ones((hi[1] - lo[1], hi[0] - lo[0]), bool)

        for p, q in ((a, b), (b, c), (c, a)):
            e = ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) * np.sign(area)
            inside &= e > -.8 * np.hypot(*(q - p))

        cell = out[lo[1]:hi[1], lo[0]:hi[0]]
        cell[inside] = l

    return out, label


def spread(label, passes):
    for _ in range(passes):
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near = np.roll(label, step, axis)
            label = np.where(label < 0, near, label)

    return label


def density(sheet, label, size):
    count = label.max() + 1
    a, b, c = (sheet.pos[sheet.tri[:, i]] for i in range(3))
    real = np.bincount(label, np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2, count)
    a, b, c = (sheet.uv[sheet.tri[:, i]] * np.array(size) for i in range(3))
    flat = np.bincount(label, np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2, count)

    return np.sqrt(np.maximum(flat, 1e-9) / np.maximum(real, 1e-9)), real


def lab(rgb):
    c = np.asarray(rgb, 'f4') / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]], 'f4')
    f = np.cbrt(np.maximum(c @ m.T / np.array([.9505, 1, 1.089], 'f4'), 1e-5))

    return np.stack((1.16 * f[..., 1] - .16, 5 * (f[..., 0] - f[..., 1]), 2 * (f[..., 1] - f[..., 2])), -1) * np.array([.62, 1.35, 1.35], 'f4')


def clusters(sheet, k=8):
    w, h = sheet.colour.size
    grid, _ = raster(sheet, (w, h))
    soft = lab(np.asarray(sheet.colour.filter(ImageFilter.GaussianBlur(w / 340)), 'f4'))
    used = soft[grid >= 0]
    rng = np.random.default_rng(3)
    pick = used[rng.integers(len(used), size=min(len(used), 40000))]
    centres = [pick[0]]

    for _ in range(k - 1):
        d = np.min([((pick - c) ** 2).sum(1) for c in centres], axis=0)
        centres.append(pick[np.searchsorted(np.cumsum(d) / d.sum(), .5)] if d.sum() else pick[0])

    centres = np.array(centres)

    for _ in range(25):
        near = ((pick[:, None] - centres[None]) ** 2).sum(2).argmin(1)

        for i in range(k):
            if (near == i).any():
                centres[i] = pick[near == i].mean(0)

    centres = centres[np.argsort(centres[:, 0])]
    flat = soft.reshape(-1, 3)
    near = np.concatenate([((flat[i:i + 262144, None] - centres[None]) ** 2).sum(2).argmin(1) for i in range(0, len(flat), 262144)])

    return grid, near.reshape(h, w)
