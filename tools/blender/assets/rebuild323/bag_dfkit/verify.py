"""Check the actual DFKit exports and corresponding review images."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "dfkit"
SPEC = json.loads((ROOT / "spec.json").read_text())["044"]
TIER = {"044": 2, "044-medium": 3, "044-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(name):
    cap = SPEC["cap"] * TIER[name] // 2
    path = DEST / (name + ".glb")
    data = path.read_bytes()
    stats = json.loads((DEST / (name + ".stats.json")).read_text())
    native = stats["triangles"]
    assert native <= cap
    magic, version, length, size, block = struct.unpack_from("<4sIII4s", data)
    assert magic == b"glTF" and length == len(data) and version == 2 and block == b"JSON"
    doc = json.loads(data[20 : 20 + size])
    payload = memoryview(data)[28 + size :]
    (node,) = doc["nodes"]
    assert node["mesh"] == 0 and not {"translation", "rotation", "scale", "matrix"}.intersection(node)
    (mesh,) = doc["meshes"]

    def view(index):
        desc = doc["bufferViews"][index]
        assert desc["buffer"] == 0
        offset = desc.get("byteOffset", 0)
        return payload[offset : offset + desc["byteLength"]]

    def accessor(index):
        acc = doc["accessors"][index]
        dtype = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[acc["componentType"]]
        out = np.frombuffer(view(acc["bufferView"]), dtype=dtype, offset=acc.get("byteOffset", 0))
        assert np.isfinite(out).all()
        return out.reshape(acc["count"], -1)

    textures = {}
    vertices = []
    pieces = []
    triangles = 0
    for prim in mesh["primitives"]:
        assert prim.get("mode", 4) == 4
        attrs = prim["attributes"]
        pos, normal, uv = [accessor(attrs[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
        assert len(pos) == len(normal) == len(uv) and uv.shape[1] == 2
        assert np.allclose(np.linalg.norm(normal, axis=1), 1, atol=0.001)
        idx = accessor(prim["indices"]).reshape(-1, 3)
        assert idx.max() < len(pos)
        a, b, c = uv[idx].transpose(1, 0, 2)
        u, v = b - a, c - a
        assert np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]).min() > 1e-10
        assert len({tuple(sorted(map(tuple, t))) for t in pos[idx]}) == len(idx)
        a, b, c = pos[idx].transpose(1, 0, 2)
        assert np.min(np.linalg.norm(np.cross(b - a, c - a), axis=1)) > 1.0e-10
        triangles += len(idx)
        pieces.append(pos[idx][:, :, [0, 2, 1]] * [1, -1, 1])
        vertices.extend(pos[:, [0, 2, 1]] * [1, -1, 1])
        m = doc["materials"][prim["material"]]
        slot = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        im = doc["images"][doc["textures"][slot]["source"]]
        raw = view(im["bufferView"])
        assert im["mimeType"] == "image/jpeg" and raw[:2] == b"\xff\xd8"
        textures[m["name"]] = sha(raw)

    assert len(textures) == len(doc["materials"])
    assert triangles == native
    from PIL import Image

    for angle in ("front", "rear", "entry", "back", "left", "right"):
        image = DEST / (name + "-" + angle + ".png")
        assert image.stat().st_mtime >= (DEST / (name + ".blend")).stat().st_mtime
        with Image.open(image) as im:
            assert im.size == (800, 640)
            im.verify()
    for key, op in [("lo", np.min), ("hi", np.max)]:
        assert np.allclose(op(vertices, axis=0), SPEC[key], atol=0.002)
    print(name, triangles, cap, len(textures), "embedded material textures")
    return textures


if __name__ == "__main__":
    maps = [verify(name) for name in sys.argv[1:] or TIER]
    assert all(item == maps[0] for item in maps)
    print("Verified matching material names and identical albedo payloads.")
