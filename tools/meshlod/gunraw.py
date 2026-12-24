import io
import json
import os
import struct
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
args = sys.argv[1:]
sys.argv = sys.argv[:1]

import gunnear
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
BUDGET = 13000
KINDS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def rotation(q):
    x, y, z, w = q

    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Source:
    def __init__(self, folder):
        self.folder = folder
        self.doc = json.load(open(f"{folder}/scene.gltf"))
        self.blob = open(f"{folder}/{self.doc['buffers'][0]['uri']}", "rb").read()
        self.prims = []

        for root in self.doc["scenes"][self.doc.get("scene", 0)]["nodes"]:
            self.walk(root, np.eye(4))

    def accessor(self, index):
        entry = self.doc["accessors"][index]
        view = self.doc["bufferViews"][entry["bufferView"]]
        kind = np.dtype(KINDS[entry["componentType"]])
        width = kind.itemsize * WIDTHS[entry["type"]]
        stride = view.get("byteStride") or width
        start = view.get("byteOffset", 0) + entry.get("byteOffset", 0)
        raw = np.frombuffer(self.blob, np.uint8)
        rows = raw[start + np.arange(entry["count"])[:, None] * stride + np.arange(width)]

        return rows.copy().view(kind).reshape(-1, WIDTHS[entry["type"]])

    def walk(self, index, parent):
        node = self.doc["nodes"][index]

        if "matrix" in node:
            local = np.array(node["matrix"], float).reshape(4, 4).T
        else:
            local = np.eye(4)
            local[:3, :3] = rotation(node.get("rotation", [0, 0, 0, 1])) * np.array(node.get("scale", [1, 1, 1]))
            local[:3, 3] = node.get("translation", [0, 0, 0])

        world = parent @ local

        if "mesh" in node:
            for prim in self.doc["meshes"][node["mesh"]]["primitives"]:
                at = prim["attributes"]
                turn = np.linalg.inv(world[:3, :3])
                nrm = self.accessor(at["NORMAL"]).astype(float) @ turn
                idx = self.accessor(prim["indices"]).reshape(-1, 3).astype(np.int64)

                if np.linalg.det(world[:3, :3]) < 0:
                    idx = idx[:, ::-1]

                self.prims.append({
                    "mat": prim.get("material", 0),
                    "pos": self.accessor(at["POSITION"]).astype(float) @ world[:3, :3].T + world[:3, 3],
                    "nrm": nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9),
                    "uv": self.accessor(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else np.zeros((len(nrm), 2)),
                    "idx": idx,
                })

        for child in node.get("children", []):
            self.walk(child, world)

    def image(self, index):
        return Image.open(f"{self.folder}/{self.doc['images'][self.doc['textures'][index]['source']]['uri']}")


def islands(pos, idx):
    _, place = np.unique(np.round(pos, 5), axis=0, return_inverse=True)
    corners = place.reshape(-1)[idx]
    label = np.arange(corners.max() + 1)

    while True:
        low = label[corners].min(1)
        fresh = label.copy()

        for k in range(3):
            np.minimum.at(fresh, corners[:, k], low)

        fresh = fresh[fresh]

        if (fresh == label).all():
            return label[corners[:, 0]]

        label = fresh


def inside(box, lo, hi):
    return all(box[k] is None or (lo[k] >= box[k][0] and hi[k] <= box[k][1]) for k in range(3))


def matches(rule, prim, mat, count, lo, hi, first, last):
    if "prim" in rule and prim not in rule["prim"]:
        return False

    if "mat" in rule and mat not in rule["mat"]:
        return False

    if "tris" in rule and not rule["tris"][0] <= count <= rule["tris"][1]:
        return False

    if "raw" in rule and not inside(rule["raw"], first, last):
        return False

    return "box" not in rule or inside(rule["box"], lo, hi)


def gather(source, spec):
    turn = np.array(spec["turn"], float)
    parts = {}
    points = np.concatenate([p["pos"] for i, p in enumerate(source.prims) if i not in spec.get("skip", [])]) @ turn.T
    low, high = points.min(0), points.max(0)

    if "frame" in spec:
        low, high = np.array(spec["frame"][0], float), np.array(spec["frame"][1], float)

    size = (high - low)[0]

    for i, prim in enumerate(source.prims):
        if i in spec.get("skip", []):
            continue

        pos = (prim["pos"] @ turn.T - low) / size
        nrm = prim["nrm"] @ turn.T
        label = islands(pos, prim["idx"])

        for island in np.unique(label):
            tri = prim["idx"][label == island]
            box = pos[tri].reshape(-1, 3)
            own = prim["pos"][tri].reshape(-1, 3)
            facts = (i, prim["mat"], len(tri), box.min(0), box.max(0), own.min(0), own.max(0))

            if any(matches(rule, *facts) for rule in spec.get("drop", [])):
                continue

            part = "magazine" if any(matches(rule, *facts) for rule in spec.get("mag", [])) else "body"
            place = pos[tri].reshape(-1, 3)

            if part == "magazine" and "seat" in spec:
                place = place + turn @ np.array(spec["seat"], float) / size

            parts.setdefault((part, prim["mat"]), []).append((place, nrm[tri].reshape(-1, 3), prim["uv"][tri].reshape(-1, 2)))

    return parts


def weld(chunks):
    rows = np.hstack([np.concatenate([c[k] for c in chunks]) for k in range(3)]).astype(np.float32)
    unique, index = np.unique(np.round(rows, 6), axis=0, return_inverse=True)

    return unique[:, :3].copy(), unique[:, 3:6].copy(), unique[:, 6:].copy(), index.reshape(-1).astype(np.uint32)


def widths(spec, count):
    plain = [2048, 1024, 1024, 1024] if count == 1 else [2048, 1024, 512, 512] if count == 2 else [1024, 1024, 512, 512]

    return dict(zip(("base", "normal", "rough", "light"), spec.get("widths", plain)))


def encoded(image, width, quality):
    width = min(width, int(os.environ.get("RAW_WIDTH", width)))

    if image.size[0] > width:
        image = image.resize((width, image.size[1] * width // image.size[0]), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=quality, optimize=True)

    return out.getvalue(), image


def softened(image, relief):
    flat = np.array([127.5, 127.5, 255], np.float32)
    rgb = np.asarray(image.convert("RGB"), np.float32)

    return Image.fromarray((flat + (rgb - flat) * relief).astype(np.uint8))


def measured(image, rough, metal):
    rgb = np.asarray(image.convert("RGB"), np.float32)

    return Image.fromarray(np.clip(rgb * np.array([1, rough, metal], np.float32), 0, 255).astype(np.uint8))


def whites(image):
    rgb = np.asarray(image.convert("RGB"), np.float32)
    lit = np.clip((rgb.min(2) - 205) / 30, 0, 1)[..., None]

    return Image.fromarray((np.array([255, 196, 112], np.float32) * lit).astype(np.uint8))


def pieces(pos, nrm, uv, idx):
    room = 65535

    if len(pos) <= room:
        return [(pos, nrm, uv, idx)]

    out = []
    tri = idx.reshape(-1, 3)
    start = 0

    while start < len(tri):
        stop = min(start + room // 3, len(tri))
        used, local = np.unique(tri[start:stop], return_inverse=True)
        out.append((pos[used], nrm[used], uv[used], local.reshape(-1).astype(np.uint32)))
        start = stop

    return out


def build(source, spec, out_path):
    parts = gather(source, spec)
    welded = {key: weld(chunks) for key, chunks in parts.items()}
    total = sum(len(w[3]) for w in welded.values()) // 3
    budget = int(os.environ.get("RAW_BUDGET", spec.get("budget", BUDGET)))
    sizes = {key: len(w[3]) // 3 for key, w in welded.items()}

    if total > budget:
        for key, (pos, nrm, uv, idx) in welded.items():
            pos, nrm, uv = (np.ascontiguousarray(a, np.float32) for a in (pos, nrm, uv))
            share = max(int(sizes[key] * budget / total), 60) * 3
            idx = np.ascontiguousarray(idx, np.uint32)
            welded[key] = (pos, nrm, uv, gunnear.reduce(pos, nrm, uv, idx, share) if share < len(idx) else idx)

    blob = bytearray()
    views, accessors, images, textures, materials = [], [], [], [], []

    def add(data, target=None):
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        blob.extend(data)

        return len(views) - 1

    def push(array, kind, component, target, bounds=False):
        entry = {"bufferView": add(array.tobytes(), target), "componentType": component, "count": len(array), "type": kind}

        if bounds:
            entry |= {"min": array.min(0).tolist(), "max": array.max(0).tolist()}

        accessors.append(entry)

        return len(accessors) - 1

    def picture(index, width, quality, relief=1, gain=None):
        image = source.image(index)

        if gain:
            image = measured(image, *gain)

        data, image = encoded(image if relief == 1 else softened(image, relief), width, quality)
        images.append({"bufferView": add(data), "mimeType": "image/jpeg"})
        textures.append({"source": len(images) - 1})

        return len(textures) - 1, image

    order = sorted({mat for _, mat in welded})
    wide = widths(spec, len(order))

    for mat in order:
        old = source.doc["materials"][mat]
        pbr = old.get("pbrMetallicRoughness", {})
        fresh = {"name": f"gun{mat}", "doubleSided": True, "pbrMetallicRoughness": {}}

        if "normalTexture" in old:
            fresh["normalTexture"] = {"index": picture(old["normalTexture"]["index"], wide["normal"], 90, old["normalTexture"].get("scale", 1))[0]}

        for key in ("roughnessFactor", "metallicFactor"):
            if key in pbr:
                fresh["pbrMetallicRoughness"][key] = pbr[key]

        shared = pbr.get("metallicRoughnessTexture", {}).get("texCoord", 0) == 0

        if "metallicRoughnessTexture" in pbr and not shared:
            values = np.asarray(source.image(pbr["metallicRoughnessTexture"]["index"]).convert("RGB").resize((256, 256)), np.float32) / 255
            fresh["pbrMetallicRoughness"]["roughnessFactor"] = round(float(values[..., 1].mean()) * pbr.get("roughnessFactor", 1), 3)
            fresh["pbrMetallicRoughness"]["metallicFactor"] = round(float(values[..., 2].mean()) * pbr.get("metallicFactor", 1), 3)
        elif "metallicRoughnessTexture" in pbr:
            gain = (pbr.get("roughnessFactor", 1), pbr.get("metallicFactor", 1) * spec.get("metal", 1))
            index, image = picture(pbr["metallicRoughnessTexture"]["index"], wide["rough"], 86, gain=gain)

            for key in ("roughnessFactor", "metallicFactor"):
                fresh["pbrMetallicRoughness"].pop(key, None)

            fresh["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": index}

            if old.get("occlusionTexture", {}).get("index") == pbr["metallicRoughnessTexture"]["index"]:
                fresh["occlusionTexture"] = {"index": index}

            values = np.asarray(image.convert("RGB"), np.float32) / 255
            fresh["extras"] = {"sourceRoughness": round(float(values[..., 1].mean()), 3), "sourceMetallic": round(float(values[..., 2].mean()), 3)}

        if "baseColorFactor" in pbr and "plain" not in spec:
            fresh["pbrMetallicRoughness"]["baseColorFactor"] = pbr["baseColorFactor"]

        if "shade" in spec:
            level = fresh["pbrMetallicRoughness"].get("baseColorFactor", [1, 1, 1, 1])
            fresh["pbrMetallicRoughness"]["baseColorFactor"] = [round(v * spec["shade"], 4) for v in level[:3]] + [1]

        if "baseColorTexture" in pbr:
            fresh["pbrMetallicRoughness"]["baseColorTexture"] = {"index": picture(pbr["baseColorTexture"]["index"], wide["base"], 88)[0]}

        lit = "emissiveTexture" in old or max(old.get("emissiveFactor", [0])) > 0

        if lit and mat not in spec.get("unlit", []):
            if "emissiveTexture" in old:
                fresh["emissiveTexture"] = {"index": picture(old["emissiveTexture"]["index"], wide["light"], 88)[0]}

            fresh["emissiveFactor"] = old.get("emissiveFactor", [1, 1, 1])
            fresh.setdefault("extras", {})["glow"] = spec.get("glow", 1)

        if mat in spec.get("whites", []):
            data, _ = encoded(whites(source.image(pbr["baseColorTexture"]["index"])), 1024, 90)
            images.append({"bufferView": add(data), "mimeType": "image/jpeg"})
            textures.append({"source": len(images) - 1})
            fresh["emissiveTexture"] = {"index": len(textures) - 1}
            fresh["emissiveFactor"] = [1, 1, 1]
            fresh.setdefault("extras", {})["glow"] = spec.get("glow", 1)

        materials.append(fresh)

    meshes = []
    report = []

    for part in ("body", "magazine"):
        prims = []

        for mat in order:
            if (part, mat) not in welded:
                continue

            pos, nrm, uv, idx = welded[(part, mat)]

            for some in pieces(pos, nrm, uv, idx):
                used, local = np.unique(some[3], return_inverse=True)
                local = local.reshape(-1)
                prims.append({
                    "attributes": {"POSITION": push(some[0][used], "VEC3", 5126, 34962, True), "NORMAL": push(some[1][used], "VEC3", 5126, 34962), "TEXCOORD_0": push(some[2][used], "VEC2", 5126, 34962)},
                    "indices": push(local.astype(np.uint16), "SCALAR", 5123, 34963),
                    "material": order.index(mat),
                })

            report.append(f"{part}:{mat} {sizes[(part, mat)]}>{len(idx) // 3}")

        if prims:
            meshes.append({"name": part, "primitives": prims})

    blob.extend(b"\0" * (-len(blob) % 4))
    doc = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": list(range(len(meshes)))}],
        "nodes": [{"name": m["name"], "mesh": k} for k, m in enumerate(meshes)], "meshes": meshes, "materials": materials,
        "textures": textures, "images": images, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    with open(out_path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))

    print(os.path.basename(out_path), "source", total, " ".join(report), "bytes", os.path.getsize(out_path))


if __name__ == "__main__":
    specs = json.load(open(f"{here}/gunraw.json"))
    folder, out_dir, *names = args

    for name in names:
        spec = specs[name]
        build(Source(f"{folder}/{spec['from']}"), spec, f"{out_dir}/{name}{os.environ.get('RAW_SUFFIX', '')}.glb")
