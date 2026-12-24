import io
import json
import os
import struct

import numpy as np
from PIL import Image

COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


class Source:
    def __init__(self, path):
        self.dir = os.path.dirname(path)
        self.doc = json.load(open(path))
        self.blob = open(os.path.join(self.dir, self.doc["buffers"][0]["uri"]), "rb").read()
        self.world = {}
        for root in self.doc["scenes"][0]["nodes"]:
            self._walk(root, np.eye(4))

    def _walk(self, index, parent):
        node = self.doc["nodes"][index]
        local = np.eye(4)
        if "matrix" in node:
            local = np.array(node["matrix"], np.float64).reshape(4, 4).T
        else:
            t = np.eye(4)
            t[:3, 3] = node.get("translation", [0, 0, 0])
            x, y, z, w = node.get("rotation", [0, 0, 0, 1])
            r = np.eye(4)
            r[:3, :3] = [
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ]
            s = np.diag(list(node.get("scale", [1, 1, 1])) + [1])
            local = t @ r @ s
        world = parent @ local
        self.world[index] = world
        for child in node.get("children", []):
            self._walk(child, world)

    def accessor(self, index):
        a = self.doc["accessors"][index]
        view = self.doc["bufferViews"][a["bufferView"]]
        n = WIDTH[a["type"]]
        dt = np.dtype(COMPONENT[a["componentType"]])
        offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = view.get("byteStride", 0) or n * dt.itemsize
        arr = np.ndarray((a["count"], n), dt, self.blob, offset, (stride, dt.itemsize)).astype(np.float64)
        if a.get("normalized"):
            arr /= NORM[a["componentType"]]
        return arr

    def image(self, texture):
        source = self.doc["textures"][texture]["source"]
        return Image.open(os.path.join(self.dir, self.doc["images"][source]["uri"]))

    def node(self, name):
        for i, n in enumerate(self.doc["nodes"]):
            if n.get("name", "") == name or n.get("name", "").rsplit("_", 1)[0] == name:
                return i
        raise KeyError(name)

    def parts(self, name):
        out = []
        stack = [self.node(name)]
        while stack:
            i = stack.pop()
            node = self.doc["nodes"][i]
            stack.extend(node.get("children", []))
            if "mesh" not in node:
                continue
            m = self.world[i]
            for prim in self.doc["meshes"][node["mesh"]]["primitives"]:
                attr = prim["attributes"]
                pos = self.accessor(attr["POSITION"])
                nrm = self.accessor(attr["NORMAL"])
                pos = pos @ m[:3, :3].T + m[:3, 3]
                nrm = nrm @ np.linalg.inv(m[:3, :3])
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
                count = len(pos)
                uv = self.accessor(attr["TEXCOORD_0"]) if "TEXCOORD_0" in attr else np.zeros((count, 2))
                col = self.accessor(attr["COLOR_0"]) if "COLOR_0" in attr else np.ones((count, 4))
                if col.shape[1] == 3:
                    col = np.hstack([col, np.ones((count, 1))])
                idx = self.accessor(prim["indices"]).astype(np.int64).reshape(-1, 3)
                mat = self.doc["materials"][prim["material"]]
                out.append(dict(pos=pos, nrm=nrm, uv=uv, col=col, idx=idx, material=mat))
        return out


def png_bytes(image):
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def write_glb(path, prims, materials, images):
    blob = bytearray()
    views, accessors = [], []

    def add(data, target=None, kind=None, ctype=5126, normalized=False, minmax=False):
        while len(blob) % 4:
            blob.append(0)
        raw = data.tobytes()
        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw)}
        if target:
            view["target"] = target
        views.append(view)
        blob.extend(raw)
        acc = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(data), "type": kind}
        if normalized:
            acc["normalized"] = True
        if minmax:
            acc["min"] = data.min(axis=0).tolist()
            acc["max"] = data.max(axis=0).tolist()
        accessors.append(acc)
        return len(accessors) - 1

    primitives = []
    for p in prims:
        attr = {
            "POSITION": add(p["pos"].astype(np.float32), 34962, "VEC3", minmax=True),
            "NORMAL": add(p["nrm"].astype(np.float32), 34962, "VEC3"),
            "TEXCOORD_0": add(p["uv"].astype(np.float32), 34962, "VEC2"),
            "COLOR_0": add(np.clip(np.round(p["col"] * 255), 0, 255).astype(np.uint8), 34962, "VEC4", 5121, True),
        }
        idx = p["idx"].astype(np.uint32 if len(p["pos"]) > 65535 else np.uint16).ravel()
        primitives.append({"attributes": attr, "indices": add(idx, 34963, "SCALAR", 5125 if idx.dtype == np.uint32 else 5123), "material": p["material"]})

    image_list = []
    for data in images:
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob.extend(data)
        mime_type = "image/jpeg" if data.startswith(b"\xff\xd8") else "image/png"
        image_list.append({"bufferView": len(views) - 1, "mimeType": mime_type})

    doc = {
        "asset": {"version": "2.0", "generator": "ironflare foliage"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": os.path.basename(path)[:-4]}],
        "meshes": [{"primitives": primitives}],
        "materials": materials,
        "textures": [{"source": i, "sampler": 0} for i in range(len(images))],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "images": image_list,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    if not images:
        for k in ("textures", "samplers", "images"):
            doc.pop(k)
    while len(blob) % 4:
        blob.append(0)
    js = json.dumps(doc, separators=(",", ":")).encode()
    while len(js) % 4:
        js += b" "
    out = struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js
    out += struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    open(path, "wb").write(out)
