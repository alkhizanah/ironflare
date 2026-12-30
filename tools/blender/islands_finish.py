"""Classify connected surface charts of Islands desktop meshes and their LODs.

Run with the unmodified islands directory as input and a separate output
directory. Vertex finish codes follow src/client/finish.zig. Fully matte
and transparent charts are left in their original representation.
"""

import io
import json
import struct
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

MATTE, METAL, RUST, ENAMEL, PAINT, TIMBER, STONE, GLASS = range(255, 247, -1)

buildings = {
    "arch": [(116, 0, 130, 18, PAINT), (116, 18, 130, 34, GLASS)],
    "boathouse": [
        (73, 0, 130, 43, METAL),
        (73, 43, 100, 75, PAINT),
        (100, 43, 109, 59, TIMBER),
        (109, 43, 119, 54, PAINT),
        (119, 43, 128, 54, GLASS),
        (109, 54, 128, 63, ENAMEL),
        (111, 54, 118, 62, GLASS),
    ],
    "cave1": [
        (42, 83, 67, 130, PAINT),
        (67, 83, 83, 92, PAINT),
        (67, 92, 83, 105, GLASS),
        (83, 94, 96, 102, TIMBER),
        (96, 95, 119, 98, PAINT),
    ],
    "cube1": [
        (117, 33, 130, 86, PAINT),
        (118, 86, 130, 104, GLASS),
        (121, 104, 127, 108, ENAMEL),
    ],
    "cube1b": [(115, 0, 130, 55, PAINT), (114, 55, 127, 73, GLASS)],
    "cube1c": [(114, 46, 130, 101, PAINT), (0, 92, 14, 111, GLASS)],
    "cube1p": [
        (112, 0, 129, 53, PAINT),
        (112, 53, 124, 70, GLASS),
        (0, 87, 92, 100, TIMBER),
    ],
    "cube2": [
        (122, 0, 129, 31, PAINT),
        (40, 63, 55, 92, PAINT),
        (71, 63, 83, 79, GLASS),
    ],
    "cube2b": [
        (122, 0, 129, 33, PAINT),
        (40, 63, 70, 96, PAINT),
        (85, 63, 109, 80, GLASS),
    ],
    "cube2c": [
        (122, 0, 129, 34, PAINT),
        (40, 63, 54, 92, PAINT),
        (69, 63, 82, 79, GLASS),
        (82, 63, 103, 67, TIMBER),
    ],
    "cube3": [
        (0, 74, 21, 97, PAINT),
        (36, 74, 47, 90, PAINT),
        (47, 74, 56, 89, GLASS),
        (1, 100, 19, 119, GLASS),
    ],
    "dome1": [
        (0, 45, 13, 74, PAINT),
        (21, 45, 31, 82, PAINT),
        (30, 76, 36, 92, PAINT),
        (36, 76, 54, 90, GLASS),
        (112, 113, 121, 119, ENAMEL),
    ],
    "dome2": [
        (116, 0, 129, 67, PAINT),
        (82, 60, 87, 73, PAINT),
        (87, 60, 109, 70, GLASS),
        (119, 103, 129, 112, PAINT),
    ],
    "windmill": [
        (0, 117, 71, 130, TIMBER),
        (72, 0, 88, 29, PAINT),
        (72, 28, 130, 58, TIMBER),
        (116, 38, 121, 48, PAINT),
        (72, 81, 130, 90, TIMBER),
    ],
    "light": [
        (0, 64, 59, 80, ENAMEL),
        (0, 80, 28, 94, GLASS),
        (36, 79, 57, 115, PAINT),
        (126, 0, 130, 74, ENAMEL),
    ],
}

fittings = {
    "ac": (
        ENAMEL,
        [
            (10, 3, 98, 25, METAL),
            (30, 44, 64, 75, METAL),
            (100, 22, 129, 54, METAL),
            (112, 62, 126, 128, METAL),
        ],
    ),
    "awning": (
        MATTE,
        [
            (0, 13, 62, 56, ENAMEL),
            (92, 42, 117, 129, ENAMEL),
            (117, 19, 124, 129, ENAMEL),
        ],
    ),
    "barrel": (
        TIMBER,
        [(0, 3, 115, 16, RUST), (81, 64, 106, 130, RUST), (81, 58, 86, 65, RUST)],
    ),
    "bollard": (
        MATTE,
        [
            (19, 0, 129, 35, RUST),
            (19, 35, 129, 56, METAL),
            (19, 56, 130, 110, STONE),
            (19, 110, 59, 120, METAL),
        ],
    ),
    "chair": (
        PAINT,
        [(0, 0, 130, 12, TIMBER), (42, 12, 85, 51, MATTE), (65, 84, 75, 93, TIMBER)],
    ),
    "crates": (
        MATTE,
        [
            (0, 0, 129, 78, TIMBER),
            (0, 78, 113, 118, TIMBER),
            (59, 118, 114, 130, TIMBER),
            (55, 0, 76, 30, PAINT),
            (54, 52, 95, 79, PAINT),
        ],
    ),
    "kafe": (
        MATTE,
        [
            (69, 26, 130, 81, PAINT),
            (0, 69, 61, 111, PAINT),
            (61, 81, 81, 101, GLASS),
            (55, 101, 83, 108, TIMBER),
            (81, 96, 126, 102, PAINT),
        ],
    ),
    "lamp": (
        ENAMEL,
        [
            (0, 0, 95, 12, STONE),
            (0, 12, 76, 37, STONE),
            (12, 48, 34, 76, GLASS),
            (46, 40, 68, 67, GLASS),
            (42, 72, 65, 100, GLASS),
            (69, 72, 92, 100, GLASS),
            (0, 76, 25, 95, STONE),
            (93, 81, 119, 90, STONE),
        ],
    ),
    "laundry": (
        MATTE,
        [(0, 0, 44, 11, TIMBER), (0, 46, 91, 130, TIMBER), (101, 0, 126, 35, TIMBER)],
    ),
    "parasol": (
        MATTE,
        [(0, 17, 12, 130, TIMBER), (13, 82, 26, 130, METAL), (13, 53, 56, 58, METAL)],
    ),
    "pipes": (
        ENAMEL,
        [
            (31, 23, 74, 35, METAL),
            (96, 102, 117, 127, METAL),
            (22, 35, 31, 129, METAL),
            (67, 9, 81, 22, METAL),
        ],
    ),
    "solar": (METAL, [(4, 100, 38, 129, GLASS), (0, 0, 21, 15, ENAMEL)]),
    "tank": (
        METAL,
        [
            (7, 46, 88, 72, RUST),
            (0, 27, 7, 126, RUST),
            (0, 126, 130, 130, RUST),
            (14, 26, 41, 42, RUST),
        ],
    ),
    "taverna": (
        MATTE,
        [
            (77, 0, 110, 35, TIMBER),
            (77, 35, 125, 73, PAINT),
            (77, 73, 98, 90, STONE),
            (0, 79, 59, 130, PAINT),
            (59, 90, 108, 130, PAINT),
        ],
    ),
    "wire": (
        METAL,
        [
            (0, 7, 62, 130, MATTE),
            (62, 16, 114, 68, RUST),
            (62, 73, 95, 127, ENAMEL),
            (96, 81, 115, 130, ENAMEL),
            (116, 5, 130, 130, MATTE),
        ],
    ),
}
for k in ("outcrop", "rock", "parapet", "rampart", "sblock", "steps", "jar", "pot"):
    fittings[k] = (STONE, [])


def get(j, b, k):
    a = j["accessors"][k]
    v = j["bufferViews"][a["bufferView"]]
    dt = np.dtype(
        {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
    )
    n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    return np.ndarray(
        (a["count"], n),
        dt,
        buffer=b,
        offset=v.get("byteOffset", 0) + a.get("byteOffset", 0),
        strides=(v.get("byteStride", n * dt.itemsize), dt.itemsize),
    )


def read(p):
    buf = bytearray(p.read_bytes())
    end = 20 + struct.unpack_from("<I", buf, 12)[0]
    j = json.loads(buf[20:end])
    return j, memoryview(buf)[end + 8 :], buf


def split(face):
    p = np.arange(face.max() + 1)
    while True:
        f = p[face]
        minimum = f.min(1)
        if (f == minimum[:, None]).all():
            break
        for i in range(3):
            np.minimum.at(p, f[:, i], minimum)
        p = p[p]
    return p[face[:, 0]]


def classify(name, uv, pos, faces, image):
    source = buildings.get(name)
    default, boxes = (STONE, source) if source is not None else fittings[name]
    label = np.full(len(faces), default, dtype="u1")
    mid = uv[faces].mean(1)
    x, y = mid.T * 130
    for x0, y0, x1, y1, finish in boxes:
        mask = (x >= x0) & (x < x1) & (y >= y0) & (y < y1)
        label[mask] = finish
    if name in buildings:
        glass = label == GLASS
        hh, ww = image.shape[:2]
        pixel = np.clip(mid * [ww, hh], 0, [ww - 1, hh - 1]).astype("i4")
        rgb = image[pixel[:, 1], pixel[:, 0]].astype("f4")
        if name == "cube1b":
            label[glass & (rgb[:, 1] > 1.12 * rgb[:, 0])] = PAINT
        if name in ("cube1", "cube1p", "cave1", "cube3"):
            label[glass & (rgb[:, 2] > 1.27 * rgb[:, 0]) & (rgb[:, 2] > 75)] = PAINT
    ids = split(faces)
    a, b, c = pos[faces].transpose(1, 0, 2)
    weights = np.linalg.norm(np.cross(b - a, c - a), axis=1).astype("f8") + 1.0e-12
    score = np.zeros((len(pos), 8), "f8")
    np.add.at(score, (ids, 255 - label), weights)
    winner = np.argmax(score, axis=1)
    uniformity = score.max(1) / np.maximum(score.sum(1), 1.0e-20)
    winner[uniformity < 0.89] = 0
    if name in buildings and name != "light":
        lo = np.full((len(pos), 3), np.inf)
        hi = np.full((len(pos), 3), -np.inf)
        np.minimum.at(lo, ids, pos[faces].min(1))
        np.maximum.at(hi, ids, pos[faces].max(1))
        span = np.sort(hi - lo, axis=1)
        pane = np.zeros(len(pos))
        np.add.at(pane, ids, weights * glass)
        window = pane > 0.76 * np.maximum(score.sum(1), 1e-12)
        winner[window] = 255 - PAINT
        winner[window & (span[:, 0] < 0.06) & (span[:, 1] > 0.18)] = 255 - GLASS
    return (255 - winner[ids]).astype("u1")


def run(path, dest, im):
    name = path.name.split(".")[0]
    j, b, buf = read(path)
    changes = Counter()
    for mesh in j["meshes"]:
        for pr in mesh["primitives"]:
            if pr.get("material", 0) != 0:
                continue
            attrs = pr["attributes"]
            if "COLOR_0" not in attrs:
                continue
            c = get(j, b, attrs["COLOR_0"])
            if c.dtype != np.uint8 or c.shape[1] != 4:
                continue
            faces = get(j, b, pr["indices"]).reshape(-1, 3)
            uv = get(j, b, attrs["TEXCOORD_0"])
            pos = get(j, b, attrs["POSITION"])
            out = classify(name, uv, pos, faces, im)
            groups = split(faces)
            blocked = np.unique(groups[(c[faces, 3] != 255).any(1)])
            ok = ~np.isin(groups, blocked) & (out != MATTE)
            if not ok.any():
                continue
            c[faces[ok], 3] = out[ok, None]
            if not np.all(c[faces[ok], 3] == out[ok, None]):
                raise ValueError(path)
            changes.update(map(int, out[ok]))
    if changes:
        dest.write_bytes(buf)
    return changes


def main(src, dst):
    if src.resolve() == dst.resolve():
        raise ValueError("Keep a separate original directory")
    dst.mkdir(parents=True, exist_ok=True)
    for name in sorted(set(fittings) | set(buildings)):
        path = src / f"{name}.hd.glb"
        if not path.exists():
            continue
        j, b, _ = read(path)
        m = j["materials"][0]["pbrMetallicRoughness"]
        tex = j["textures"][m["baseColorTexture"]["index"]]["source"]
        view = j["bufferViews"][j["images"][tex]["bufferView"]]
        off = view.get("byteOffset", 0)
        im = np.array(Image.open(io.BytesIO(b[off : off + view["byteLength"]])).convert("RGB"))
        for f in [path, *sorted(src.glob(f"{name}.hd.lod*.glb"))]:
            result = run(f, dst / f.name, im)
            if f == path:
                print(name, dict(result), flush=True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
