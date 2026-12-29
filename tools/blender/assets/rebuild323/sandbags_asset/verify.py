"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["073"]
TIER = {"073": 2, "073-medium": 3, "073-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_sandbags(tris, labels):
    # Fuse UV and normal splits, not nearby bags. Count connected shells
    # and check the complete frontal projection on a two-millimetre grid.
    groups = {}
    solid = np.zeros((600, 2000), dtype=bool)
    for tri in tris:
        verts = {tuple(v) for v in tri}
        joined = set(verts)
        for v in verts:
            joined.update(groups.get(v, set()))
        for v in joined:
            groups[v] = joined
        xy = (tri[:, [0, 2]] + [2, 0]) * 500
        a, b, c = xy
        d, e = b - a, c - a
        den = d[0] * e[1] - d[1] * e[0]
        if abs(den) < 1.0e-9:
            continue
        x1, y1 = xy.min(0).astype(int)
        x2, y2 = np.ceil(xy.max(0)).astype(int)
        x2 = min(2000, x2)
        y2 = min(600, y2)
        y, x = np.ogrid[y1:y2, x1:x2]
        x = x + 0.5 - a[0]
        y = y + 0.5 - a[1]
        u = (x * e[1] - y * e[0]) / den
        v = (d[0] * y - d[1] * x) / den
        solid[y1:y2, x1:x2] |= (u >= -1.0e-7) & (v >= -1.0e-7) & (u + v <= 1.0000001)
    blobs = {id(group): np.array(list(group)) for group in groups.values()}
    counts = [0] * 5
    halves = [0] * 5
    courses = [[] for _ in range(5)]
    for g in blobs.values():
        j = np.searchsorted([0.19, 0.409, 0.643, 0.895], g[:, 2].mean())
        courses[j].append(g)
        counts[j] += 1
        halves[j] += int(np.ptp(g[:, 0]) < 0.43)
        if not j:
            assert g[:, 2].min() < 0.001
    assert counts == [6, 7, 6, 7, 6] and halves == [0, 2, 0, 2, 0], (counts, halves)
    for j, row in enumerate(courses):
        row = sorted(row, key=lambda points: points[:, 0].mean())
        bins = [-1.996] + [a / 3 for a in range(-5 if j % 2 else -4, 6 if j % 2 else 5, 2)] + [1.996]
        for i, g in enumerate(row):
            assert abs(g[:, 0].min() - bins[i]) < 0.075
            assert abs(g[:, 0].max() - bins[i + 1]) < 0.075
            assert abs(g[:, 1].mean()) < 0.045
            assert abs(np.ptp(g[:, 1]) - [0.61, 0.58, 0.55, 0.52, 0.50][j]) < 0.067
            if not j:
                continue
            # Each higher sack needs at least one overlapping bearing
            # interval with its neighbour below, including both half ends.
            below = [
                h
                for h in courses[j - 1]
                if min(g[:, 0].max(), h[:, 0].max()) - max(g[:, 0].min(), h[:, 0].min()) > 0.16
            ]
            assert below and all(h[:, 2].max() > g[:, 2].min() for h in below)
    assert np.mean([np.ptp(g[:, 2]) for g in courses[0]]) + 0.04 < np.mean(
        [np.ptp(g[:, 2]) for g in courses[-1]]
    )
    holes = ~solid[18:544, 21:-21]
    print(counts, halves, "uncovered 2mm samples", holes.sum())
    if holes.any():
        y, x = np.nonzero(holes)
        print("Exposed at", np.unique((x + 21) // 20), np.unique((y + 18) // 20))
    assert not holes.any()


def verify(name):
    cap = [1216, 1824, 2432][TIER[name] - 2]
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

    check_sandbags(np.concatenate(shapes), labels)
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
