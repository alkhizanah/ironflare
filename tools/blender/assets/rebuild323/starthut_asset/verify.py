"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["037"]
TIER = {"037": 2, "037-medium": 3, "037-high": 4}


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

    def front(x, z):
        return ray([x, -3, z], [0, 1, 0])

    def above(x, y):
        return ray([x, y, 5], [0, 0, -1])

    for s in [-1, 1]:
        latch, reach = front(s * 0.79, 0.866)
        assert latch in ("tin", "iron") and 0.94 < reach < 1.05, (s, latch, reach)
        assert front(s * 0.82, 1.235)[0] == "amber"
        assert front(s * 0.877, 1.901)[0] == "red"
        assert front(s * 0.817, 0.23)[0] in ("tin", "packed")
        assert above(s * 0.82, -1.911)[0] == "amber"
        assert above(s * 1.04, -0.923)[0] == "snow"
        assert above(s * 0.68, 0.568)[0] == "snow"
        assert ray([2 * s, 1.145, 1.02], [-s, 0, 0])[0] == ("clapboard" if s > 0 else "leeward")
    assert front(-1.036, 1.095)[0] == "timer"
    assert front(-0.42, 0.862)[0] == "red"
    assert front(-0.03, 0.862)[0] == "white"
    assert front(0.439, 0.862)[0] == "red"
    assert front(0.423, 1.57)[0] == "wall" and front(0.423, 1.57)[1] > 4.39
    assert front(0.23, 2.826)[0] == "red"
    assert front(-0.059, 3.168)[0] == "dial"
    assert front(0.375, 0.149)[0] == "kick"
    assert ray([2, 0.065, 2.097], [-1, 0, 0])[0] == "glass"
    assert ray([-2, 0.065, 2.097], [1, 0, 0])[0] == "leeward"
    for j in range(7):
        assert above(0.00037, -0.613 + j * 0.372)[0] == "snow"
    for j in range(9):
        assert ray([0.194, -2.151 + j * 0.19, 0.35], [0, 0, -1])[0] == "packed"
    print("Checked 9 launch boards, roof, enclosure, window, clock, barrier and timing gear.")


def verify(name):
    cap = [1424, 2136, 2848][TIER[name] - 2]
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
        assert idx.max() < len(pos)
        a, b, c = pos[idx].transpose(1, 0, 2)
        assert np.min(np.linalg.norm(np.cross(b - a, c - a), axis=1)) > 1.0e-10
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
