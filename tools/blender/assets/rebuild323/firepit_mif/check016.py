"""Read the three embedded GLB binary payloads independently of Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

BASE = Path.home() / "ssd/ironflare/rebuild323"
SPEC = json.loads((BASE / "spec.json").read_text())["016"]


def check(tier, factor):
    raw = (BASE / "mif" / (tier + ".glb")).read_bytes()
    assert struct.unpack_from("<4sII", raw) == (b"glTF", 2, len(raw))
    json_length = struct.unpack_from("<I", raw, 12)[0]
    manifest = json.loads(raw[20 : 20 + json_length])
    binary = memoryview(raw)[28 + json_length :]
    assert len(manifest["meshes"]) == len(manifest["nodes"]) == 1
    assert not set(manifest["nodes"][0]) & {
        "scale",
        "translation",
        "rotation",
        "matrix",
    }

    def view(number):
        record = manifest["bufferViews"][number]
        start = record.get("byteOffset", 0)
        return binary[start : start + record["byteLength"]]

    def load(number):
        record = manifest["accessors"][number]
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[record["componentType"]]
        return np.frombuffer(
            view(record["bufferView"]), dtype=dtype, offset=record.get("byteOffset", 0)
        ).reshape(record["count"], -1)

    textures = {}
    for mat in manifest["materials"]:
        tex_id = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        tex = manifest["textures"][tex_id]
        sampler = manifest["samplers"][tex["sampler"]]
        assert sampler.get("wrapS", 10497) == sampler.get("wrapT", 10497) == 10497
        image = manifest["images"][tex["source"]]
        data = view(image["bufferView"])
        if mat["name"].endswith("Flame"):
            assert image["mimeType"] == "image/png" and data[:4] == b"\x89PNG"
            assert mat["alphaMode"] == "BLEND" and "emissiveTexture" in mat
        else:
            assert image["mimeType"] == "image/jpeg" and data[:2] == b"\xff\xd8"
        textures[mat["name"]] = hashlib.sha256(data).hexdigest()
    found = False
    vertices = []
    count = 0
    for part in manifest["meshes"][0]["primitives"]:
        assert part.get("mode", 4) == 4
        attributes = part["attributes"]
        pts = load(attributes["POSITION"])
        normals = load(attributes["NORMAL"])
        uv = load(attributes["TEXCOORD_0"])
        assert np.isfinite(pts).all() and np.isfinite(uv).all()
        assert np.allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-5)
        tri = load(part["indices"]).reshape(-1, 3)
        assert tri.max() < len(pts) and len(pts) == len(uv) == len(normals)
        a, b, c = pts[tri.T]
        assert np.linalg.norm(np.cross(b - a, c - a), axis=1).min() > 1.0e-10
        vertices.append(pts[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0]))
        if manifest["materials"][part["material"]]["name"].endswith("Flame"):
            expected = np.array(
                [[p for p, rgb in face] for face in flame()], dtype=np.float32
            )
            actual = vertices[-1][tri].astype(np.float32)
            assert actual.shape == (90, 3, 3) and np.array_equal(expected, actual), (
                "Captured flame vertices changed"
            )
            found = True
        count += len(tri)
    assert found
    vertices = np.vstack(vertices)
    assert np.allclose(vertices.min(axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(vertices.max(axis=0), SPEC["hi"], atol=0.002)
    assert count <= int(SPEC["cap"] * factor)
    print(tier, count, "triangles,", len(textures), "embedded textures")
    return textures


if __name__ == "__main__":
    low = check("016", 1.0)
    medium = check("016-medium", 1.5)
    high = check("016-high", 2.0)
    assert low == medium == high
    print("All tiers use the same material names and identical albedo payloads.")
