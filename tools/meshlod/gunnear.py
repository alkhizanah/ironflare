import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import meshlod as ml
import numpy as np

TARGET = int(os.environ.get("NEAR_TARGET", "8500"))
ABOVE = TARGET + int(os.environ.get("NEAR_MARGIN", "1000"))
SUFFIX = os.environ.get("NEAR_SUFFIX", "near")
UV_WEIGHT = 20.0
NORMAL_WEIGHT = 0.5
PROTECT_BIT = 2


def simplify(pos, attrs, weights, idx, target, lock, options):
    out = np.zeros(len(idx), np.uint32)
    result = ml.ctypes.c_float(0)
    n = ml.LIB.meshopt_simplifyWithAttributes(
        ml.ptr(out, ml.U32P), ml.ptr(idx, ml.U32P), len(idx), ml.ptr(pos, ml.F32P), len(pos), 12,
        ml.ptr(attrs, ml.F32P), attrs.shape[1] * 4, ml.ptr(weights, ml.F32P), attrs.shape[1],
        lock.ctypes.data if lock is not None else None, int(target), ml.ctypes.c_float(1.0), options, ml.ctypes.pointer(result),
    )

    return out[:n].copy()


def seams(pos, uv):
    _, place = np.unique(np.round(pos * 1e5).astype(np.int64), axis=0, return_inverse=True)
    place = place.reshape(-1)
    high = np.full((place.max() + 1, 2), -1e9)
    low = np.full((place.max() + 1, 2), 1e9)
    np.maximum.at(high, place, uv)
    np.minimum.at(low, place, uv)

    return ((high - low).max(1) > 1e-4)[place]


def reduce(pos, nrm, uv, idx, target):
    attrs = np.ascontiguousarray(np.hstack([nrm * NORMAL_WEIGHT, uv * UV_WEIGHT]), np.float32)
    weights = np.ones(attrs.shape[1], np.float32)
    lock = np.ascontiguousarray(seams(pos, uv) * PROTECT_BIT, np.uint8)
    options = ml.ERROR_ABSOLUTE | ml.PERMISSIVE
    out = simplify(pos, attrs, weights, idx, target, lock, options)

    if len(out) > target * 1.1:
        out = simplify(pos, attrs, weights, idx, target, None, options)

    return out


def process(path):
    doc, blob = ml.read_glb(path)
    prims = [p for m in doc["meshes"] for p in m["primitives"]]
    total = sum(doc["accessors"][p["indices"]]["count"] for p in prims) // 3

    if total <= ABOVE:
        print(os.path.basename(path), total, "kept")

        return

    chunk = bytearray()
    views = []
    accessors = []
    kept = 0

    def add(array, kind, component, target, bounds=False):
        data = array.tobytes()

        while len(chunk) % 4:
            chunk.append(0)

        views.append({"buffer": 0, "byteOffset": len(chunk), "byteLength": len(data), "target": target})
        chunk.extend(data)
        entry = {"bufferView": len(views) - 1, "componentType": component, "count": len(array), "type": kind}

        if bounds:
            entry["min"] = array.min(0).tolist()
            entry["max"] = array.max(0).tolist()

        accessors.append(entry)

        return len(accessors) - 1

    for prim in prims:
        attributes = prim["attributes"]
        pos = np.ascontiguousarray(ml.accessor(doc, blob, attributes["POSITION"])[:, :3], np.float32)
        nrm = np.ascontiguousarray(ml.accessor(doc, blob, attributes["NORMAL"])[:, :3], np.float32)
        uv = np.ascontiguousarray(ml.accessor(doc, blob, attributes["TEXCOORD_0"])[:, :2], np.float32) if "TEXCOORD_0" in attributes else np.zeros((len(pos), 2), np.float32)
        view = doc["accessors"][prim["indices"]]
        buffer = doc["bufferViews"][view["bufferView"]]
        kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[view["componentType"]]
        start = buffer.get("byteOffset", 0) + view.get("byteOffset", 0)
        idx = np.ascontiguousarray(np.frombuffer(blob, kind, view["count"], start), np.uint32)
        share = max(int(len(idx) / 3 * TARGET / total), 24) * 3
        out = reduce(pos, nrm, uv, idx, min(share, len(idx)))

        if len(out) == 0:
            out = idx

        used, local = np.unique(out, return_inverse=True)
        local = local.reshape(-1)

        if len(used) > 65535:
            raise SystemExit(f"{path}: too many vertices")

        fresh = {"POSITION": add(pos[used], "VEC3", 5126, 34962, True), "NORMAL": add(nrm[used], "VEC3", 5126, 34962)}

        if "TEXCOORD_0" in attributes:
            fresh["TEXCOORD_0"] = add(uv[used], "VEC2", 5126, 34962)

        prim["attributes"] = fresh
        prim["indices"] = add(local.astype(np.uint16), "SCALAR", 5123, 34963)
        kept += len(local) // 3

    for material in doc.get("materials", []):
        for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            material.pop(key, None)

        pbr = material.get("pbrMetallicRoughness", {})
        pbr.pop("baseColorTexture", None)
        pbr.pop("metallicRoughnessTexture", None)
        material.pop("extensions", None)

    for key in ("images", "textures", "samplers", "animations", "skins", "extensionsUsed", "extensionsRequired"):
        doc.pop(key, None)

    while len(chunk) % 4:
        chunk.append(0)

    doc["accessors"] = accessors
    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(chunk)}]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    with open(f"{path[:-4]}.{SUFFIX}.glb", "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(chunk)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(chunk), 0x004E4942) + bytes(chunk))

    print(os.path.basename(path), total, SUFFIX, kept)


for p in sys.argv[1:]:
    process(p)
