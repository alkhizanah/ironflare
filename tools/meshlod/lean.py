import ctypes
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/blender/suburb"))

import numpy as np

import lodchain as L

PROPS = ROOT / "src/client/assets/props"
STEPS = (0.03, 0.08, 0.2, 0.5)


def part(doc, blob, prim):
    at = prim["attributes"]
    pos = np.ascontiguousarray(L.accessor(doc, blob, at["POSITION"]), np.float32)
    nrm = L.accessor(doc, blob, at["NORMAL"])
    uv = L.accessor(doc, blob, at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
    idx = np.ascontiguousarray(L.accessor(doc, blob, prim["indices"]).ravel(), np.uint32)

    return pos, nrm, uv, idx


def reduce(pos, nrm, uv, idx, error):
    attrs = np.ascontiguousarray(np.hstack([nrm] + ([uv] if uv is not None else [])), np.float32)
    weights = np.array([0.02] * 3 + [0.05] * (attrs.shape[1] - 3), np.float32)
    out = np.zeros(len(idx), np.uint32)
    result = ctypes.c_float(0)
    lock = np.zeros(len(pos), np.uint8)
    n = L.LIB.meshopt_simplifyWithAttributes(
        L.ptr(out, L.U32P), L.ptr(idx, L.U32P), len(idx), L.ptr(pos, L.F32P), len(pos), 12,
        L.ptr(attrs, L.F32P), attrs.shape[1] * 4, L.ptr(weights, L.F32P), len(weights), lock.ctypes.data,
        3, ctypes.c_float(error), L.ERROR_ABSOLUTE | L.PRUNE | L.PERMISSIVE, ctypes.pointer(result),
    )

    return out[:n].copy(), float(result.value)


def save(path, doc, blob, kept):
    views, accessors, body = [], [], b""

    def put(data, accessor, target):
        nonlocal body
        accessors.append({**accessor, "bufferView": len(views), "byteOffset": 0})
        views.append({"buffer": 0, "byteOffset": len(body), "byteLength": len(data), "target": target})
        body += L.pad(data)

        return len(accessors) - 1

    meshes = []

    for mesh in doc["meshes"]:
        prims = []

        for prim in mesh["primitives"]:
            idx = kept.pop(0)

            if len(idx) == 0:
                continue

            used, order = np.unique(idx, return_inverse=True)
            order = np.ascontiguousarray(order.ravel(), np.uint32)
            tidy = np.zeros_like(order)
            L.LIB.meshopt_optimizeVertexCache(L.ptr(tidy, L.U32P), L.ptr(order, L.U32P), len(order), len(used))
            attributes = {}

            for name, i in prim["attributes"].items():
                a = doc["accessors"][i]
                view = doc["bufferViews"][a["bufferView"]]
                wide = np.dtype(L.TYPES[a["componentType"]]).itemsize * L.WIDTH[a["type"]]
                stride = view.get("byteStride", wide)
                at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
                raw = np.frombuffer(blob, np.uint8)
                rows = raw[(at + used[:, None] * stride + np.arange(wide)[None]).astype(np.int64)]
                keep = {k: a[k] for k in ("componentType", "normalized", "type") if k in a}

                if name == "POSITION":
                    p = rows.copy().view(np.float32).reshape(-1, 3)
                    keep.update(min=p.min(0).tolist(), max=p.max(0).tolist())

                if wide % 4:
                    rows = np.pad(rows, ((0, 0), (0, 4 - wide % 4)))

                attributes[name] = put(rows.tobytes(), {**keep, "count": len(used)}, 34962)

                if wide % 4:
                    views[-1]["byteStride"] = rows.shape[1]

            big = len(used) > 65535
            count = put(tidy.astype(np.uint32 if big else np.uint16).tobytes(), {"componentType": 5125 if big else 5123, "count": len(tidy), "type": "SCALAR"}, 34963)
            prims.append({**prim, "attributes": attributes, "indices": count})

        meshes.append({**mesh, "primitives": prims})

    out = {**doc, "meshes": meshes, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(body)}]}
    text = L.pad(json.dumps(out, separators=(",", ":")).encode(), b" ")
    chunk = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(body), 0x004E4942) + body
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(chunk)) + chunk)


def tris(path):
    doc, _ = L.read(path)

    return sum(doc["accessors"][p["indices"]]["count"] // 3 for m in doc["meshes"] for p in m["primitives"])


def wants(path):
    lods = path.with_name(path.name[:-4] + ".lods")

    if not lods.exists():
        return False

    phone = path.with_name(path.name.replace(".hd.glb", ".ph.lods"))

    return (phone.exists() and "chain" in phone.read_text()) or ("foliage" not in lods.read_text() and tris(path) > 800)


def plain(material):
    kept = {k: v for k, v in material.items() if k in ("name", "alphaMode", "alphaCutoff", "doubleSided")}

    return {**kept, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}


def steps(words):
    found = []
    skip = False

    for w in words:
        if skip:
            skip = False
        elif w in ("impostor", "distant"):
            skip = True
        elif w[0].isdigit():
            found.append(float(w))

    return found


def one(path):
    stem = path.name[:-4]
    lods = path.with_name(stem + ".lods")
    words = lods.read_text().split()
    words = words[:words.index("lean")] if "lean" in words else words
    errors = steps(words)
    level = len(errors)
    doc, blob = L.read(path)

    if doc.get("images") or doc.get("extensionsRequired"):
        doc = {k: v for k, v in doc.items() if k not in ("images", "textures", "samplers", "extensionsRequired", "extensionsUsed")}
        doc["materials"] = [plain(m) for m in doc.get("materials", [])]

    parts = [part(doc, blob, p) for m in doc["meshes"] for p in m["primitives"]]
    previous = tris(path.with_name(f"{stem}.lod{level}.glb")) if level else tris(path)
    made = []

    for k in range(level + 1, 6):
        path.with_name(f"{stem}.lod{k}.glb").unlink(missing_ok=True)

    for error in STEPS:
        if level + len(made) >= 5 or error <= (errors[-1] if errors else 0):
            continue

        done = [reduce(*p, error) for p in parts]
        count = sum(len(i) for i, _ in done) // 3

        if count < 4 or count > previous * 0.75:
            continue

        save(path.with_name(f"{stem}.lod{level + len(made) + 1}.glb"), doc, blob, [i for i, _ in done])
        made.append(max(max(e for _, e in done), error * 0.5))
        previous = count

    lods.write_text(" ".join(words + ["lean"] + [f"{e:.5f}" for e in made]) + "\n")
    print(path.parent.name, stem, tris(path), "->", *[tris(path.with_name(f"{stem}.lod{k}.glb")) for k in range(1, level + len(made) + 1)], flush=True)


if __name__ == "__main__":
    for p in [Path(a) for a in sys.argv[1:]] or sorted(PROPS.glob("*/*.hd.glb")):
        try:
            if wants(p):
                one(p)
        except (KeyError, IndexError) as e:
            print("skipped", p.parent.name, p.name, repr(e), flush=True)
