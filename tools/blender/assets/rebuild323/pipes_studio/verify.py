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
spec = json.loads((root / "spec.json").read_text())["069"]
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
    mats = {}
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
        mats[doc["materials"][prim["material"]]["name"]] = xyz[:, [0, 2, 1]] * [1, -1, 1]
        nt += len(tri)
    # Each pipe is a complete through extrusion. Every lining has two
    # open rings of equal diameter and no cap triangles.
    bore = np.unique(mats["Cement lining"].round(6), axis=0)
    shell = np.unique(mats["Spun concrete"].round(6), axis=0)
    wood = np.unique(mats["Sawn oak"].round(6), axis=0)
    sectors = len(bore) // 10
    assert sectors in (16, 20, 24)
    for x in (-1.13, 0, 1.13, -0.565, 0.565):
        mask = np.hypot(bore[:, 0] - x, bore[:, 2] - (1.57 if abs(x) == 0.565 else 0.67)) < 0.51
        group = bore[mask]
        assert len(group) == 2 * sectors, (x, len(group))
        for y in np.unique(group[:, 1]):
            ring = group[group[:, 1] == y]
            assert len(ring) == sectors
            assert np.allclose(np.hypot(ring[:, 0] - x, ring[:, 2] - np.mean(ring[:, 2])), 0.42, atol=0.0001)
    deck = wood[(abs(wood[:, 0]) > 1.798) & (abs(abs(wood[:, 1]) - 0.75) > 0.086), 2].max()
    for x in (-1.13, 0, 1.13):
        bearing = shell[(abs(shell[:, 0] - x) < 0.001) & (shell[:, 1] < 0.9)]
        assert np.isclose(bearing[:, 2].min(), deck, atol=0.0001)
    for y in (-0.75, 0.75):
        for sign in (-1, 1):
            chocks = wood[(abs(wood[:, 1] - y) < 0.085) & (wood[:, 0] * sign > 1.3)]
            assert len(chocks) >= 6
            assert chocks[:, 2].max() > deck + 0.25

    # Reconstruct upper and lower axis heights from the exported bores.
    # At a common y-section, two congruent aligned polygonal pipe profiles
    # meet at the midpoint of the segment between their axes.
    def axis(x, y):
        group = bore[np.hypot(bore[:, 0] - x, bore[:, 2] - (1.57 if abs(x) == 0.565 else 0.67)) < 0.51]
        a, b = np.unique(group[:, 1])
        low = group[group[:, 1] == a, 2].mean()
        high = group[group[:, 1] == b, 2].mean()
        return low + (high - low) * (y - a) / (b - a)

    theta = np.linspace(0, np.pi / 2, sectors // 4 + 1)
    for y, r in ((-1.113, 0.515), (0.96, 0.56)):
        contact = 2 * np.interp(0.565 / 2, r * np.sin(theta), r * np.cos(theta))
        for x, d in ((-0.565, -1.13), (-0.565, 0), (0.565, 0), (0.565, 1.13)):
            assert abs(axis(x, y) - axis(d, y) - contact) < 0.0001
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
    maps = inspect(out / f"069{suffix}.glb", spec["cap"] * (2 + tier) // 2)
    if common is None:
        common = maps
    assert common == maps
print("Tier texture bytes match")

if __name__ == "__main__" and "--renders" in sys.argv:
    for suffix in ("", "-medium", "-high"):
        stem = out / ("069" + suffix)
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
