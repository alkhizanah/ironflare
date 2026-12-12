"""Bake the outfit finish into spare COLOR_0 alpha on the shipped skinned LODs.

The equipment mask's green region contains the helmet, plates and equipment.
The red uniform region and blue hand/boot region remain matte. Texture samples
at triangle centres avoid sampling the padding just outside UV islands.
"""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image


def attribute(doc, data, start, index, components, dtype):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    width = np.dtype(dtype).itemsize
    offset = start + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return np.ndarray((accessor["count"], components), dtype, buffer=data,
                      offset=offset, strides=(view.get("byteStride", components * width), width))


def bake(path, zones):
    data = bytearray(path.read_bytes())
    json_size, = struct.unpack_from("<I", data, 12)
    doc = json.loads(data[20:20 + json_size])
    start = 28 + json_size
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            indices = primitive["indices"]
            color_acc = doc["accessors"][attrs["COLOR_0"]]
            assert color_acc["type"] == "VEC4" and color_acc["componentType"] == 5123 and color_acc["normalized"]
            assert doc["accessors"][attrs["TEXCOORD_0"]]["componentType"] == 5126
            assert primitive.get("mode", 4) == 4
            index_type = {5121: "u1", 5123: "<u2", 5125: "<u4"}[doc["accessors"][indices]["componentType"]]
            tris = attribute(doc, data, start, indices, 1, index_type).reshape(-1, 3)
            uv = attribute(doc, data, start, attrs["TEXCOORD_0"], 2, "<f4")
            colors = attribute(doc, data, start, attrs["COLOR_0"], 4, "<u2")
            xy = np.clip(uv[tris].mean(axis=1), 0, 1)
            height, width = zones.shape
            x = np.minimum((xy[:, 0] * width).astype(int), width - 1)
            y = np.minimum((xy[:, 1] * height).astype(int), height - 1)
            weights = zones[y, x]
            total = np.bincount(tris.ravel(), minlength=len(colors))
            finish = np.bincount(tris.ravel(), weights=weights.repeat(3), minlength=len(colors))
            # Quantise to the renderer's RGBA8 vertex representation.
            alpha = 255 - np.rint(128 * finish / np.maximum(total, 1)).astype(np.uint16)
            colors[:, 3] = alpha * 257
    if data != path.read_bytes():
        path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    for mask in sorted(root.glob("*.mask.png")):
        name = mask.name.removesuffix(".mask.png")
        rgb = np.asarray(Image.open(mask).convert("RGB"), dtype=np.float32) / 255
        zones = rgb[:, :, 1] * (1 - np.maximum(rgb[:, :, 0], rgb[:, :, 2]))
        for suffix in ("", ".lod1", ".lod2", ".lod3"):
            bake(root / f"{name}{suffix}.glb", zones)
