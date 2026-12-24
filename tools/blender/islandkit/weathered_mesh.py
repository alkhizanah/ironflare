"""Corner-indexed editing of harbour kit meshes with their static AO sidecars."""

import json
import struct

import numpy as np

SHEET = np.array([2048.0, 1280.0])
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def fetch(doc, data, offset, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    kind = np.dtype(TYPES[a["componentType"]])
    count = WIDTH[a["type"]]
    start = offset + view.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = view.get("byteStride", kind.itemsize * count)
    rows = np.frombuffer(data, "u1", stride * (a["count"] - 1) + kind.itemsize * count, start)
    index = np.arange(a["count"])[:, None] * stride + np.arange(kind.itemsize * count)
    return rows[index].copy().view(kind).reshape(a["count"], count)


class Model:
    def __init__(self, path):
        data = path.read_bytes()
        size = struct.unpack_from("<I", data, 12)[0]
        self.doc = json.loads(data[20 : 20 + size])
        primitive = self.doc["meshes"][0]["primitives"][0]
        self.keys = primitive["attributes"]
        node = self.doc["nodes"][0]
        self.scale = np.array(node.get("scale", [1, 1, 1]), float)
        self.shift = np.array(node.get("translation", [0, 0, 0]), float)
        raw = {k: fetch(self.doc, data, 28 + size, i) for k, i in self.keys.items()}
        faces = fetch(self.doc, data, 28 + size, primitive["indices"]).reshape(-1, 3).astype(int)
        ao = np.frombuffer(path.with_suffix(".ao").read_bytes(), "u1")
        if len(ao) != len(raw["POSITION"]) + 1 or ao[0] != 2:
            raise ValueError(path)
        self.source_faces = len(faces)
        self.p = (raw["POSITION"][faces] * self.scale + self.shift).astype(float)
        self.n = raw["NORMAL"][faces][:, :, :3] / 127.0
        self.uv = raw["TEXCOORD_0"][faces] / 65535.0 * SHEET
        self.rgb = raw["COLOR_0"][faces][:, :, :3].astype(float)
        self.alpha = raw["COLOR_0"][faces][:, :, 3]
        self.ao = ao[1:][faces].astype(int)
        self.box = self.p.min((0, 1)), self.p.max((0, 1))
        self.weld = self.pieces(faces, len(raw["POSITION"]))
        self.leaves = None

    @staticmethod
    def pieces(faces, count):
        root = np.arange(count)

        def find(a):
            while root[a] != a:
                root[a] = root[root[a]]
                a = root[a]
            return a

        for a, b, c in faces:
            x, y, z = find(a), find(b), find(c)
            root[y] = x
            root[z] = x
        return np.array([find(a) for a in faces[:, 0]])

    def geometry(self):
        cross = np.cross(self.p[:, 1] - self.p[:, 0], self.p[:, 2] - self.p[:, 0])
        length = np.linalg.norm(cross, axis=1)
        return cross / np.maximum(length, 1e-12)[:, None], length / 2

    def within(self, x, y, w, h):
        at = self.uv.mean(1)
        return (at[:, 0] >= x) & (at[:, 0] < x + w) & (at[:, 1] >= y) & (at[:, 1] < y + h)

    def groups(self, mask=None):
        for piece in np.unique(self.weld if mask is None else self.weld[mask]):
            where = self.weld == piece
            yield np.flatnonzero(where if mask is None else where & mask)

    def drop(self, mask):
        for name in ("p", "n", "uv", "rgb", "alpha", "ao", "weld"):
            setattr(self, name, getattr(self, name)[~mask])

    def pin(self):
        lo, hi = self.box
        loose = self.leaves["p"].reshape(-1, 3)
        loose[:] = loose.clip(lo, hi)
        for axis in range(3):
            for bound, pick in ((lo, np.argmin), (hi, np.argmax)):
                if abs(self.p[:, :, axis] - bound[axis]).min() > self.scale[axis]:
                    i = pick(loose[:, axis])
                    twins = (loose == loose[i]).all(1)
                    loose[twins, axis] = bound[axis]

    def stream(self, p, n, uv, rgb, alpha, ao):
        q = np.rint((p.reshape(-1, 3) - self.shift) / self.scale).clip(-32767, 32767).astype("<i2")
        n = n.reshape(-1, 3)
        n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        rows = np.zeros(len(q), [("p", "<i2", 3), ("n", "i1", 3), ("uv", "<u2", 2), ("c", "u1", 4), ("a", "u1")])
        rows["p"], rows["n"] = q, np.rint(n * 127).astype("i1")
        rows["uv"] = np.rint(uv.reshape(-1, 2) * 65535).clip(0, 65535).astype("<u2")
        rows["c"][:, :3] = np.rint(rgb.reshape(-1, 3)).clip(0, 255).astype("u1")
        rows["c"][:, 3], rows["a"] = alpha.reshape(-1), ao.reshape(-1)
        _, first, inverse = np.unique(rows, return_index=True, return_inverse=True)
        order = np.argsort(first)
        rank = np.empty_like(order)
        rank[order] = np.arange(len(order))
        rows = rows[first[order]]
        streams = {
            "POSITION": np.pad(rows["p"], ((0, 0), (0, 1))),
            "NORMAL": np.pad(rows["n"], ((0, 0), (0, 1))),
            "TEXCOORD_0": rows["uv"],
            "COLOR_0": rows["c"],
        }
        return streams, rank[inverse.reshape(-1)].astype("<u2"), rows["a"].tobytes()

    @staticmethod
    def leafy(doc):
        primitive = json.loads(json.dumps(doc["meshes"][0]["primitives"][0]))
        slots = {**{(k,): v for k, v in primitive["attributes"].items()}, (): primitive["indices"]}
        for key, index in slots.items():
            accessor = dict(doc["accessors"][index])
            doc["bufferViews"].append(dict(doc["bufferViews"][accessor["bufferView"]]))
            accessor["bufferView"] = len(doc["bufferViews"]) - 1
            doc["accessors"].append(accessor)
            if key:
                primitive["attributes"][key[0]] = len(doc["accessors"]) - 1
            else:
                primitive["indices"] = len(doc["accessors"]) - 1
        material = json.loads(json.dumps(doc["materials"][primitive["material"]]))
        material.update(name="climber", alphaMode="MASK", alphaCutoff=0.45, doubleSided=True)
        doc["materials"].append(material)
        primitive["material"] = len(doc["materials"]) - 1
        doc["meshes"][0]["primitives"].append(primitive)

    def save(self, path):
        count = len(self.p) + (0 if self.leaves is None else len(self.leaves["p"]))
        if count > self.source_faces:
            raise ValueError(f"{path.name} {count}/{self.source_faces}")
        parts = [self.stream(self.p, self.n, self.uv / SHEET, self.rgb, self.alpha, self.ao)]
        doc = json.loads(json.dumps(self.doc))
        if self.leaves is not None:
            leaf = self.leaves
            parts.append(self.stream(leaf["p"], leaf["n"], leaf["uv"], leaf["rgb"], np.full(leaf["ao"].shape, 255), leaf["ao"]))
            self.leafy(doc)
        binary = bytearray()
        for primitive, (streams, indices, _) in zip(doc["meshes"][0]["primitives"], parts):
            items = [(primitive["attributes"][k], v) for k, v in streams.items()]
            for index, stream in items + [(primitive["indices"], indices)]:
                accessor = doc["accessors"][index]
                accessor["count"] = len(stream)
                accessor.pop("byteOffset", None)
                view = doc["bufferViews"][accessor["bufferView"]]
                view.update(byteOffset=len(binary), byteLength=stream.nbytes)
                if "byteStride" in view:
                    view["byteStride"] = stream.strides[0]
                binary += stream.tobytes()
                binary += b"\0" * (-len(binary) % 4)
            box = doc["accessors"][primitive["attributes"]["POSITION"]]
            box["min"], box["max"] = (f(0).tolist() for f in (streams["POSITION"][:, :3].min, streams["POSITION"][:, :3].max))
        doc["buffers"][0]["byteLength"] = len(binary)
        header = json.dumps(doc, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        path.write_bytes(
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(binary), len(header), b"JSON")
            + header
            + struct.pack("<I4s", len(binary), b"BIN\0")
            + bytes(binary)
        )
        path.with_suffix(".ao").write_bytes(bytes([2]) + b"".join(ao for _, _, ao in parts))
