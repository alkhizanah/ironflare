"""Shade leaf sprays without touching shared Japan kit geometry or atlases.

Run with a pristine props/japan input folder, output directory, and textures/plants.png.
"""

import argparse
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

from forest_canopy import unit, visibility

SPECIES = {
    "cherry": (0.44, 0.38, [1.0, 0.97, 0.98], [0.02, 0.03, 0.041]),
    "maple": (0.41, 0.37, [1.0, 1.03, 0.98], [0.02, 0.17, 0.09]),
    "tree": (0.47, 0.38, [0.76, 0.89, 0.89], [0.18, 0.07, -0.06]),
    "olive": (0.34, 0.24, [0.96, 1.0, 0.93], [0.065, 0.055, -0.025]),
    "potted": (0.36, 0.26, [1.0, 1.0, 0.93], [0.074, 0.035, -0.047]),
}


def shade(source, output, sheet):
    raw = bytearray(source.read_bytes())
    allowed = bytearray(len(raw))
    k = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + k])

    def attr(ix, buffer=raw):
        acc = doc["accessors"][ix]
        v = doc["bufferViews"][acc["bufferView"]]
        dtype = np.dtype(
            {
                5126: "<f4",
                5120: "i1",
                5121: "u1",
                5122: "<i2",
                5123: "<u2",
                5125: "<u4",
            }[acc["componentType"]]
        )
        width = {"VEC3": 3, "VEC2": 2, "VEC4": 4, "SCALAR": 1}[acc["type"]]
        return np.ndarray(
            (acc["count"], width),
            buffer=buffer,
            dtype=dtype,
            offset=k + 28 + v["byteOffset"] + acc.get("byteOffset", 0),
            strides=(v.get("byteStride", width * dtype.itemsize), dtype.itemsize),
        )

    part = doc["meshes"][0]["primitives"][-1]
    assert doc["materials"][part["material"]]["alphaMode"] == "MASK"
    a = part["attributes"]
    p, n, uv, col = [
        attr(a[x]) for x in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")
    ]
    faces = attr(part["indices"]).reshape(-1, 3)
    if "images" in doc:
        view = doc["bufferViews"][doc["images"][0]["bufferView"]]
        start = k + 28 + view["byteOffset"]
        im = Image.open(io.BytesIO(raw[start : start + view["byteLength"]]))
        mask = uv[:, 0] > 0.225
    else:
        assert doc["materials"][part["material"]]["name"] == "plants"
        im = Image.open(sheet)
        uv = uv.astype(float) / 65535
        mask = uv[:, 1] < 0.3
    assert np.all(mask[faces].any(1) == mask[faces].all(1))
    idx = np.cumsum(mask) - 1
    tris = idx[faces[mask[faces].all(1)]]
    sky, drift = visibility(
        p[mask].astype(float), tris, uv[mask], np.array(im.convert("RGBA"))[:, :, 3]
    )
    bend, contrast, base, warm = SPECIES[source.stem]
    old = unit(n[mask].astype(float))
    side = unit(drift + [0, 0.36, 0])
    side -= old * np.minimum((side * old).sum(1, keepdims=True), 0)
    normals = unit((1 - bend) * old + bend * side)
    n[mask] = normals if n.dtype.kind == "f" else np.rint(normals * 127)
    gain = 1 + contrast * (sky - 0.57)
    tint = np.array(base) + (sky - 0.46) * np.array(warm)
    col[mask, :3] = np.rint(col[mask, :3] * gain * tint).clip(0, 255)
    for key in ("NORMAL", "COLOR_0"):
        target = attr(a[key], allowed).view("u1")
        target[mask, : 3 * attr(a[key]).itemsize] = 255
    diff = np.frombuffer(raw, dtype="u1") != np.frombuffer(
        source.read_bytes(), dtype="u1"
    )
    assert diff.any() and np.all(np.frombuffer(allowed, dtype="u1")[diff] == 255)
    assert np.min((unit(n[mask].astype(float)) * old).sum(1)) > 0.70
    output.write_bytes(raw)
    print(source.name, len(tris), mask.sum(), diff.sum())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("sheet", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate staging directory")
    args.output.mkdir(exist_ok=True, parents=True)
    for plant in SPECIES:
        filename = plant + ".glb"
        shade(args.source / filename, args.output / filename, args.sheet)
