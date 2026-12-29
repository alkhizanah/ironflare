"""Check the washhouse as consumed by the mesh viewer, including cross-tier texture reuse."""

import hashlib
import json
import struct
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["041"]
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
    assert len(hashes) == 14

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
        geom = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]) / area[:, None]
        nrm = accessor(pr["attributes"]["NORMAL"])[t]
        assert np.min(np.sum(nrm * geom[:, None, :], axis=-1)) > 0
        triangles += len(t)
    assert np.allclose(np.min(points, axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(np.max(points, axis=0), SPEC["hi"], atol=0.002)
    assert triangles == stats["triangles"] <= stats["cap"]
    assert set(parts) == set(hashes)
    assert triangles <= {"041": 2300, "041-medium": 3453, "041-high": 4604}[name]
    # Measure the location of the leaf, its recessed reveal and independent
    # latch in the exported mesh, including all four bays.
    leaf = parts["Washhouse | Door"]
    plate = parts["Washhouse | Latch"]
    jamb = parts["Washhouse | Joinery"]
    for x in (-3.15, -1.05, 1.05, 3.15):
        door = leaf[abs(leaf[:, 0] - x) < 0.5]
        assert np.allclose([door[:, 0].min(), door[:, 0].max()], [x - 0.481, x + 0.481], atol=0.001)
        assert np.all(door[:, 1] > -1.98)
        for side in (-1, 1):
            post = jamb[(abs(jamb[:, 0] - x - side * 0.57) < 0.077) & (jamb[:, 1] < -2.1)]
            assert len(post)
        lock = plate[
            (plate[:, 0] - x > 0.29)
            & (plate[:, 0] - x < 0.43)
            & (plate[:, 2] > 1.13)
            & (plate[:, 2] < 1.487)
        ]
        assert len(lock) > 9 and lock[:, 1].min() < -2.07
    track = parts["Washhouse | Track"]
    assert np.ptp(track[:, 0]) > 9.3 and np.all(track[:, 1] < -2.1)
    roof = parts["Washhouse | Roof"]
    assert roof[roof[:, 1] < -2, 2].min() > roof[roof[:, 1] > 2, 2].max() + 0.46
    assert np.all(parts["Washhouse | Lantern"][:, 1] < -2.16)
    assert np.all(leaf[:, 1] < -1.92)

    print(f"{name} — {triangles} triangles, {len(hashes)} embedded albedos")
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
