"""Read both audits and inspect the actual GLB primitive, including its alpha mask."""

import hashlib
import json
import struct
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from match import sample
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
out = root / "asset"
spec = json.loads((root / "spec.json").read_text())["027"]
images = set()
for tier, stem in enumerate(("027", "027-medium", "027-high")):
    cap = int(spec["cap"] * (1 + tier * 0.5))
    reports = []
    for ext in ("blend", "glb"):
        path = out / f"{stem}.{ext}"
        report = json.loads((out / f"{stem}.{ext}.audit.json").read_text())
        assert report["technical_limits_passed"] and not report["findings"]
        data = path.read_bytes()
        assert report["input_sha256"] == hashlib.sha256(data).hexdigest()
        assert len(report["objects"]) == 1 and not report["objects"][0]["negative_transform"]
        assert report["textures"][0]["packed"] and not report["textures"][0]["missing"]
        reports.append(report)
    assert reports[0]["counts"] == reports[1]["counts"]
    assert np.allclose(*[r["units"]["dimensions_blender_units"] for r in reports], atol=0.0001)
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])

    def view(i, doc=doc, n=n, data=data):
        info = doc["bufferViews"][i]
        offset = 28 + n + info.get("byteOffset", 0)
        return data[offset : offset + info["byteLength"]]

    def arr(i, m, doc=doc, view=view):
        info = doc["accessors"][i]
        dtype = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[info["componentType"]]
        a = np.frombuffer(view(info["bufferView"]), dtype=dtype).reshape(-1, m)
        assert np.isfinite(a).all()
        return a

    assert len(doc["meshes"]) == len(doc["nodes"]) == len(doc["materials"]) == 1
    assert not set(doc["nodes"][0]).intersection(["rotation", "scale", "translation", "matrix"])
    [prim] = doc["meshes"][0]["primitives"]
    attr = prim["attributes"]
    p = arr(attr["POSITION"], 3)
    uv = arr(attr["TEXCOORD_0"], 2)
    normals = arr(attr["NORMAL"], 3)
    t = arr(prim["indices"], 3)
    assert len(t) == report["counts"]["triangles_with_instances"] <= cap
    assert np.allclose(np.linalg.norm(normals, axis=1), 1, atol=0.0001)
    xyz = p[:, (0, 2, 1)] * np.array([1, -1, 1])
    assert np.allclose(xyz.min(0), spec["lo"], atol=0.002)
    assert np.allclose(xyz.max(0), spec["hi"], atol=0.002)
    assert 0 <= uv.min() and uv.max() <= 1
    a, b, c = uv[t].transpose(1, 0, 2)
    u = b - a
    v = c - a
    assert np.min(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])) > 1e-10
    a, b, c = p[t].transpose(1, 0, 2)
    cross = np.cross(b - a, c - a)
    assert np.min(np.linalg.norm(cross, axis=1)) > 1e-9
    assert ((cross * normals[t].mean(axis=1)).sum(axis=1) > 0).all()
    assert len({tuple(sorted(map(tuple, tri))) for tri in p[t]}) == len(t)
    [mat] = doc["materials"]
    assert mat["alphaMode"] == "MASK" and mat["doubleSided"] and abs(mat["alphaCutoff"] - 0.39) < 0.0001
    tex = doc["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    payload = view(doc["images"][tex["source"]]["bufferView"])
    images.add((mat["name"], hashlib.sha256(payload).hexdigest()))
    atlas = Image.open(BytesIO(payload))
    assert atlas.size == (2048, 2048) and atlas.mode == "RGBA"
    mask = np.array(atlas.getchannel("A")) > 255 * 0.39
    assert mask[:, :512].all()
    for i in range(12):
        x = 512 + 512 * (i % 3)
        y = i // 3 * 512
        cell = mask[y : y + 512, x : x + 512]
        assert 0.095 < cell.mean() < 0.85 and cell[505, 256] and not cell[:3].any()
    # Test the exported mask inside each foliage triangle, independent of
    # the coverage of the full source texture. Count tissue and voids.
    leaf = uv[t].min(axis=1)[:, 0] > 0.25
    assert leaf.any() and not leaf.all()
    a, b, c = uv[t[leaf]].transpose(1, 0, 2)
    cover = np.zeros(len(a), dtype=int)
    queries = 0
    for i in range(21):
        for j in range(21 - i):
            s = (i + 0.31) / 21
            q = (j + 0.31) / 21
            xy = (2048 * (a * (1 - s - q) + b * s + c * q)).astype(int)
            cover += mask[xy[:, 1], xy[:, 0]]
            queries += 1
    print(
        "Masked foliage triangles",
        len(a),
        "empty",
        np.count_nonzero(cover == 0),
        "mean fraction",
        round(cover.mean() / queries, 3),
    )
    assert np.all(cover > 0)
    # At the origin of each twig its two equal-height UV corners straddle
    # one opaque collar. Check these pairs in the exported index buffer.
    leaves = t[leaf]
    edges = leaves[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    bottom = np.abs((uv[edges, 1] * 2048) % 512 - 505) < 0.05
    starts = edges[bottom.all(axis=1)]
    rootuv = np.rint(uv[starts].mean(axis=1) * 2048).astype(int)
    assert len(rootuv) > 500 and mask[rootuv[:, 1], rootuv[:, 0]].all()
    print(len(rootuv), "opaque shoot roots")
    print(stem, len(t), "triangles, foliage opacity", round(mask[:, 512:].mean(), 3))
    # Every masked shoot starts inside branchwood. Trace the six cardinal
    # rays from the midpoint of its opaque stem to the actual bark shell.
    roots = xyz[starts].mean(axis=1)
    bark = xyz[t[~leaf]]
    hits = np.zeros((len(roots), 6), dtype=bool)
    for i in range(0, len(roots), 64):
        batch = roots[i : i + 64]
        for direction in range(3):
            axis = (direction + 1) % 3
            side = (direction + 2) % 3
            a, b, c = bark.transpose(1, 0, 2)
            u, v = b - a, c - a
            y = batch[:, axis, None] - a[:, axis]
            z = batch[:, side, None] - a[:, side]
            det = u[:, axis] * v[:, side] - u[:, side] * v[:, axis]
            inv = np.divide(1, det, out=np.zeros_like(det), where=abs(det) > 1e-12)
            f = (y * v[:, side] - z * v[:, axis]) * inv
            g = (z * u[:, axis] - y * u[:, side]) * inv
            valid = (f >= 0) & (g >= 0) & (f + g <= 1) & (inv != 0)
            dist = a[:, direction] + f * u[:, direction] + g * v[:, direction] - batch[:, direction, None]
            for j, sign in enumerate((-1, 1)):
                good = valid & (dist * sign > 0) & (dist * sign < 0.175)
                hits[i : i + len(batch), 2 * direction + j] = good.any(axis=1)
    print("Bark contacts", np.bincount(hits.sum(axis=1)))
    assert (hits.sum(axis=1) >= 3).all()
    if "--geometry" in sys.argv:
        continue
    stats = json.loads((out / f"{stem}.stats.json").read_text())
    assert stats["triangles"] == len(t) and stats["asset"] == spec["asset"]
    assert all(np.allclose(stats[k], spec[k], atol=0.002) for k in ("lo", "hi"))
    for angle in ("front", "rear", "entry", "back", "left", "right"):
        shot = out / f"{stem}-{angle}.png"
        assert shot.stat().st_mtime >= path.stat().st_mtime
        im = Image.open(shot)
        assert im.size == (800, 640)
        im.verify()
    sample(out / f"{stem}-entry.png")
assert len(images) == 1
print("Shared atlas", images)
