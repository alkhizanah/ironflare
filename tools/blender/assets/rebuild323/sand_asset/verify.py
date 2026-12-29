"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["072"]
TIER = {"072": 2, "072-medium": 3, "072-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_sand(tris, labels):
    # Probe the ridge, damp shovel face and the opposing bank in metres, Z up.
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

    assert abs(5 - above(0.4247, 0.2048)[1] - 1.6222) < 0.0002
    assert min(5 - above(u, v)[1] for u, v in ((0.3, 0.2), (0.51, 0.21), (0.41, 0.12))) > 1.49
    for z in (0.5, 0.72, 0.95):
        mat, d = front(0.58, z)
        assert mat == "slice"
        sides = (front(0.29, z)[1] + front(0.88, z)[1]) * 0.5
        assert d > sides + 0.04, (z, d, sides)
        assert ray([0.58, 3, z], [0, -1, 0])[0] == "loose"
    assert labels.count("slice") == 24
    # In the common studio, Z=-6 mm is the receiving plane. The masked
    # toe stays close to the ground so it cannot read as a floating rim.
    fringe = tris[np.asarray(labels) == "fines", :, 2]
    assert np.all((fringe > -0.006) & (fringe < 0))
    assert len(fringe) in (36, 46, 56)
    print("Surveyed crest, one recessed blade face, continuous rear slope and fine apron verified.")


def verify(name):
    cap = [352, 528, 704][TIER[name] - 2]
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
        if m["name"] == "fines":
            from io import BytesIO

            from PIL import Image

            assert m["doubleSided"] and m["alphaMode"] == "MASK" and abs(m["alphaCutoff"] - 0.43) < 0.001
            mask = np.asarray(Image.open(BytesIO(raw)).getchannel("A")) > 255 * 0.43
            covered = np.zeros(len(idx))
            assert mask[:4].all() and not mask[-4:].any()
            for i in range(28):
                for j in range(28 - i):
                    u, v = (i + 0.32) / 28, (j + 0.32) / 28
                    xy = ([1024, 256] * ((ua * (1 - u - v) + ub * u + uc * v) % 1)).astype(int)
                    covered += mask[xy[:, 1], xy[:, 0]]
            assert covered.min() > 9 and covered.max() < 396
        else:
            assert im["mimeType"] == "image/jpeg" and raw[:2] == b"\xff\xd8"
        textures[m["name"]] = sha(raw)

    check_sand(np.concatenate(shapes), labels)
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
