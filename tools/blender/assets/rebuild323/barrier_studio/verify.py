"""Audit both the GLB bytes and the packed scene files in Blender background mode."""

import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())["045"]
out = root / "studio"
common = None
try:
    import bpy
except ImportError:
    bpy = None


def inspect(path, cap):
    data = path.read_bytes()
    magic, version, size, js = struct.unpack_from("<4I", data)
    assert (magic, version, size) == (0x46546C67, 2, len(data))
    doc = json.loads(data[20 : 20 + js])
    buf = memoryview(data)[28 + js :]
    assert len(doc["nodes"]) == len(doc["meshes"]) == 1
    node = doc["nodes"][0]
    assert not set(node).intersection({"matrix", "scale", "rotation", "translation"})
    assert node["mesh"] == 0

    def view(idx):
        v = doc["bufferViews"][idx]
        pos = v.get("byteOffset", 0)
        return buf[pos : pos + v["byteLength"]]

    def values(idx):
        a = doc["accessors"][idx]
        dtype = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        return np.frombuffer(view(a["bufferView"]), dtype, offset=a.get("byteOffset", 0)).reshape(
            a["count"], -1
        )

    maps = {}
    for m in doc["materials"]:
        tx = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        img = doc["images"][doc["textures"][tx]["source"]]
        encoded = view(img["bufferView"])
        Image.open(io.BytesIO(encoded)).verify()
        maps[m["name"]] = hashlib.sha256(encoded).hexdigest()
    parts = {}
    pts = []
    nt = 0
    for prim in doc["meshes"][0]["primitives"]:
        assert prim.get("mode", 4) == 4
        attr = prim["attributes"]
        xyz, norm, uv = [values(attr[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
        tri = values(prim["indices"]).reshape(-1, 3)
        assert len(xyz) == len(norm) == len(uv)
        assert np.isfinite(xyz).all() and np.isfinite(uv).all()
        assert uv.min() >= 0 and uv.max() <= 1, (uv.min(0), uv.max(0))
        assert np.allclose(np.linalg.norm(norm, axis=1), 1, atol=0.001)
        assert tri.max() < len(xyz)
        a, b, c = xyz[tri].transpose(1, 0, 2)
        cross = np.cross(b - a, c - a)
        area = np.linalg.norm(cross, axis=1)
        assert np.all((cross * norm[tri].mean(axis=1)).sum(1) > 0)
        assert np.all(area > 1e-8)
        tex = uv[tri]
        det = np.abs(np.linalg.det(tex[:, 1:] - tex[:, :1]))
        assert np.all(det > 1e-11), (prim["material"], np.sum(det < 1e-11))
        pts.extend(xyz[:, [0, 2, 1]] * [1, -1, 1])
        nt += len(tri)
        if doc["materials"][prim["material"]]["name"] in ("Traffic red", "Chalk white"):
            # No face bleeds across the midpoint into its neighbor's atlas.
            assert np.all((uv[tri, 0].max(axis=1) < 0.5) | (uv[tri, 0].min(axis=1) > 0.5))
            for side in (-1, 1):
                for half in (-1, 1):
                    mask = (xyz[:, 2] * side > 0.11) & (xyz[:, 0] * half > 0.08) & (xyz[:, 1] < 1)
                    assert mask.any()
                    assert np.all((uv[mask, 0] > 0.5) == (side == half))
        parts[doc["materials"][prim["material"]]["name"]] = (xyz[:, [0, 2, 1]] * [1, -1, 1], tri)
    # Three shared shell interfaces at both sides, following the offsets
    # of the interlocking lips rather than a constant-width gap.
    red, white = (parts[key][0] for key in ("Traffic red", "Chalk white"))
    shared = set(map(tuple, red)) & set(map(tuple, white))
    for seam in (-1, 0, 1):
        for z, step in ((0, 0.012), (0.223, 0.012), (0.399, -0.020), (1.006, -0.020), (1.04, -0.020)):
            joints = [p[1] for p in shared if abs(p[0] - seam - step) < 0.0001 and abs(p[2] - z) < 0.0001]
            assert min(joints) < -0.08 and max(joints) > 0.08
    # The amber boxes sit on the black pedestal. Check its support,
    # and verify that the two chalk-white modules have only filling plugs.
    metal, _ = parts["Hinge and lamps"]
    for i in range(4):
        column = metal[np.abs(metal[:, 0] - (i - 1.5)) < 0.11]
        assert np.isclose(column[:, 2].min(), 1.04)
        assert np.isclose(column[:, 2].max(), 1.085 if i % 2 else 1.235)
        if not i % 2:
            assert np.sum(np.isclose(column[:, 2], 1.134)) >= 8
    assert nt <= cap
    assert np.max(abs(np.min(pts, axis=0) - spec["lo"])) < 0.002
    assert np.max(abs(np.max(pts, axis=0) - spec["hi"])) < 0.002
    if bpy:
        bpy.ops.wm.open_mainfile(filepath=str(path.with_suffix(".blend")), load_ui=False, use_scripts=False)
        (obj,) = bpy.context.scene.objects
        assert obj.type == "MESH" and obj.matrix_world.is_identity
        assert len(obj.data.uv_layers) == 1
        assert sum(len(p.vertices) - 2 for p in obj.data.polygons) == nt
        for mat in obj.data.materials:
            assert mat.name in maps
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            (link,) = bsdf.inputs["Base Color"].links
            assert link.from_node.image.packed_file
    print(path.name, nt, "/", cap, "tris", len(maps), "albedos", size, "bytes")
    return maps


for tier, suffix in enumerate(("", "-medium", "-high")):
    maps = inspect(out / f"045{suffix}.glb", spec["cap"] * (2 + tier) // 2)
    if common is None:
        common = maps
    assert common == maps
print("Tier texture bytes match")

if __name__ == "__main__" and "--renders" in sys.argv:
    for suffix in ("", "-medium", "-high"):
        stem = out / ("045" + suffix)
        stats = json.loads(stem.with_suffix(".stats.json").read_text())
        latest = max(stem.with_suffix(ext).stat().st_mtime_ns for ext in (".blend", ".glb"))
        assert stats["asset"] == spec["asset"]
        assert 0 < stats["triangles"] <= stats["cap"]
        assert all(np.allclose(stats[key], spec[key], atol=0.002) for key in ("lo", "hi"))
        for tag in ("front", "rear", "entry", "back", "left", "right"):
            path = Path(f"{stem}-{tag}.png")
            assert path.stat().st_mtime_ns >= latest, path
            with Image.open(path) as im:
                assert im.size == (800, 640)
                im.verify()
    print("18 fresh 800x640 renders")
