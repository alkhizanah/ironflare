import json
import struct

import numpy as np


def write_glb(path, positions, normals, colours, uvs, indices, image=None, mime=None, alpha=False):
    pos = np.array([(p[0], p[2], -p[1]) for p in positions], np.float32)
    nrm = np.array([(n[0], n[2], -n[1]) for n in normals], np.float32)
    col = np.clip(np.array(colours, np.float32) * 255 + 0.5, 0, 255).astype(np.uint8)

    if col.shape[1] == 3:
        col = np.concatenate([col, np.full((len(col), 1), 255, np.uint8)], 1)

    uv = np.array(uvs, np.float32)
    big = len(pos) > 65535
    idx = np.array(indices, np.uint32 if big else np.uint16)
    chunks = [pos.tobytes(), nrm.tobytes(), uv.tobytes(), col.tobytes(), idx.tobytes()]
    views = []
    blob = b""

    for c in chunks:
        while len(blob) % 4:
            blob += b"\0"

        views.append((len(blob), len(c)))
        blob += c

    material = {"pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 1.0}, "doubleSided": False}
    doc = {
        "asset": {"version": "2.0", "generator": "ironflare frontier"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "materials": [material],
        "bufferViews": [],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": pos.min(0).tolist(), "max": pos.max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(pos), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": len(pos), "type": "VEC2"},
            {"bufferView": 3, "componentType": 5121, "normalized": True, "count": len(pos), "type": "VEC4"},
            {"bufferView": 4, "componentType": 5125 if big else 5123, "count": len(idx), "type": "SCALAR"},
        ],
    }

    for k, (off, size) in enumerate(views):
        view = {"buffer": 0, "byteOffset": off, "byteLength": size}

        if k < 4:
            view["target"] = 34962
        else:
            view["target"] = 34963

        doc["bufferViews"].append(view)

    if image is not None:
        while len(blob) % 4:
            blob += b"\0"

        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(image)})
        blob += image
        doc["images"] = [{"bufferView": len(doc["bufferViews"]) - 1, "mimeType": mime}]
        doc["textures"] = [{"source": 0}]
        material["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}

        if alpha:
            material["alphaMode"] = "MASK"
            material["alphaCutoff"] = 0.45

    while len(blob) % 4:
        blob += b"\0"

    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 12 + 8 + len(js) + 8 + len(blob)

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
