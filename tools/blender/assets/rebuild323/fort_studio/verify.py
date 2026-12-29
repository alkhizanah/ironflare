"""Audit both the GLB bytes and the packed scene files in Blender background mode."""

import hashlib
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())["018"]
out = root / "studio"
common = None
try:
    import bpy
except ImportError:
    bpy = None


def contact_test(mesh):
    """Sample the full packed sweep at the two beds and within each course."""
    from math import cos, radians, sin

    from mathutils.bvhtree import BVHTree

    tree = BVHTree.FromPolygons([v.co for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons])
    misses = []
    rays = 0
    for level, sample_heights in enumerate(
        (
            (0.052, 0.143, 0.227, 0.285, 0.312),
            (0.323, 0.342, 0.373, 0.48, 0.601, 0.654, 0.671),
            (0.682, 0.691, 0.718, 0.786, 0.91, 0.967),
        )
    ):
        # Exclude the exposed steps, allowing for their hand-cut end bevels.
        start = -50 + level * 280 / 12 + 5
        for a in np.linspace(start, 180 - start, 241):
            direction = (1.07 * cos(radians(a)), 0.903 * sin(radians(a)), 0.0)
            for z in sample_heights:
                hit = tree.ray_cast((0.0, 0.0, z), direction, 2.0)
                if hit[0] is None:
                    misses.append((round(a, 2), z))
                rays += 1
    for z in (0.102, 0.292, 0.445, 0.632, 0.956):
        assert tree.ray_cast((0.0, 0.0, z), (0.0, -1.0, 0.0), 1.8)[0] is None, "Doorway blocked"
    print("Radial wall rays", rays, "misses", len(misses))
    assert not misses, misses[:8]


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
    assert nt <= cap
    assert np.max(abs(np.min(pts, axis=0) - spec["lo"])) < 0.002
    assert np.max(abs(np.max(pts, axis=0) - spec["hi"])) < 0.002
    if bpy:
        bpy.ops.wm.open_mainfile(filepath=str(path.with_suffix(".blend")), load_ui=False, use_scripts=False)
        (obj,) = bpy.context.scene.objects
        assert obj.type == "MESH" and obj.matrix_world.is_identity
        assert len(obj.data.uv_layers) == 1
        assert sum(len(p.vertices) - 2 for p in obj.data.polygons) == nt
        contact_test(obj.data)
        for mat in obj.data.materials:
            assert mat.name in maps
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            (link,) = bsdf.inputs["Base Color"].links
            assert link.from_node.image.packed_file
    print(path.name, nt, "/", cap, "tris", len(maps), "albedos", size, "bytes")
    return maps


for tier, suffix in enumerate(("", "-medium", "-high")):
    maps = inspect(out / f"018{suffix}.glb", spec["cap"] * (2 + tier) // 2)
    if common is None:
        common = maps
    assert common == maps
print("Tier texture bytes match")
