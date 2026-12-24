"""Finish the street kit after corner_panel.py. Read a clean kit into a separate directory.

Slice 8 is shared by all nine shop meshes. Its pixel rectangles must agree
with shopglass() in src/client/matlib.zig. No extra material or draw group.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "islandkit"))
from harbour import accessor
from street_finish import BUILDINGS


def facade(p, n, rgb, uv, layer, tri):
    x, y, z = p.T
    # Warm opaque backs/reveals used the entire repeating display texture.
    # Park those in the quiet part of the glass instead of wrapping into trim.
    window = layer == 16
    glass = window & (rgb[:, 2] > rgb[:, 0])
    uv[window & ~glass] = (.35, .22)
    across = np.where(abs(n[:, 0]) > .6, z, x)
    uv[glass, 0] = np.clip(.48 + across[glass] * .079, .012, .988)
    uv[glass, 1] = (5 + 94 * np.clip(uv[glass, 1], 0, 1)) / 256
    # Map the reflection continuously through the three street-level bays.
    display = glass & (y < 2.55)
    uv[display, 0] = np.clip(.5 + across[display] * .165, .02, .98)
    rgb[display] = (83, 102, 118) - 43 * uv[display, 1:2]
    lo, hi = y[tri].min(1), y[tri].max(1)
    plates = tri[(lo > .20) & (lo < .27) & (hi > 1.26) & (hi < 1.52)
                 & np.isin(layer[tri], [2, 26]).all(1)]
    for face in plates:
        a = across[face]
        if np.ptp(a) < .35 or np.ptp(a) > 2.1:
            continue
        uv[face, 0] = (6 + 116 * (a - a.min()) / np.ptp(a)) / 256
        uv[face, 1] = (110 + 140 * (y[face].max() - y[face]) / np.ptp(y[face])) / 256
        rgb[face] = (151, 132, 113) * (.82 + .12 * y[face, None])
        layer[face] = 16
    # Only corner has a built-in condenser in this bay.
    fan = (layer == 12) & (z > 1.928) & (z < 1.934) & (x > -1.5) & (x < -1.08) & (abs(y - 3.745) < .20) & (n[:, 2] > .8)
    uv[fan] = np.column_stack((160 + 131 * (x[fan] + 1.29), 225 - 131 * (y[fan] - 3.745))) / 256
    layer[fan] = 16
    rgb[fan] = (118, 117, 110)
    bars = (layer == 12) & (z > 1.936) & (z < 1.942) & (x > -1.5) & (x < -1.08) & (abs(y - 3.745) < .20)
    rgb[bars] = (126, 123, 115)


def canopy(p, n, rgb, uv, layer, tri, ao, roof):
    # Reuse both roof boxes and the intersecting strip. An L section with
    # two spans, finished end caps and a turned hem uses the same 36 faces.
    faces = np.flatnonzero(roof[tri].all(1))
    ids = np.unique(tri[faces])
    if len(faces) != 36 or len(ids) != 72 or np.isin(tri[~roof[tri].all(1)], ids).any():
        return False
    near, far = p[ids, 2].max(), p[ids, 2].min()
    crown = p[ids, 1].max()
    groups = iter(zip(ids.reshape(-1, 4), faces.reshape(-1, 2)))

    def quad(points, normal, tone, coords):
        v, f = next(groups)
        p[v] = points
        a, b, c, d = points
        axis = np.cross(np.subtract(b, a), np.subtract(c, a))
        order = [[0, 1, 2], [0, 2, 3]]
        if np.dot(axis, normal) < 0:
            axis *= -1
            order = [[0, 2, 1], [0, 3, 2]]
        tri[f] = v[order]
        n[v] = axis / np.linalg.norm(axis)
        layer[v] = 16
        rgb[v] = np.array([202, 100, 49]) * tone
        uv[v] = (np.array(coords) * (116, 78) + (134, 110)) / 256
        ao[v] = 242 if tone >= .85 else 202

    def profile(x):
        sag = .046 if x == .084 else 0
        return [(x, h - sag, z) for h, z in ((crown, -.622), (1.918, .621), (1.784, near),
                                             (1.74, .623), (1.74, .598), (1.86, .598), (2.03, far))]

    spans = [-.935, .084, .935]
    normals = [(0, 1, 0), (0, 0, 1), (0, 0, 1), (0, -1, 0), (0, 0, -1), (0, -1, 0), (0, 0, -1)]
    for start, end in zip(spans, spans[1:]):
        left, right = profile(start), profile(end)
        a, b = (start + .935) / 1.87, (end + .935) / 1.87
        for i, (normal, tone) in enumerate(zip(normals, (1, .97, .81, .66, .71, .68, .87))):
            j = (i + 1) % len(left)
            t0, t1 = {1: (.75, .96), 2: (.94, 1)}.get(i, (0, 1))
            quad([left[i], right[i], right[j], left[j]], normal, tone, [(a, t0), (b, t0), (b, t1), (a, t1)])
    for x in (spans[0], spans[-1]):
        section = profile(x)
        for edges in ((0, 1, 5, 6), (1, 3, 4, 5)):
            quad([section[i] for i in edges], (x, 0, 0), .86, [(0, 0), (1, 0), (1, 1), (0, 1)])
    return True


def cart(p, n, rgb, uv, layer, tri, ao):
    x, y, z = p.T
    roof = ((layer == 30) & (y > 1.73)) | ((layer == 8) & (y > 1.70) & (z > .58))
    if not canopy(p, n, rgb, uv, layer, tri, ao, roof):
        # Simplified silhouettes have fewer spans. Match near canvas values.
        layer[roof] = 16
        uv[roof, 0] = (134 + 116 * np.clip((x[roof] + .935) / 1.87, 0, 1)) / 256
        t = np.where(abs(n[:, 1]) > .7, (z + .63) / 1.26, (1.92 - y) / .18)
        uv[roof, 1] = (110 + 78 * np.clip(t[roof], 0, 1)) / 256
        rgb[roof] = (202, 100, 49) * (.86 + .13 * n[roof, 1:2])
    # Each split noren used two unrelated layers on its facing triangles.
    cloth = (abs(x) < .699) & (z > .54) & (z < .57) & (y > 1.415) & (y < 1.745) & ~roof
    layer[cloth] = 46
    uv[cloth] = np.column_stack((x[cloth] * 1.45, .56 - (y[cloth] - 1.42) * 1.46))
    rgb[cloth] = (216, 203, 178) * (1 - .86 * (y[cloth, None] - 1.42))
    ao[cloth] = np.where(y[cloth] > 1.6, 180, 242)
    y[cloth & (y < 1.5)] += .012 * np.sin(x[cloth & (y < 1.5)] * 14)
    # Keep sharp board ends. Vertical battens, the corner posts and the
    # feet need longitudinal grain on both exposed sides.
    wood = layer == 8
    upright = wood & (((abs(x) > .645) & (abs(x) < .78) & ((y > 1.01) | (y < .33))) |
                      ((abs(x) < .647) & (z > .129) & (z < .15) & (y < .93)))
    # The side wall and wheel face are long-grain boards too. Restrict
    # the rings to actual sawn ends of uprights and thin counter edges.
    side = wood & ~upright & (abs(n[:, 0]) > .70)
    end = (upright & (abs(n[:, 1]) > .95)) | (side & (y > .905) & (y < .986) & (abs(x) > .785))
    tins = wood & (abs(x) < .54) & (y > .975) & (y < 1.30) & (z < -.13)
    layer[wood] = 22
    layer[end] = 24
    uv[wood, 0] = np.where(upright, y, np.where(side, z, x))[wood] * .85
    uv[wood, 1] = np.where(upright, np.where(abs(n[:, 2]) > .7, x, z),
                           np.where(abs(n[:, 1]) > .7, z, y))[wood] * 1.44
    uv[end] = np.column_stack((z[end], np.where(upright, x, y)[end])) * .85 + (.15, .18)
    tint = .88 - .24 * np.clip((.18 - y) / .18, 0, 1) - .15 * np.clip((y - .70) / .21, 0, 1) * (y < .91)
    rgb[wood] *= tint[wood, None]
    layer[tins] = 6
    rgb[tins] = (147, 135, 113) * (.82 + .15 * n[tins, 1:2])
    boards = wood & (abs(z - .157) < .002) & (abs(n[:, 2]) > .9) & (y > .54) & (y < .78)
    layer[boards] = 16
    uv[boards, 0] = (198 + 52 * np.clip((x[boards] + .01) / .62, 0, 1)) / 256
    uv[boards, 1] = (201 + 48 * np.clip((.77 - y[boards]) / .22, 0, 1)) / 256
    rgb[boards] = (182, 136, 84)


def finish(path, dest):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + size])
    part, = doc['meshes'][0]['primitives']

    def stream(index):
        return accessor(doc, data, 28 + size, index)

    p, n, c, uv = [stream(part['attributes'][k]) for k in ('POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0')]
    tri = stream(part['indices']).reshape(-1, 3)
    maximum = np.iinfo(c.dtype).max
    layer = np.rint(c[:, 3].astype(float) * 64 / maximum).astype(int)
    rgb = c[:, :3].astype(float) * 255 / maximum
    if path.name.startswith('ramen.'):
        sidecar = bytearray(path.with_suffix('.ao').read_bytes())
        assert sidecar[0] == 2 and len(sidecar) == len(p) + 1
        cart(p, n, rgb, uv, layer, tri, np.frombuffer(sidecar, dtype='u1', offset=1))
        (dest / path.with_suffix('.ao').name).write_bytes(sidecar)
    else:
        facade(p, n, rgb, uv, layer, tri)
    c[:, 3] = np.rint(layer * (maximum / 64))
    c[:, :3] = np.rint(np.clip(rgb, 0, 255) * (maximum / 255))
    (dest / path.name).write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    assert args.kit.resolve() != args.dest.resolve()
    args.dest.mkdir(parents=True, exist_ok=True)
    for source in sorted(args.kit.glob('*.glb')):
        if source.name.split('.')[0] in BUILDINGS | {'ramen'}:
            finish(source, args.dest)
