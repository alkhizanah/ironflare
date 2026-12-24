import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

names, sys.argv = sys.argv[1:], sys.argv[:1]

import gunnear
import meshlod as ml
import numpy as np

TARGET = int(os.environ.get("SHORT_TARGET", "5000"))
KINDS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}


def source(stem):
    for tail in (".vm12.phone.glb", ".vm12.glb", ".phone.glb", ".glb"):
        if os.path.exists(stem + tail):
            return stem + tail


def parts(doc):
    for node in doc["nodes"]:
        if "mesh" in node:
            yield from doc["meshes"][node["mesh"]]["primitives"]


def process(stem):
    path = source(stem)
    doc, blob = ml.read_glb(path)
    prims = list(parts(doc))
    total = sum(doc["accessors"][p["indices"]]["count"] for p in prims) // 3
    out = [struct.pack("<I", len(prims))]
    kept = 0

    if total <= TARGET * 1.1:
        print(os.path.basename(path), total, "kept")

        return

    for prim in prims:
        at = prim["attributes"]
        pos = np.ascontiguousarray(ml.accessor(doc, blob, at["POSITION"])[:, :3], np.float32)
        nrm = np.ascontiguousarray(ml.accessor(doc, blob, at["NORMAL"])[:, :3], np.float32)
        uv = np.ascontiguousarray(ml.accessor(doc, blob, at["TEXCOORD_0"])[:, :2], np.float32) if "TEXCOORD_0" in at else np.zeros((len(pos), 2), np.float32)
        view = doc["accessors"][prim["indices"]]
        buffer = doc["bufferViews"][view["bufferView"]]
        start = buffer.get("byteOffset", 0) + view.get("byteOffset", 0)
        idx = np.ascontiguousarray(np.frombuffer(blob, KINDS[view["componentType"]], view["count"], start), np.uint32)
        share = max(int(len(idx) / 3 * TARGET / total), 24) * 3
        short = gunnear.reduce(pos, nrm, uv, idx, min(share, len(idx)))

        if len(short) == 0:
            short = idx

        out.append(struct.pack("<II", len(pos), len(short)) + short.astype("<u2").tobytes())
        kept += len(short) // 3

    with open(stem + ".short", "wb") as file:
        file.write(b"".join(out))

    print(os.path.basename(path), total, "short", kept)


for name in names:
    process(name[:-4] if name.endswith(".glb") else name)
