import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."))
sys.path.insert(0, os.path.join(root, "tools", "meshlod"))
os.environ.setdefault("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so"))

import meshlod as ml

GLASS = (0.33, 0.61, 0.69)
MAPS = ("baseColor", "metallicRoughness", "normal")


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def read(path):
    doc = json.load(open(path))
    blob = open(os.path.join(os.path.dirname(path), doc["buffers"][0]["uri"]), "rb").read()
    parts = []
    stack = [(n, np.eye(4)) for n in doc["scenes"][doc.get("scene", 0)]["nodes"]]

    while stack:
        index, parent = stack.pop()
        node = doc["nodes"][index]
        world = parent @ ml.node_matrix(node)
        stack += [(c, world) for c in node.get("children", [])]

        if "mesh" not in node:
            continue

        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            a = prim["attributes"]
            pos = ml.accessor(doc, blob, a["POSITION"])[:, :3].astype(np.float64) @ world[:3, :3].T + world[:3, 3]
            nrm = unit(ml.accessor(doc, blob, a["NORMAL"])[:, :3].astype(np.float64) @ np.linalg.inv(world[:3, :3]))
            uv = ml.accessor(doc, blob, a["TEXCOORD_0"])[:, :2].astype(np.float64)
            tri = ml.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
            parts.append({"name": node.get("name", ""), "pos": pos, "nrm": nrm, "uv": uv, "tri": tri, "mat": prim.get("material", 0)})

    return parts


def islands(part):
    pos, tri = part["pos"], part["tri"]
    keys = np.round(pos / (np.ptp(pos, axis=0).max() * 1e-5)).astype(np.int64)
    _, key = np.unique(keys, axis=0, return_inverse=True)
    key = key.reshape(-1)
    parent = np.arange(key.max() + 1)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]

        return x

    for a, b, c in key[tri]:
        ra = find(a)
        parent[find(b)] = ra
        parent[find(c)] = ra

    label = np.array([find(k) for k in key[tri[:, 0]]])

    return [dict(part, tri=tri[label == k]) for k in np.unique(label)]


def compact(part):
    used, back = np.unique(part["tri"], return_inverse=True)

    return dict(part, pos=part["pos"][used], nrm=part["nrm"][used], uv=part["uv"][used], tri=back.reshape(-1, 3))


def join(parts):
    pos, nrm, uv, tri, base = [], [], [], [], 0

    for p in map(compact, parts):
        pos.append(p["pos"])
        nrm.append(p["nrm"])
        uv.append(p["uv"])
        tri.append(p["tri"] + base)
        base += len(p["pos"])

    return {"pos": np.vstack(pos), "nrm": np.vstack(nrm), "uv": np.vstack(uv), "tri": np.vstack(tri)}


def reduce(part, target, normal=0.6, texture=0.4, lock=None):
    part = compact(part)

    if target >= len(part["tri"]):
        return part

    span = np.ptp(part["pos"], axis=0).max()
    pos = np.ascontiguousarray((part["pos"] - part["pos"].min(0)) / span, np.float32)
    attrs = np.ascontiguousarray(np.hstack([part["nrm"], part["uv"]]), np.float32)
    weights = np.array([normal * 0.2] * 3 + [texture] * 2, np.float32)
    idx = np.ascontiguousarray(part["tri"].reshape(-1), np.uint32)
    held = np.ascontiguousarray(lock(part), np.uint8) if lock else None
    out = np.zeros(len(idx), np.uint32)
    err = ml.ctypes.c_float(0)
    n = ml.LIB.meshopt_simplifyWithAttributes(
        ml.ptr(out, ml.U32P), ml.ptr(idx, ml.U32P), len(idx), ml.ptr(pos, ml.F32P), len(pos), 12,
        ml.ptr(attrs, ml.F32P), 20, ml.ptr(weights, ml.F32P), 5, held.ctypes.data if held is not None else None,
        target * 3, ml.ctypes.c_float(1.0), 0, ml.ctypes.pointer(err),
    )

    return compact(dict(part, tri=out[:n].reshape(-1, 3).astype(np.int64)))


def disc(z, radius, facing, centre, sides=28, bulge=0.5):
    a = 2 * np.pi * np.arange(sides) / sides
    ring = np.column_stack([np.cos(a), np.sin(a)])
    flat = np.vstack([[[0, 0]], ring])
    pos = np.column_stack([flat * radius + centre, np.full(len(flat), float(z))])
    nrm = unit(np.column_stack([flat * bulge, np.full(len(flat), float(facing))]))
    uv = np.column_stack([0.5 + flat[:, 0] * 0.5, 0.5 - flat[:, 1] * 0.5])
    tri = np.array([[0, 1 + k, 1 + (k + 1) % sides] for k in range(sides)])

    return {"pos": pos, "nrm": nrm, "uv": uv, "tri": tri if facing > 0 else tri[:, ::-1]}


def cup(profile, centre, sides, spot):
    pts = np.array(profile, float)
    step = np.diff(pts, axis=0)
    length = np.linalg.norm(step, axis=1)
    along = np.concatenate([[0], np.cumsum(length)]) / length.sum()
    seg = np.column_stack([-step[:, 1], step[:, 0]]) / length[:, None]
    bend = unit(np.vstack([seg[:1], seg[1:] + seg[:-1], seg[-1:]]))
    a = 2 * np.pi * np.arange(sides) / sides
    ring = np.column_stack([np.cos(a), np.sin(a)])
    pos, nrm, uv, tri = [], [], [], []

    for j, (z, r) in enumerate(pts):
        pos.append(np.column_stack([ring * r + centre, np.full(sides, z)]))
        nrm.append(np.column_stack([ring * bend[j, 1], np.full(sides, bend[j, 0])]))
        uv.append(ring * [1, -1] * (0.40 + 0.55 * along[j]) * spot[2] + spot[:2])

    for j in range(len(pts) - 1):
        for i in range(sides):
            p, q, u, v = j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i
            tri += [[p, q, u], [p, u, v]]

    return {"pos": np.vstack(pos), "nrm": np.vstack(nrm), "uv": np.vstack(uv), "tri": np.array(tri)}


def rubber(images, spot, ridges):
    size = images["baseColor"].size[0]
    x0, y0, r = spot[0] * size, spot[1] * size, spot[2] * size
    y, x = np.mgrid[0:size, 0:size] + 0.5
    d = np.hypot(x - x0, y - y0) / r
    t = np.clip((d - 0.40) / 0.55, 0, 1)
    rng = np.random.default_rng(7)
    grain = np.asarray(Image.fromarray(np.uint8(rng.random((size // 3, size // 3)) * 255)).resize((size, size), Image.Resampling.BICUBIC), np.float32) / 255
    patch = np.asarray(Image.fromarray(np.uint8(rng.random((size // 24, size // 24)) * 255)).resize((size, size), Image.Resampling.BICUBIC), np.float32) / 255
    wave = np.where((t > ridges[0]) & (t < ridges[1]), 0.5 - 0.5 * np.cos((t - ridges[0]) / (ridges[1] - ridges[0]) * 2 * np.pi * ridges[2]), 0.6)
    lip = np.exp(-(((t - ridges[3]) / 0.05) ** 2))
    tone = (30 + 16 * patch + 8 * grain) * (0.62 + 0.5 * wave) * (1 + 0.55 * lip) * np.clip(0.35 + t * 4, 0, 1)
    slope = np.gradient(wave, axis=(0, 1))
    n = unit(np.dstack([-slope[1] * 1.6 + (grain - 0.5) * 0.10, slope[0] * 1.6 + (np.roll(grain, 5, 0) - 0.5) * 0.10, np.ones((size, size))]))
    face = {
        "baseColor": tone[..., None] * [1.0, 0.99, 0.98],
        "metallicRoughness": np.dstack([np.full((size, size), 255.0), 176 - 40 * lip + 30 * (patch - 0.5), np.zeros((size, size))]),
        "normal": n * 127.5 + 127.5,
    }
    mask = np.clip((1.0 - d) * r / 1.5, 0, 1)[..., None]

    return {m: Image.fromarray(np.uint8(np.clip(np.asarray(images[m], np.float32) * (1 - mask) + face[m] * mask, 0, 255) + 0.5)) for m in MAPS}


def lens_image(size=128, square=False):
    y, x = np.mgrid[0:size, 0:size] / (size - 1) * 2 - 1
    r = np.maximum(np.abs(x), np.abs(y)) if square else np.hypot(x, y)
    up = -y
    want = np.zeros((size, size, 3)) + np.array([0.030, 0.036, 0.058])
    sky = np.exp(-(((x * 0.55 - up + 0.42) / 0.34) ** 2)) * np.clip(1.15 - r, 0, 1)
    want += sky[..., None] * np.array([0.12, 0.20, 0.30])

    if square:
        want = np.zeros((size, size, 3)) + np.array([0.030, 0.036, 0.058])
        want += (np.clip(0.5 + up * 0.5, 0, 1) ** 1.6)[..., None] * np.array([0.05, 0.10, 0.17])
        slant = x * 0.8 - up * 0.6
        want += (np.exp(-(((slant + 0.38) / 0.2) ** 2)) * np.clip(0.75 + up * 0.35, 0, 1))[..., None] * np.array([0.10, 0.16, 0.22])
        want += (np.exp(-(((slant - 0.12) / 0.06) ** 2)) * np.clip(0.7 + up * 0.35, 0, 1))[..., None] * np.array([0.05, 0.09, 0.13])
        want += (np.clip(-up - 0.25, 0, 1) ** 1.5)[..., None] * np.array([0.07, 0.035, 0.09])
        want *= (1 - 0.6 * np.clip((r - 0.88) / 0.1, 0, 1))[..., None]

        return Image.fromarray(np.uint8(np.clip(want / np.array(GLASS), 0, 1) * 255 + 0.5))

    glint = np.exp(-(((np.hypot(x + 0.22, up - 0.18) - 0.62) / 0.05) ** 2)) * np.clip(up + 0.1, 0, 1)
    want += glint[..., None] * np.array([0.20, 0.27, 0.33])
    low = np.exp(-(((np.hypot(x - 0.12, up + 0.16) - 0.55) / 0.12) ** 2)) * np.clip(-up, 0, 1)
    want += low[..., None] * np.array([0.13, 0.07, 0.17])
    want *= (1 - 0.88 * np.clip((r - 0.80) / 0.17, 0, 1))[..., None]

    return Image.fromarray(np.uint8(np.clip(want / np.array(GLASS), 0, 1) * 255 + 0.5))


def jpeg(image, quality):
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=quality, subsampling=0, optimize=True)

    return out.getvalue()


def order(part):
    key = np.ascontiguousarray(np.hstack([part["pos"], np.round(part["nrm"], 3), part["uv"]]).astype(np.float32)[part["tri"].reshape(-1)])
    count = len(key)
    seq = np.arange(count, dtype=np.uint32)
    remap = np.zeros(count, np.uint32)
    unique = ml.LIB.meshopt_generateVertexRemap(ml.ptr(remap, ml.U32P), ml.ptr(seq, ml.U32P), count, key.ctypes.data, count, 32)
    first = np.zeros(unique, np.int64)
    first[remap[::-1]] = np.arange(count)[::-1]
    idx = np.zeros(count, np.uint32)
    ml.LIB.meshopt_optimizeVertexCache(ml.ptr(idx, ml.U32P), ml.ptr(remap, ml.U32P), count, unique)
    flat = np.ascontiguousarray(key[first])
    done = np.zeros_like(flat)
    size = ml.LIB.meshopt_optimizeVertexFetch(done.ctypes.data, ml.ptr(idx, ml.U32P), count, flat.ctypes.data, unique, 32)

    return done[:size], idx


def write(path, body, lens, images, glass, surface, quality=90):
    views, accessors, prims, blob = [], [], [], bytearray()

    def put(data, target=None):
        while len(blob) % 4:
            blob.append(0)

        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}

        if target:
            view["target"] = target

        views.append(view)
        blob.extend(data)

        return len(views) - 1

    nodes, meshes = [], []

    for name, part, material in (("body", body, 0), ("lens", lens, 1)):
        verts, idx = order(part)
        attributes = {}

        for key, lo, hi, kind in (("POSITION", 0, 3, "VEC3"), ("NORMAL", 3, 6, "VEC3"), ("TEXCOORD_0", 6, 8, "VEC2")):
            data = np.ascontiguousarray(verts[:, lo:hi])
            entry = {"bufferView": put(data.tobytes(), 34962), "componentType": 5126, "count": len(data), "type": kind}

            if key == "POSITION":
                entry["min"], entry["max"] = data.min(0).tolist(), data.max(0).tolist()

            accessors.append(entry)
            attributes[key] = len(accessors) - 1

        accessors.append({"bufferView": put(idx.astype(np.uint16).tobytes(), 34963), "componentType": 5123, "count": len(idx), "type": "SCALAR"})
        meshes.append({"name": name, "primitives": [{"attributes": attributes, "indices": len(accessors) - 1, "material": material}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1})

    pbr = {"baseColorFactor": [1, 1, 1, 1], "roughnessFactor": 1, "metallicFactor": 1}
    gun = {"name": "gun", "doubleSided": True, "pbrMetallicRoughness": pbr, "extras": {"sourceRoughness": surface[0], "sourceMetallic": surface[1]}}
    clear = {"name": "lens", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [*GLASS, 1], "metallicFactor": 0, "roughnessFactor": 0.1}}
    doc = {"asset": {"version": "2.0", "generator": "ironflare opticpack"}, "scene": 0, "scenes": [{"nodes": [0, 1]}], "nodes": nodes, "meshes": meshes, "materials": [gun, clear], "accessors": accessors, "bufferViews": views}

    if images:
        files = [jpeg(images[m], quality) for m in MAPS] + [jpeg(glass, 88)]
        doc["images"] = [{"bufferView": put(f), "mimeType": "image/jpeg"} for f in files]
        doc["textures"] = [{"source": k} for k in range(len(files))]
        pbr["baseColorTexture"] = {"index": 0}
        pbr["metallicRoughnessTexture"] = {"index": 1}
        gun["normalTexture"] = {"index": 2}
        clear["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 3}

    while len(blob) % 4:
        blob.append(0)

    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
