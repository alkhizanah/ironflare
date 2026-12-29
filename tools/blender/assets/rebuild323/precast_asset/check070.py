"""Read staged GLB records and the Asset Studio reports without Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
spec = json.loads((root / "spec.json").read_text())["070"]
caps = {"070": 564, "070-medium": spec["cap"] * 3 // 2, "070-high": spec["cap"] * 2}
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
        assert mat.get("alphaMode", "OPAQUE") == ("MASK" if "aggregate" in mat["name"] else "OPAQUE")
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
    # Confirm the exported mask, triangle coverage and seam alignment where
    # each cast aperture meets the long channel. Work in glTF Y-up space.
    import io
    from PIL import Image
    cut = next(p for p in doc["meshes"][0]["primitives"]
               if "aggregate" in doc["materials"][p["material"]]["name"])
    mat=doc["materials"][cut["material"]]
    assert mat["alphaMode"]=="MASK" and mat["doubleSided"]
    assert abs(mat.get("alphaCutoff",.5)-.5)<1e-6
    tex=doc["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    view=doc["bufferViews"][doc["images"][tex["source"]]["bufferView"]]
    offset=28+size+view.get("byteOffset",0)
    mask=np.asarray(Image.open(io.BytesIO(blob[offset:offset+view["byteLength"]])).getchannel("A"))
    def opaque(uv):
        return mask[(uv[...,1]*1024).astype(int),(uv[...,0]*1024).astype(int)]>=128
    index=unpack(cut["indices"]).reshape(-1,3)
    vertex=unpack(cut["attributes"]["POSITION"])[index]
    uv=unpack(cut["attributes"]["TEXCOORD_0"])[index]
    assert len(index)==72
    rng=np.random.default_rng(70)
    samples=rng.dirichlet(np.ones(3),size=320)
    coords=np.einsum("ki,nij->nkj",samples,uv)
    assert (opaque(coords).mean(axis=1)>.05).all()
    # Sample all 12 end caps along their diameters. Count exactly 3 separate
    # voids on each and check that all six slabs have the same core centres.
    for tier in range(3):
        for side in [-1,1]:
            centre=.38*side
            y=.17+tier*.26
            subset=(np.abs(vertex[:,:,1].mean(axis=1)-y)<.10)&(vertex[:,:,2].mean(axis=1)*side<0)
            for direction in [-1,1]:
                ids=subset & (vertex[:,:,0].mean(axis=1)*direction>0)
                assert ids.sum()==6
                points=vertex[ids][:,:,[1,2]].reshape(-1,2)
                A=np.column_stack((points,np.ones(len(points))))
                coeff=np.linalg.lstsq(A,uv[ids].reshape(-1,2),rcond=None)[0]
                xs=np.linspace(-.34,.34,681)
                coords=np.column_stack((xs*0+y,-centre-xs,xs*0+1))@coeff
                openings=~opaque(coords)
                starts=xs[np.flatnonzero(np.diff(openings.astype(int))==1)]
                stops=xs[np.flatnonzero(np.diff(openings.astype(int))==-1)]
                assert len(starts)==len(stops)==3
                assert np.allclose((starts+stops)*.5,[-.21,0,.21],atol=.003)
                assert np.allclose(stops-starts,.103,atol=.004)
    print(key, "12 masked cut ends verified, 3 clear apertures each")
    # Inspect the top deck at the real pick points. No hidden top face may
    # span the recess, and all four eyes must terminate below its floor.
    def triangles(label):
        prim=next(p for p in doc["meshes"][0]["primitives"] if label in doc["materials"][p["material"]]["name"])
        return unpack(prim["attributes"]["POSITION"])[unpack(prim["indices"]).reshape(-1,3)]
    cement=triangles("Formed")
    steel=triangles("Bent")
    timber=triangles("timber")
    a,b,c=cement.transpose(1,0,2)
    u,v=b-a,c-a
    det=u[:,0]*v[:,2]-u[:,2]*v[:,0]
    use=abs(det)>1.e-9
    for side,xr in ((.38,.50),(-.38,1.40)):
        for x in (-1.504,xr):
            s=((x-a[:,0])*v[:,2]-(side-a[:,2])*v[:,0])/np.where(use,det,1.)
            t=((side-a[:,2])*u[:,0]-(x-a[:,0])*u[:,2])/np.where(use,det,1.)
            heights=(a[:,1]+s*u[:,1]+t*v[:,1])[use&(s>=-1e-5)&(t>=-1e-5)&(s+t<=1.00001)]
            assert np.isclose(heights.max(),.761,atol=.0001)
            loop=steel[(np.abs(steel[:,:,0]-x)<.15)&(np.abs(steel[:,:,2]-side)<.03)]
            assert loop[:,1].min()<.760 and abs(loop[:,1].max()-.84631)<.0001
    assert np.any((timber[:,:,0]<1.)&(timber[:,:,0]>.80)&(timber[:,:,2]>.05)&(timber[:,:,1]==np.float32(.6)))
    print(key, "19 mm recesses and four embedded eyes verified, with a bearing pad beneath the short plank")
