"""Read the three embedded GLB binary payloads independently of Blender."""

import hashlib
import json
import struct
from pathlib import Path

import numpy as np

BASE = Path.home() / "ssd/ironflare/rebuild323"
SPEC = json.loads((BASE / "spec.json").read_text())["031"]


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
        assert mat.get("alphaMode", "OPAQUE") == "OPAQUE"
        tex_id = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        tex = manifest["textures"][tex_id]
        sampler = manifest["samplers"][tex["sampler"]]
        assert sampler.get("wrapS", 10497) == sampler.get("wrapT", 10497) == 10497
        image = manifest["images"][tex["source"]]
        data = view(image["bufferView"])
        assert image["mimeType"] == "image/jpeg" and data[:2] == b"\xff\xd8"
        textures[mat["name"]] = hashlib.sha256(data).hexdigest()
    assert len(textures) == 13
    vertices = []
    count = 0
    for part in manifest["meshes"][0]["primitives"]:
        assert part.get("mode", 4) == 4
        attributes = part["attributes"]
        pts = load(attributes["POSITION"])
        normals = load(attributes["NORMAL"])
        uv = load(attributes["TEXCOORD_0"])
        assert np.isfinite(pts).all() and np.isfinite(uv).all()
        assert uv.min() >= 0 and uv.max() <= 1
        assert np.allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-5)
        tri = load(part["indices"]).reshape(-1, 3)
        assert tri.max() < len(pts) and len(pts) == len(uv) == len(normals)
        a, b, c = pts[tri.T]
        assert np.linalg.norm(np.cross(b - a, c - a), axis=1).min() > 1.0e-10
        vertices.append(pts[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0]))
        xyz = vertices[-1]
        material = manifest["materials"][part["material"]]["name"].split(" | ")[1]
        if material == "Glass":
            assert len(tri) == 4
            for side, cy in ((1, -0.9), (-1, -0.3)):
                pane = xyz[side * xyz[:, 0] > 2.6]
                assert len(pane) == 4 and abs(pane[:, 1].mean() - cy) < 1e-5
        if material == "Iron":
            top = xyz[xyz[:, 2] > 5.715]
            assert np.max(np.linalg.norm(top[:, :2] - [1.25, 0.55], axis=1)) < 0.239
        if material == "Snow":
            side = xyz[(xyz[:, 0] > 2.74) & (xyz[:, 2] < 1.5)]
            rear = xyz[(xyz[:, 1] > 2.74) & (xyz[:, 2] < 1.5) & (xyz[:, 0] < 2.19)]
            for mound, axis in ((side, 0), (rear, 1)):
                assert mound[:, 2].min() < 0 and mound[:, 2].max() > 0.61
                assert mound[mound[:, axis].argmax(), 2] < 0
                assert mound[:, axis].min() < 2.918 and mound[:, axis].max() > 3.47
        if material == "Zinc":
            height_above_pitch = xyz[:, 2] - (4.971 - 0.552 * xyz[:, 0])
            assert height_above_pitch.min() < 0.139 and height_above_pitch.max() > 0.413
            assert np.allclose(xyz[:, :2].mean(axis=0), [1.25, 0.55], atol=0.04)
        count += len(tri)
    vertices = np.vstack(vertices)
    assert np.allclose(vertices.min(axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(vertices.max(axis=0), SPEC["hi"], atol=0.002)
    assert count <= int(SPEC["cap"] * factor)
    print(tier, count, "triangles,", len(textures), "embedded textures")
    return textures


if __name__ == "__main__":
    low = check("031", 1.0)
    medium = check("031-medium", 1.5)
    high = check("031-high", 2.0)
    assert low == medium == high
    print("All tiers use the same material names and identical JPEG payloads.")
