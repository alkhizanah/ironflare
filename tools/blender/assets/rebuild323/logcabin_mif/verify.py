"""Check the notched log cabin as consumed by the mesh viewer, including cross-tier texture reuse."""

from pathlib import Path
from io import BytesIO
import hashlib, json, struct, sys

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["020"]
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
    assert len(hashes) == 10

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
    # Two four-pane window surfaces set behind their frames, and only one door.
    sunset = parts["Log cabin | Glass"]
    assert len(sunset) == 12 and np.all(sunset[:, 0] > -1.0)
    rear = sunset[sunset[:, 1] > 3]
    right = sunset[sunset[:, 0] > 2.8]
    assert len(rear) == len(right) == 6
    assert np.allclose([np.median(rear[:, 0]), np.median(right[:, 1])], [0, -0.84], atol=0.001)
    door = parts["Log cabin | Door"]
    assert np.all(door[:, 1] < -3.42)
    assert np.allclose(
        [door[:, 0].min(), door[:, 0].max(), door[:, 2].min(), door[:, 2].max()],
        [-0.67, 0.67, 0.14, 2.426],
        atol=0.001,
    )
    # The 56 wall tails must project in alternating courses on all eight
    # corners of the two intersecting wall families.
    cuts = parts["Log cabin | Rounds"]
    cuts = cuts[cuts[:, 2] < 3.37]
    for axis, half, base_h in [(0, 2.8, 0.446), (1, 3.42, 0.225)]:
        for side in (-1, 1):
            for end in (-1, 1):
                pts = cuts[(cuts[:, axis] * end > half + 0.265) & (cuts[:, 1 - axis] * side > 1.9)]
                assert len(pts)
                runs = np.array(
                    [
                        np.median(pts[np.abs(pts[:, 2] - base_h - 0.445 * k) < 0.199, axis]) * end
                        for k in range(7)
                    ]
                )
                assert np.min(np.abs(np.diff(runs))) > 0.11
                assert np.all(np.diff(runs)[:-1] * np.diff(runs)[1:] < 0)
    print(f"{name} — {triangles} triangles, {len(hashes)} embedded albedos")
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
