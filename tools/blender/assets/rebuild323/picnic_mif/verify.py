"""Check the picnic table as consumed by the mesh viewer, including cross-tier texture reuse."""

import hashlib
import json
import struct
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["026"]
DEST = ROOT / "mif"


def verify_package(name):
    data = (DEST / (name + ".glb")).read_bytes()
    assert (DEST / (name + ".blend")).stat().st_size > 0
    stats = json.loads((DEST / (name + ".stats.json")).read_text())
    assert len(data) == struct.unpack_from("<I", data, 8)[0]
    for view_name in ["front", "rear", "entry", "back", "left", "right"]:
        img = Image.open(DEST / (name + "-" + view_name + ".png"))
        assert img.size == (800, 640)
        img.verify()
        assert (DEST / (name + "-" + view_name + ".png")).stat().st_mtime >= (
            DEST / (name + ".glb")
        ).stat().st_mtime
    # The native Blender exporter emits a JSON descriptor followed by one packed binary block.
    n = struct.unpack_from("<I", data, 12)[0]
    scene = json.loads(data[20 : 20 + n])
    binary = data[28 + n :]
    assert len(scene["nodes"]) == len(scene["meshes"]) == 1
    assert not any(k in scene["nodes"][0] for k in ("translation", "rotation", "scale", "matrix"))

    def view(k):
        v = scene["bufferViews"][k]
        start = v.get("byteOffset", 0)
        assert not v.get("byteStride")
        return binary[start : start + v["byteLength"]]

    def accessor(k):
        a = scene["accessors"][k]
        assert not a.get("byteOffset")
        dtype = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
        return np.frombuffer(view(a["bufferView"]), dtype=dtype).reshape(a["count"], -1)

    hashes = {}
    for mat in scene["materials"]:
        tex = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        i = scene["textures"][tex]["source"]
        payload = view(scene["images"][i]["bufferView"])
        img = Image.open(BytesIO(payload))
        assert max(img.size) <= 2048
        img.verify()
        hashes[mat["name"]] = hashlib.sha256(payload).hexdigest()
    assert len(hashes) == 9

    triangles = 0
    points = []
    parts = {}
    cuts = set()
    for pr in scene["meshes"][0]["primitives"]:
        t = accessor(pr["indices"]).reshape(-1, 3)
        xyz = accessor(pr["attributes"]["POSITION"])[t]
        # The app consumes glTF's Y-up space. Compare the delivery in the original Blender coordinates.
        local = xyz.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1]
        points.extend(local)
        parts[scene["materials"][pr["material"]]["name"]] = local
        uv = accessor(pr["attributes"]["TEXCOORD_0"])[t]
        if scene["materials"][pr["material"]]["name"] == "Picnic | End":
            mid = uv.mean(axis=1)
            cuts.update((14 * np.floor(mid[:, 0] * 2) + np.floor(mid[:, 1] * 14)).astype(int).tolist())
        assert np.isfinite(uv).all()
        q, r = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        area_uv = q[:, 0] * r[:, 1] - q[:, 1] * r[:, 0]
        assert (np.abs(area_uv) > 1e-10).all(), (
            len(area_uv),
            scene["materials"][pr["material"]]["name"],
            area_uv.min(),
        )
        assert np.allclose(np.linalg.norm(accessor(pr["attributes"]["NORMAL"]), axis=1), 1, atol=1e-5)
        area = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1)
        assert np.all(area > 1e-10)
        geom = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]) / area[:, None]
        nrm = accessor(pr["attributes"]["NORMAL"])[t]
        assert np.min(np.sum(nrm * geom[:, None, :], axis=-1)) > 0
        triangles += len(t)
    assert np.allclose(np.min(points, axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(np.max(points, axis=0), SPEC["hi"], atol=0.002)
    assert triangles == stats["triangles"] <= stats["cap"]
    assert set(parts) == set(hashes)
    assert triangles <= {"026": 764, "026-medium": 1158, "026-high": 1544}[name]
    assert cuts == set(range(26 if name == "026" else 28))
    top = parts["Picnic | Top"]
    # Identify nine physically separate rows by their upper edges.
    for c, w in [
        (-0.78, 0.16),
        (-0.60, 0.16),
        (-0.32, 0.144),
        (-0.16, 0.144),
        (0.0, 0.144),
        (0.16, 0.144),
        (0.32, 0.144),
        (0.60, 0.16),
        (0.78, 0.16),
    ]:
        z = 0.84 if abs(c) < 0.45 else 0.5
        row = top[np.abs(top[:, 1] - c) < w / 2 + 0.00001]
        assert np.allclose(np.min(row, axis=0), [-1.08, c - w / 2, z - 0.009], atol=0.00001)
        assert np.allclose(np.max(row, axis=0), [1.08, c + w / 2, z], atol=0.00001)
    brace = parts["Picnic | Brace"]
    snow = parts["Picnic | Snow"]
    for sign in (-1, 1):
        assert np.any((brace[:, 0] * sign > 0.72) & (brace[:, 2] < 0.41))
        assert np.any((np.abs(brace[:, 0]) < 0.04) & (brace[:, 2] > 0.75))
        assert np.any((snow[:, 1] * sign > 0.55) & (snow[:, 2] > 0.517))
        assert np.any((snow[:, 0] * sign > 0.4) & (snow[:, 2] > 0.88))
        assert np.any((snow[:, 1] * sign > 0.6) & (snow[:, 2] < 0.01))
    assert np.max(np.abs(np.min(points, axis=0) - SPEC["lo"])) < 0.00001
    assert np.max(np.abs(np.max(points, axis=0) - SPEC["hi"])) < 0.00001
    print(
        name, triangles, "triangles", len(cuts), "individual end cuts, nine planks, braces and snow checked"
    )
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:] or ("026", "026-medium", "026-high")]
assert all(albedos == tiers[0] for albedos in tiers)
print("Identical embedded textures at every tier.")
