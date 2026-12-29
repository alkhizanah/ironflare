"""Check the log cabin package as consumed by the mesh viewer, including cross-tier texture reuse."""

from pathlib import Path
from io import BytesIO
import hashlib, json, struct, sys

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())["020"]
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
    assert len(hashes) == 10

    triangles = 0
    points = []
    openings = {}
    for pr in scene["meshes"][0]["primitives"]:
        t = accessor(pr["indices"]).reshape(-1, 3)
        xyz = accessor(pr["attributes"]["POSITION"])[t]
        # The app consumes glTF's Y-up space. Compare the delivery in the original Blender coordinates.
        local = xyz.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1]
        points.extend(local)
        material = scene["materials"][pr["material"]]["name"]
        if material in ("Door", "Glass"):
            openings[material] = np.unique(local, axis=0)

        uv = accessor(pr["attributes"]["TEXCOORD_0"])[t]
        assert np.isfinite(uv).all()
        assert np.allclose(np.linalg.norm(accessor(pr["attributes"]["NORMAL"]), axis=1), 1, atol=1e-5)
        area = np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1)
        assert np.all(area > 1e-10)
        triangles += len(t)
    assert np.allclose(np.min(points, axis=0), SPEC["lo"], rtol=0, atol=0.002)
    assert np.allclose(np.max(points, axis=0), SPEC["hi"], rtol=0, atol=0.002)
    # Prevent accidental mirroring of the shell when exporting the two window recesses.
    door = openings["Door"]
    glass = openings["Glass"]
    assert len(door) == 4 and np.allclose(door.mean(0), [0, -3.453, 1.30], atol=0.001)
    back = glass[glass[:, 1] > 3.0]
    right = glass[glass[:, 0] > 2.5]
    assert len(glass) == 8 and len(back) == len(right) == 4
    assert np.allclose(back.mean(0), [0, 3.42, 1.88], atol=0.001)
    assert np.allclose(right.mean(0), [2.8, -0.84, 1.879], atol=0.001)
    assert triangles == audit["counts"]["triangles_with_instances"]
    print(f"{name} — {triangles} triangles, {len(hashes)} embedded albedos")
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
