import ctypes
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import meshlod as ml
import numpy as np
import png

ERRORS = tuple(float(e) for e in os.environ.get("GUN_ERRORS", "0.004 0.012").split())
TARGETS = (3000, 1000)
OPTIC_TARGETS = (1300, 780)
HEAVY = ("Mid_ScoutCarbine", "Mid_Bruiser")
SEAM = 0.3
STEPS = 24
SOFT = 70.0
HARD = ml.CREASE
images = {}


def image(doc, blob, index):
    if index not in images:
        view = doc["bufferViews"][doc["images"][index]["bufferView"]]
        start = view.get("byteOffset", 0)
        data = blob[start : start + view["byteLength"]]
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            images[index] = png.decode(data).astype(np.float32) / 255
        else:
            import io

            from PIL import Image

            images[index] = np.asarray(Image.open(io.BytesIO(bytes(data))).convert("RGBA"), np.float32) / 255

    return images[index]


def texel(doc, blob, prim, mat):
    info = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    uv_name = f"TEXCOORD_{info.get('texCoord', 0)}" if info else None

    if info is None or uv_name not in prim["attributes"]:
        return np.ones(4, np.float32)

    pixels = image(doc, blob, doc["textures"][info["index"]]["source"])
    h, w = pixels.shape[:2]
    uv = ml.accessor(doc, blob, prim["attributes"][uv_name])
    x = np.mod(uv[:, 0], 1) * w - 0.5
    y = np.mod(uv[:, 1], 1) * h - 0.5
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    x0 %= w
    y0 %= h
    top = pixels[y0, x0] * (1 - fx) + pixels[y0, x1] * fx
    bottom = pixels[y1, x0] * (1 - fx) + pixels[y1, x1] * fx

    return top * (1 - fy) + bottom * fy


def lit(doc, blob, prim, mat):
    colour = texel(doc, blob, prim, mat)

    if "glow" not in mat.get("extras", {}):
        return colour

    if "emissiveTexture" in mat:
        light = texel(doc, blob, prim, {"pbrMetallicRoughness": {"baseColorTexture": mat["emissiveTexture"]}})[:, :3]
    else:
        light = np.array([mat["emissiveFactor"]], np.float32)

    colour = np.atleast_2d(colour)
    mixed = np.minimum(colour[:, :3] + light, 1)

    return np.concatenate([mixed, np.broadcast_to(colour[:, 3:], (len(mixed), 1))], 1)


def sloppy(pos, idx, target):
    run = ml.LIB.meshopt_simplifySloppy
    run.restype = ctypes.c_size_t
    run.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_void_p]
    src = np.ascontiguousarray(idx, np.uint32)
    out = np.zeros(len(src), np.uint32)
    n = run(out.ctypes.data, src.ctypes.data, len(src), pos.ctypes.data, len(pos), 12, None, int(target), 1.0, None)

    return out[:n].copy()


def blend(pos, col):
    _, place = np.unique(np.round(pos * 1e5).astype(np.int64), axis=0, return_inverse=True)
    place = place.reshape(-1)
    count = np.bincount(place)
    mean = np.stack([np.bincount(place, col[:, k]) / count for k in range(4)], 1)
    high = np.full((len(count), 4), -1e9)
    low = np.full((len(count), 4), 1e9)
    np.maximum.at(high, place, col)
    np.minimum.at(low, place, col)
    even = (high - low).max(1)[place] <= SEAM

    return np.where(even[:, None], mean[place], col).astype(np.float32)


def process(path):
    images.clear()
    doc, blob = ml.read_glb(path)
    pos, nrm, col, idx = ml.gather(doc, blob, lit)
    size = float((pos.max(0) - pos.min(0)).max())
    optic = os.path.basename(path).startswith("Optic_")
    targets = OPTIC_TARGETS if optic else TARGETS
    textured = optic or os.path.basename(path[:-4]) in HEAVY or all(m.get("name", "").startswith("gun") for m in doc.get("materials", [{}]))

    if textured:
        col = np.round(blend(pos, col) * STEPS) / STEPS
        col = col.astype(np.float32)

    ml.CREASE = SOFT if textured else HARD

    welded, src_of = ml.weld(pos, col, idx)
    wpos = np.ascontiguousarray(pos[src_of], np.float32)
    wcol = np.ascontiguousarray(col[src_of], np.float32)
    lock = ml.protect_flags(wpos, wcol)
    material = {"name": "gun", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.1, "roughnessFactor": 0.55}}
    stem = path[:-4]
    report = [f"{os.path.basename(stem)} {len(idx) // 3}"]

    for level, error in enumerate(ERRORS, 1):
        if textured:
            target = min(targets[level - 1] * 3, len(idx))
            simplified, _ = ml.simplify(wpos, wcol, welded, target, size, lock, False)

            if len(simplified) > target * 1.25:
                pruned, _ = ml.simplify(wpos, wcol, welded, target, size, None, True)

                if len(pruned) >= target // 2:
                    simplified = pruned

            if len(simplified) > target * 1.5:
                simplified = sloppy(wpos, simplified, target)
        else:
            simplified, _ = ml.simplify(wpos, wcol, welded, 3, error * size, lock)

        rp, rn, rc, ri = ml.build_render(wpos, nrm, wcol, simplified, False, src_of)
        ml.write_glb(f"{stem}.lod{level}.glb", rp, rn, rc, ri, material)
        report.append(f"L{level} {len(ri) // 3}")

    print(" ".join(report))


for p in sys.argv[1:]:
    process(p)
