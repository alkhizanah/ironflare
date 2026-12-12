import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import meshlod as ml
import numpy as np

PLACES = {"POSITION": 1e6, "NORMAL": 500.0, "TEXCOORD_0": 4096.0}
FORMS = {"POSITION": "VEC3", "NORMAL": "VEC3", "TEXCOORD_0": "VEC2"}


def process(path):
    doc, blob = ml.read_glb(path)
    prims = [p for m in doc["meshes"] for p in m["primitives"]]

    if any(set(p["attributes"]) - set(PLACES) for p in prims):
        print(os.path.basename(path), "skipped")

        return

    chunk = bytearray()
    views = []
    accessors = []
    before = 0
    after = 0

    def view(data, target=None):
        while len(chunk) % 4:
            chunk.append(0)

        entry = {"buffer": 0, "byteOffset": len(chunk), "byteLength": len(data)}

        if target:
            entry["target"] = target

        views.append(entry)
        chunk.extend(data)

        return len(views) - 1

    def add(array, kind, component, target, bounds=False):
        entry = {"bufferView": view(array.tobytes(), target), "componentType": component, "count": len(array), "type": kind}

        if bounds:
            entry["min"] = array.min(0).tolist()
            entry["max"] = array.max(0).tolist()

        accessors.append(entry)

        return len(accessors) - 1

    for prim in prims:
        data = {name: np.ascontiguousarray(ml.accessor(doc, blob, at), np.float32) for name, at in prim["attributes"].items()}
        info = doc["accessors"][prim["indices"]]
        source = doc["bufferViews"][info["bufferView"]]
        kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[info["componentType"]]
        idx = np.frombuffer(blob, kind, info["count"], source.get("byteOffset", 0) + info.get("byteOffset", 0)).astype(np.int64)
        key = np.hstack([np.round(data[name] * PLACES[name]) for name in data]).astype(np.int64)
        _, first, same = np.unique(key, axis=0, return_index=True, return_inverse=True)
        merged = same.reshape(-1)[idx]
        used, order = np.unique(merged, return_index=True)
        used = used[np.argsort(order)]
        slot = np.zeros(len(first), np.int64)
        slot[used] = np.arange(len(used))
        local = np.ascontiguousarray(slot[merged], np.uint32)
        packed = np.zeros_like(local)
        ml.LIB.meshopt_optimizeVertexCache(ml.ptr(packed, ml.U32P), ml.ptr(local, ml.U32P), len(local), len(used))
        flow, order = np.unique(packed, return_index=True)
        flow = flow[np.argsort(order)]
        back = np.zeros(len(used), np.int64)
        back[flow] = np.arange(len(flow))
        keep = first[used][flow]

        if len(keep) > 65535:
            raise SystemExit(f"{path}: too many vertices")

        before += len(data["POSITION"])
        after += len(keep)
        prim["attributes"] = {name: add(data[name][keep], FORMS[name], 5126, 34962, name == "POSITION") for name in data}
        prim["indices"] = add(back[packed].astype(np.uint16), "SCALAR", 5123, 34963)

    for image in doc.get("images", []):
        source = doc["bufferViews"][image["bufferView"]]
        start = source.get("byteOffset", 0)
        image["bufferView"] = view(bytes(blob[start : start + source["byteLength"]]))

    while len(chunk) % 4:
        chunk.append(0)

    doc["accessors"] = accessors
    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(chunk)}]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(chunk)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(chunk), 0x004E4942) + bytes(chunk))

    print(os.path.basename(path), "verts", before, "->", after)


for p in sys.argv[1:]:
    process(p)
