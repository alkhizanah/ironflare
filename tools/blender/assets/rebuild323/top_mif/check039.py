"""Read the three embedded GLB binary payloads independently of Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

BASE = Path.home() / "ssd/ironflare/rebuild323"
SPEC = json.loads((BASE / "spec.json").read_text())["039"]


def check_span(tier, wire):
    # Use the captured #032 export and the final span scale and shear in
    # src/client/alpinelift.zig. Yaw is reversed for the descending span.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from check_lift import positions

    rope = positions(BASE / "mif" / (tier.replace("039", "032") + ".glb"))
    left = 4.492760 + 1.3 * 9.115
    right = 5.387988 + 10.81
    half = (left + right) * 0.5
    rope[:, 0] *= -1.82 * 1.3 / 1.799
    rope[:, 1] = (
        half
        + (half - 12.172598 - 3.84) / 0.4 * rope[:, 1]
        - (right - left) * rope[:, 2] / 12
    )
    rope[:, 2] = 54 - rope[:, 2] * 8 / 12
    for sign in [-1, 1]:
        knot = rope[(rope[:, 2] > 58) & (sign * rope[:, 0] > 0)]
        center = (knot.min(0) + knot.max(0)) * 0.5
        diff = 1000 * np.linalg.norm(
            center[:2] - [wire[sign][0], wire[sign][2] + 5.387988]
        )
        overlap = 1000 * (center[2] - (64 - wire[sign][1]))
        print(
            tier, "span offset (mm)", round(diff, 4), "overlap (mm)", round(overlap, 3)
        )
        assert diff < 0.25 and overlap > 19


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
    assert len(textures) == 17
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
        if material == "Rope":
            # Match the actual last span at (world z=58, local y=6).
            wire = {}
            for sign in (-1, 1):
                ring = xyz[(xyz[:, 1] > 6.009) & (sign * xyz[:, 0] > 0)]
                assert len(ring) >= 4
                center = (ring.max(axis=0) + ring.min(axis=0)) * 0.5
                assert np.allclose(
                    center, [sign * 1.82 * 1.3, 6.01004, 10.81], atol=0.00002
                )
                assert np.min(xyz[:, 1]) < -5.61
                wire[sign] = center
            check_span(tier, wire)
        if material == "Grating":
            assert np.allclose(xyz[:, 2].max(), 3.96)
            shoulder = xyz[xyz[:, 2] > 3.95]
            assert np.allclose(shoulder[:, 1], -4.353)
            assert np.allclose(np.ptp(shoulder[:, 0]), 4.9)
        if material == "Bearing":
            post = xyz[
                (np.abs(xyz[:, 0]) < 0.36)
                & (np.abs(xyz[:, 1] + 3.24) < 0.36)
                & (xyz[:, 2] < 9.44)
            ]
            assert post[:, 2].min() < 4.3 and post[:, 2].max() > 9.4
            beam = xyz[
                (np.abs(xyz[:, 1] + 3.24) < 0.23) & (np.abs(xyz[:, 2] - 10.393) < 0.22)
            ]
            assert np.ptp(beam[:, 0]) > 6.70
        if material == "Spun":
            bearing = xyz[
                (np.abs(xyz[:, 0]) < 0.75)
                & (np.abs(xyz[:, 1] + 3.24) < 0.7)
                & (xyz[:, 2] > 9.228)
            ]
            assert bearing[:, 2].min() < 9.26 and bearing[:, 2].max() > 10.5
        if material == "Glazing":
            assert len(tri) == 10
        if material == "Yellow":
            assert abs(xyz[:, 1].min() - SPEC["lo"][1]) < 1e-5
        a, b, c = uv[tri.T]
        assert (
            np.abs(
                (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1])
                - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
            ).min()
            > 1e-11
        )
        count += len(tri)
    vertices = np.vstack(vertices)
    assert np.allclose(vertices.min(axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(vertices.max(axis=0), SPEC["hi"], atol=0.002)
    assert count <= (2556 if factor == 1 else int(SPEC["cap"] * factor))
    print(tier, count, "triangles,", len(textures), "embedded textures")
    return textures


if __name__ == "__main__":
    low = check("039", 1.0)
    medium = check("039-medium", 1.5)
    high = check("039-high", 2.0)
    assert low == medium == high
    print("All tiers use the same material names and identical JPEG payloads.")
