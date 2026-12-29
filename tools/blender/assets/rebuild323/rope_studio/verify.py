"""Audit both the GLB bytes and the packed scene files in Blender background mode."""

import hashlib
import io
import json
import struct
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image

root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())["032"]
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
        for mat in obj.data.materials:
            assert mat.name in maps
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            (link,) = bsdf.inputs["Base Color"].links
            assert link.from_node.image.packed_file
    print(path.name, nt, "/", cap, "tris", len(maps), "albedos", size, "bytes")
    return maps


for tier, suffix in enumerate(("", "-medium", "-high")):
    maps = inspect(out / f"032{suffix}.glb", spec["cap"] * (2 + tier) // 2)
    if common is None:
        common = maps
    assert common == maps
print("Tier texture bytes match")

if __name__ == "__main__" and "--renders" in sys.argv:
    for suffix in ("", "-medium", "-high"):
        stem = out / ("032" + suffix)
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


def placement(path):
    """Re-evaluate the four shared tower datums and five fitted span joins.

    The existing map applies the grade as a shear after authoring. Measure
    overlap at each tower's center plane, independently of camera coverage.
    """
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    (obj,) = bpy.context.scene.objects
    mesh = obj.data
    vertices = np.array([v.co[:] for v in mesh.vertices])
    skin = np.unique([i for face in mesh.polygons if face.material_index == 0 for i in face.vertices])
    pts = vertices[skin]
    assert abs(max(pts[:, 1]) - 6.01526) < 0.0001
    assert abs(min(pts[:, 1]) + 6.01526) < 0.0001
    for side in [-1, 1]:
        s = pts[pts[:, 0] * side > 0]
        rings = np.unique(s[:, 1])
        assert np.min(np.diff(rings)) > 0.7
        for y in rings:
            row = s[s[:, 1] == y]
            mid = (row.max(0) + row.min(0)) * 0.5
            assert abs(mid[0] * side - 1.799) < 0.0001
            assert abs((row[:, 0].max() - row[:, 0].min()) - 0.0628) < 0.0001
            assert abs(mid[2] - 0.4 * ((y / 6.01526) ** 2 - 1)) < 0.0001
            # The assembled roller bank at x = 1.82 has a 68 mm tread.
            world = row[:, 0] * side * (1.82 * 1.3 / 1.799)
            assert np.max(abs(world - 1.82 * 1.3)) < 0.034 * 1.3
        assert abs(8.9 + 0.187 + 0.028 - 9.115) < 0.00001
    # src/shared/maps/alpine.zig and src/client/alpinelift.zig
    heights = (
        [0.344585 + 10.08]
        + [h + 1.3 * 9.115 for h in (0.163422, 1.449454, 3.106811, 4.492760)]
        + [5.387988 + 10.81]
    )
    spans = [
        (-3.5, 11, 7.021407),
        (10, 16, 8.656439),
        (26, 16, 10.128132),
        (42, 16, 11.649786),
        (54, 8, 12.172598),
    ]
    joins = []
    for i, (center, depth, chair) in enumerate(spans):
        a, b = heights[i : i + 2]
        sy = ((a + b) * 0.5 - chair - 3.84) / 0.4
        end_z = np.interp(6, rings, 0.4 * ((rings / 6.01526) ** 2 - 1)) * sy
        assert abs(end_z) < 0.004
        joins.append(
            (center - depth / 2, center + depth / 2, a + end_z, b + end_z, (rings[-1] - 6) * depth / 12)
        )
    for prev, nxt in pairwise(joins):
        assert prev[1] == nxt[0]
        assert prev[4] + nxt[4] > 0.025
        assert abs(prev[3] - nxt[2]) < 0.003
    print(
        path.name,
        "checked 4 tower centerlines and 5 spans, minimum overlap",
        round(min(a[4] + b[4] for a, b in pairwise(joins)) * 1000, 1),
        "mm",
    )


if bpy:
    for suffix in ("", "-medium", "-high"):
        placement(out / f"032{suffix}.blend")
