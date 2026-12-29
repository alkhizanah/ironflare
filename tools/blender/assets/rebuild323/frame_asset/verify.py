"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["057"]
TIER = {"057": 2, "057-medium": 3, "057-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_frame(tris, labels):
    # Verify the mechanical interfaces in the actual export, in metres, Z up.
    def ray(origin, axis):
        a, b, c = tris.transpose(1, 0, 2)
        u, v = b - a, c - a
        d = np.array(axis)
        h = np.cross(d, v)
        f = np.sum(u * h, axis=1)
        valid = np.abs(f) > 1.0e-11
        f[~valid] = 1
        r = origin - a
        q = np.cross(r, u)
        ta = np.sum(r * h, axis=1) / f
        tb = q @ d / f
        distance = np.sum(v * q, axis=1) / f
        valid &= (ta >= -1.0e-6) & (tb >= -1.0e-6) & (ta + tb <= 1 + 1.0e-6) & (distance > 0) & (f > 0)
        if not np.any(valid):
            return None, np.inf
        nearest = np.argmin(np.where(valid, distance, np.inf))
        return labels[nearest], distance[nearest]

    # Each member has a full lower flange reaching both 336 mm-wide
    # column heads. Check every endpoint in the exported geometry rather
    # than inferring the presence of a beam from the adjacent deck.
    soles = tris[np.array(labels) == "primer"]
    for level, count in ((1, 38), (2, 34)):
        flat = soles[np.all(np.isclose(soles[:, :, 2], 3.6 * level - 0.36, atol=1e-5), axis=1)]
        assert len(flat) == 2 * count
        centers = set()
        for face in flat:
            a, b = face[:, :2].min(0), face[:, :2].max(0)
            assert np.allclose(sorted(b - a), [0.228, 3.664], atol=0.0001)
            centers.add(tuple(np.rint((a + b) * 0.5).astype(int)))
        assert len(centers) == count
    # The same 24 feet, two setbacks and every installed deck bay.
    for i in range(6):
        for j in range(4):
            x, y = 4 * i - 2, 2 - 4 * j
            mat, d = ray([x + 0.276, y + 0.27, 0.3], [0, 0, -1])
            assert mat == "concrete" and abs(d - 0.209) < 0.001
            for z in (1.8, 5.45):
                m, d = ray([x, y - 0.39, z], [0, 1, 0])
                occupied = z < 2 or j != 3 or i not in (0, 5)
                assert (d < 0.5) == occupied
    for level in (1, 2):
        holes = {(0, 0)} if level == 1 else {(0, 2), (4, 2), (1, 0), (2, 1), (4, 0)}
        for i in range(5):
            for j in range(3):
                x, y = 4 * i + 0.233, -4 * j - 0.574
                mat, d = ray([x, y, level * 3.6 + 0.18], [0, 0, -1])
                if (i, j) not in holes:
                    assert mat in ("ridge", "return", "deck") and d < 0.27, (i, j, mat, d)
                else:
                    assert d > 0.45
    for z, start, direction in [(0, -1.8, 1), (3.6, 17.8, -1)]:
        for j in range(12):
            m, d = ray([start + direction * (j + 0.5) * 0.3, 0.93, z + 0.3 * (j + 1) + 0.12], [0, 0, -1])
            assert m == "grip" and abs(d - 0.12) < 0.001
    for x, y, h in [(4, 2, 0), (12, -10, 0), (0, 2, 3.6), (8, -10, 3.6), (16, 2, 3.6)]:
        m, d = ray([x, y - 0.3, h + 1.679], [0, 1, 0])
        assert m == "yellow" and abs(d - 0.254) < 0.004
    for j in range(6):
        m, d = ray([1.2 + j * 0.5, -8, 4.05], [0, 0, -1])
        assert m in ("deck", "yellow") and abs(d - 0.21) < 0.001
    print(
        "All 24 pads and columns, 24 occupied floor bays, open cuts, five braces, six loose joists and both 12-step flights verified."
    )


def verify(name):
    cap = [7212, 11034, 14712][TIER[name] - 2]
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
    shapes = []
    labels = []
    triangles = 0
    for prim in mesh["primitives"]:
        assert prim.get("mode", 4) == 4
        attrs = prim["attributes"]
        pos, normal, uv = [accessor(attrs[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
        assert len(pos) == len(normal) == len(uv) and uv.shape[1] == 2
        assert np.allclose(np.linalg.norm(normal, axis=1), 1, atol=0.001)
        idx = accessor(prim["indices"]).reshape(-1, 3)
        ua, ub, uc = uv[idx].transpose(1, 0, 2)
        assert np.abs(np.linalg.det(np.stack((ub - ua, uc - ua), axis=1))).min() > 1.0e-12
        assert idx.max() < len(pos)
        a, b, c = pos[idx].transpose(1, 0, 2)
        cross = np.cross(b - a, c - a)
        assert np.min(np.linalg.norm(cross, axis=1)) > 1e-10
        assert np.all((cross * normal[idx].mean(axis=1)).sum(axis=1) > 0)
        triangles += len(idx)
        vertices.extend(pos[:, [0, 2, 1]] * [1, -1, 1])
        m = doc["materials"][prim["material"]]
        shapes.append((pos[idx][:, :, [0, 2, 1]]) * [1, -1, 1])
        labels.extend([m["name"]] * len(idx))
        slot = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        im = doc["images"][doc["textures"][slot]["source"]]
        raw = view(im["bufferView"])
        assert im["mimeType"] == "image/jpeg" and raw[:2] == b"\xff\xd8"
        textures[m["name"]] = sha(raw)

    check_frame(np.concatenate(shapes), labels)
    assert len(textures) == len(doc["materials"])
    assert triangles == native
    for key, op in [("lo", np.min), ("hi", np.max)]:
        assert np.allclose(op(vertices, axis=0), SPEC[key], atol=0.002)
    print(name, triangles, cap, len(textures), "embedded material textures")
    import os

    from PIL import Image

    if os.getenv("SKIP_RENDERS"):
        return textures
    for viewname in os.getenv("IF_VIEWS", "front,rear,entry,back,left,right").split(","):
        shot = DEST / f"{name}-{viewname}.png"
        assert shot.stat().st_mtime >= path.stat().st_mtime
        with Image.open(shot) as frame:
            assert frame.size == (800, 640)
            frame.verify()
    return textures


if __name__ == "__main__":
    maps = [verify(name) for name in sys.argv[1:] or TIER]
    assert all(item == maps[0] for item in maps)
    print("Verified matching material names and identical albedo payloads.")
