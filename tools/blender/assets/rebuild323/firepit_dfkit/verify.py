"""Independent export and motion-envelope checks for Alpine hearth 016."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

ROOT = Path.home() / "ssd/ironflare/rebuild323"
SPEC = json.loads((ROOT / "spec.json").read_text())["016"]
CAPTURE = np.asarray([[p for p, _ in tri] for tri in flame()])


def check(name, cap, renders):
    path = ROOT / "dfkit" / name
    assert path.with_suffix(".blend").stat().st_size
    data = path.with_suffix(".glb").read_bytes()
    magic, version, size, meta = struct.unpack_from("<4s3I", data)
    assert (magic, version, size) == (b"glTF", 2, len(data))
    scene, buf = json.loads(data[20:20+meta]), data[28+meta:]
    assert len(scene["meshes"]) == len(scene["nodes"]) == 1
    assert not {"scale", "rotation", "translation", "matrix"}.intersection(scene["nodes"][0])

    def blob(i):
        chunk = scene["bufferViews"][i]
        start = chunk.get("byteOffset", 0)
        assert not chunk.get("byteStride")
        return buf[start:start+chunk["byteLength"]]

    def array(i):
        a = scene["accessors"][i]
        dtype = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        return np.frombuffer(blob(a["bufferView"]), dtype, offset=a.get("byteOffset", 0)).reshape(a["count"], -1)

    def image_data(tex):
        img = scene["images"][scene["textures"][tex["index"]]["source"]]
        return blob(img["bufferView"])

    def image_hash(tex):
        return hashlib.sha256(image_data(tex)).hexdigest()

    hashes = {}
    points = []
    for p in scene["meshes"][0]["primitives"]:
        m = scene["materials"][p["material"]]
        hashes[m["name"]] = image_hash(m["pbrMetallicRoughness"]["baseColorTexture"])
        t = array(p["indices"]).reshape(-1, 3)
        xyz, uv, normals = [array(p["attributes"][attr])[t] for attr in ("POSITION", "TEXCOORD_0", "NORMAL")]
        assert np.allclose(np.linalg.norm(normals, axis=-1), 1, atol=1e-5)
        assert np.isfinite(uv).all() and uv.min() >= 0 and uv.max() <= 1
        u, v = uv[:,1] - uv[:,0], uv[:,2] - uv[:,0]
        assert np.min(np.abs(u[:,0]*v[:,1] - u[:,1]*v[:,0])) > 1e-10
        area = np.cross(xyz[:,1] - xyz[:,0], xyz[:,2] - xyz[:,0])
        assert np.min(np.linalg.norm(area, axis=-1)) > 1e-10
        local = xyz[:,:,[0,2,1]] * [1,-1,1]
        points.extend(local)
        if "emissiveTexture" in m:
            hashes["emission"] = image_hash(m["emissiveTexture"])
            assert m["alphaMode"] == "BLEND" and m["doubleSided"]
            assert min(m["emissiveFactor"]) > 0
            assert hashes[m["name"]] == hashes["emission"]
            # Measure sampled texels inside each tongue, excluding atlas gutters.
            # A correctly linked alpha channel can still be nearly invisible.
            base = m["pbrMetallicRoughness"]
            with Image.open(BytesIO(image_data(base["baseColorTexture"]))) as img:
                assert img.mode == "RGBA"
                i, j = np.triu_indices(32)
                weights = np.column_stack((i, j - i, 31 - j)) / 31
                coords = weights @ uv
                x, y = np.floor(coords * img.size).astype(int).transpose(2, 0, 1)
                rgba = np.asarray(img)[y, x]
                opacity = rgba[..., 3] * base.get("baseColorFactor", [1]*4)[3]
                for tongue in np.split(opacity, 3):
                    assert np.percentile(tongue, 90) > 125
                    assert np.percentile(tongue, 10) < 20
            np.testing.assert_array_equal(local, CAPTURE)
    assert len(points) <= cap and len(hashes) == 3
    assert np.allclose(np.min(points, axis=(0,1)), SPEC["lo"], atol=.00001)
    assert np.allclose(np.max(points, axis=(0,1)), SPEC["hi"], atol=.00001)
    if renders:
        for angle in ("entry", "back", "left", "right", "front", "rear"):
            png = path.parent / f"{name}-{angle}.png"
            assert png.stat().st_mtime >= path.with_suffix(".blend").stat().st_mtime
            with Image.open(png) as image:
                assert image.size == (800,640)
                image.verify()
        assert json.loads(path.with_suffix(".stats.json").read_text())["triangles"] == len(points)
    print(name, len(points), "triangles, exact bounds and 90 unmodified flame triangles")
    return hashes


if __name__ == "__main__":
    a, b, c = [check("016" + tier, cap, "--renders" in sys.argv)
               for tier, cap in (("",1115), ("-medium",1672), ("-high",2230))]
    assert a == b == c
