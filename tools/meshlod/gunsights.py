import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import meshlod as ml
import numpy as np

SPECS = {
    "Mid_Hush": {
        "length": 1.12,
        "centre": -0.0093,
        "paint": (-0.612, -0.598, 0.078, 0.0845),
        "boxes": (
            ((-0.0062, 0.0062), (0.0830, 0.0868), (-0.612, -0.600)),
            ((-0.0062, -0.0018), (0.0866, 0.0923), (-0.612, -0.600)),
            ((0.0018, 0.0062), (0.0866, 0.0923), (-0.612, -0.600)),
            ((-0.0012, 0.0012), (0.0835, 0.0923), (-0.932, -0.927)),
        ),
    },
    "Mid_Sturm": {"length": 1.04, "centre": 0.0058, "uv": (0.8906, 0.1445), "boxes": (((-0.0015, 0.0015), (0.1488, 0.1567), (-0.857, -0.853)),)},
    "Mid_Nagant": {"length": 0.24, "centre": -0.0014, "paint": (-0.196, -0.188, 0.045, 0.0505), "boxes": (((-0.00075, 0.00075), (0.0495, 0.0560), (-0.1945, -0.1915)),)},
}


def cube(lo, hi):
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    faces = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    pos, nrm, uv, idx = [], [], [], []
    middle = corners.mean(0)

    for face in faces:
        quad = corners[list(face)]
        normal = np.cross(quad[1] - quad[0], quad[2] - quad[0])
        normal /= np.linalg.norm(normal)
        base = len(pos)

        if normal @ (quad.mean(0) - middle) < 0:
            normal = -normal
            quad = quad[::-1]

        pos.extend(quad)
        nrm.extend([normal] * 4)
        uv.extend([(-1, -1), (1, -1), (1, 1), (-1, 1)])
        idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    return np.array(pos), np.array(nrm), np.array(uv, float), np.array(idx)


def process(path):
    spec = SPECS[os.path.basename(path)[:-4]]
    doc, blob = ml.read_glb(path)
    prims = [p for m in doc["meshes"] for p in m["primitives"]]
    every = np.concatenate([ml.accessor(doc, blob, p["attributes"]["POSITION"]) for p in prims])
    low, high = every.min(0).astype(float), every.max(0).astype(float)
    centre = (low + high) / 2
    scale = spec["length"] * 0.85 / (high[0] - low[0])
    shift = spec["length"] * 0.42
    body = prims[0]
    data = {name: ml.accessor(doc, blob, at).astype(np.float64) for name, at in body["attributes"].items()}
    info = doc["accessors"][body["indices"]]
    source = doc["bufferViews"][info["bufferView"]]
    kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[info["componentType"]]
    idx = np.frombuffer(blob, kind, info["count"], source.get("byteOffset", 0) + info.get("byteOffset", 0)).astype(np.int64)
    d = data["POSITION"] - centre
    game = np.stack([d[:, 2] * scale, d[:, 1] * scale, -d[:, 0] * scale - shift], 1)
    if "uv" in spec:
        spot = np.array(spec["uv"])
    else:
        z0, z1, y0, y1 = spec["paint"]
        near = (game[:, 2] >= z0) & (game[:, 2] <= z1) & (game[:, 1] >= y0) & (game[:, 1] <= y1)
        spot = np.median(data["TEXCOORD_0"][near], axis=0)
    added = {name: [value] for name, value in data.items()}
    indices = [idx]
    count = len(data["POSITION"])

    for (x0, x1), (y0, y1), (z0, z1) in spec["boxes"]:
        pos, nrm, uv, tri = cube((spec["centre"] + x0, y0, z0), (spec["centre"] + x1, y1, z1))
        model = np.stack([centre[0] - (pos[:, 2] + shift) / scale, centre[1] + pos[:, 1] / scale, centre[2] + pos[:, 0] / scale], 1)
        facing = np.stack([-nrm[:, 2], nrm[:, 1], nrm[:, 0]], 1)
        flat = model[tri.reshape(-1, 3)]
        wound = np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0])
        flip = (wound * facing[tri.reshape(-1, 3)[:, 0]]).sum(1) < 0
        faces = tri.reshape(-1, 3).copy()
        faces[flip] = faces[flip][:, ::-1]
        added["POSITION"].append(model)
        added["NORMAL"].append(facing)
        added["TEXCOORD_0"].append(spot + uv * 0.006)
        indices.append(faces.reshape(-1) + count)
        count += len(pos)

    chunk = bytearray(blob)

    def push(array, kind, component, target, bounds=False):
        while len(chunk) % 4:
            chunk.append(0)

        raw = array.tobytes()
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(chunk), "byteLength": len(raw), "target": target})
        chunk.extend(raw)
        entry = {"bufferView": len(doc["bufferViews"]) - 1, "componentType": component, "count": len(array), "type": kind}

        if bounds:
            entry["min"] = array.min(0).tolist()
            entry["max"] = array.max(0).tolist()

        doc["accessors"].append(entry)

        return len(doc["accessors"]) - 1

    for name, parts in added.items():
        array = np.ascontiguousarray(np.concatenate(parts), np.float32)
        body["attributes"][name] = push(array, "VEC2" if name == "TEXCOORD_0" else "VEC3", 5126, 34962, name == "POSITION")

    body["indices"] = push(np.ascontiguousarray(np.concatenate(indices), np.uint16), "SCALAR", 5123, 34963)

    while len(chunk) % 4:
        chunk.append(0)

    doc["buffers"] = [{"byteLength": len(chunk)}]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(chunk)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(chunk), 0x004E4942) + bytes(chunk))

    top = np.concatenate([np.concatenate(added["POSITION"]), every])
    lift = ((top.min(0)[1] + top.max(0)[1]) / 2 - centre[1]) * scale
    print(os.path.basename(path), "sights added, plan lift", round(float(lift), 5), "uv", np.round(spot, 3).tolist())


for p in sys.argv[1:]:
    process(p)
