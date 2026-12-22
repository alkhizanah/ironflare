"""Rebuild the ridge tent and the wall tent cloth with sagging bays, pegged hems and painted folds.

tent(source, output) reads a pristine tent GLB, never its own output. The fly keeps its outline
and stays inside the original triangle count.
"""
import json
import struct
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from harbour import accessor, components
from forest_surfaces import drape, seam, soil

HERE = Path(__file__).resolve().parent


def sheet(shape, folds, seed, slack, seams, reach=.13, base=196):
    level = drape(shape, folds, seed, slack)

    for at in seams:
        seam(level, int(round(at * (shape[1] - 1))))

    y = np.linspace(0, 1, shape[0])[:, None]
    level = level * (.92 + .16 * (1 - y))
    level *= 1 - .50 * soil(level, seed + 5, reach)

    return np.clip(level * base, 30, 255)


def flap(level):
    top, left, high, wide = 20, 49, 18, 30
    y, x = np.mgrid[:high, :wide]
    pane = np.where((x + y) % 2, 88.0, 72.0)
    curtain = y < 3 + x * .34
    pane = np.where(curtain, 172 + 26 * np.sin(x * .9 + y * .4), pane)
    border = np.minimum(np.minimum(x, wide - 1 - x), np.minimum(y, high - 1 - y))
    pane[border == 0] = 118
    pane[border == 1] = 214
    pane[:3] = np.array([224, 200, 112])[:, None]
    pane[:6, [4, wide - 5]] = 80
    level[top:top + high, left:left + wide] = pane
    level[top + high:top + high + 2, left:left + wide] *= .66


def tent_sheet(name):
    if name == 'tent':
        fly = sheet((64, 60), ((.33, 1, .10, .10, .030), (.33, 1, .33, .15, .026), (.33, 1, .60, .12, .032), (.98, 1, .66, .20, .034),
                               (.98, 1, .85, .10, .026), (.02, 1, .20, .45, .020)), 501,
                    ((-.33, .33, .55, .12, .026), (.33, .99, .50, .14, .030), (.33, .99, .74, .12, .030)), (.33,))
        end = sheet((64, 60), ((.97, 1, .30, .30, .034), (.97, 1, .55, .60, .032), (.97, .98, .45, .86, .024), (.05, .02, .45, .60, .026),
                               (.05, .02, .30, .75, .022)), 521, (), (.62,))

        return np.uint8(np.hstack((fly, end)))

    wall = sheet((56, 128), ((.01, .03, .20, .70, .030), (.01, .03, .12, .85, .026), (.25, .03, .19, .80, .026), (.25, .03, .33, .75, .028),
                             (.75, .03, .68, .78, .028), (.75, .03, .82, .75, .026), (.99, .03, .82, .70, .030), (.99, .03, .90, .85, .026),
                             (.5, .03, .47, .40, .018), (.5, .03, .54, .42, .018)), 541, (), (.25, .75), .15, 194)
    wall[-7] *= .72
    flap(wall)
    roof = sheet((40, 128), ((.01, 1, .16, .10, .030), (.33, 1, .22, .10, .030), (.33, 1, .40, .08, .028), (.67, 1, .60, .08, .028),
                             (.67, 1, .78, .10, .030), (.99, 1, .84, .10, .030)), 561,
                 ((.0, .33, .55, .14, .012), (.33, .67, .50, .16, .012), (.67, 1.0, .55, .14, .012)), (.167, .333, .5, .667, .833), .10, 198)

    return np.uint8(np.vstack((wall, roof)))


def tent_uv(name, p, n):
    x, y, z = p.T

    if name == 'tent':
        if abs(n[2]) > .8:
            return np.column_stack((61.0 + np.clip(np.abs(x) / 1.40, 0, 1) * 58, .5 + np.clip((2.14 - y) / 2.08, 0, 1) * 63)) / (120, 64)

        return np.column_stack((.5 + np.clip(np.abs(z) / 1.88, 0, 1) * 58, .5 + np.clip((2.17 - y) / 2.12, 0, 1) * 63)) / (120, 64)

    if abs(n[1]) < .3 and y.max() < 2.95 and not (np.ptp(z) < .01 and z.mean() > 2.3):
        along = x if abs(n[2]) > .5 else z

        return np.column_stack((64 + np.clip(along / 2.12, -1, 1) * 63, .5 + np.clip((2.83 - y) / 2.77, 0, 1) * 55)) / (128, 96)

    if z.min() > 1.8 and y.max() < 1.7:
        return np.column_stack((64 + x / 2.36 * 63, 58 + np.clip((1.66 - y) / .27, 0, 1) * 37)) / (128, 96)

    return np.column_stack((64 + np.clip(x / 2.34, -1, 1) * 63, 57.5 + np.clip((2.94 - y) / 1.38, 0, 1) * 37.5)) / (128, 96)


def grid(rows, colors):
    points, shades, faces = [], [], []

    for j in range(len(rows) - 1):
        a, b = rows[j], rows[j + 1]
        start = len(points)
        points += [*a, *b]
        shades += [*colors[j][0], *colors[j][1]]
        count = len(a)

        for i in range(count - 1):
            q = (start + i, start + i + 1, start + count + i, start + count + i + 1)
            faces += [(q[0], q[2], q[1]), (q[1], q[2], q[3])]

    return np.array(points, float), np.array(shades, float), np.array(faces)


def fly(name):
    if name == 'tent':
        length, foot, ridge, hem, tilt = 1.86, 1.43, 2.17, .08, (.46, 1.0)
        stations = np.array([-1.86, -1.66, -1.14, -.62, -.21, .21, .62, 1.14, 1.66, 1.86])
        pegs = np.array([-1.66, -.62, .62, 1.66])
        body, trim = np.array([102, 138, 119]), None
    else:
        length, foot, ridge, hem, tilt = 2.32, 2.04, 2.93, 1.57, (.52, .90, 1.0)
        stations = np.linspace(-length, length, 7)
        pegs = stations[::2]
        body, trim = np.array([176, 126, 96]), np.array([62, 78, 74])

    bay = np.array([np.sin(np.pi * np.interp(s, pegs, np.arange(len(pegs))) % np.pi) for s in stations])
    bay = np.abs(bay)
    sides = []

    for side in (-1, 1):
        rows = [np.column_stack((np.zeros(len(stations)), ridge - (.055 if name == 'tent' else .07) * np.cos(stations / length * np.pi / 2) ** 1.2, stations))]

        for t in tilt:
            sag = (.012 + .090 * bay) * np.sin(np.pi * min(t, .97))
            lift = (.10 if name == 'tent' else .07) * bay * t ** 5
            out = foot * t - sag * .8
            y = ridge + (hem - ridge) * t - sag * .6 + lift
            y = np.maximum(y, hem)
            rows.append(np.column_stack((side * out, y, stations)))

        colors = []

        for j in range(len(rows) - 1):
            tone = trim if trim is not None and j == len(rows) - 2 else body
            pair = []

            for k in (j, j + 1):
                t = 0 if k == 0 else tilt[k - 1]
                gain = (1.16 - .22 * t) * (1 - .13 * bay * (t > 0) * (t < 1)) * (1.0 if t < 1 else .84)
                pair.append(tone * gain[:, None])

            colors.append(pair)

        p, c, f = grid(rows, colors)
        f = f if side < 0 else f[:, ::-1]
        sides.append((p, c, f))

        for end in (-1, 1):
            z0, z1 = end * length, end * (length - (.18 if name == 'tent' else .24))
            top, low = np.array([0, ridge - .025]), np.array([side * (foot - .02), hem + .005])
            strip = np.array([[top[0], top[1], z0], [top[0], top[1], z1], [low[0], low[1], z0], [low[0], low[1], z1]])
            flip = (side < 0) == (end > 0)
            faces = np.array([(0, 1, 2), (1, 3, 2)] if flip else [(0, 2, 1), (1, 2, 3)])
            sides.append((strip, np.repeat(body[None] * .62, 4, 0), faces))

    offset, points, shades, faces = 0, [], [], []

    for p, c, f in sides:
        points.append(p)
        shades.append(c)
        faces.append(f + offset)
        offset += len(p)

    points, shades, faces = np.concatenate(points), np.concatenate(shades), np.concatenate(faces)

    if name == 'walltent':
        points = points[:, [2, 1, 0]]
        faces = faces[:, ::-1]

    cross = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    count = 0

    for p, _, f in sides:
        size = len(f)

        if len(p) > 4 and cross[count:count + size, 1].sum() < 0:
            faces[count:count + size] = faces[count:count + size, ::-1]
        elif len(p) == 4 and cross[count:count + size, 1].sum() > 0:
            faces[count:count + size] = faces[count:count + size, ::-1]

        count += size

    cross = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    key = np.unique(np.column_stack((np.round(points, 3), (np.arange(len(points)) * 0))), axis=0, return_inverse=True)[1].ravel()
    split = np.zeros(len(points), int)
    at = 0

    for k, (p, _, _) in enumerate(sides):
        split[at:at + len(p)] = k
        at += len(p)

    key = np.unique(np.column_stack((key, split)), axis=0, return_inverse=True)[1].ravel()
    total = np.zeros((key.max() + 1, 3))

    for corner in range(3):
        np.add.at(total, key[faces[:, corner]], cross)

    normals = total[key]
    normals = np.where(normals[:, 1:2] < 0, -normals, normals)

    return points, normals / np.linalg.norm(normals, axis=1, keepdims=True), shades, faces


def read(source):
    data = bytearray(source.read_bytes())
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + size])
    part, = doc['meshes'][0]['primitives']
    fields = {k: np.array(accessor(doc, data, 28 + size, v)) for k, v in part['attributes'].items()}

    return doc, fields, np.array(accessor(doc, data, 28 + size, part['indices'])).ravel().astype(int)


def shares(points, indices):
    _, weld = np.unique(np.round(points, 3), axis=0, return_inverse=True)
    weld = weld.ravel()
    label = np.empty(weld.max() + 1, int)

    for i, group in enumerate(components(weld[indices], weld.max() + 1)):
        label[group] = i

    return label[weld]


def pack(doc, fields, indices, image, scale, output):
    blob = bytearray()
    views, accessors = [], []

    def add(raw, **extra):
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(raw), **extra})
        blob.extend(raw)
        blob.extend(bytes(-len(blob) % 4))

        return len(views) - 1

    count = len(fields['POSITION'])
    part, = doc['meshes'][0]['primitives']
    order = sorted([*part['attributes'].items(), ('INDEX', part['indices'])], key=lambda item: item[1])

    for name, _ in order:
        if name == 'INDEX':
            view = add(indices.astype('<u2').tobytes(), target=34963)
            accessors.append({'bufferView': view, 'componentType': 5123, 'count': len(indices), 'type': 'SCALAR'})
            continue

        value = fields[name]
        kind = {'POSITION': (5122, 'VEC3', 8), 'NORMAL': (5120, 'VEC3', 4), 'COLOR_0': (5121, 'VEC4', 0), 'TEXCOORD_0': (5123, 'VEC2', 0)}[name]
        padded = np.zeros((count, 4), value.dtype) if kind[1] == 'VEC3' else value

        if kind[1] == 'VEC3':
            padded[:, :3] = value

        view = add(padded.tobytes(), target=34962, **({'byteStride': kind[2]} if kind[2] else {}))
        entry = {'bufferView': view, 'componentType': kind[0], 'count': count, 'type': kind[1]}

        if name == 'POSITION':
            entry |= {'min': value.min(0).tolist(), 'max': value.max(0).tolist()}
        else:
            entry['normalized'] = True

        accessors.append(entry)

    doc['images'][0]['bufferView'] = add(image)
    doc['bufferViews'], doc['accessors'] = views, accessors
    doc['buffers'][0]['byteLength'] = len(blob)
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    output.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(header) + len(blob))
                       + struct.pack('<I4s', len(header), b'JSON') + header
                       + struct.pack('<I4s', len(blob), b'BIN\0') + blob)


def occlusion(source, output, old, new):
    saved = source.with_suffix('.ao').read_bytes()
    values = np.frombuffer(saved, np.uint8)[1:]
    assert len(values) == len(old[0])
    found = []

    for p, n in zip(*new):
        gap = np.linalg.norm(old[0] - p, axis=1) + .6 * (1 - old[1] @ n)
        found.append(values[int(np.argmin(gap))])

    output.with_suffix('.ao').write_bytes(saved[:1] + bytes(found))


def tent(source, output):
    name = source.name.split('.')[0]
    doc, fields, indices = read(source)
    scale = np.array(doc['nodes'][0]['scale'])
    points = fields['POSITION'] * scale
    normals = fields['NORMAL'] / np.maximum(np.linalg.norm(fields['NORMAL'].astype(float), axis=1, keepdims=True), 1)
    color = fields['COLOR_0'].astype(float)
    low = '.lod' in source.name
    before = points, normals
    triangles = len(indices) // 3
    bounds = points.min(0), points.max(0)
    cloth = color[:, 3] == 255

    if not low:
        label = shares(points, indices)
        sizes = np.array([len(np.unique(indices[label[indices] == k])) for k in range(label.max() + 1)])
        gone = label == int(np.argmax(sizes))

        for k in range(label.max() + 1):
            inside = points[label == k]
            thin = len(inside) == 4 and np.ptp(inside, axis=0).min() < .03 and np.ptp(inside[:, 1]) > 1

            if thin and (color[label == k, 3] == 56).all():
                gone |= label == k

        keep = ~gone
        faces = indices.reshape(-1, 3)
        faces = faces[keep[faces[:, 0]]]
        renumber = np.cumsum(keep) - 1
        p, n, c, f = fly(name)
        base = int(keep.sum())
        points = np.concatenate((points[keep], p))
        normals = np.concatenate((normals[keep], n))
        color = np.concatenate((color[keep], np.column_stack((c, np.full(len(c), 255)))))
        indices = np.concatenate((renumber[faces], f + base)).ravel()
        cloth = np.concatenate((cloth[keep], np.zeros(len(p), bool)))
        points = np.clip(points, *bounds)

        if name == 'tent':
            panel = np.append(cloth, np.zeros(len(points) - len(cloth), bool)) & (np.abs(np.abs(points[:, 2]) - 1.68) < .025) & (points[:, 1] > .02)
            points[panel, 0] *= .995
            points[panel, 1] -= .02 * (points[panel, 1] > 1.6)

        assert len(indices) // 3 <= triangles, (name, len(indices) // 3, triangles)

    gray = color[:, :3] @ np.array([.27, .6, .13])
    foot = points[:, 1] - bounds[0][1]
    dirty = np.exp(-foot / .16)[:, None] * np.array([.42, .46, .54])
    fresh = (color[:, :3] * .80 + gray[:, None] * .20) * 1.30
    color[cloth, :3] = (fresh * (1 - dirty))[cloth]
    hem = ~cloth & (color[:, 3] == 255)
    color[hem, :3] = (color[:, :3] * (1 - dirty))[hem]
    fields = {'POSITION': np.rint(points / scale).clip(-32767, 32767).astype('<i2'), 'NORMAL': np.rint(normals * 127).astype('i1'),
              'COLOR_0': np.minimum(np.rint(color.clip(0, 255) / 4) * 4, 255).astype('u1')}
    fields['COLOR_0'][:, 3] = np.rint(color[:, 3])

    if low and 'TEXCOORD_0' not in doc['meshes'][0]['primitives'][0]['attributes']:
        image = Image.fromarray(np.full((4, 4), 200, np.uint8))
    else:
        uv = np.zeros((len(points), 2))

        for g in components(indices, len(points)):
            if fields['COLOR_0'][g[0], 3] == 255:
                uv[g] = np.clip(tent_uv(name, points[g], normals[g].mean(0)), 0, 1)

        kept = read(source)[1]['TEXCOORD_0']
        other = np.rint(uv * 65535).astype('<u2')
        fixed = fields['COLOR_0'][:, 3] != 255

        if not low:
            kept = np.concatenate((kept[keep], np.zeros((len(points) - int(keep.sum()), 2), '<u2')))

        other[fixed] = kept[fixed]
        fields['TEXCOORD_0'] = other
        image = Image.fromarray(tent_sheet(name))
        image = image.resize((64, 32), Image.Resampling.BOX) if low else image

    packed = BytesIO()
    image.save(packed, 'PNG', optimize=True)
    pack(doc, fields, indices, packed.getvalue(), scale, output)
    occlusion(source, output, before, (points, normals))
