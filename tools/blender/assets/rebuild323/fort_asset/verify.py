"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["018"]
TIER = {"018": 2, "018-medium": 3, "018-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_wall(triangles):
    """Probe wall coverage over the stepped arc with outward horizontal rays."""
    a, b, c = triangles.transpose(1, 0, 2)
    e1, e2 = b - a, c - a
    # Weld coincident UV splits before testing whether the upper wall skin
    # contains naked edges. The under-ground contact skirt remains open.
    points, idx = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    ids = idx.reshape(-1, 3)
    pairs = np.concatenate((ids[:, [0, 1]], ids[:, [1, 2]], ids[:, [2, 0]]))
    edges, valence = np.unique(np.sort(pairs, axis=1), axis=0, return_counts=True)
    assert np.all(valence[points[edges][:, :, 2].min(axis=1) > 0.14] == 2)
    count = 0
    for height in np.arange(0.015, 0.971, 0.015):
        start = -40 if height < 0.27 else -16 if height < 0.61 else 8
        theta = np.deg2rad(np.arange(start, 181 - start))
        d = np.stack((1.17 * np.cos(theta), 0.91 * np.sin(theta), np.zeros_like(theta)), axis=1)
        o = [0, 0, height] - a
        h = np.cross(d[:, None, :], e2)
        q = np.cross(o, e1)
        det = np.einsum("aji,ji->aj", h, e1)
        inv = np.divide(1, det, out=np.zeros_like(det), where=abs(det) > 1e-9)
        u = np.einsum("aji,ji->aj", h, o) * inv
        v = (d @ q.T) * inv
        t = np.einsum("ji,ji->j", q, e2) * inv
        hits = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1.000001) & (t >= 0.38) & (t <= 1.68)
        assert np.all(hits.any(axis=1)), (height, np.rad2deg(theta[~hits.any(axis=1)]))
        count += len(d)
    print(count, "radial wall probes passed")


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
    check_wall(np.concatenate(pieces))
    for key, op in [("lo", np.min), ("hi", np.max)]:
        assert np.allclose(op(vertices, axis=0), SPEC[key], atol=0.002)
    print(name, triangles, cap, len(textures), "embedded material textures")
    return textures


if __name__ == "__main__":
    maps = [verify(name) for name in sys.argv[1:] or TIER]
    assert all(item == maps[0] for item in maps)
    print("Verified matching material names and identical albedo payloads.")
