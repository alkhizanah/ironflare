import argparse
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "suburb"))
from clean_walls import Model

SEGMENTS = 16
WIDE = np.array([1.5, 1.42])
PROFILE = ((1.1, -0.14), (1.0, 0.05), (0.89, 0.34), (0.8, 0.62), (0.715, 0.9), (0.63, 1.14), (0.54, 1.33), (0.42, 1.46), (0.27, 1.54), (0.13, 1.57))
PEAK = 1.58
CAP = 6
RUST = np.array([0.74, 0.66, 0.62])
RUST_LAYER = 54
RIDGE = np.array([122.0, 107.0, 88.0])
GULLY = np.array([62.0, 50.0, 38.0])
GRAIN_LAYER = 36
TILE = 0.62


def unit(rows):
    return rows / np.maximum(np.linalg.norm(rows, axis=-1, keepdims=True), 1e-9)


def ridge(angle, drift):
    turn = angle + 0.22 * drift

    return 0.65 * (1 - 2 * np.abs(np.sin(3.5 * turn + 0.4))) + 0.35 * np.sin(3 * turn + 4.0)


def rings():
    roll = np.random.default_rng(23)
    grid = np.zeros((len(PROFILE), SEGMENTS, 3))

    for row, (reach, height) in enumerate(PROFILE):
        angle = math.tau * (np.arange(SEGMENTS) + 0.5 * (row % 2) + 0.24 * (roll.random(SEGMENTS) - 0.5)) / SEGMENTS
        body = min(1, max(0, (len(PROFILE) - row) / 5))
        wide = reach * (1 + 0.13 * body * ridge(angle, height) + 0.06 * body * (roll.random(SEGMENTS) - 0.5))
        lift = height + 0.09 * (roll.random(SEGMENTS) - 0.5) * (row > 0)
        grid[row] = np.stack([wide * np.cos(angle) * WIDE[0], np.minimum(lift, PEAK), wide * np.sin(angle) * WIDE[1]], axis=1)

    return grid


def heap():
    grid = rings()
    flat = [*grid.reshape(-1, 3), np.array([0.03, PEAK, -0.02])]
    faces = []

    for row in range(len(PROFILE) - 1):
        for i in range(SEGMENTS):
            j = (i + 1) % SEGMENTS
            a, b, c, d = row * SEGMENTS + i, row * SEGMENTS + j, (row + 1) * SEGMENTS + i, (row + 1) * SEGMENTS + j
            faces += [(row, i, (a, c, d)), (row, i, (a, d, b))] if row % 2 else [(row, i, (a, c, b)), (row, i, (b, c, d))]

    last = (len(PROFILE) - 1) * SEGMENTS
    faces += [(len(PROFILE) - 1, i, (last + i, len(flat) - 1, last + (i + 1) % SEGMENTS)) for i in range(SEGMENTS)]
    at = np.array(flat)
    own = np.array([np.cross(at[t[1]] - at[t[0]], at[t[2]] - at[t[0]]) for _, _, t in faces])
    smooth = np.zeros_like(at)

    for (_, _, corners), face in zip(faces, own):
        for corner in corners:
            smooth[corner] += face

    smooth = unit(smooth)
    keys, pos, normal, uv, rgb, tri = {}, [], [], [], [], []

    for (row, slot, corners), face in zip(faces, unit(own)):
        chart = -1 if row >= CAP else slot // 4
        middle = math.tau * (chart * 4 + 2) / SEGMENTS

        for corner in corners:
            key = (corner, chart)

            if key not in keys:
                place = at[corner]
                angle = math.atan2(place[2], place[0])
                crest = np.clip(0.5 + 0.62 * ridge(angle, place[1]), 0, 1) if row < CAP - 1 else 0.62
                low = np.clip(place[1] / PEAK, 0, 1)
                keys[key] = len(pos)
                pos.append(place)
                normal.append(smooth[corner] * 0.45)
                turn = (angle - middle + math.pi) % math.tau - math.pi
                uv.append(np.array([place[0], place[2]]) * TILE if chart < 0 else np.array([turn * 1.25 + chart * 0.37, -place[1] * 0.55 + chart * 0.61]) * TILE)
                rgb.append((*np.clip((GULLY + (RIDGE - GULLY) * (0.25 + 0.75 * crest)) * (0.86 + 0.22 * low), 0, 255), GRAIN_LAYER / 64 * 255))

            normal[keys[key]] = normal[keys[key]] + face * 0.25
            tri.append(keys[key])

    return packed(np.array(pos, np.float32), unit(np.array(normal)).astype(np.float32), np.array(uv, np.float32), np.rint(rgb).astype(np.uint8), np.array(tri, np.uint16))


def packed(pos, normal, uv, colour, tri):
    streams = [(pos, "VEC3", 5126), (normal, "VEC3", 5126), (uv, "VEC2", 5126), (colour, "VEC4", 5121), (tri, "SCALAR", 5123)]
    blob, views, accessors = b"", [], []

    for data, kind, code in streams:
        raw = data.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": 34963 if kind == "SCALAR" else 34962})
        accessors.append({"bufferView": len(accessors), "componentType": code, "count": len(data), "type": kind})
        blob += raw + bytes(-len(raw) % 4)

    accessors[0] |= {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}
    accessors[3]["normalized"] = True
    doc = {
        "asset": {"version": "2.0", "generator": "dronefire construction kit"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "materials": [{"name": "kit", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": views,
        "accessors": accessors,
    }
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)

    return struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob


def rust(model):
    rgb = model.rgb()
    part = model.layer == RUST_LAYER
    rgb[part] *= RUST
    model.store(rgb, model.layer)

    return model.data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    for name, change in (("spoil", lambda _: heap()), ("pilewall", rust)):
        for path in [args.source / f"{name}.glb", *sorted(args.source.glob(f"{name}.lod*.glb"))]:
            model = Model(path)
            (args.output / path.name).write_bytes(change(model))


if __name__ == "__main__":
    main()
