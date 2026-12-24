#!/usr/bin/env python3
import ctypes
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np

WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
TYPE = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}
GUNS = {
    "strike_tank": {"at": (0.055, 0.37, -1.6), "take": lambda lo, hi: lo[2] < -2.2 and lo[0] > -0.6 and hi[0] < 0.6},
    "strike_tank2": {"at": (0.01, 0.36, -1.92), ".lod1": 180, "take": lambda lo, hi: lo[2] < -2.2 and lo[0] > -0.6 and hi[0] < 0.6},
    "strike_aa": {"at": (0.0, 0.92, 0.12), "take": lambda lo, hi: lo[1] > 0.68 and lo[0] > -0.345 and hi[0] < 0.345},
}


def read(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]

    return json.loads(data[20:20 + n]), data[28 + n:]


def column(doc, blob, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    kind = np.dtype(TYPE[a["componentType"]])
    width = WIDTH[a["type"]]
    stride = v.get("byteStride", kind.itemsize * width)
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)

    return np.ndarray((a["count"], width), kind, blob, start, (stride, kind.itemsize)).copy()


def islands(points, tris):
    _, key = np.unique((points / 0.002).round().astype(int), axis=0, return_inverse=True)
    key = key.ravel()
    parent = list(range(key.max() + 1))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]

        return x

    for a, b, c in key[tris]:
        parent[find(a)] = find(b)
        parent[find(a)] = find(c)

    return np.array([find(a) for a in key[tris[:, 0]]])


def trim(doc, blob, picks, target):
    lib = ctypes.CDLL(os.path.expanduser(os.environ.get("MESHOPT_LIB", "~/.cache/battle/libmeshopt.so")))
    floats = ctypes.POINTER(ctypes.c_float)
    ints = ctypes.POINTER(ctypes.c_uint)
    size = ctypes.c_size_t
    lib.meshopt_simplifyWithAttributes.restype = size
    lib.meshopt_simplifyWithAttributes.argtypes = [ints, ints, size, floats, size, size, floats, size, floats, size, ctypes.c_void_p, size, ctypes.c_float, ctypes.c_uint, floats]
    total = sum(len(t) for _, t in picks)
    out = []

    for prim, tris in picks:
        goal = int(target * len(tris) / total)

        if len(tris) <= max(goal, 2):
            out.append((prim, tris))

            continue

        points = column(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
        normals = column(doc, blob, prim["attributes"]["NORMAL"]).astype(np.float32)
        uvs = column(doc, blob, prim["attributes"]["TEXCOORD_0"]).astype(np.float32)
        extra = np.ascontiguousarray(np.concatenate((normals, uvs), 1), np.float32)
        weights = np.array((0.15, 0.15, 0.15, 0.5, 0.5), np.float32)
        source = np.ascontiguousarray(tris.ravel(), np.uint32)
        result = np.zeros(len(source), np.uint32)
        error = ctypes.c_float(0)
        n = lib.meshopt_simplifyWithAttributes(result.ctypes.data_as(ints), source.ctypes.data_as(ints), len(source), points.ctypes.data_as(floats), len(points), 12, extra.ctypes.data_as(floats), 20, weights.ctypes.data_as(floats), 5, None, goal * 3, ctypes.c_float(1.0), 1 << 5, ctypes.pointer(error))
        out.append((prim, result[:n].astype(int).reshape(-1, 3)))

    return out


def write(path, doc, blob, groups, name, pictures):
    out = bytearray()
    views = []
    accessors = []

    def view(payload, extra):
        out.extend(b"\0" * (-len(out) % 4))
        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(payload), **extra})
        out.extend(payload)

        return len(views) - 1

    new = json.loads(json.dumps(doc))

    if pictures:
        for image in new.get("images", []):
            v = doc["bufferViews"][image["bufferView"]]
            start = v.get("byteOffset", 0)
            image["bufferView"] = view(blob[start:start + v["byteLength"]], {})
    else:
        for key in ("images", "textures", "samplers"):
            new.pop(key, None)

        for material in new["materials"]:
            for holder in (material, material.get("pbrMetallicRoughness", {})):
                for key in [k for k in holder if k.endswith("Texture")]:
                    del holder[key]

    meshes = [[] for _ in groups]

    for prims, shift, prim, tris in [(meshes[k], shift, *pick) for k, (picks, shift) in enumerate(groups) for pick in picks]:
        if not len(tris):
            continue

        used, flat = np.unique(tris, return_inverse=True)
        attributes = {}

        for key, i in prim["attributes"].items():
            rows = column(doc, blob, i)[used]

            if key == "POSITION":
                rows = rows - np.array(shift, rows.dtype)

            source = doc["accessors"][i]
            entry = {"bufferView": view(rows.tobytes(), {"target": 34962}), "componentType": source["componentType"], "count": len(rows), "type": source["type"]}

            if source.get("normalized"):
                entry["normalized"] = True

            if key == "POSITION":
                entry.update(min=rows.min(0).tolist(), max=rows.max(0).tolist())

            accessors.append(entry)
            attributes[key] = len(accessors) - 1

        kind = 5123 if len(used) < 65536 else 5125
        rows = flat.ravel().astype(TYPE[kind])
        accessors.append({"bufferView": view(rows.tobytes(), {"target": 34963}), "componentType": kind, "count": len(rows), "type": "SCALAR"})
        prims.append({**prim, "attributes": attributes, "indices": len(accessors) - 1})

    out.extend(b"\0" * (-len(out) % 4))
    new.update(bufferViews=views, accessors=accessors, buffers=[{"byteLength": len(out)}], meshes=[{"primitives": prims} for prims in meshes], nodes=[{"name": f"{name}{k or ''}", "mesh": k} for k in range(len(groups))], scenes=[{"nodes": list(range(len(groups)))}], scene=0)
    head = json.dumps(new, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(out)) + struct.pack("<II", len(head), 0x4E4F534A) + head + struct.pack("<II", len(out), 0x004E4942) + bytes(out))


def main(source, target):
    for car, rule in GUNS.items():
        full = None

        for level in ("", ".lod1", ".lod2"):
            doc, blob = read(Path(source) / car / f"turret{level}.glb")
            keep = []
            gun = []

            if len(doc["meshes"]) != 1 or len(doc["nodes"]) != 1:
                sys.exit(f"{car}: one node with one mesh is expected")

            for prim in doc["meshes"][0]["primitives"]:
                points = column(doc, blob, prim["attributes"]["POSITION"])
                tris = column(doc, blob, prim["indices"]).ravel().astype(int).reshape(-1, 3)
                island = islands(points, tris)
                mask = np.zeros(len(tris), bool)

                for i in np.unique(island):
                    own = island == i
                    corners = points[tris[own].ravel()]
                    mask[own] = rule["take"](corners.min(0), corners.max(0))

                keep.append((prim, tris[~mask]))
                gun.append((prim, tris[mask]))

            budget = sum(len(t) for _, t in keep) + sum(len(t) for _, t in gun)

            if full is None:
                full = (doc, blob, gun)
                body = (doc, blob, keep)
                gun_doc, gun_blob = doc, blob
            else:
                room = max(sum(len(t) for _, t in gun), rule.get(level, 0))
                gun_doc, gun_blob = full[0], full[1]
                gun = trim(*full, room)

                if budget - room < sum(len(t) for _, t in keep):
                    keep = trim(*body, budget - room)
                    doc, blob = body[0], body[1]

            out = Path(target) / car
            write(out / f"turret{level}.glb", doc, blob, [(keep, (0, 0, 0))], f"turret{level}", not level)
            write(out / f"gun{level}.glb", gun_doc, gun_blob, [(gun, rule["at"])], f"gun{level}", False)
            print(car, level or "full", "turret", sum(len(t) for _, t in keep), "gun", sum(len(t) for _, t in gun))

        (Path(target) / car / "gun.txt").write_text("%.5f %.5f %.5f" % rule["at"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
