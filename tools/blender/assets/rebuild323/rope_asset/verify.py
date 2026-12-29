"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["032"]
TIER = {"032": 2, "032-medium": 3, "032-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_span(triangles):
    """Check the welded geometry, then fit its endpoints like alpinelift.zig."""
    from collections import Counter

    assert (abs(triangles[:, :, 0]) > 1.74).all()
    assert np.all(np.sign(triangles[:, :, 0]) == np.sign(triangles[:, 0:1, 0]))
    for sign in (-1, 1):
        tube = triangles[triangles[:, 0, 0] * sign > 0]
        points, faces = np.unique(tube.reshape(-1, 3), axis=0, return_inverse=True)
        faces = faces.reshape(-1, 3)
        edges = Counter((a, b) for f in faces for a, b in zip(f, np.roll(f, 1)))
        assert all(count == 1 and edges[b, a] == 1 for (a, b), count in edges.items())
        assert len(points) - len(edges) // 2 + len(faces) == 2
        known = {0}
        while True:
            more = {a for a, b in edges if b in known}
            if more.issubset(known):
                break
            known.update(more)
        assert len(known) == len(points)
        for end in (-1, 1):
            tail = points[points[:, 1] * end > 6]
            mid = (tail.min(0) + tail.max(0)) / 2
            assert abs(mid[0] * 1.82 * 1.3 / 1.799 - sign * 1.82 * 1.3) < 0.0001
            assert abs(mid[2]) < 0.0001
            assert tail[:, 1].min() * end > 6.0
        center = points[np.abs(points[:, 1]) < 0.01]
        assert abs(0.5 * (center[:, 2].min() + center[:, 2].max()) + 0.4) < 0.0001


def check_coverage(image):
    """Look for missing columns as a side view drops below one pixel per rope."""
    from PIL import Image

    with Image.open(image) as frame:
        gray = frame.convert("L")
    for scale in (1, 4, 8):
        for offset in range(0, scale, max(scale // 4, 1)):
            # Area filter at four subpixel phases on the approved studio backdrop.
            shifted = gray.crop((0, offset, 800, 640 + offset))
            a = np.asarray(
                shifted.resize((800 // scale, 640 // scale), Image.Resampling.BOX), dtype=float
            )
            backdrop = float(np.median(a[10:20]))
            x = np.arange(48 // scale, 752 // scale)
            for row in (322.5, 341.5):
                y = np.rint((row - 23 * ((x * scale - 400.0) / 356) ** 2 - offset) / scale - 0.5).astype(
                    int
                )
                stripe = a[y[:, None] + np.arange(-1, 2), x[:, None]]
                assert (backdrop - np.min(stripe, axis=1) > 4).all(), (image, scale, offset, row)


def verify(name):
    cap = SPEC["cap"] * TIER[name] // 2
    for fmt in ("blend", "glb"):
        path = DEST / (name + "." + fmt)
        audit = json.loads(Path(str(path) + ".audit.json").read_text())
        assert audit["technical_limits_passed"] and not audit["findings"]
        data = path.read_bytes()
        assert audit["input_sha256"] == sha(data)
        assert audit["counts"]["mesh_instances"] == 1
        if fmt == "blend":
            assert all(t["packed"] for t in audit["textures"])
            native = audit["counts"]["triangles_with_instances"]
        else:
            assert audit["counts"]["triangles_with_instances"] == native <= cap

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
    check_span(np.concatenate(pieces))
    from PIL import Image

    for angle in ("front", "rear", "entry", "back", "left", "right"):
        image = DEST / (name + "-" + angle + ".png")
        assert image.stat().st_mtime >= (DEST / (name + ".blend")).stat().st_mtime
        with Image.open(image) as im:
            assert im.size == (800, 640)
            im.verify()
        if angle in ("left", "right"):
            check_coverage(image)
    for key, op in [("lo", np.min), ("hi", np.max)]:
        assert np.allclose(op(vertices, axis=0), SPEC[key], atol=0.002)
    print(name, triangles, cap, len(textures), "embedded material textures")
    return textures


if __name__ == "__main__":
    maps = [verify(name) for name in sys.argv[1:] or TIER]
    assert all(item == maps[0] for item in maps)
    print("Verified matching material names and identical albedo payloads.")
