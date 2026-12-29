"""Check the Mif worksite props as consumed by the mesh viewer, including cross-tier texture reuse."""

import hashlib
import os
import json
import struct
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
SPEC = json.loads((ROOT / "spec.json").read_text())[sys.argv[1][:3]]
DEST = ROOT / "mif"


def verify_package(name):
    data = (DEST / (name + ".glb")).read_bytes()
    assert (DEST / (name + ".blend")).stat().st_size > 0
    preview = os.environ.get("MIF_PREVIEW") == "1"
    assert len(data) == struct.unpack_from("<I", data, 8)[0]
    for view_name in [] if preview else ["front", "rear", "entry", "back", "left", "right"]:
        img = Image.open(DEST / (name + "-" + view_name + ".png"))
        assert img.size == (800, 640)
        assert Path(img.filename).stat().st_mtime >= (DEST / (name + ".blend")).stat().st_mtime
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
        if mat.get("alphaMode") == "MASK":
            assert mat.get("alphaCutoff",.5) == .5
            alpha = np.asarray(Image.open(BytesIO(payload)))[:,:,3]
            assert alpha.min() == 0 and alpha.max() == 255
    assert len(hashes)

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
    limit = int(SPEC["cap"] * {"":1, "-medium":1.5, "-high":2}[name[3:]])
    assert triangles <= limit
    if not preview:
        stats = json.loads((DEST / (name + ".stats.json")).read_text())
        assert triangles == stats["triangles"]
    assert set(parts) == set(hashes)
    print(name, triangles, limit, len(hashes), "embedded textures")
    return hashes


tiers = [verify_package(key) for key in sys.argv[1:]]
assert all(albedos == tiers[0] for albedos in tiers)
