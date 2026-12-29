"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["071"]
TIER = {"071": 2, "071-medium": 3, "071-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_rebar(tris, labels):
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

    for xx, yy, t, n in [(-0.5, 0.5, 2.0, 6), (0.5, 0.46, 1.72, 5)]:
        for dx in (-0.28, 0, 0.28):
            for dy in (-0.28, 0, 0.28):
                if not dx and not dy:
                    continue
                m, d = above(xx + dx, yy + dy)
                assert m == "sheared" and abs(d - (5 - t + (0.04 if dx * dy == 0 else 0))) < 0.001
        for k in range(n):
            assert ray([xx + 0.10, yy - 0.45, 0.28 + 0.30 * k], [0, 1, 0])[0] == "hoop"
            ksign = -1 if (k + n) % 2 else 1
            assert (
                ray([xx + ksign * 0.207, yy + ksign * 0.262, 0.28 + 0.30 * k + 0.04], [0, 0, -1])[0]
                == "hoop"
            )
    assert labels.count("lash") == 88
    for row, n in enumerate((7, 6, 5)):
        for j in range(n):
            for sign in (-1, 1):
                assert (
                    ray(
                        [2 * sign, -0.42 + (j - (n - 1) * 0.5) * 0.1, 0.165 + 0.08659 * row], [-sign, 0, 0]
                    )[0]
                    == "sheared"
                )
    for sign in (-1, 1):
        assert above(sign * 0.4, -0.42)[0] == "zinc"
        assert above(sign * 0.75, -0.92)[0] == "larch"
    print("16 uprights, 6/5 hoops, 44 corner knots, two skids, 18 bars with two straps")


def verify(name):
    cap = [828, 1242, 1656][TIER[name] - 2]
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
        if m["name"] == "lash":
            from io import BytesIO

            from PIL import Image

            assert m["doubleSided"] and m["alphaMode"] == "MASK" and abs(m["alphaCutoff"] - 0.34) < 0.001
            mask = np.asarray(Image.open(BytesIO(raw)).getchannel("A")) > 255 * 0.34
            covered = np.zeros(len(idx))
            for i in range(24):
                for j in range(24 - i):
                    u, v = (i + 0.32) / 24, (j + 0.32) / 24
                    xy = (256 * (ua * (1 - u - v) + ub * u + uc * v)).astype(int)
                    covered += mask[xy[:, 1], xy[:, 0]]
            assert covered.min() > 8 and covered.max() < 240
        else:
            assert im["mimeType"] == "image/jpeg" and raw[:2] == b"\xff\xd8"
        textures[m["name"]] = sha(raw)

    check_rebar(np.concatenate(shapes), labels)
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
