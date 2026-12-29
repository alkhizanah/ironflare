"""Read staged GLB records and the Asset Studio reports without Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
spec = json.loads((root / "spec.json").read_text())["050"]
caps = {"050": 3830, "050-medium": spec["cap"] * 3 // 2, "050-high": spec["cap"] * 2}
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
