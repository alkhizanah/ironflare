import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("BPYLIB") or os.path.expanduser("~/.cache/battle/bpylib"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "meshlod"))

ARGS = sys.argv[1:]
del sys.argv[1:]

import json
import struct

import meshlod as ml
import numpy as np

os.environ.setdefault("PAINT_EDGE", "0.45")
ml.PAINT_EDGE = float(os.environ["PAINT_EDGE"])
BLEND = 0.3
COVER = ("walk", "gravel", "tumbleweed")
SMALL = ("barrel", "crate", "box", "chest", "bench", "fence", "lantern", "pole", "cactus", "pear", "sage", "saguaro", "deadtree")
LEVELS = {"house": "0.042", "small": "0.016 0.05", "mid": "0.025 0.075", "mesa": "0.1"}
SKIP_LOD = ("rock_0", "rock_4", "windmill")
TILE = {0: 3.0, 11: 1.2, 4: 1.9, 10: 1.0, 14: 1.2, 15: 1.0, 16: 1.0, 17: 1.2, 18: 2.0, 19: 1.1, 20: 4.0, 22: 1.1, 23: 1.5, 24: 3.0, 30: 2.0, 32: 0.8, 33: 2.0}
UV_SCALE = 64
ROCK = {"mesa_0": 3.0, "mesa_1": 3.0, "mesa_2": 3.0, "orebin": 0.4, "spoil": 0.5, "pillar": 1.0}
# Keep LOD1 within the previous triangle budgets and retain the switch distances.
LANDMARK_LODS = {
    "watertower": (510, 0.10, 0.07352),
    "headframe": (834, 0.095, 0.07429),
    "mesa_0": (684, 0.14, 0.09866),
    "house_0": (3447, 0.07, 0.04180),
    "house_1": (2623, 0.07, 0.04197),
    "house_3": (3807, 0.07, 0.04194),
    "house_4": (2664, 0.07, 0.04083),
    "house_6": (2397, 0.07, 0.04194),
    "house_7": (3036, 0.07, 0.04159),
    "house_8": (1783, 0.07, 0.04192),
    "house_10": (2515, 0.07, 0.04198),
    "house_11": (1483, 0.07, 0.04175),
}


def level(name):
    if name.startswith("house_"):
        return LEVELS["house"]

    if name.startswith("mesa_"):
        return LEVELS["mesa"]

    return LEVELS["small"] if name in SMALL else LEVELS["mid"]


def cluster(pos, col, idx):
    spots = {}
    remap = np.zeros(len(pos), np.uint32)
    groups = []

    for i in np.unique(idx):
        key = tuple(np.round(pos[i] * 2000).astype(np.int64))
        near = spots.setdefault(key, [])

        for g in near:
            if np.abs(col[i][:3] - groups[g][1][:3]).max() < BLEND and abs(col[i][3] - groups[g][1][3]) < 1e-3:
                groups[g][2].append(i)
                remap[i] = g
                break
        else:
            near.append(len(groups))
            remap[i] = len(groups)
            groups.append((i, col[i].copy(), [i]))

    first = np.array([g[0] for g in groups], np.int64)
    wpos = np.ascontiguousarray(pos[first], np.float32)
    wcol = np.ascontiguousarray([col[g[2]].mean(axis=0) for g in groups], np.float32)

    return wpos, wcol, np.ascontiguousarray(remap[idx], np.uint32), first


def layer_lock(wpos, wcol):
    keys = np.round(wpos * 2000).astype(np.int64)
    _, group = np.unique(keys, axis=0, return_inverse=True)
    group = group.reshape(-1)
    hi = np.full(group.max() + 1, -1.0)
    lo = np.full(group.max() + 1, 2.0)
    np.maximum.at(hi, group, wcol[:, 3])
    np.minimum.at(lo, group, wcol[:, 3])

    return (hi - lo)[group] > 1e-3


def box_uv(name, pos, nrm, col):
    code = np.round(col[:, 3] * 64).astype(np.int64)
    layer = np.where(code % 2 == 1, 32 + (code - 1) // 2, code // 2)
    tile = np.array([TILE.get(int(k), 1.0) for k in layer], np.float32)
    tile *= np.where(layer == 20, ROCK.get(name, 0.65), 1.0).astype(np.float32)
    a = np.abs(nrm)
    up = (a[:, 1] >= a[:, 0]) & (a[:, 1] >= a[:, 2])
    side = ~up & (a[:, 0] >= a[:, 2])
    u = np.where(up, pos[:, 0], np.where(side, pos[:, 2], pos[:, 0]))
    v = np.where(up, pos[:, 2], pos[:, 1])

    return np.ascontiguousarray(np.stack([u / tile, v / tile], 1), np.float32)


def write_lod(path, pos, nrm, col, uv, idx, material):
    assert len(pos) <= 65535
    cu8 = np.round(np.clip(col, 0, 1) * 255).astype(np.uint8)
    uq = np.round(np.clip(uv / UV_SCALE + 0.5, 0, 1) * 65535).astype(np.uint16)
    chunks = [pos.astype(np.float32).tobytes(), nrm.astype(np.float32).tobytes(), cu8.tobytes(), idx.astype(np.uint16).tobytes(), uq.tobytes()]
    views, blob = [], b""

    for i, chunk in enumerate(chunks):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(chunk), "target": 34963 if i == 3 else 34962})
        blob = ml.pad4(blob + chunk)

    doc = {
        "asset": {"version": "2.0", "generator": "ironflare frontier lod"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2, "TEXCOORD_0": 4}, "indices": 3, "material": 0}]}],
        "materials": [material],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": views,
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": pos.min(0).tolist(), "max": pos.max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(pos), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5121, "normalized": True, "count": len(pos), "type": "VEC4"},
            {"bufferView": 3, "componentType": 5123, "count": len(idx), "type": "SCALAR"},
            {"bufferView": 4, "componentType": 5123, "normalized": True, "count": len(pos), "type": "VEC2"},
        ],
    }
    js = ml.pad4(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    total = 12 + 8 + len(js) + 8 + len(blob)

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def process(path):
    name = os.path.basename(path)[:-4]
    stem = path[:-4]
    doc, blob = ml.read_glb(path)
    pos, nrm, col, idx = ml.gather(doc, blob)
    flat = ml.is_flat(pos, nrm, idx)
    wpos, wcol, welded, src_of = cluster(pos, col, idx)
    lock = ml.protect_flags(wpos, wcol)
    lock = np.ascontiguousarray(np.where(layer_lock(wpos, wcol), ml.PROTECT, lock).astype(np.uint8))
    material = {"name": "kit", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}}

    for k in (1, 2):
        if os.path.exists(f"{stem}.lod{k}.glb"):
            os.remove(f"{stem}.lod{k}.glb")

    if os.path.exists(f"{stem}.lods"):
        os.remove(f"{stem}.lods")

    report = [name, str(len(idx) // 3)]

    if name not in COVER and name not in SKIP_LOD:
        current = welded
        total = 0.0
        errors = []
        landmark = LANDMARK_LODS.get(name)
        budgets = (landmark[1],) if landmark else tuple(map(float, level(name).split()))
        target = landmark[0] * 3 if landmark else 3

        for budget in budgets:
            simplified, error = ml.simplify(wpos, wcol, welded, target, budget, lock)

            if landmark and len(simplified) > target:
                raise ValueError(f"{name}: LOD1 exceeds its {landmark[0]} triangle budget")

            if len(simplified) == 0 or len(simplified) >= len(current) * 0.75 or len(current) < 900:
                continue

            total = max(error, total)
            current = simplified
            rp, rn, rc, ri = ml.build_render(wpos, nrm, wcol, current, True, src_of)
            write_lod(f"{stem}.lod{len(errors) + 1}.glb", rp, rn, rc, box_uv(name, rp, rn, rc), ri, material)
            errors.append(landmark[2] if landmark else total)
            report.append(f"L{len(errors)} {len(current) // 3} {total * 100:.1f}cm")

        if errors:
            with open(f"{stem}.lods", "w") as f:
                f.write(" ".join(f"{e:.5f}" for e in errors) + "\n")

    print(" ".join(report))


folder = ARGS[0]

for f in sorted(os.listdir(folder)):
    if f.endswith(".glb") and ".lod" not in f:
        process(os.path.join(folder, f))
