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
spec = json.loads((root / "spec.json").read_text())["046"]
out = root / "studio"
common = None
try:
    import bpy
except ImportError:
    bpy = None


def fit(points):
    x, y, z = points.T
    # Every wide face has a throat and a back wall, 196 mm behind the face.
    for center, base in [(-1.6, 0), (0, 0), (1.6, 0), (-0.8, 0.79), (0.8, 0.79)]:
        for side in (-1, 1):
            mask = (abs(x - center) < 0.12) & (abs(z - base - 0.262) < 0.09)
            for depth in (0, 0.019, 0.196):
                assert np.sum(mask & np.isclose(y * side, 0.410 - depth)) >= 4
    for center in [-1.96, -1.24, -0.36, 0.36, 1.24, 1.96, -1.16, -0.44, 0.44, 1.16]:
        top = center in [-1.16, -0.44, 0.44, 1.16]
        height = 0.79 if top else 0
        deck = np.isclose(z, height + 0.79)
        crest = np.isclose(z, height + 0.88)
        dist = np.hypot(x - center, y)
        assert np.sum(deck & (dist < 0.1841)) >= 6
        assert np.sum(crest & (dist < 0.153)) >= 6
        if not top and abs(center) < 1.3:
            # Socket corners admit the 184 mm sweep with at least 28 mm clear.
            rim = np.isclose(abs(x - center), 0.212) & np.isclose(abs(y), 0.212)
            for level in (0.79, 0.9):
                assert len(np.unique(points[rim & np.isclose(z, level)], axis=0)) == 4
    # Each keyed vertical land stays 4 mm from its joint centerline.
    for center, top in [(-0.8, False), (0.8, False), (0, True)]:
        course = (z > 0.79) if top else (z < 0.79)
        assert np.isclose(np.min(abs(x[course] - center)), 0.004, atol=0.0001)
        # Front and rear returns of the hidden cast key bridge the gap.
        key = np.isclose(abs(x - center), 0.055) & np.isclose(abs(y), 0.182)
        for dz in (0.001, 0.789):
            ring = points[key & np.isclose(z, dz + (0.79 if top else 0))]
            assert len(np.unique(ring, axis=0)) == 4
    # Upper course bears on the flat lower decks between the socket rims.
    assert np.any(np.isclose(z, 0.79) & np.isclose(abs(y), 0.377))
    assert np.any(np.isclose(z, 0.79) & np.isclose(abs(y), 0.392))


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
    fit(np.asarray(pts))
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
    maps = inspect(out / f"046{suffix}.glb", spec["cap"] * (2 + tier) // 2)
    if common is None:
        common = maps
    assert common == maps
print("Tier texture bytes match")

if __name__ == "__main__" and "--renders" in sys.argv:
    for suffix in ("", "-medium", "-high"):
        stem = out / ("046" + suffix)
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
