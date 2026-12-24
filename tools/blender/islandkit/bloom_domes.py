"""Round flower heads for the geranium pots and the bougainvillea.

python3 tools/blender/islandkit/bloom_domes.py INPUT_KIT OUTPUT_KIT

Runs once, after climber_clumps.py. Geranium heads become domes on stems. Bougainvillea
cards of one head wrap around it like a ball, and no card hangs over the trunk. Vertex and triangle counts stay the same.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import climber_atlas
import trim_colours
from climber_cards import islands

UP = np.array([0.0, 1.0, 0.0])
DOMES = {"geranium.glb": (4, 17), "geranium.lod1.glb": (4, 17), "geranium.lod2.glb": (6, 9)}
ROUND = 6
CLUSTER = np.array([64.0, 55.0]), np.array([52.0, 46.0])
STEM = (62.5, 126.0), (65.5, 126.0), (64.0, 108.0)
HEADS = 13
TRUNK = 0.95


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Kit:
    def __init__(self, path):
        self.path = path
        self.blob = bytearray(path.read_bytes())
        size = struct.unpack("<I", self.blob[12:16])[0]
        self.doc = json.loads(self.blob[20 : 20 + size])
        self.base = 28 + size
        self.data = bytes(self.blob[self.base :])
        self.metre = self.doc["nodes"][0]["scale"][0]
        self.ao = bytearray(path.with_suffix(".ao").read_bytes())
        before = 1
        for part in self.doc["meshes"][0]["primitives"]:
            if self.doc["materials"][part["material"]]["name"] == "climber":
                self.part, self.shade_at = part, before
            before += self.doc["accessors"][part["attributes"]["POSITION"]]["count"]
        at = self.part["attributes"]
        self.p = self.get(at["POSITION"]) * self.metre
        self.n = unit(self.get(at["NORMAL"])[:, :3] / 127)
        self.uv = self.get(at["TEXCOORD_0"]) / 65535 * climber_atlas.SIZE
        self.rgb = self.get(at["COLOR_0"])
        self.faces = self.get(self.part["indices"]).reshape(-1, 3).astype(int)
        slot = self.doc["accessors"][at["POSITION"]]
        self.box = np.array(slot["min"]) * self.metre, np.array(slot["max"]) * self.metre
        _, weld = np.unique(self.p, axis=0, return_inverse=True)
        weld = weld.ravel()
        self.cards = [np.nonzero(np.isin(weld, g))[0] for g in islands(weld[self.faces], weld.max() + 1)]

    def get(self, slot):
        return trim_colours.read(self.doc, self.data, slot).astype(float)

    def put(self, slot, rows):
        start, stride, kind, wide, _ = trim_colours.spans(self.doc, slot)
        for i, row in enumerate(np.rint(rows)):
            at = self.base + start + i * stride
            self.blob[at : at + kind.itemsize * len(row)] = row.astype(kind).tobytes()

    def within(self, card, name):
        x, y = climber_atlas.cell(name)
        middle = self.uv[card].mean(0)
        return x <= middle[0] < x + climber_atlas.CELL and y <= middle[1] < y + climber_atlas.CELL

    def save(self, folder):
        at = self.part["attributes"]
        self.put(at["POSITION"], self.p.clip(*self.box) / self.metre)
        self.put(at["NORMAL"], unit(self.n) * 127)
        self.put(at["TEXCOORD_0"], self.uv / climber_atlas.SIZE * 65535)
        self.put(at["COLOR_0"], self.rgb.clip(0, 255))
        self.put(self.part["indices"], self.faces.reshape(-1, 1))
        (folder / self.path.name).write_bytes(bytes(self.blob))
        (folder / self.path.with_suffix(".ao").name).write_bytes(bytes(self.ao))
        print(self.path.name, len(self.faces), "climber triangles")


def geranium(kit):
    sides, cards = DOMES[kit.path.name]
    heads = [c for c in kit.cards if kit.within(c, "umbel")]
    green = [c for c in kit.cards if kit.within(c, "geranium")]
    middle = np.array([kit.p[c].mean(0) for c in green])
    hidden = np.argsort(np.linalg.norm((middle - middle.mean(0)) * [1, 0.6, 1], axis=1))
    heads += [green[k] for k in hidden[: cards - len(heads)]]
    spare = np.sort(np.concatenate(heads))
    rows = np.nonzero(np.isin(kit.faces, spare).all(1))[0]
    leaves = np.setdiff1d(np.arange(len(kit.p)), spare)
    low, high = kit.p[leaves].min(0), kit.p[leaves].max(0)
    foot = np.array([(low[0] + high[0]) / 2, low[1] + 0.04, (low[2] + high[2]) / 2])
    corner = np.array(climber_atlas.cell("umbel"), float)
    p, n, uv, rgb, ao, faces = [], [], [], [], [], []

    def vertex(spot, normal, texel, tone, open_sky):
        p.append(spot)
        n.append(unit(normal))
        uv.append(corner + texel)
        rgb.append(np.array(tone, float))
        ao.append(open_sky)

    for k in range(ROUND):
        rng = np.random.default_rng(310 + k)
        ring = 0.12 if k == 0 else (1.0, 0.70, 0.92, 0.62, 1.05)[k - 1]
        a = 0.9 + k * 2 * np.pi / (ROUND - 1) + rng.uniform(-0.2, 0.2)
        out = np.array([np.cos(a), 0, np.sin(a)])
        size = (0.082 if k == 0 else 0.080 - 0.016 * ring) * rng.uniform(0.94, 1.06)
        at = np.array([foot[0], kit.box[1][1] - 0.016 - 0.125 * ring**1.4 - rng.uniform(0, 0.025), foot[2]]) + out * 0.19 * ring
        axis = unit(UP + out * (0.95 * ring if k else 0.36) + rng.uniform(-0.08, 0.08, 3))
        side = unit(np.cross(axis, [0.31, 0.2, 0.93]))
        up = np.cross(axis, side)
        turn = rng.uniform(0, 6.28)
        tone = rng.uniform(0.86, 1.0)
        first = len(p)

        def rim(j, count, reach, drop, wide, light, sky, twist=0.0):
            b = turn + (j + twist) * 2 * np.pi / count
            ray = np.cos(b) * side + np.sin(b) * up
            vertex(at + (ray * reach - axis * drop * rng.uniform(0.92, 1.08)) * size, ray * reach + axis * (1.05 - drop) + 0.12 * UP, CLUSTER[0] + CLUSTER[1] * wide * np.array([np.cos(b), np.sin(b)]), 255 * tone * np.array(light), sky)

        if sides == 4:
            for j in range(4):
                rim(j, 4, 0.58, 0.03, 0.36, (1, 1, 1), 240)
            for j in range(4):
                rim(j, 4, 1.06, 0.80, 0.97, (0.76, 0.68, 0.72), 184, 0.5)
            faces += [(first, first + 1, first + 2), (first, first + 2, first + 3)]
            for j in range(4):
                a0, a1, b0, b1 = first + j, first + (j + 1) % 4, first + 4 + j, first + 4 + (j + 3) % 4
                faces += [(a0, b0, a1), (a0, b1, b0)]
        else:
            vertex(at, axis, CLUSTER[0], 255 * tone * np.ones(3), 240)
            for j in range(sides):
                rim(j, sides, 1.02, 0.62, 1.0, (0.86, 0.80, 0.83), 208)
                faces.append((first, first + 1 + j, first + 1 + (j + 1) % sides))
            continue
        across = unit(np.cross(axis, out))
        hook = len(p)
        for spot, reach in zip(STEM, (-0.006, 0.006, 0.0)):
            vertex((foot + out * 0.05 if reach else at - axis * size * 0.1) + across * reach, out + UP * 0.6, np.array(spot), (190, 190, 190) if reach else (240, 240, 240), 176)
        faces.append((hook, hook + 1, hook + 2))
    p, n = np.array(p), np.array(n)
    if len(p) > len(spare) or len(faces) > len(rows):
        raise ValueError(f"{kit.path.name}: {len(p)} of {len(spare)} vertices, {len(faces)} of {len(rows)} triangles")
    for j, f in enumerate(faces):
        cross = np.cross(p[f[1]] - p[f[0]], p[f[2]] - p[f[0]])
        if cross @ n[list(f)].sum(0) < 0:
            faces[j] = f[0], f[2], f[1]
    slots = spare[: len(p)]
    kit.p[spare], kit.uv[spare] = p[0], uv[0]
    kit.p[slots], kit.n[slots], kit.uv[slots], kit.rgb[slots, :3] = p, n, np.array(uv), np.array(rgb)
    for s, value in zip(slots, ao):
        kit.ao[kit.shade_at + s] = value
    kit.faces[rows] = spare[0]
    kit.faces[rows[: len(faces)]] = slots[np.array(faces)]


def gather(points):
    chosen = [points[np.argmin(points[:, 0])]]
    while len(chosen) < HEADS:
        gap = np.min([np.linalg.norm(points - c, axis=1) for c in chosen], 0)
        chosen.append(points[gap.argmax()])
    middle = np.array(chosen)
    for _ in range(40):
        owner = np.linalg.norm(points[:, None] - middle[None], axis=2).argmin(1)
        middle = np.array([points[owner == k].mean(0) if (owner == k).any() else middle[k] for k in range(HEADS)])
    return middle


def bougain(kit, heads):
    blooms = [c for c in kit.cards if kit.within(c, "bloom_a") or kit.within(c, "bloom_b")]
    for card in kit.cards:
        low = kit.p[card, 1].min()
        if low < TRUNK:
            kit.p[card, 1] += TRUNK - low
    middles = np.array([kit.p[c].mean(0) for c in blooms])
    if heads is None:
        heads = gather(middles[:, :2])
    owner = np.linalg.norm(middles[:, None, :2] - heads[None], axis=2).argmin(1)
    for k in range(HEADS):
        mine = np.nonzero(owner == k)[0]
        if not len(mine):
            continue
        reach = max(0.20, np.linalg.norm(middles[mine, :2] - heads[k], axis=1).max())
        core = np.array([*heads[k], middles[mine, 2].mean() - reach * 0.30])
        for i in mine:
            card = blooms[i]
            facing = unit(kit.n[card].mean(0))
            sign = 1 if facing[2] >= 0 else -1
            flat = (middles[i, :2] - heads[k]) / reach
            far = min(np.linalg.norm(flat), 1.0)
            aim = unit(np.array([*(flat * 0.80), sign * np.sqrt(max(1.12 - far * far, 0.22))]))
            axis = np.cross(facing, aim)
            s, c = np.linalg.norm(axis), facing @ aim
            local = kit.p[card] - middles[i]
            if s > 1e-4:
                axis = axis / s
                local = local * c + np.cross(axis, local) * s + np.outer(local @ axis, axis) * (1 - c)
            lift = np.sqrt(max(1.0 - 0.80 * far * far, 0.0)) * reach * 0.55
            place = np.array([*middles[i, :2], core[2] + sign * lift])
            rim = np.linalg.norm(local - np.outer(local @ aim, aim), axis=1)
            local = local - np.outer((rim / max(rim.max(), 1e-6)) ** 2 * 0.055, aim)
            kit.p[card] = place + local
            round_out = unit(kit.p[card] - core + aim * reach * 0.25)
            kit.n[card] = unit(0.6 * round_out + 0.4 * aim + 0.30 * UP)
            deep = np.clip(0.80 + 0.28 * (kit.p[card] - core) @ np.array([0, 0.5, 0.9 * sign]) / reach, 0.76, 1.0)
            kit.rgb[card, :3] = kit.rgb[card, :3] * deep[:, None]
    return heads


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    for name in DOMES:
        kit = Kit(source / name)
        geranium(kit)
        kit.save(target)
    heads = None
    for name in ("bougain.glb", "bougain.lod1.glb", "bougain.lod2.glb"):
        kit = Kit(source / name)
        heads = bougain(kit, heads)
        kit.save(target)


if __name__ == "__main__":
    main()
