"""Fit the shop pictures onto the existing Suburb buildings.

python3 fit.py <source kit directory> <output directory>

Run it on the buildings as clean_walls.py leaves them, never on its own output.
Triangle and vertex counts stay as they are. The half-closed shutter becomes a
short cloth and its housing becomes the fascia sign.
"""
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
SHEET = np.array((1024.0, 2048.0))
PARTS = {"room": (0, 340), "sign": (342, 414), "cloth": (416, 496)}
KINDS = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
GLASS = SIGN = 248 / 255
RIBBED, PAINTED = 12, 30


class Kit:
    def __init__(self, path):
        self.data = bytearray(path.read_bytes())
        size = struct.unpack_from("<I", self.data, 12)[0]
        self.start = 28 + size
        self.tree = json.loads(self.data[20:20 + size])

    def view(self, index):
        entry = self.tree["accessors"][index]
        home = self.tree["bufferViews"][entry["bufferView"]]
        kind = np.dtype(KINDS[entry["componentType"]])
        width = WIDTH[entry["type"]]
        at = self.start + home.get("byteOffset", 0) + entry.get("byteOffset", 0)

        return np.ndarray((entry["count"], width), kind, self.data, at, (home.get("byteStride") or width * kind.itemsize, kind.itemsize))


def place(part, u, v):
    top, low = PARTS[part]
    x = 1.5 + np.clip(u, 0, 1) * 509
    y = top + 1.5 + np.clip(v, 0, 1) * (low - top - 3)

    return np.stack((x, y), 1) / SHEET


class Front:
    """Vertex masks and edits for one building's street face."""

    def __init__(self, pos, normal, uv, colour, tri):
        self.pos, self.normal, self.uv, self.colour, self.tri = pos, normal, uv, colour, tri
        self.layer = np.rint(colour[:, 3] * 64).astype(int)
        self.home = pieces(pos, tri)
        self.start = pos.copy()
        self.done = np.zeros(len(pos), bool)

    def inside(self, low, high):
        return ((self.start > np.array(low) - 0.012) & (self.start < np.array(high) + 0.012)).all(1)

    def whole(self, low, high):
        """Pieces lying completely inside the box."""
        out = ~self.inside(low, high)
        stray = np.zeros(self.home.max() + 1, bool)
        stray[self.home[out]] = True

        return ~stray[self.home]

    def paint(self, mask, part, u, v):
        self.uv[mask] = place(part, np.broadcast_to(u, len(self.pos))[mask], np.broadcast_to(v, len(self.pos))[mask])
        self.colour[mask] = (1, 1, 1, GLASS)
        self.done |= mask

    def glass(self, low, high, bays, axis=0, panels=(), rows=(0, 1)):
        """Hang the room behind an opening. Each bay is (start, end, room start, room end)."""
        flat = self.start[:, 2 - axis]
        window = self.inside(low, high)
        pane = window & np.isin(self.layer, (16, 18, 20))

        if panels:
            pane |= window & np.isin(self.layer, panels) & self.whole(low, high) & (np.abs(self.normal[:, 2 - axis]) > 0.9)

        whole = pane[self.tri].all(1)
        pane[:] = False
        pane[self.tri[whole]] = True
        pane[np.unique(self.tri[~whole])] = False
        along = self.start[:, axis]
        middle = np.zeros(len(along))
        middle[self.tri] = along[self.tri].mean(1)[:, None]
        u = np.zeros(len(along))

        for start, end, first, last in bays:
            here = (middle > min(start, end)) & (middle < max(start, end))
            u[here] = first + (np.clip((along[here] - start) / (end - start), 0, 1)) * (last - first)

        self.paint(pane, "room", u, rows[0] + (high[1] - self.start[:, 1]) / (high[1] - low[1]) * (rows[1] - rows[0]))

        return pane

    def cloth(self, low, high, drop, reach, front):
        """Stretch the middle rail into a short cloth, or paint pieces already hung."""
        rail = self.whole(low, high) & (np.ptp(np.array((low, high)), axis=0)[0] > 0)
        top = self.start[:, 1] > (low[1] + high[1]) / 2
        self.pos[rail, 1] = np.where(top, drop[1], drop[0])[rail]
        self.pos[rail & (self.start[:, 2] > (low[2] + high[2]) / 2), 2] = front
        self.paint(rail, "cloth", (self.start[:, 0] - reach[0]) / (reach[1] - reach[0]), np.where(top, 0.0, 1.0))

        return rail

    def board(self, low, high, target=None, shift=(0, 0, 0)):
        """Turn a fascia plate into the sign. Its edges take the border colour."""
        plate = self.whole(low, high)
        low, high = np.array(low), np.array(high)
        u, v = ((self.start - low) / (high - low))[:, 0], ((high - self.start) / (high - low))[:, 1]

        if target:
            self.pos[plate, 0] = target[0] + u[plate] * (target[1] - target[0])

        self.pos[plate] += np.array(shift)
        self.paint(plate, "sign", u, v)
        edge = plate & (self.normal[:, 2] < 0.8)
        self.paint(edge, "sign", 0.004, 0.5)

        return plate


def corner_shop(front):
    front.glass((-1.60, 0.0, 1.36), (1.56, 2.52, 1.50), ((-1.62, 1.58, 0, 1),))
    front.glass((1.66, 1.46, -1.18), (1.81, 2.45, 1.19), ((1.18, -1.17, 0.18, 0.98),), axis=2, rows=(0.20, 0.57))
    front.cloth((-1.62, 1.44, 1.38), (1.58, 1.55, 1.53), (1.92, 2.48), (-1.62, 1.58), 1.515)
    front.board((-1.92, 2.67, 1.55), (1.88, 3.12, 1.71))
    bars = front.whole((-0.60, 0.0, 1.38), (-0.50, 2.53, 1.53)) | front.whole((0.46, 0.0, 1.38), (0.56, 2.53, 1.53))
    front.pos[bars & (front.start[:, 2] > 1.42), 2] = 1.395


def panel_shop(front):
    front.glass((-1.73, 0.0, 1.06), (1.27, 2.52, 1.14), ((-1.73, 1.27, 0, 1),))
    front.cloth((-1.73, 1.47, 1.10), (1.27, 1.52, 1.19), (1.88, 2.46), (-1.73, 1.27), 1.20)
    front.board((-1.78, 2.64, 1.31), (1.82, 3.06, 1.41))


def market_hall(front):
    front.glass((-3.76, 0.0, 1.39), (1.64, 2.47, 1.47), ((-3.76, -2.42, 0, 0.485), (-2.42, -1.06, 0.485, 1), (-1.06, 0.28, 0.485, 1), (0.28, 1.64, 0, 0.485)))
    front.glass((1.99, 0.0, 1.39), (3.58, 2.47, 1.47), ((1.99, 3.58, 0.485, 1),))
    front.cloth((-3.76, 1.44, 1.43), (1.64, 1.49, 1.52), (1.86, 2.44), (-3.76, 1.64), 1.53)
    front.cloth((1.99, 1.44, 1.43), (3.58, 1.49, 1.52), (1.86, 2.44), (1.99, 7.39), 1.53)
    front.board((-3.47, 2.75, 1.73), (-1.86, 3.25, 1.83), (-3.06, 0.94))


def wide_shop(front):
    front.glass((0.50, 0.0, 1.20), (3.50, 2.47, 1.28), ((0.50, 3.50, 0, 1),))
    front.cloth((0.50, 1.44, 1.24), (3.50, 1.49, 1.33), (1.80, 2.40), (0.50, 3.50), 1.34)
    front.board((0.40, 2.52, 1.45), (3.60, 2.97, 1.55), shift=(0, -0.31, 0.72))
    slats = front.inside((-3.49, 1.45, 1.34), (-0.31, 2.47, 1.42)) & (front.whole((-3.49, 1.45, 1.34), (-0.31, 2.48, 1.42)))
    front.pos[slats, 1] = 2.47 - (2.47 - front.start[slats, 1]) * 2.38


def parlour_shop(front):
    front.glass((-2.50, 0.0, 1.11), (2.50, 2.62, 1.19), ((-2.50, -1.25, 0, 0.485), (-1.25, 0, 0.485, 1), (0, 1.25, 0.485, 1), (1.25, 2.50, 0, 0.485)), panels=(32,))
    front.cloth((-2.50, 1.52, 1.15), (2.50, 1.57, 1.24), (2.00, 2.60), (-2.50, 2.50), 1.25)


def hut_shop(front):
    front.glass((-1.20, 0.0, 1.23), (1.20, 2.02, 1.31), ((-1.20, 1.20, 0, 1),), panels=(4,))


def shutter_shop(front):
    front.glass((-1.50, 0.0, 1.24), (1.50, 2.47, 1.30), ((-1.50, 1.50, 0, 1),))
    slats = front.whole((-1.49, 1.07, 1.37), (1.49, 2.48, 1.45))
    hood = front.whole((-1.56, 2.46, 1.36), (1.56, 2.78, 1.70))
    drop = np.clip((2.47 - front.start[:, 1]) / 1.385, 0, 1)
    front.pos[slats, 1] = 2.38 - drop[slats] * 0.58
    front.pos[slats, 2] = 1.435 + 0.035 * drop[slats]
    front.normal[slats] = (0, -0.06, 0.998)
    front.paint(slats, "cloth", (front.start[:, 0] + 1.48) / 2.96, drop)
    front.pos[hood, 1] = 2.36 + (front.start[hood, 1] - 2.47) / 0.29 * 0.40
    front.paint(hood, "sign", (front.start[:, 0] + 1.53) / 3.06, (2.76 - front.pos[:, 1]) / 0.40)
    front.paint(hood & (front.normal[:, 2] <= 0.8), "sign", 0.004, 0.5)


def untouched(front):
    pass


def pieces(pos, tri):
    """Smallest vertex number of the welded piece each vertex belongs to."""
    weld = np.unique(np.rint(pos / 0.001).astype(int), axis=0, return_inverse=True)[1].reshape(-1)
    mark = np.arange(weld.max() + 1)

    while True:
        low = mark[weld[tri]].min(1)
        step = mark.copy()

        for k in range(3):
            np.minimum.at(step, weld[tri[:, k]], low)

        if (step == mark).all():
            return mark[weld]

        mark = step


def smooth_trims(pos, colour, tri):
    """Sills, rails and window bars leave the ribbed shutter layer for painted metal."""
    ribbed = np.rint(colour[:, 3] * 64).astype(int) == RIBBED
    home = pieces(pos, tri)
    count = 0

    for mark in np.unique(home[ribbed]):
        part = home == mark
        reach = np.sort(np.ptp(pos[part], axis=0))

        if reach[1] < 0.22 and (ribbed[part]).all():
            colour[part, 3] = PAINTED / 64
            count += int(part.sum())

    return count


SHOPS = {"shop2": shutter_shop, "corner": corner_shop, "shop3": panel_shop, "konbini": market_hall, "wide": wide_shop, "parlour": parlour_shop, "barhut": hut_shop}


def convert(source, target, recipe):
    kit = Kit(source)
    shape = kit.tree["meshes"][0]["primitives"][0]
    keys = shape["attributes"]
    pos, normal, uv, stored = (kit.view(keys[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
    full = np.iinfo(stored.dtype).max
    colour = stored / full
    tri = kit.view(shape["indices"]).reshape(-1, 3)
    trims = smooth_trims(pos, colour, tri)
    front = Front(pos, normal, uv, colour, tri)
    recipe(front)
    painted = front.done
    mixed = painted[tri].any(1) & ~painted[tri].all(1)
    assert not mixed.any(), (source.name, int(mixed.sum()))
    alpha = np.rint(colour[tri, 3] * 255)
    special = painted[tri].all(1)
    assert (alpha[special] == alpha[special][:, :1]).all(), source.name
    plain = ~painted
    uv[plain] += np.ceil(1.0 - uv[plain].min(0) + 0.01)
    stored[:] = np.rint(np.clip(colour, 0, 1) * full).astype(stored.dtype)

    target.write_bytes(kit.data)
    print(source.name, int(painted.sum()), "trim vertices", trims)


def main():
    source, target = map(Path, sys.argv[1:3])
    target.mkdir(parents=True, exist_ok=True)

    for name, recipe in SHOPS.items():
        for path in sorted(source.glob(f"{name}.glb")) + sorted(source.glob(f"{name}.lod[0-9].glb")):
            convert(path, target / path.name, recipe)

        if (source / f"{name}.lod.glb").exists():
            convert(source / f"{name}.lod.glb", target / f"{name}.lod.glb", untouched)


if __name__ == "__main__":
    main()
