import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, JpegImagePlugin

from camp_volcano_form import adjust, pieces
from islands_finish import ENAMEL, METAL, get, read


def sat(v):
    return np.clip(v, 0, 1)


def form(v, n, c, t):
    original = v.copy()
    bins = np.zeros(5, dtype=int)
    stack = []
    for k, (x, y, z), (w, h, length) in pieces(original, t):
        if abs(x) > 1.17 and .57 < h < .60 and .56 < length < .57:
            v[k, 0] = np.sign(x) * (1.191 + .36 * (abs(v[k, 0]) - 1.183))
            c[k, 3] = METAL
            bins[0] += 1
        elif abs(x + .7) < .02 and .71 < h < .74 and .60 < w < .62:
            v[k, 2] = np.sign(z) * (.480 + .36 * (abs(v[k, 2]) - .473))
            c[k, 3] = METAL
            bins[1] += 1
        elif abs(x) > 1.19 and h < .09 and length > .56:
            edge = sat((abs(v[k, 0]) - 1.183) / .041)
            v[k, 0] += np.sign(x) * (.0118 + .008 * edge)
            c[k, 3] = METAL
            c[k, :3] = np.rint(c[k, :3] * (.76 + .24 * edge[:, None]))
            bins[2] += 1
        elif abs(x + .7) < .02 and h < .09 and w > .59 and abs(z) > .47:
            edge = sat((abs(v[k, 2]) - .473) / .038)
            v[k, 2] += np.sign(z) * .0113 * (1 - edge)
            c[k, 3] = ENAMEL
            c[k, :3] = np.rint(c[k, :3] * (.74 + .26 * edge[:, None]))
            bins[3] += 1
        elif x < -.65 and y > 1.60 and .22 < w < .27:
            stack.append(k)
            c[k, 3] = METAL
            bins[4] += 1
    assert list(bins) == [2, 2, 8, 10, 2], bins
    adjust(v, n, t, original)
    for k in stack:
        radius = v[k][:, [0, 2]] + [.729, 0]
        radius /= np.linalg.norm(radius, axis=1, keepdims=True)
        radial = radius * np.linalg.norm(n[k][:, [0, 2]], axis=1, keepdims=True)
        old = n[k][:, [0, 2]]
        side = np.sum(old * radial, axis=1) > .15
        fixed = n[k].copy()
        fixed[side, 0] = radial[side, 0]
        fixed[side, 2] = radial[side, 1]
        n[k] = fixed
    assert np.array_equal(v.min(0), original.min(0)) and np.array_equal(v.max(0), original.max(0))
    assert not np.ptp(c[t, 3], axis=1).any()


def cabinet(images):
    rgb, normal = images
    rng = np.random.default_rng(59)
    for bounds, cx, cy, rx, ry in (
        ((59, 1164, 304, 1410), 182.7, 1289, 99.5, 102),
        ((59, 1494, 304, 1749), 182.7, 1630, 99.5, 102),
        ((773, 1153, 1027, 1423), 906.3, 1289, 105, 122),
        ((350, 1492, 591, 1768), 470.3, 1630, 105, 122),
    ):
        left, top, right, bottom = bounds
        y, x = np.mgrid[top:bottom, left:right]
        border = np.minimum.reduce((x - left, y - top, right - x - 1, bottom - y - 1))
        fade = sat(border / 4)[..., None]
        dx, dy = abs(x - cx) - rx, abs(y - cy) - ry
        rim = np.maximum(dx, dy)
        shade = .995 - .38 * np.exp(-np.maximum(rim, 0) / 3.1)
        wear = rng.normal(0, 2, x.shape)
        for _ in range(29):
            u, w = rng.uniform([left, top], [right, bottom])
            a = rng.uniform(.35, 1.45)
            dent = np.hypot((x - u) / a, (y - w) / (.65 * a))
            wear += -116 * sat(1.5 - dent) + 23 * np.exp(-((dent - 1.7) / .35)**2)
        paint = shade[..., None] * [246, 169, 5] + wear[..., None]
        cavity = sat((-rim - 2.3) / 2.8)[..., None]
        paint += cavity * ([19, 17, 15] - paint)
        height = -.35 * sat(1 - rim / 1.9) + .0017 * wear
        ny, nx = np.gradient(height)
        vector = np.dstack((-nx, -ny, np.ones_like(nx)))
        vector /= np.linalg.norm(vector, axis=2, keepdims=True)
        for atlas, field in ((rgb, paint), (normal, (1 + vector) * 127.5)):
            region = atlas[top:bottom, left:right]
            region[:] = np.rint(np.clip(region + fade * (field - region), 0, 255))


def screens(images):
    for left, top, right, bottom, count in ((1107, 229, 1289, 405, 4), (1107, 964, 1331, 1154, 5)):
        y, x = np.mgrid[top - 3:bottom + 3, left - 3:right + 3]
        u, w = x - left, y - top
        step = 5.8
        row = np.rint(u / (step * np.sqrt(.75)))
        a = u - row * step * np.sqrt(.75)
        b = (w + (row % 2) * step * .5 + step * .5) % step - step * .5
        distance = np.hypot(a, b)
        perforation = sat((distance - 1.55) / .94)
        margin = np.minimum.reduce((x - left, y - top, right - x, bottom - y))
        shade = .68 + .32 * sat(margin / 9)
        pitch = 311.2 * (.146 if count == 4 else .144)
        shadow = (u - 311.2 * (.096 if count == 4 else .092) + pitch * .5) % pitch - pitch * .5
        shade *= .99 - .35 * np.exp(-((shadow + 5) / 8)**2)
        field = shade[..., None] * (np.array([12, 12, 13]) + perforation[..., None] * [54, 51, 46])
        slope = .48 * np.exp(-((distance - 2.1) / .6)**2) / np.maximum(distance, .001)
        n = np.dstack((-a * slope, -b * slope, np.ones_like(slope)))
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        for atlas, value in zip(images, (field, (n + 1) * 127.5)):
            atlas[top - 3:bottom + 3, left - 3:right + 3] = np.rint(value)


def bake(doc, data):
    views = [doc['bufferViews'][i['bufferView']] for i in doc['images']]
    originals = [Image.open(io.BytesIO(data[v['byteOffset']:v['byteOffset'] + v['byteLength']])) for v in views]
    assert all(im.size == (2048, 2048) for im in originals)
    images = [np.array(im) for im in originals]
    cabinet(images)
    screens(images)
    payload = bytearray(data[:views[0]['byteOffset']])
    for pixels, original, view in zip(images, originals, views):
        encoded = io.BytesIO()
        Image.fromarray(pixels).save(encoded, 'JPEG', qtables=original.quantization,
                                    subsampling=JpegImagePlugin.get_sampling(original), optimize=True)
        view.update(byteLength=len(encoded.getvalue()), byteOffset=len(payload))
        payload.extend(encoded.getvalue())
        payload.extend(bytes(-len(payload) % 4))
    doc['buffers'][0]['byteLength'] = len(payload)
    meta = json.dumps(doc, separators=(',', ':')).encode()
    meta += b' ' * (-len(meta) % 4)
    return (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(meta) + len(payload), len(meta), b'JSON')
            + meta + struct.pack('<I4s', len(payload), b'BIN\0') + payload)


def main(src, dst):
    assert src.resolve() != dst.resolve()
    dst.mkdir(exist_ok=True, parents=True)
    files = sorted(src.glob('genset.hd*.glb'))
    assert len(files) == 4
    for path in files:
        doc, data, raw = read(path)
        part, = doc['meshes'][0]['primitives']
        v, n, c = [get(doc, data, part['attributes'][key]) for key in ('POSITION', 'NORMAL', 'COLOR_0')]
        t = get(doc, data, part['indices']).reshape(-1, 3)
        form(v, n, c, t)
        if path.name == 'genset.hd.glb':
            raw = bake(doc, data)
        print(path.name, len(t), 'triangles, byte delta', len(raw) - path.stat().st_size)
        (dst / path.name).write_bytes(raw)


if __name__ == '__main__':
    main(*(Path(x) / 'construction' for x in sys.argv[1:]))
