"""Read staged GLB records and the Asset Studio reports without Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
spec = json.loads((root / "spec.json").read_text())["069"]
caps = {"069": 1444, "069-medium": spec["cap"] * 3 // 2, "069-high": spec["cap"] * 2}
maps = {}
for key in sys.argv[1:] or caps:
    reports = []
    for fmt in ("blend", "glb"):
        path = folder / f"{key}.{fmt}"
        report = json.loads((folder / f"{key}.{fmt}.audit.json").read_text())
        assert hashlib.sha256(path.read_bytes()).hexdigest() == report["input_sha256"]
        assert report["technical_limits_passed"] and not report["findings"]
        assert report["textures"] and all(t["packed"] for t in report["textures"])
        reports.append(report["counts"]["triangles_with_instances"])
    blob = path.read_bytes()
    magic, version, total, size, kind = struct.unpack_from("<4sIII4s", blob)
    assert (magic, version, total, kind) == (b"glTF", 2, len(blob), b"JSON")
    data = json.loads(blob[20 : 20 + size])
    assert len(data["nodes"]) == len(data["meshes"]) == 1
    assert set(data["nodes"][0]) == {"name", "mesh"}
    tris = 0
    bounds = []
    seen = set()
    for primitive in data["meshes"][0]["primitives"]:
        attrs = primitive["attributes"]
        assert {"NORMAL", "TEXCOORD_0", "POSITION"} <= attrs.keys()
        tris += data["accessors"][primitive["indices"]]["count"] // 3
        pos = data["accessors"][attrs["POSITION"]]
        lo, hi = pos["min"], pos["max"]
        bounds.append([lo[0], -hi[2], lo[1], hi[0], -lo[2], hi[1]])
        mat = data["materials"][primitive["material"]]
        assert mat.get("alphaMode", "OPAQUE") == "OPAQUE"
        tex = data["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
        image = data["images"][tex["source"]]
        view = data["bufferViews"][image["bufferView"]]
        offset = 28 + size + view["byteOffset"]
        albedo = blob[offset : offset + view["byteLength"]]
        digest = hashlib.sha256(albedo).hexdigest()
        assert maps.setdefault(mat["name"], digest) == digest
        seen.add(mat["name"])
    assert seen == set(maps) and len(data["materials"]) == len(maps)
    assert reports == [tris, tris] and tris <= caps[key]
    extents = [(min if i < 3 else max)(row) for i, row in enumerate(zip(*bounds))]
    err = max(abs(a - b) for a, b in zip(extents, spec["lo"] + spec["hi"]))
    assert err < 0.002
    print(f"{key} {tris}/{caps[key]} triangles, bound error {err:.7f} m")
print("Verified shared surfaces", maps)

# Verify shading and area in the exported, triangulated vertex streams.
import numpy as np
for key in sys.argv[1:] or caps:
    blob = (folder / f"{key}.glb").read_bytes()
    size = struct.unpack_from("<I", blob, 12)[0]
    doc = json.loads(blob[20:20 + size])

    def unpack(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        stride = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        dtype = {5121: "<u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        off = 28 + size + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        values = np.frombuffer(blob, dtype=dtype, count=a["count"] * stride, offset=off)
        return values.reshape(-1, stride)

    for p in doc["meshes"][0]["primitives"]:
        indices = unpack(p["indices"]).reshape(-1, 3)
        vertices, normals, uv = [unpack(p["attributes"][attr])[indices]
                                for attr in ("POSITION", "NORMAL", "TEXCOORD_0")]
        area = np.cross(vertices[:,1]-vertices[:,0], vertices[:,2]-vertices[:,0])
        assert (np.linalg.norm(area, axis=1) > 1e-9).all()
        assert (np.abs(np.linalg.norm(normals, axis=2) - 1) < .0001).all()
        assert (np.sum(area * normals.mean(axis=1), axis=1) > 0).all()
        u, v = uv[:,1] - uv[:,0], uv[:,2] - uv[:,0]
        assert (np.abs(u[:,0]*v[:,1] - u[:,1]*v[:,0]) > 1.e-11).all()
        assert uv.min() >= 0 and uv.max() <= 1
    print(key, "unit normals, winding and textured face areas verified")
    # Clear line of sight through all five bores, checked on exported geometry.
    pipe = next(p for p in doc["meshes"][0]["primitives"]
                if "concrete" in doc["materials"][p["material"]]["name"])
    a,b,c = unpack(pipe["attributes"]["POSITION"])[unpack(pipe["indices"]).reshape(-1,3)].transpose(1,0,2)
    u,v = b-a,c-a
    det = u[:,0]*v[:,1]-u[:,1]*v[:,0]
    use = abs(det)>1e-9
    for x0,h in [(-1.12,.66),(0,.66),(1.12,.66),(-.56,1.615),(.56,1.615)]:
        for angle in np.arange(12)*np.pi/6:
            for radius in (0.,.38,.486):
                x=x0+radius*np.cos(angle)
                z=h+radius*np.sin(angle)
                s=((x-a[:,0])*v[:,1]-(z-a[:,1])*v[:,0])/np.where(use,det,1)
                t=((z-a[:,1])*u[:,0]-(x-a[:,0])*u[:,1])/np.where(use,det,1)
                hits=(a[:,2]+s*u[:,2]+t*v[:,2])[use & (s>=-1.e-5) & (t>=-1.e-5) & (s+t<=1.00001)]
                if radius<.4:
                    assert not len(hits)
                else:
                    assert len(hits)>=2 and hits.max()-hits.min()>2.15
    print(key, "confirmed all five bores are open and seated in full-length barrels")
