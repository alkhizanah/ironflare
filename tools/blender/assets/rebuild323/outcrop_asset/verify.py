"""Check the outcrop package as consumed by the mesh viewer, including cross-tier texture reuse."""

from pathlib import Path
from io import BytesIO
import hashlib, json, struct, sys

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["024"]
DEST = ROOT / "asset"


def verify_package(name):
    for suffix in [".blend", ".glb"]:
        artifact = DEST / (name + suffix)
        audit = json.loads(artifact.with_suffix(suffix + ".audit.json").read_text())
        data = artifact.read_bytes()
        assert audit["technical_limits_passed"] and not audit["findings"]
        assert hashlib.sha256(data).hexdigest() == audit["input_sha256"]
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
    assert set(hashes) == {"Granite", "Firn"}

    triangles = 0
    points = []
    for pr in scene["meshes"][0]["primitives"]:
        t = accessor(pr["indices"]).reshape(-1, 3)
        xyz = accessor(pr["attributes"]["POSITION"])[t]
        # The app consumes glTF's Y-up space. Compare the delivery in the original Blender coordinates.
        points.extend(xyz.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1])
        uv = accessor(pr["attributes"]["TEXCOORD_0"])[t]
        assert np.isfinite(uv).all()
        e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        assert np.all(np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) > 1e-9)
        # Verify the powder bank stays on the lower shelf as the control net refines.
        if scene["materials"][pr["material"]]["name"] == "Firn":
            high = xyz.reshape(-1, 3)[np.argmax(xyz[:, :, 1])]
            assert 0.71 < high[1] < 0.81 and high[0] > 0.6 and high[2] > 0.18
        else:
            assert np.min(uv) >= 0 and np.max(uv) <= 1
            assert abs(np.max(xyz[:, :, 1]) - SPEC["hi"][2]) < 1e-5

        assert np.allclose(np.linalg.norm(accessor(pr["attributes"]["NORMAL"]), axis=1), 1, atol=1e-5)
        area = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1)
        assert np.all(area > 1e-10)
        triangles += len(t)
    assert np.allclose(np.min(points, axis=0), SPEC["lo"], rtol=0, atol=0.002)
    assert np.allclose(np.max(points, axis=0), SPEC["hi"], rtol=0, atol=0.002)
    assert triangles == audit["counts"]["triangles_with_instances"]
    print(f"{name} — {triangles} triangles, {len(hashes)} embedded albedos")
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
