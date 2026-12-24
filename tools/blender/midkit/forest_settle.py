"""Even out texture density and settle grime on the Forest Camp props after the 2048x1024 atlas.

Usage: python forest_settle.py source_directory output_directory
Reads the committed GLB files, never its own output. Only TEXCOORD_0 and COLOR_0 values change:
triangles, vertices, positions, occlusion files and file sizes stay as they are.
The moss and damp feet on the timber follow the first pass made for the fallen logs and stumps.
"""
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'islandkit')]

from forest_surfaces import CELLS
from harbour import accessor, components

SKIP = {'tent', 'walltent', 'tuft', 'fern', 'flower', 'lily', 'toadstool', 'cooler'}
ATLAS = np.array([1024.0, 512.0])
TIMBER = {'logcabin': .12, 'leanto': .12, 'woodshed': .1}
LOGS = ('fallen', 'stump', 'roots', 'cordwood', 'firewood')
SAWN = .64
RIM = .81
LAMP = (30.5, 4.5, 26, 38)
SUNNY = 108
STONES = {'boulder': .35, 'rock': .4, 'spire': .3, 'stone': .2, 'well': .3, 'firepit': .2}
WOODEN = ('log0', 'log1', 'beam', 'wall', 'deck', 'silver')
COURSE = (88.5, 123.0)
SPLITS = (-1.16, .95)
CLEAR = {'beam': (22, 19, 6, 19.5), 'silver': (22, 21, 15, 12)}
SHADE = (138, 426, 28, 28)
SHADE_TONE = np.array([.84, .86, .98])
LUMA = np.array([.27, .6, .13])


class Prop:
    def __init__(self, path):
        self.name = path.name.split('.')[0]
        self.low = '.lod' in path.name
        self.data = bytearray(path.read_bytes())
        size = struct.unpack_from('<I', self.data, 12)[0]
        doc = json.loads(self.data[20:20 + size])
        part, = doc['meshes'][0]['primitives']
        slots = part['attributes']
        node = next(n for n in doc['nodes'] if 'mesh' in n)
        self.uv, self.color = (accessor(doc, self.data, 28 + size, slots[k]) for k in ('TEXCOORD_0', 'COLOR_0'))
        self.place = accessor(doc, self.data, 28 + size, slots['POSITION'])
        self.points = np.array(self.place, float) * node.get('scale', [1, 1, 1])
        self.scale = node.get('scale', [1, 1, 1])
        self.doc, self.size, self.slot = doc, size, slots['POSITION']
        normals = np.array(accessor(doc, self.data, 28 + size, slots['NORMAL']), float)
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-6)
        self.index = np.array(accessor(doc, self.data, 28 + size, part['indices'])).ravel().astype(int)
        self.top = 1.0 if self.uv.dtype.kind == 'f' else float(np.iinfo(self.uv.dtype).max)
        self.texel = np.array(self.uv, float) / self.top * ATLAS
        self.paint = np.array(self.color[:, :3], float)
        self.islands = components(self.index, len(self.points))
        self.kind = np.full(len(self.points), '', object)

        for g in self.islands:
            self.kind[g] = cell(self.texel[g].mean(0))

    def sink(self, mine, step):
        moved = (self.points[mine] + step) / self.scale
        self.place[mine] = moved if self.place.dtype.kind == 'f' else np.rint(moved)
        self.points[mine] += step
        spot = self.doc['accessors'][self.slot]
        spot['min'], spot['max'] = self.place.min(0).tolist(), self.place.max(0).tolist()
        text = json.dumps(self.doc, separators=(',', ':')).encode()
        assert len(text) <= self.size
        self.data[20:20 + self.size] = text.ljust(self.size)

    def save(self, path):
        self.uv[:] = np.rint(self.texel / ATLAS * self.top) if self.top > 1 else self.texel / ATLAS
        self.color[:, :3] = np.clip(np.rint(self.paint), 0, 255)
        path.write_bytes(self.data)


def cell(at):
    return next((k for k, (x, y, w, h) in CELLS.items() if x <= at[0] < x + w and y <= at[1] < y + h), '')


def plinths(prop):
    x, y, w, _ = CELLS['fieldstone']

    for g in prop.islands:
        p, n = prop.points[g], prop.normals[g].mean(0)

        if prop.kind[g[0]] != 'fieldstone' or prop.name == 'bridge' or np.ptp(p[:, 1]) > .6 or p[:, 1].min() < -.2:
            continue

        along = 0 if np.ptp(p[:, 0]) >= np.ptp(p[:, 2]) else 2
        span = np.ptp(p[:, along])

        if span < .30 or n[1] > .95 or n[1] < -.95:
            continue

        lift = p[:, 1].min() // .285 * .285 if p[:, 1].max() > .57 else 0
        width = min(span * 24, w - 10)
        start = zlib.crc32(np.round(p.mean(0), 1).tobytes()) / 2 ** 32 * (w - 10 - width)
        prop.texel[g, 0] = x + 5 + start + (p[:, along] - p[:, along].min()) / span * width
        prop.texel[g, 1] = y + np.clip(COURSE[1] - (p[:, 1] - lift) * 60, *COURSE)


def slabs(prop):
    x, y, w, h = CELLS['rock']

    for g in prop.islands:
        p, u = prop.points[g], prop.texel[g]
        kind = prop.kind[g[0]]

        if kind == 'deck' and np.ptp(u[:, 1]) < 3:
            top = CELLS['deck'][1]
            row = (u[:, 1].mean() - top) // 8
            prop.texel[g, 1] = top + row * 8 + 4 + (u[:, 1] - u[:, 1].mean())

        if kind in CLEAR and np.ptp(u[:, 1]) < 1:
            top = CELLS[kind][1]
            row = int(np.clip((u[:, 1].mean() - top) // 16, 0, 3))
            prop.texel[g, 1] = top + row * 16 + CLEAR[kind][row] / 2

        if kind == 'block' and abs(prop.normals[g].mean(0)[1]) > .9 and max(np.ptp(p[:, 0]), np.ptp(p[:, 2])) > 3.5:
            flat = p[:, [0, 2]] - p[:, [0, 2]].min(0)
            scale = min((w - 10) / np.ptp(flat[:, 0]), (h - 10) / np.ptp(flat[:, 1]))
            prop.texel[g] = [x + 5, y + 5] + flat * scale


def shades(prop):
    x, y, w, h = SHADE

    for g in prop.islands:
        p = prop.points[g]
        size = np.ptp(p, axis=0)

        if prop.kind[g[0]] != 'silver' or size.max() > .2 or p[:, 1].min() < 2:
            continue

        side = p[:, 0] - p[:, 0].min() + p[:, 2] - p[:, 2].min()
        prop.texel[g, 0] = x + side / max(np.ptp(side), 1e-6) * w
        prop.texel[g, 1] = y + (p[:, 1].max() - p[:, 1]) / size[1] * h
        prop.paint[g] = np.minimum(prop.paint[g] * SHADE_TONE, 255)


def loosen(prop):
    x, y, w, h = CELLS['bark']
    hosts = [g for g in prop.islands if prop.kind[g[0]] == 'bark' and not (prop.name == 'fallen' and trunk(prop, g))]

    if not hosts:
        return

    inside = np.zeros(len(prop.points), bool)
    inside[np.concatenate(hosts)] = True
    weight, rate = 0, np.zeros(2)

    for t in prop.index.reshape(-1, 3):
        if not inside[t[0]]:
            continue

        edge = prop.points[t[1:]] - prop.points[t[0]]
        area = np.linalg.norm(np.cross(*edge))

        if area > 1e-7:
            rate += np.linalg.norm(np.linalg.pinv(edge) @ (prop.texel[t[1:]] - prop.texel[t[0]]), axis=0) * area
            weight += area

    rate = rate / max(weight, 1e-9)
    gain = np.minimum(1, np.maximum(150, rate[::-1] * .9) / np.maximum(rate, 1e-6))
    middle = np.array([x + w / 2, y + h / 2])
    prop.texel[inside] = middle + (prop.texel[inside] - middle) * gain
    print(prop.name, 'low' if prop.low else 'full', 'bark px/m', rate.round() * 2, 'kept', gain.round(2))


def trunk(prop, g):
    p = prop.points[g]
    r = np.hypot(p[:, 1] - .56, p[:, 2] - .03)

    return p[:, 0].min() > -2.02 and np.ptp(p[:, 0]) > .15 and r.min() > .35 and r.max() < .62


def fallen(prop):
    x, y, w, h = CELLS['bark']
    left, right = SPLITS

    for g in prop.islands:
        p = prop.points[g]

        if prop.kind[g[0]] in ('deck', 'beam') and trunk(prop, g):
            prop.kind[g] = 'bark'
            prop.paint[g] = prop.paint[g].mean(0) * 1.05

        if prop.kind[g[0]] != 'bark':
            continue

        spread = np.ptp(p[:, 0])

        if len(g) > 7 and spread < .08 and np.ptp(p[:, 1]) > .5:
            cx, cy, cw, ch = CELLS['end']
            middle = (p[:, 1:].min(0) + p[:, 1:].max(0)) / 2
            reach = np.hypot(*(p[:, 1:] - middle).T).max()
            twin = np.concatenate([k for k in prop.islands if prop.kind[k[0]] == 'end' and abs(prop.points[k, 0].mean() - p[:, 0].mean()) < .1 and np.ptp(prop.points[k, 1]) > .4] or [g])

            for k in (g, twin):
                arm = (prop.points[k][:, 1:] - middle) / reach * .84
                prop.texel[k] = np.column_stack((cx + cw / 2 + arm[:, 1] * (cw / 2 - 5), cy + ch / 2 - arm[:, 0] * (ch / 2 - 5)))

            prop.paint[g] = prop.paint[twin].mean(0)
            prop.kind[g] = 'end'
            continue

        if not trunk(prop, g):
            continue

        side = 0 if p[:, 0].mean() < left else 1 if p[:, 0].mean() < right else 2
        run = [p[:, 0] + 1.97, .81 - (p[:, 0] - left), -1.30 + (p[:, 0] - right)][side]
        turn = np.degrees(np.arctan2(p[:, 1] - .56, p[:, 2] - .03)) - SUNNY
        round_ = np.abs((turn + 180) % 360 - 180) / 180
        prop.texel[g, 0] = x + 5 + np.clip((run + 1.30) / 2.13, 0, 1) * (w - 10)
        prop.texel[g, 1] = y + 5 + round_ * (h - 10)


def stump(prop):
    x, y, _, h = CELLS['bark']
    levels = np.array([.07, .19, .47, .85])

    for g in prop.islands:
        p, n = prop.points[g], prop.normals[g].mean(0)
        r = np.hypot(p[:, 0], p[:, 2])

        if p[:, 1].min() > .84 and prop.kind[g[0]] == 'bark':
            cx, cy, cw, ch = CELLS['end']
            prop.texel[g] = [cx + cw / 2, cy + ch / 2] + p[:, [0, 2]] / .49 * RIM * cw / 2
            prop.kind[g] = 'end'
            prop.paint[g] = 255
            continue

        if prop.kind[g[0]] == 'end' or r.min() < .44 or np.abs(p[:, 1, None] - levels).min(1).max() > .02:
            continue

        middle = np.arctan2(p[:, 0].mean(), p[:, 2].mean())
        turn = np.arctan2(p[:, 0], p[:, 2]) - middle
        turn = np.arctan2(np.sin(turn), np.cos(turn))
        middle += (turn.max() + turn.min()) / 2
        turn -= (turn.max() + turn.min()) / 2
        slot = int(np.round((np.degrees(middle) + 17) / 36)) % 10
        start = 26 if slot in (2, 7) else 82 + slot * 7 % 41
        prop.texel[g, 0] = x + 8 + (slot * 37 % 90) + (.85 - p[:, 1]) * 165
        prop.texel[g, 1] = y + np.clip(start + turn * r * 135, 5, h - 5)

        if prop.kind[g[0]] != 'bark':
            prop.kind[g] = 'bark'
            prop.paint[g] = 105


def rims(prop):
    x, y, w, h = CELLS['end']
    middle = np.array([x + w / 2, y + h / 2])

    for g in prop.islands:
        if prop.kind[g[0]] == 'end' and np.ptp(prop.points[g], axis=0).max() > .55:
            prop.texel[g] = middle + (prop.texel[g] - middle) * RIM / .92


def sawn(prop):
    x, y, w, h = CELLS['end']
    middle = np.array([x + w / 2, y + h / 2])

    for g in prop.islands:
        if prop.kind[g[0]] != 'end':
            continue

        arm = prop.texel[g] - middle
        reach = np.hypot(*arm.T) / (w / 2)

        if len(g) == 4 and np.hypot(*arm.mean(0)) < w * .05 and reach.max() > SAWN:
            prop.texel[g] = middle + arm * SAWN / reach.max()


def lid(prop):
    x, y, w, h = CELLS['deck']

    for g in prop.islands:
        p = prop.points[g]

        if prop.kind[g[0]] != 'end' or p[:, 1].min() < 1:
            continue

        prop.texel[g] = [x + w / 2, y + 40] + p[:, [0, 2]] * [150, 100]
        prop.kind[g] = 'deck'
        prop.paint[g] *= .86


def staves(prop):
    p = prop.points
    side = (prop.kind == 'beam') & (np.abs(prop.normals[:, 1]) < .5)

    for g in prop.islands:
        if side[g].all() and np.ptp(p[g, 1]) > .06:
            turn = np.arctan2(p[g, 0].mean(), p[g, 2].mean())
            prop.paint[g] *= .76 + .40 * (zlib.crc32(np.int64(np.round(turn * 2.55)).tobytes()) / 2 ** 32)

    prop.paint[side] *= (.62 + .38 * np.clip(p[side, 1] / .42, 0, 1))[:, None] * [1.12, 1, .86]
    hoop = prop.kind == 'steel'
    prop.paint[hoop] *= [.92, .80, .70]


def lamps(prop):
    x, y = CELLS['white'][:2]
    left, top, w, h = LAMP

    for g in prop.islands:
        p, n = prop.points[g], prop.normals[g].mean(0)
        size = np.ptp(p, axis=0)

        if prop.kind[g[0]] != 'linen' or abs(n[1]) > .3 or size[1] < .24:
            continue

        along = 0 if abs(n[2]) > abs(n[0]) else 2
        wide = size[along] > .1
        side = (p[:, along] - p[:, along].min()) / max(size[along], 1e-6)
        prop.texel[g, 0] = x + left + (side * w if wide else side)
        prop.texel[g, 1] = y + top + (p[:, 1].max() - p[:, 1]) / size[1] * h
        prop.paint[g] = 232


def canvas(prop):
    skin = np.isin(prop.kind, ('olive', 'rust'))
    high = np.clip(prop.points[skin, 1] / 1.6, 0, 1)
    tone = np.interp(high, [0, .10, .30, .65, 1], [.60, .74, .92, 1.0, 1.14])
    soil = np.clip(1 - high / .28, 0, 1)[:, None]
    prop.paint[skin] *= tone[:, None] * (1 - soil * np.array([0, .05, .14]))


def ropes(prop):
    x, y, _, _ = CELLS['linen']

    for g in prop.islands:
        p = prop.points[g]
        reach = np.hypot(p[:, 0], p[:, 2])

        if prop.kind[g[0]] == 'rust' and reach.max() > 2.4 and np.ptp(reach) > .5:
            prop.texel[g] = [x + 64, y + 64]
            prop.paint[g] = [214, 200, 170]


def rails(prop):
    wood = np.isin(prop.kind, ('silver', 'beam', 'deck'))
    foot = np.clip(prop.points[wood, 1] / .35, 0, 1)
    prop.paint[wood] = (prop.paint[wood] @ LUMA)[:, None] * np.array([1.06, 1.0, .90]) * (.62 + .38 * foot)[:, None] * 1.12

    for g in prop.islands:
        if wood[g].all():
            prop.paint[g] *= .84 + .30 * (zlib.crc32(np.round(prop.points[g].mean(0) * 4).astype(np.int64).tobytes()) / 2 ** 32)


def round_light(prop):
    hide = np.isin(prop.kind, ('bark',))
    level = (prop.paint[hide] @ LUMA)[:, None] * np.array([1.02, 1.0, .95])
    prop.paint[hide] = level * np.interp(prop.normals[hide, 1], [-1, -.35, .25, .8], [.55, .74, 1.0, 1.1])[:, None]
    face = prop.kind == 'end'
    prop.paint[face] += (235 - prop.paint[face]) * .5


def drift(p, seed):
    p = p * 1.6 + seed

    return .5 + .25 * np.sin(p[:, 0] * 1.7 + 1.3 * np.sin(p[:, 2] * 1.1)) + .25 * np.sin(p[:, 2] * 2.1 + p[:, 1] * 1.3 + 1.7 * np.sin(p[:, 0] * .9))


def settle(prop):
    roof = prop.kind == 'metal'

    if roof.any() and prop.paint[roof].mean() > 215:
        prop.paint[roof] *= 185 / prop.paint[roof].mean()

    amount = TIMBER.get(prop.name, STONES.get(prop.name, 0))
    p, up = prop.points, prop.normals[:, 1]
    high = np.clip(p[:, 1] - (0 if prop.name in ('logcabin', 'leanto', 'woodshed') else p[:, 1].min()), 0, None)
    hosts = np.isin(prop.kind, ('bark', 'log0', 'log1') if prop.name in TIMBER else ('rock', 'block'))
    field = drift(p, len(prop.name))
    lying = np.clip(up * 1.3 - .25, 0, 1) * np.clip((field - .42) * 3.2, 0, 1)
    damp = np.clip(1 - high / .55, 0, 1) * np.clip(1 - np.abs(up) * .8, 0, 1) * np.clip((field - .35) * 2, 0, 1) * .7
    moss = np.maximum(lying, damp) * hosts * amount
    prop.paint += ((prop.paint @ LUMA)[:, None] * np.array([.80, .94, .58]) - prop.paint) * moss[:, None]
    foot = np.exp(-high / .11) * .30 * (np.isin(prop.kind, WOODEN + ('bark', 'fieldstone', 'block')) & (high < .5)) * (up < .9)
    prop.paint *= (1 - foot)[:, None] * np.array([1, .98, .94]) ** foot[:, None]


EXTRA = {'barrel': (lid, staves), 'lantern': (lamps,), 'dome': (canvas, ropes), 'fence': (rails,)}


def main():
    source, output = Path(sys.argv[1]), Path(sys.argv[2])

    for path in sorted(source.glob('*.glb')):
        prop = Prop(path) if path.name.split('.')[0] not in SKIP else None

        if prop is None:
            continue

        if prop.name == 'lights':
            shades(prop)
            prop.save(output / path.name)
            continue

        plinths(prop)
        slabs(prop)
        loosen(prop)

        if prop.name == 'fallen':
            fallen(prop)

        if prop.name == 'stump':
            rims(prop)
            stump(prop)

        sawn(prop)
        settle(prop)

        if prop.name in LOGS:
            round_light(prop)

        if prop.name in EXTRA:
            for each in EXTRA[prop.name]:
                each(prop)

        prop.save(output / path.name)


if __name__ == '__main__':
    main()
