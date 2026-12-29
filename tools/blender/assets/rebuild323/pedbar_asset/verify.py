"""Validate exported GLBs and the revisions recorded in both Asset Studio audits."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
DEST = ROOT / "asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["067"]
TIER = {"067": 2, "067-medium": 3, "067-high": 4}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(name):
    cap = [228, 342, 456][TIER[name] - 2]
    for fmt in ("blend", "glb"):
        path = DEST / (name + "." + fmt)
        audit = json.loads(Path(str(path) + ".audit.json").read_text())
        assert audit["technical_limits_passed"] and not audit["findings"]
        data = path.read_bytes()
        assert audit["input_sha256"] == sha(data)
        assert audit["counts"]["mesh_instances"] == 1
        if fmt == "blend":
            assert all(t["packed"] for t in audit["textures"])
            native = audit["counts"]["triangles_with_instances"]
        else:
            assert audit["counts"]["triangles_with_instances"] == native <= cap

    magic, version, length, size, block = struct.unpack_from("<4sIII4s", data)
    assert magic == b"glTF" and length == len(data) and version == 2 and block == b"JSON"
    doc = json.loads(data[20 : 20 + size])
    payload = memoryview(data)[28 + size :]
    (node,) = doc["nodes"]
    assert node["mesh"] == 0 and not {"translation", "rotation", "scale", "matrix"}.intersection(node)
    (mesh,) = doc["meshes"]

    def view(index):
        desc = doc["bufferViews"][index]
        assert desc["buffer"] == 0
        offset = desc.get("byteOffset", 0)
        return payload[offset : offset + desc["byteLength"]]

    def accessor(index):
        acc = doc["accessors"][index]
        dtype = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[acc["componentType"]]
        out = np.frombuffer(view(acc["bufferView"]), dtype=dtype, offset=acc.get("byteOffset", 0))
        assert np.isfinite(out).all()
        return out.reshape(acc["count"], -1)

    assembled = {}
    textures = {}
    vertices = []
    triangles = 0
    for prim in mesh["primitives"]:
        assert prim.get("mode", 4) == 4
        attrs = prim["attributes"]
        pos, normal, uv = [accessor(attrs[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
        assert len(pos) == len(normal) == len(uv) and uv.shape[1] == 2
        assert np.allclose(np.linalg.norm(normal, axis=1), 1, atol=0.001)
        idx = accessor(prim["indices"]).reshape(-1, 3)
        assert idx.max() < len(pos)
        a, b, c = pos[idx].transpose(1, 0, 2)
        assert np.min(np.linalg.norm(np.cross(b - a, c - a), axis=1)) > 1.0e-10
        triangles += len(idx)
        vertices.extend(pos[:, [0, 2, 1]] * [1, -1, 1])
        m = doc["materials"][prim["material"]]
        slot = m["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        im = doc["images"][doc["textures"][slot]["source"]]
        raw = view(im["bufferView"])
        assert im["mimeType"] == "image/jpeg" and raw[:2] == b"\xff\xd8"
        textures[m["name"]] = sha(raw)
        assembled[m["name"]] = pos[idx][:, :, [0, 2, 1]] * [1, -1, 1]

    assert len(textures) == len(doc["materials"])
    assert triangles == native
    for key, op in [("lo", np.min), ("hi", np.max)]:
        assert np.allclose(op(vertices, axis=0), SPEC[key], atol=0.002)
    print(name, triangles, cap, len(textures), "embedded material textures")
    from io import BytesIO
    from PIL import Image
    def part(label):
        return assembled["Pedestrian barrier | "+label].reshape(-1,3)
    film=part("Film")
    clips=part("Keeper")
    rods=part("Spindle")
    soles=part("Rubber")
    for side in (-1,1):
        assert np.isclose(0,soles[soles[:,0]*side>.6,2].min())
        for z in (.677,.923):
            tips=clips[(np.abs(clips[:,2]-z)<.034)&(clips[:,0]*side>.8)]
            xx=tips[:,0]*side
            assert xx.max()>.94 and xx.min()<.90
            assert tips[:,1].min()<film[:,1].min() and tips[:,1].max()>film[:,1].max()
    for x in np.arange(-5,6)*.16:
        subset=rods[np.abs(rods[:,0]-x)<.014]
        assert np.isclose(subset[:,2].min(),.23) and np.isclose(subset[:,2].max(),film[:,2].min())
    # Check the actual embedded sheet rather than the uncompressed masks.
    m=next(m for m in doc["materials"] if m["name"].endswith("| Film"))
    tex=doc["textures"][m["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    image_bytes=view(doc["images"][tex["source"]]["bufferView"])
    pixels=np.array(Image.open(BytesIO(image_bytes))).astype(float)
    def starts(v):
        line=pixels[int(len(pixels)*v)]
        red=np.convolve(line[:,0]-line[:,1],np.ones(23)/23,mode="same")>72
        pos=np.flatnonzero(np.diff(np.r_[0,red.astype(int)])==1)
        assert len(pos)==5, pos
        return pos
    assert np.all(starts(.20)>starts(.80))
    print(name, "verified four keeper contacts, 11 bars, five full slashes and foot contacts.")
    import os

    from PIL import Image

    for viewname in os.getenv("IF_VIEWS", "front,rear,entry,back,left,right").split(","):
        shot = DEST / f"{name}-{viewname}.png"
        assert shot.stat().st_mtime >= path.stat().st_mtime
        with Image.open(shot) as frame:
            assert frame.size == (800, 640)
            frame.verify()
    return textures


if __name__ == "__main__":
    maps = [verify(name) for name in sys.argv[1:] or TIER]
    assert all(item == maps[0] for item in maps)
    print("Verified matching material names and identical albedo payloads.")
