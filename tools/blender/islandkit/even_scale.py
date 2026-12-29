"""Even texture scale, warm limewash and the tidal stain on harbour masonry.
Texture coordinates, vertex tints and buried terrace faces only, with the same triangles.

python3 tools/blender/islandkit/even_scale.py INPUT_KIT OUTPUT_KIT
"""

import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

from trim_colours import read, spans

SHEET = np.array([2048.0, 1280.0])
STRIP = np.array([1538.0, 512.0]), np.array([2046.0, 658.0])
PLASTER = np.array([520.0, 520.0]), 496.0
STONE = np.array([1036.0, 7.0]), np.array([1524.0, 505.0])
WALLS = (512, 0, 1024, 1024), (0, 512, 512, 930), (1029, 773, 1275, 1019)
ROOF = np.array([204.7, 193.3, 174.1]) / np.array([217.7, 211.2, 202.7])
WASH = {
    "cube1b": (1.0, 1.034, 1.112), "cube2b": (1.0, 1.034, 1.112), "boathouse": (1.0, 1.034, 1.112),
    "cube1c": (1.004, 1.012, 1.043), "cube2c": (1.004, 1.012, 1.043),
}
BUILT = "arch", "block", "boathouse", "cave1", "cube1", "cube1b", "cube1c", "cube1p", "cube2", "cube2b", "cube2c", "cube3", "dome1", "dome2", "quay", "stair", "windmill"
DENSITY = 111.0


class Kit:
    def __init__(self, path):
        self.path = path
        self.blob = bytearray(path.read_bytes())
        size = struct.unpack("<I", self.blob[12:16])[0]
        self.doc = json.loads(self.blob[20 : 20 + size])
        self.base = 28 + size
        self.data = bytes(self.blob[self.base :])
        self.unit = np.array(self.doc["nodes"][0].get("scale", (1, 1, 1)))
        self.dirty = 0

    def parts(self):
        at = 0

        for mesh in self.doc["meshes"]:
            for part in mesh["primitives"]:
                slots = part["attributes"]
                points = read(self.doc, self.data, slots["POSITION"]).astype(float) * self.unit

                if "TEXCOORD_0" in slots:
                    yield part, at, points

                at += len(points)

    def put(self, slot, index, values):
        start, stride, kind, *_ = spans(self.doc, slot)
        at = self.base + start + index * stride
        raw = np.asarray(np.rint(values), kind).tobytes()
        self.blob[at : at + len(raw)] = raw
        self.dirty += 1


def normals(points, faces):
    out = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])

    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def only(chosen, faces, count):
    outside = np.zeros(count, bool)
    outside[faces[~chosen].ravel()] = True

    return [i for i in np.unique(faces[chosen]) if not outside[i]]


def roofs(kit, part, points, faces, uv):
    texel = uv / 65535 * SHEET
    inside = ((texel >= STRIP[0]) & (texel <= STRIP[1])).all(1)
    facing = normals(points, faces)[:, 1]
    up = facing > 0.6
    curved = set(faces[up & (facing < 0.98)].ravel())
    chosen = up & inside[faces].all(1)
    picks = only(chosen, faces, len(points))

    if not picks:
        return

    span = points[:, [0, 2]].max(0) - points[:, [0, 2]].min(0)
    scale = min(DENSITY, PLASTER[1] / span.max())
    name = kit.path.name.split(".")[0]
    turn = zlib.crc32(name.encode())
    flip = np.array([turn & 1, turn >> 1 & 1], bool)
    tint = read(kit.doc, kit.data, part["attributes"]["COLOR_0"])

    for i in picks:
        spot = (points[i, [0, 2]] - points[:, [0, 2]].min(0)) * scale
        spot = np.where(flip, PLASTER[1] - spot, spot)
        kit.put(part["attributes"]["TEXCOORD_0"], i, (PLASTER[0] + spot) / SHEET * 65535)
        tone = WASH.get(name, (1, 1, 1)) if i in curved or name == "boathouse" else ROOF
        kit.put(part["attributes"]["COLOR_0"], i, np.append(np.clip(tint[i, :3] * tone, 0, 255), tint[i, 3:]))


def wash(kit, name, part, points, faces, uv):
    if name not in WASH:
        return

    flat = set(faces[normals(points, faces)[:, 1] > 0.98].ravel())
    tint = read(kit.doc, kit.data, part["attributes"]["COLOR_0"])

    for i, (x, y) in enumerate(uv / 65535 * SHEET):
        rgb = tint[i, :3].astype(float)

        if i in flat or rgb.max() - rgb.min() > 0.26 * rgb.max() or not any(a <= x < c and b <= y < d for a, b, c, d in WALLS):
            continue

        kit.put(part["attributes"]["COLOR_0"], i, np.append(np.clip(rgb * WASH[name], 0, 255), tint[i, 3:]))


def halves(kit, part, points, faces, shade):
    slots = part["attributes"]
    tint = read(kit.doc, kit.data, slots["COLOR_0"])
    facing = normals(points, faces)
    low, high = (np.abs(points[:, 1] - y) < 0.02 for y in (-2.7, -0.3))
    deep, sunk = (np.abs(points[:, 1] - y) < 0.02 for y in (-6.0, -3.62))

    for axis, side in ((0, 1), (0, -1), (2, 1), (2, -1)):
        flat = facing[:, axis] * side > 0.99
        upper = np.unique(faces[flat & (low | high)[faces].all(1)])
        lower = np.unique(faces[flat & (deep | sunk)[faces].all(1)])

        if len(upper) != 4 or len(lower) != 4:
            raise ValueError(f"{kit.path.name}: expected one tall face and one buried face, found {len(upper)} and {len(lower)}")

        along = 2 - axis
        start, end = points[upper, along].min(), points[upper, along].max()
        chart = read(kit.doc, kit.data, slots["TEXCOORD_0"])
        place = read(kit.doc, kit.data, slots["POSITION"])
        forward = chart[upper[points[upper, along].argmax()], 0] > chart[upper[points[upper, along].argmin()], 0]
        corner = {(bool(points[i, along] > 0), bool(high[i])): i for i in upper}
        middle = {top: (tint[corner[False, top]].astype(float) + tint[corner[True, top]]) / 2 for top in (False, True)}

        for ids, first, last in ((upper, start, 0.0), (lower, 0.0, end)):
            for i in ids:
                right, top = bool(points[i, along] > 0), bool(high[i] or sunk[i])
                model = corner[right, top]
                spot = place[model].astype(float)
                spot[along] = (last if right else first) / kit.unit[along]
                kit.put(slots["POSITION"], i, spot)
                column = STONE[1][0] if right == forward else STONE[0][0]
                kit.put(slots["TEXCOORD_0"], i, np.array([column, STONE[0][1] if top else STONE[1][1]]) / SHEET * 65535)
                edge = right == (ids is lower)
                kit.put(slots["COLOR_0"], i, tint[model] if edge else middle[top])

                if shade is not None:
                    shade[1 + i] = shade[1 + model]


def stairs(kit, part, points, faces, uv):
    texel = uv / 65535 * SHEET
    flat = normals(points, faces)[:, 1] < -0.9
    chosen = flat & (np.abs(points[:, 1][faces] - 4.2).max(1) < 0.05)

    for i in only(chosen, faces, len(points)):
        kit.put(part["attributes"]["TEXCOORD_0"], i, np.array([texel[i, 0], STONE[0][1] + 6 + points[i, 2] * DENSITY]) / SHEET * 65535)


def tidal_stain(kit, part, points):
    # Islands' deck is 1.30 m above datum and the sea is at 0.35 m.
    # All three LODs retain the same stone courses around the waterline.
    slot = part["attributes"]["COLOR_0"]
    tint = read(kit.doc, kit.data, slot)
    x, y, z = points.T
    height = y + (1.30 - 0.35)
    # Periodic along both walls so the ends of adjacent 4.4 m blocks meet.
    splash = 0.065 * np.sin((x + z) * (2 * np.pi / 4.4))
    damp = np.clip((0.56 + splash - height) / 0.62, 0, 1)
    film = np.clip((0.21 - height) / 0.30, 0, 1)
    gain = 1 - damp[:, None] * [0.27, 0.23, 0.20] - film[:, None] * [0.17, 0.08, 0.16]
    for i in np.flatnonzero(damp > 0):
        kit.put(slot, i, np.append(tint[i, :3] * gain[i], tint[i, 3]))


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)

    for path in sorted(source.glob("*.glb")):
        name = path.name.split(".")[0]

        if name not in BUILT:
            continue

        kit = Kit(path)
        shade_path = path.with_suffix(".ao")
        shade = bytearray(shade_path.read_bytes()) if name == "block" and shade_path.is_file() else None

        for part, at, points in kit.parts():
            if name == "quay":
                tidal_stain(kit, part, points)
                continue

            uv = read(kit.doc, kit.data, part["attributes"]["TEXCOORD_0"]).astype(float)
            faces = read(kit.doc, kit.data, part["indices"]).reshape(-1, 3).astype(int)

            if uv.max() <= 1:
                raise ValueError(f"{path.name}: unexpected texture coordinate format")

            wash(kit, name, part, points, faces, uv)
            kit.data = bytes(kit.blob[kit.base :])

            if name != "stair":
                roofs(kit, part, points, faces, uv)

            if name == "block" and at == 0:
                halves(kit, part, points, faces, shade)

            if name == "stair":
                stairs(kit, part, points, faces, uv)

        if kit.dirty:
            (target / path.name).write_bytes(bytes(kit.blob))
            print(path.name, kit.dirty)

        if shade is not None:
            (target / shade_path.name).write_bytes(bytes(shade))


main()
