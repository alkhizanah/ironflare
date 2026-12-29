"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["036"]
TIER = {"036": 2, "036-medium": 3, "036-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_mask(raw, m, tri):
    from PIL import Image
    from io import BytesIO

    assert m["doubleSided"] and m["alphaMode"] == "MASK"
    assert abs(m["alphaCutoff"] - 0.39) < 0.0001
    atlas = Image.open(BytesIO(raw))
    assert atlas.mode == "RGBA" and atlas.size == (2048, 1024)
    mask = np.asarray(atlas.getchannel("A")) > m["alphaCutoff"] * 255
    for cell in range(8):
        x = cell % 4 * 512
        y = cell // 4 * 512
        patch = mask[y : y + 512, x : x + 512]
        assert 0.18 < patch.mean() < 0.88 and patch[506, 256] and not patch[:3].any()
    assert tri.min() > 0 and tri.max() < 1
    a, b, c = tri.transpose(1, 0, 2)
    u, v = b - a, c - a
    assert np.min(abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])) > 1.0e-9
    covered = np.zeros(len(a), dtype=int)
    for i in range(22):
        for j in range(22 - i):
            samples = (a + u * ((i + 0.33) / 22) + v * ((j + 0.33) / 22)) * atlas.size
            x, y = samples.astype(int).T
            covered += mask[y, x]
    print(
        len(tri), "foliage triangles, empty", np.sum(covered == 0), "mean coverage", covered.mean() / 253
    )
    assert covered.min() > 0


def check_insertions(bark, needles, uv):
    # Centerline in the atlas runs from texel 506 up to 5. Verify every
    # spray root lies on a parent rib or inside the trunk or a wood limb.
    texels = uv * [2048, 1024] % 512
    rib = np.abs(texels[:, :, 0] - 256) < 0.002
    root = rib & (np.abs(texels[:, :, 1] - 506) < 0.002)
    bases = np.unique(needles[root], axis=0)
    segments = needles[rib.sum(1) == 2]
    ribsegments = rib[rib.sum(1) == 2]
    p, q = segments[ribsegments].reshape(-1, 2, 3).transpose(1, 0, 2)
    d = q - p
    linked = []
    for origin in bases:
        # Consider only the interior of other ribs. Own rib has an endpoint here.
        t = ((origin - p) * d).sum(1) / np.sum(d * d, axis=1)
        internal = (t > 1.0e-4) & (t < 1 - 1.0e-4)
        on_rib = np.linalg.norm(p + d * t[:, None] - origin, axis=1) < 0.001
        on_knot = np.any(np.linalg.norm(needles[rib & ~root] - origin, axis=1) < 0.001)
        linked.append(on_knot or np.any(internal & on_rib))
    woody = bases[~np.array(linked, dtype=bool)]
    a, b, c = bark.transpose(1, 0, 2)
    # Count short hits across the bark on both sides of the insertion.
    hits = np.zeros(len(woody), dtype=int)
    for axis in range(3):
        i, j = (axis + 1) % 3, (axis + 2) % 3
        d = b - a
        e = c - a
        det = d[:, i] * e[:, j] - e[:, i] * d[:, j]
        inv = np.divide(1.0, det, out=np.zeros_like(det), where=abs(det) > 1e-11)
        r = woody[:, None, :] - a[None, :, :]
        t = (r[:, :, i] * e[:, j] - e[:, i] * r[:, :, j]) * inv
        k = (d[:, i] * r[:, :, j] - r[:, :, i] * d[:, j]) * inv
        allowed = (t >= 0) & (k >= 0) & (t + k <= 1) & (inv != 0)
        delta = t * d[:, axis] + k * e[:, axis] - r[:, :, axis]
        for sign in (-1, 1):
            hits += np.any(allowed & (delta * sign > 0) & (delta * sign < 0.18), axis=1)
    outside = hits < 3
    print(
        "Spray insertions",
        len(bases),
        "on another rib",
        sum(linked),
        "in bark",
        len(woody) - outside.sum(),
        "unattached",
        outside.sum(),
    )
    assert not outside.any(), woody[outside][:4]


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
        uv0, uv1, uv2 = uv[idx].transpose(1, 0, 2)
        ds = uv1 - uv0
        dt = uv2 - uv0
        assert np.abs(ds[:, 0] * dt[:, 1] - ds[:, 1] * dt[:, 0]).min() > 1e-11
        assert len({tuple(sorted(map(tuple, tri))) for tri in pos[idx]}) == len(idx)

        a, b, c = pos[idx].transpose(1, 0, 2)
        assert np.min(np.linalg.norm(np.cross(b - a, c - a), axis=1)) > 1.0e-10
        triangles += len(idx)
        pieces.append(pos[idx][:, :, [0, 2, 1]] * [1, -1, 1])
        vertices.extend(pos[:, [0, 2, 1]] * [1, -1, 1])
        m = doc["materials"][prim["material"]]
        slot = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        im = doc["images"][doc["textures"][slot]["source"]]
        raw = view(im["bufferView"])
        if m["name"] == "Sprays":
            assert im["mimeType"] == "image/png"
            check_mask(raw, m, uv[idx])
            needles = pieces[-1], uv[idx]
        else:
            bark = pieces[-1]
            assert im["mimeType"] == "image/jpeg" and raw[:2] == bytes([255, 216])

        textures[m["name"]] = sha(raw)

    assert len(textures) == len(doc["materials"])
    assert triangles == native
    check_insertions(bark, *needles)
    from PIL import Image

    for angle in ("front", "rear", "entry", "back", "left", "right"):
        image = DEST / (name + "-" + angle + ".png")
        assert image.stat().st_mtime >= (DEST / (name + ".blend")).stat().st_mtime
        with Image.open(image) as im:
            assert im.size == (800, 640)
            im.verify()
    for key, op in [("lo", np.min), ("hi", np.max)]:
        assert np.allclose(op(vertices, axis=0), SPEC[key], atol=0.002)
    print(name, triangles, cap, len(textures), "embedded material textures")
    return textures


if __name__ == "__main__":
    maps = [verify(name) for name in sys.argv[1:] or TIER]
    assert all(item == maps[0] for item in maps)
    print("Verified matching material names and identical albedo payloads.")
