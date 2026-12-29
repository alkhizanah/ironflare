"""Read staged GLB records and the Asset Studio reports without Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
spec = json.loads((root / "spec.json").read_text())["026"]
caps = {"026": spec["cap"], "026-medium": spec["cap"] * 3 // 2, "026-high": spec["cap"] * 2}
maps = set()
for key in sys.argv[1:] or caps:
    reports = []
    for fmt in ("blend", "glb"):
        path = folder / f"{key}.{fmt}"
        report = json.loads((folder / f"{key}.{fmt}.audit.json").read_text())
        assert hashlib.sha256(path.read_bytes()).hexdigest() == report["input_sha256"]
        assert report["technical_limits_passed"] and not report["findings"]
        assert len(report["textures"]) == 1 and report["textures"][0]["packed"]
        reports.append(report["counts"]["triangles_with_instances"])
    blob = path.read_bytes()
    magic, version, total, size, kind = struct.unpack_from("<4sIII4s", blob)
    assert (magic, version, total, kind) == (b"glTF", 2, len(blob), b"JSON")
    data = json.loads(blob[20 : 20 + size])
    assert len(data["nodes"]) == len(data["meshes"]) == len(data["materials"]) == 1
    assert set(data["nodes"][0]) == {"name", "mesh"}
    (primitive,) = data["meshes"][0]["primitives"]
    attrs = primitive["attributes"]
    assert {"NORMAL", "TEXCOORD_0", "POSITION"} <= attrs.keys()
    tri = data["accessors"][primitive["indices"]]["count"] // 3
    assert reports == [tri, tri] and tri <= caps[key]
    pos = data["accessors"][attrs["POSITION"]]
    lo, hi = pos["min"], pos["max"]
    blender_bounds = [lo[0], -hi[2], lo[1], hi[0], -lo[2], hi[1]]
    err = max(abs(a - b) for a, b in zip(blender_bounds, spec["lo"] + spec["hi"]))
    assert err < 0.002
    mat = data["materials"][primitive["material"]]
    assert mat.get("alphaMode", "OPAQUE") == "OPAQUE"
    tex = data["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    image = data["images"][tex["source"]]
    view = data["bufferViews"][image["bufferView"]]
    offset = 28 + size + view["byteOffset"]
    albedo = blob[offset : offset + view["byteLength"]]
    maps.add((mat["name"], hashlib.sha256(albedo).hexdigest()))
    print(
        f"{key}   {tri}/{caps[key]} triangles   max bound error {err:.7f} m   {len(albedo)} bytes of albedo"
    )
assert len(maps) == 1
print("Verified shared surface", maps.pop())
