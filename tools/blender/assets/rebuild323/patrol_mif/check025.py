"""Read the three embedded GLB binary payloads independently of Blender."""

import hashlib
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BASE = Path.home() / "ssd/ironflare/rebuild323"
SPEC = json.loads((BASE / "spec.json").read_text())["025"]


def inspect_envelope(surface):
    """Test the outside of each facade with backface culling at 2 mm spacing."""
    triangles = np.concatenate(surface, axis=0)
    normal = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    center = triangles.mean(axis=1)
    for side in ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)):
        outward = np.asarray(side)
        across = np.cross(np.array([0, 0, 1]), outward)
        mask = Image.new("1", (1900, 1520))
        draw = ImageDraw.Draw(mask)
        keep = (normal @ outward > 1e-8) & (center @ outward > 1.65)
        visible = triangles[keep]
        u = (visible @ across + 1.9) * 500
        v = (visible[:, :, 2] - 0.197) * 500
        for a, b in zip(u, v):
            draw.polygon(list(zip(a, b)), fill=1)
        assert np.asarray(mask).all(), f"Open seam on facade facing {side}"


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
    surface = []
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
        if material == "Iron":
            whip = xyz[xyz[:, 2] > 5.54]
            assert len(whip) >= 5
            assert np.linalg.norm(whip[:, :2] - [1.35, 1.55], axis=1).max() < 0.034
        elif material == "Glass":
            assert len(tri) == 6
            for axis, sign, base, head in (
                (1, -1, 1.58, 2.88),
                (0, 1, 1.34, 2.78),
                (0, -1, 1.34, 2.78),
            ):
                pane = xyz[sign * xyz[:, axis] > 1.88]
                assert len(pane) == 4
                assert np.allclose(
                    [pane[:, 2].min(), pane[:, 2].max()], [base, head], atol=1e-5
                )
        elif material == "Vermilion":
            assert xyz[:, 1].min() > -1.948 and xyz[:, 1].max() < -1.74
        elif material == "Tread":
            step = xyz[xyz[:, 1] < -2.448]
            assert np.isclose(step[:, 2].max(), 0.207)
        surface.append(vertices[-1][tri])
        # A locally flipped strip can pass a silhouette test at one angle.
        winding = (np.cross(b - a, c - a) * normals[tri].mean(axis=1)).sum(axis=1)
        assert winding.min() > 0, (material, winding.min())
        st = uv[tri]
        area = np.abs(np.linalg.det(st[:, 1:] - st[:, :1]))
        assert area.min() > 1e-11, (material, area.min())
        count += len(tri)
    inspect_envelope(surface)
    vertices = np.vstack(vertices)
    assert np.allclose(vertices.min(axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(vertices.max(axis=0), SPEC["hi"], atol=0.002)
    assert count <= int(SPEC["cap"] * factor)
    print(tier, count, "triangles,", len(textures), "embedded textures")
    return textures


if __name__ == "__main__":
    low = check("025", 1.0)
    medium = check("025-medium", 1.5)
    high = check("025-high", 2.0)
    assert low == medium == high
    print("All tiers use the same material names and identical JPEG payloads.")
