"""Dress the Japanese pond boulder's broken shoulder and damp foot.

Run on clean and output props roots, respectively. Requires Pillow and NumPy.
The desktop model and all six distance files share local coordinates. Retain
the mesh slots, their UVs and their order so the matching AO remains valid.
"""
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def read(file):
    raw = bytearray(file.read_bytes())
    offset = 20 + struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:offset])
    data = memoryview(raw)[offset + 8:]
    part, = doc['meshes'][0]['primitives']

    def stream(key):
        acc = doc['accessors'][key]
        view = doc['bufferViews'][acc['bufferView']]
        dtype = np.dtype({5126: '<f4', 5123: '<u2', 5125: '<u4'}[acc['componentType']])
        width = {'VEC3': 3, 'VEC2': 2, 'VEC4': 4, 'SCALAR': 1}[acc['type']]
        return np.ndarray((acc['count'], width), dtype=dtype, buffer=data,
                          offset=view.get('byteOffset', 0) + acc.get('byteOffset', 0),
                          strides=(view.get('byteStride', dtype.itemsize * width), dtype.itemsize))

    v, n, uv, color = [stream(part['attributes'][k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0')]
    t = stream(part['indices']).reshape(-1, 3)
    return raw, doc, data, v, n, uv, color, t


def clamp(x):
    return np.clip(x, 0, 1)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def shape(v, n, color, t):
    p = v.astype('f8')
    x, y, z = p.T
    low, high = p.min(0), p.max(0)
    new = p.copy()
    fresh = np.zeros(len(p))
    for plane, offset, strength in (
        ((-.70, .56, .33), .471, .91),
        ((.16, .50, .85), .427, .84),
        ((.58, .50, -.64), .463, .90),
    ):
        direction = unit(np.array(plane))
        grain = .0026 * np.sin(47 * x + 32 * z + 20 * y) + .0018 * np.sin(35 * y - 58 * z)
        depth = np.maximum(new @ direction - offset + grain, 0)
        new -= direction * (strength * depth[:, None])
        fresh = np.maximum(fresh, clamp(depth / .021))

    fault = x + .315 - .41 * y + .065 * z + .006 * np.sin(34 * y + 9 * z)
    notch = np.exp(-(fault / .023)**2) * clamp((z - .07) / .13) * clamp((y - .07) / .16)
    new -= notch[:, None] * np.array([-.003, .013, .02])
    toe = clamp((x - .14) / .06) * clamp((z - .27) / .08) * clamp((.185 - y) / .06)
    new[:, 1] -= toe * np.maximum(y, 0) * (.28 + .09 * np.sin(17 * x))
    anchor = (p == low) | (p == high)
    new[anchor] = p[anchor]
    new = np.clip(new, low, high)

    def faces(pos):
        a, b, c = pos[t].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    original = faces(p)
    _, weld = np.unique(p, axis=0, return_inverse=True)
    weld = weld.ravel()
    scale = np.ones(len(p))
    for _ in range(24):
        v[:] = p + (new - p) * scale[weld, None]
        current = faces(v.astype('f8'))
        ratio = (current * original).sum(1) / (original * original).sum(1)
        if ratio.min() >= .30:
            break
        scale[np.unique(weld[t[ratio < .30]])] *= .8
    assert ratio.min() >= .30
    assert np.array_equal(v.min(0), low) and np.array_equal(v.max(0), high)

    def radial(f):
        sums = np.zeros_like(p)
        for column in t.T:
            np.add.at(sums, weld[column], f)
        return unit(sums[weld])

    a, b = radial(original), radial(current)
    axis = np.cross(a, b)
    turn = np.cross(axis, n)
    n[:] = unit(n + turn + np.cross(axis, turn) / (1 + (a * b).sum(1, keepdims=True)))
    moisture = clamp((.177 + .026 * np.sin(17 * x + 28 * z) - y) / .17)
    gain = 1 - moisture[:, None] * [.28, .23, .24] - .21 * notch[:, None]
    gain *= 1 - .045 * (1 - fresh[:, None])
    color[:, :3] = np.rint(color[:, :3] * gain)
    print(len(t), 'triangles, %.1f mm maximum cut, %.3f minimum signed area ratio' %
          (1000 * np.linalg.norm(v - p, axis=1).max(), ratio.min()))


def chart(v, uv, t, size):
    points = np.zeros((size, size, 3), dtype='f')
    occupied = np.zeros((size, size), dtype=bool)
    for face in t:
        a, b, c = uv[face] * size - .5
        lo = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
        hi = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        y, x = np.mgrid[lo[1]:hi[1]+1, lo[0]:hi[0]+1]
        u, w = b - a, c - a
        det = u[0] * w[1] - u[1] * w[0]
        if abs(det) < 1e-6:
            continue
        s = ((x - a[0]) * w[1] - (y - a[1]) * w[0]) / det
        r = ((y - a[1]) * u[0] - (x - a[0]) * u[1]) / det
        keep = (s >= 0) & (r >= 0) & (s + r <= 1)
        i = (y[keep], x[keep])
        points[i] = np.c_[1 - s[keep] - r[keep], s[keep], r[keep]] @ v[face]
        occupied[i] = True
    inside = occupied.copy()
    edge = np.zeros_like(occupied, dtype='f')
    for i in range(8):
        edge += (~inside) / 8
        inside &= np.roll(inside, 1, 0) & np.roll(inside, -1, 0) & np.roll(inside, 1, 1) & np.roll(inside, -1, 1)
    for _ in range(6):
        for axis, side in ((0, 1), (1, -1), (0, -1), (1, 1)):
            new = ~occupied & np.roll(occupied, side, axis)
            points[new] = np.roll(points, side, axis)[new]
            occupied |= new
    return occupied, points[occupied], edge[occupied]


def noise(p, freq, seed):
    q = p * freq
    grid = np.floor(q).astype('i')
    f = q - grid
    f = (f * f * (3 - 2 * f)).astype('f')
    index = grid @ np.array([1, 257, 32647])
    values = np.random.default_rng(seed).uniform(-1, 1, 65536).astype('f')
    def row(offset):
        a = values[(index + offset) & 65535]
        b = values[(index + offset + 1) & 65535]
        return a + (b - a) * f[:, 0]
    def layer(offset):
        a = row(offset)
        return a + (row(offset + 257) - a) * f[:, 1]
    a = layer(0)
    return a + (layer(32647) - a) * f[:, 2]


def seam_blend(points, rgb):
    p = (points + .55) * 67
    base = np.floor(p).astype('i4')
    weight = p - base
    index = base @ np.array([1, 80, 6400])
    cells = np.zeros((80**3, 4), 'f')
    samples = np.column_stack((rgb, np.ones(len(rgb), dtype='f')))

    def corners():
        for i in range(8):
            bits = (i >> np.arange(3)) & 1
            k = index + bits @ np.array([1, 80, 6400])
            w = np.where(bits, weight, 1 - weight).prod(1)
            yield k, w

    for key, strength in corners():
        for channel in range(4):
            cells[:, channel] += np.bincount(key, samples[:, channel] * strength, minlength=len(cells))
    out = np.zeros_like(samples)
    for key, strength in corners():
        out += cells[key] * strength[:, None]
    return out[:, :3] / out[:, 3:]


def material(doc, data, v, uv, t):
    view = doc['bufferViews'][doc['images'][1]['bufferView']]
    start = view['byteOffset']
    assert doc['images'][1]['name'] == 'EMIT'
    assert len(data) - start - view['byteLength'] < 4
    im = Image.open(io.BytesIO(data[start:start + view['byteLength']]))
    pixels = np.array(im.convert('RGB'))
    mask, points, edge = chart(v, uv, t, im.width)
    x, y, z = points.T
    broad = noise(points, 11, 11)
    veins = noise(points, 34, 12)
    shards = noise(points, 88, 13)
    grain = noise(points, 191, 14)
    rgb = pixels[mask].astype('f')
    rgb += clamp(1.6 * edge[:, None]) * (seam_blend(points, rgb) - rgb)
    light = rgb.mean(1)
    wet = .137 - y + .078 * broad + .044 * veins + .024 * shards + .013 * grain
    moss = clamp((wet + .024) / .055) * clamp(.79 + .36 * veins + .25 * grain)
    shade = .61 + .38 * light / 128 + .13 * broad + .20 * shards + .20 * grain
    green = shade[:, None] * [82, 95, 49]
    mineral = .42 * veins + .59 * shards + .43 * grain
    flakes = clamp((-mineral - .40) * 4)
    quartz = clamp((mineral - .49) * 4)
    fault = x + .315 - .41 * y + .065 * z + .006 * np.sin(34 * y + 9 * z)
    fault += .012 * veins + .004 * shards + .002 * grain
    depth = clamp((z - .10) / .14) * clamp((y - .065) / .17) * clamp((.50 - y) / .07)
    split = depth * np.exp(-(fault / .0047)**2)
    rgb = (rgb - 121) * 1.12 + 123
    rgb *= [1, 1.012, 1.036]
    rgb += (6 * veins + 8 * shards + (11 + 10 * edge) * grain + 41 * quartz - 50 * flakes)[:, None]
    rgb *= (1 - .55 * split[:, None])
    rgb += moss[:, None] * (green - rgb)
    pixels[mask] = np.rint(np.clip(rgb, 0, 255)).astype('u1')
    out = io.BytesIO()
    Image.fromarray(pixels).save(out, 'JPEG', quality=88, subsampling=2, optimize=True)
    payload = bytes(data[:start]) + out.getvalue()
    view['byteLength'] = len(out.getvalue())
    payload += bytes(-len(payload) % 4)
    doc['buffers'][0]['byteLength'] = len(payload)
    meta = json.dumps(doc, separators=(',', ':')).encode()
    meta += b' ' * (-len(meta) % 4)
    total = 28 + len(meta) + len(payload)
    return (struct.pack('<4sIII4s', b'glTF', 2, total, len(meta), b'JSON') + meta
            + struct.pack('<I4s', len(payload), b'BIN\0') + payload)


def main(src, dst):
    assert src.resolve() != dst.resolve()
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob('rock.hd*.glb'))
    assert len(files) == 7
    for path in files:
        raw, doc, data, v, n, uv, color, t = read(path)
        print(path.name, end=' ')
        original = v.copy()
        shape(v, n, color, t)
        if path.name == "rock.hd.glb":
            raw = material(doc, data, original, uv, t)
            print("albedo byte delta", len(raw) - path.stat().st_size)
        (dst / path.name).write_bytes(raw)


if __name__ == '__main__':
    main(*(Path(x) / 'japan' for x in sys.argv[1:]))
