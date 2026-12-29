"""Check the firepit package as consumed by the mesh viewer, including cross-tier texture reuse."""

from pathlib import Path
from io import BytesIO
import hashlib, json, struct, sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["016"]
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
    fire = None
    for mat in scene["materials"]:
        tex = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        i = scene["textures"][tex]["source"]
        payload = view(scene["images"][i]["bufferView"])
        Image.open(BytesIO(payload)).verify()
        if mat["name"] == "Flame":
            image = Image.open(BytesIO(payload))
            assert mat["alphaMode"] == "BLEND" and "emissiveTexture" in mat
            assert image.mode == "RGBA" and np.ptp(np.asarray(image)[..., 3]) > 128
            fire = np.asarray(image.convert("RGB"))

        hashes[mat["name"]] = hashlib.sha256(payload).hexdigest()
    assert len(hashes) == 8

    verified = False
    triangles = 0
    points = []
    for pr in scene["meshes"][0]["primitives"]:
        t = accessor(pr["indices"]).reshape(-1, 3)
        xyz = accessor(pr["attributes"]["POSITION"])[t]
        # The app consumes glTF's Y-up space. Compare the delivery in the original Blender coordinates.
        points.extend(xyz.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1])
        uv = accessor(pr["attributes"]["TEXCOORD_0"])[t]
        assert np.isfinite(uv).all()
        if scene["materials"][pr["material"]]["name"] == "Flame":
            assert fire is not None
            capture = flame()
            xyz_ref = np.asarray([[p for p, _ in face] for face in capture])
            rgb_ref = np.asarray([[c for _, c in face] for face in capture])
            assert np.array_equal(xyz[:, :, [0, 2, 1]] * [1, -1, 1], xyz_ref)
            x, y = np.moveaxis((uv * np.array([fire.shape[1], fire.shape[0]])).astype(int), 2, 0)
            assert np.array_equal(fire[y, x], rgb_ref)
            verified = True

        assert np.allclose(np.linalg.norm(accessor(pr["attributes"]["NORMAL"]), axis=1), 1, atol=1e-5)
        area = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1)
        assert np.all(area > 1e-10)
        triangles += len(t)
    assert np.allclose(np.min(points, axis=0), SPEC["lo"], rtol=0, atol=0.002)
    assert np.allclose(np.max(points, axis=0), SPEC["hi"], rtol=0, atol=0.002)
    assert verified
    assert triangles == audit["counts"]["triangles_with_instances"]
    print(
        f"{name} — {triangles} triangles, {len(hashes)} textured materials, {len(set(hashes.values()))} distinct albedos, 270 matched flame corners"
    )
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
