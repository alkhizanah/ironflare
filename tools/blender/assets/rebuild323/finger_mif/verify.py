"""Check the fingerpost as consumed by the mesh viewer, including cross-tier texture reuse."""

from pathlib import Path
from io import BytesIO
import hashlib, json, struct, sys

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["015"]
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
        Image.open(BytesIO(payload)).verify()
        hashes[mat["name"]] = hashlib.sha256(payload).hexdigest()
    assert len(hashes) == 5

    triangles = 0
    points = []
    parts = {}
    for pr in scene["meshes"][0]["primitives"]:
        t = accessor(pr["indices"]).reshape(-1, 3)
        xyz = accessor(pr["attributes"]["POSITION"])[t]
        # The app consumes glTF's Y-up space. Compare the delivery in the original Blender coordinates.
        local = xyz.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1]
        points.extend(local)
        parts[scene["materials"][pr["material"]]["name"]] = local
        uv = accessor(pr["attributes"]["TEXCOORD_0"])[t]
        assert np.isfinite(uv).all()
        q, r = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        area_uv = q[:, 0] * r[:, 1] - q[:, 1] * r[:, 0]
        assert (np.abs(area_uv) > 1e-10).all(), (
            len(area_uv),
            scene["materials"][pr["material"]]["name"],
            area_uv.min(),
        )
        assert np.allclose(
            np.linalg.norm(accessor(pr["attributes"]["NORMAL"]), axis=1), 1, atol=1e-5
        )
        area = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1)
        assert np.all(area > 1e-10)
        triangles += len(t)
    assert np.allclose(np.min(points, axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(np.max(points, axis=0), SPEC["hi"], atol=0.002)
    assert triangles == stats["triangles"] <= stats["cap"]
    assert set(parts) == set(hashes)
    # Check the 8 blank faces and through-straps in their actual exported
    # positions. Opposing sign pairs use the same local profile orientation.
    sheets = parts["Fingerpost | Whitewash"]
    steel = parts["Fingerpost | Iron"]
    for z, deg in [(2.16, 162), (1.903, -18), (1.57, -140), (1.316, 42)]:
        face = sheets[np.abs(sheets[:, 2] - z) < 0.101]
        assert len(face) == 18
        assert abs((face[:, 2].min() + face[:, 2].max()) * 0.5 - z) < 0.00001
        a = np.deg2rad(deg)
        u = np.array([np.cos(a), np.sin(a)])
        v = np.array([-np.sin(a), np.cos(a)])
        assert np.allclose(abs(face[:, :2] @ v), 0.025, atol=1e-5)
        assert (face[:, :2] @ u).min() > 0.06 and (face[:, :2] @ u).max() > 0.71
        for side in (-1, 1):
            pts = face[(face[:, :2] @ v) * side > 0]
            assert len(np.unique(pts, axis=0)) == 5
            tip = pts[:, :2] @ u
            # The two outermost corners end in a blunt, upper-clipped tip.
            assert pts[tip > tip.max() - 0.001, 2].max() < z + 0.022
            strap = steel[np.abs(steel[:, 2] - z) < 0.035, :2]
            assert ((strap[abs(strap @ v - 0.037 * side) < 1e-5]) @ u).max() > 0.21
    band = parts["Fingerpost | Enamel"]
    assert np.allclose([band[:, 2].min(), band[:, 2].max()], [0.95, 1.07], atol=1e-5)
    print(f"{name} — {triangles} triangles, {len(hashes)} embedded albedos")
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
