import json
from pathlib import Path

import numpy as np

COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def accessor(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    dtype = COMPONENT[acc["componentType"]]
    width = WIDTH[acc["type"]]
    size = np.dtype(dtype).itemsize * width
    stride = view.get("byteStride", 0) or size
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    raw = np.frombuffer(blob, dtype=np.uint8, count=stride * (acc["count"] - 1) + size, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(acc["count"], stride), strides=(stride, 1))

    return np.ascontiguousarray(rows[:, :size]).view(dtype).reshape(acc["count"], width)


def node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T

    t = np.eye(4)
    t[:3, 3] = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    s = np.diag(node.get("scale", [1, 1, 1]))
    m = np.eye(4)
    m[:3, :3] = r @ s

    return t @ m


def load(path):
    path = Path(path)
    doc = json.loads(path.read_text())
    blob = (path.parent / doc["buffers"][0]["uri"]).read_bytes()
    images = [path.parent / im["uri"] for im in doc.get("images", [])]
    textures = []

    for mat in doc["materials"]:
        tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        textures.append(images[doc["textures"][tex["index"]]["source"]] if tex else None)

    parts = []
    stack = [(i, np.eye(4)) for i in doc["scenes"][doc.get("scene", 0)]["nodes"]]

    while stack:
        index, parent = stack.pop()
        node = doc["nodes"][index]
        world = parent @ node_matrix(node)

        if "mesh" in node:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                pos = accessor(doc, blob, prim["attributes"]["POSITION"]).astype(np.float64)
                pos = pos @ world[:3, :3].T + world[:3, 3]
                uv = accessor(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float32)
                idx = accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
                parts.append({"pos": pos, "uv": uv, "idx": idx, "material": prim.get("material", 0)})

        for child in node.get("children", []):
            stack.append((child, world))

    return parts, textures


def normalized(path, scale, centre=None):
    parts, textures = load(path)
    allpos = np.concatenate([p["pos"] for p in parts])
    lower = allpos.min(0)
    upper = allpos.max(0)

    if centre is None:
        centre = (lower + upper) * 0.5
        centre[1] = lower[1]

    for p in parts:
        p["pos"] = ((p["pos"] - centre) * scale).astype(np.float32)

    return parts, textures, centre
