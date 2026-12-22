import json
import struct
from pathlib import Path

import numpy as np


def turn(a):
    return np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype(np.float32)


def write(path, name, v, n, uv, f, image, mime="image/jpeg"):
    blob, views, accessors = b"", [], []

    def put(raw, target=None):
        nonlocal blob
        blob += b"\0" * (-len(blob) % 4)
        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw)}

        if target:
            view["target"] = target

        views.append(view)
        blob += raw

        return len(views) - 1

    def attribute(a, kind):
        entry = {"bufferView": put(a.tobytes(), 34962), "componentType": 5126, "count": len(a), "type": kind}

        if kind == "VEC3":
            entry |= {"min": a.min(0).tolist(), "max": a.max(0).tolist()}

        accessors.append(entry)

        return len(accessors) - 1

    flat = np.ascontiguousarray(np.column_stack([uv[:, 0], 1 - uv[:, 1]]), np.float32)
    attributes = {"POSITION": attribute(turn(v), "VEC3"), "NORMAL": attribute(turn(n), "VEC3"), "TEXCOORD_0": attribute(flat, "VEC2")}
    small = len(v) < 65536
    index = f.astype(np.uint16 if small else np.uint32).ravel()
    accessors.append({"bufferView": put(index.tobytes(), 34963), "componentType": 5123 if small else 5125, "count": len(index), "type": "SCALAR"})
    material = {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 0.85}}
    doc = {
        "asset": {"version": "2.0", "generator": "ironflare multiview"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{"attributes": attributes, "indices": len(accessors) - 1, "material": 0}]}],
        "materials": [material],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987}],
        "images": [{"bufferView": put(image), "mimeType": mime}],
        "accessors": accessors,
        "bufferViews": views,
    }
    blob += b"\0" * (-len(blob) % 4)
    doc["buffers"] = [{"byteLength": len(blob)}]
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    body = struct.pack("<II", len(head), 0x4E4F534A) + head + struct.pack("<II", len(blob), 0x004E4942) + blob
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)
