"""Sage shutters, cream canvas, limewash and quay kerbs for the island harbour kit.
Vertex colours and kerb UVs only.

python3 tools/blender/islandkit/trim_colours.py INPUT_KIT OUTPUT_KIT
"""

import colorsys
import json
import struct
import sys
from pathlib import Path

import numpy as np

PLANTS = ("olive", "pine", "cypress", "bush", "rbush", "shrub", "basil", "geranium", "bougain", "lemon", "foam", "ripple", "hay", "nets")
CANVAS = ("awning", "parasol", "taverna", "kafe")
KERB = 1675, 664, 22, 346
WHITE, YELLOW, CREAM = np.array([246.0, 249.0, 252.0]), np.array([255.0, 238.0, 214.0]), np.array([250.0, 243.0, 230.0])
WASH = {
    "cube1": WHITE, "cube1p": WHITE, "cube2": WHITE, "cube3": WHITE, "windmill": WHITE, "dome1": WHITE, "dome2": WHITE,
    "cube1b": YELLOW, "cube2b": YELLOW, "boathouse": YELLOW, "cube1c": CREAM, "cube2c": CREAM,
}
KINDS = {5121: "u1", 5120: "i1", 5123: "u2", 5122: "i2", 5126: "f4", 5125: "u4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def spans(doc, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    kind = np.dtype(KINDS[a["componentType"]])
    wide = WIDTH[a["type"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", 0) or kind.itemsize * wide

    return start, stride, kind, wide, a


def read(doc, data, index):
    start, stride, kind, wide, a = spans(doc, index)

    return np.stack([np.frombuffer(data, kind, wide, start + i * stride) for i in range(a["count"])])


def sage(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(rgb / 255))
    if not (0.27 < h < 0.47 and s > 0.38):
        return None

    return np.array(colorsys.hsv_to_rgb(0.30, 0.38, min(1, v * 0.80 + 0.03))) * 255


def cream(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(rgb / 255))
    if s < 0.35 or not (h < 0.10 or h > 0.95 or 0.52 < h < 0.68):
        return None
    level = min(1.0, v * 1.12 + 0.06)

    return np.array([226.0, 207.0, 172.0]) * level


def faded(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(rgb / 255))
    if not (0.53 < h < 0.66 and s > 0.55):
        return None

    return np.array(colorsys.hsv_to_rgb(h - 0.012, s * 0.84, v)) * 255


def steel(rgb):
    grey = rgb @ [0.3, 0.59, 0.11]

    return np.array([0.95, 1.0, 1.05]) * min(grey * 0.84, 206)


def beacon(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(rgb / 255))
    if 0.53 < h < 0.68 and s > 0.55:
        return np.array([42.0, 122.0, 214.0]) * min(1.1, v * 1.45)
    if s < 0.25 and v > 0.7:
        return np.minimum(rgb * 1.25, [255, 255, 252])

    return None


def limewash(name, rgb, x, y):
    wall = 512 <= x < 1024 and y < 1024 or x < 512 and 512 <= y < 930 or 1536 <= x and 512 <= y < 1024 or 1029 <= x < 1275 and 773 <= y < 1019
    h, s, v = colorsys.rgb_to_hsv(*(rgb / 255))
    if not wall or s > 0.12 or name not in WASH:
        return None

    return rgb / 236 * WASH[name]


def kerbed(x, y):
    if not (1030 < x < 1527 and 262 < y < 306):
        return None
    along = np.clip((x - 1036) / 485, 0, 1)
    across = np.clip((y - 268) / 33, 0, 1)

    return KERB[0] + 2 + across * (KERB[2] - 4), KERB[1] + 1 + along * (KERB[3] - 2)


def kerb_vertices(faces, uv):
    inside = {i for i, (u, v) in enumerate(uv) if kerbed(u * 2048, v * 1280)}
    for face in faces:
        if not inside.issuperset(face):
            inside.difference_update(face)

    return inside


def repaint(source, target):
    name = source.name.split(".")[0]
    blob = bytearray(source.read_bytes())
    size = struct.unpack("<I", blob[12:16])[0]
    doc = json.loads(blob[20 : 20 + size])
    base = 28 + size
    data = bytes(blob[base:])
    tally = [0, 0, 0, 0, 0, 0]
    done = set()
    for mesh in doc["meshes"]:
        for part in mesh["primitives"]:
            slots = part["attributes"]
            if "TEXCOORD_0" not in slots or slots["COLOR_0"] in done:
                continue
            done.add(slots["COLOR_0"])
            uv = read(doc, data, slots["TEXCOORD_0"]).astype(float)
            uv /= 65535 if uv.max() > 8 else 1
            tint = read(doc, data, slots["COLOR_0"])
            start, stride, *_ = spans(doc, slots["COLOR_0"])
            chart, pitch, *_ = spans(doc, slots["TEXCOORD_0"])
            faces = read(doc, data, part["indices"]).reshape(-1, 3).tolist() if name in ("quay", "block") else []
            edge = kerb_vertices(faces, uv) if faces else ()
            for i, (u, v) in enumerate(uv):
                x, y = u * 2048, v * 1280
                canvas = name == "awning" or (1280 <= x < 1536 and y >= 768)
                new = None
                if canvas and name in CANVAS:
                    new = cream(tint[i, :3].astype(float))
                    tally[1] += new is not None
                elif name in ("solar", "tank") and x >= 1800 and 248 <= y < 424:
                    new = steel(tint[i, :3].astype(float))
                    tally[2] += 1
                elif name == "light":
                    new = beacon(tint[i, :3].astype(float))
                    tally[3] += new is not None
                elif not canvas:
                    new = sage(tint[i, :3].astype(float))
                    tally[0] += new is not None
                    if new is None and name.startswith(("cube", "dome", "boathouse")):
                        new = faded(tint[i, :3].astype(float))
                        tally[3] += new is not None
                    if new is None:
                        new = limewash(name, tint[i, :3].astype(float), x, y)
                        tally[4] += new is not None
                turned = kerbed(x, y) if i in edge else None
                if turned:
                    at = base + chart + i * pitch
                    blob[at : at + 4] = struct.pack("<2H", round(turned[0] / 2048 * 65535), round(turned[1] / 1280 * 65535))
                    tally[5] += 1
                if new is not None:
                    at = base + start + i * stride
                    blob[at : at + 3] = bytes(np.clip(np.rint(new), 0, 255).astype("u1"))
    if sum(tally):
        target.write_bytes(bytes(blob))
        print(source.name, "sage", tally[0], "cream", tally[1], "steel", tally[2], "blue", tally[3], "wash", tally[4], "kerb", tally[5])


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.glob("*.glb")):
        if path.name.split(".")[0] not in PLANTS and "impostor" not in path.name:
            repaint(path, target / path.name)


if __name__ == "__main__":
    main()
