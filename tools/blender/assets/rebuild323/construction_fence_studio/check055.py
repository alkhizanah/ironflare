"""Inspect exported data in place, including the bytes of every material's embedded atlas."""

from hashlib import sha256
import json
from pathlib import Path
import struct

root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())["055"]
shared = None
for tier, label in enumerate(("055", "055-medium", "055-high")):
    data = (root / "studio" / f"{label}.glb").read_bytes()
    magic, version, size, js_size, chunk = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, size, chunk) == (b"glTF", 2, len(data), b"JSON")
    document = json.loads(data[20 : 20 + js_size])
    payload = data[28 + js_size :]
    assert len(document["meshes"]) == len(document["nodes"]) == 1
    node = document["nodes"][0]
    assert not node.keys() & {"translation", "rotation", "scale", "matrix"}
    bounds = []
    tris = 0
    inputs = {}
    for primitive in document["meshes"][0]["primitives"]:
        assert {"TEXCOORD_0", "NORMAL", "POSITION"} <= primitive["attributes"].keys()
        assert primitive.get("mode", 4) == 4
        tris += document["accessors"][primitive["indices"]]["count"] // 3
        bounds.append(document["accessors"][primitive["attributes"]["POSITION"]])
        material = document["materials"][primitive["material"]]
        texture = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        image = document["images"][document["textures"][texture]["source"]]
        view = document["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        embedded = payload[start : start + view["byteLength"]]
        assert embedded.startswith((b"\xff\xd8", b"\x89PNG"))
        inputs[material["name"]] = sha256(embedded).hexdigest()
    if shared is None:
        shared = inputs
    assert shared == inputs
    for key, op, reference in [
        ("min", min, [spec["lo"][0], spec["lo"][2], -spec["hi"][1]]),
        ("max", max, [spec["hi"][0], spec["hi"][2], -spec["lo"][1]]),
    ]:
        vals = [op(b[key][i] for b in bounds) for i in range(3)]
        assert max(abs(a - b) for a, b in zip(vals, reference)) < 0.002
    assert tris <= int(min(432, spec["cap"]) * (1 + tier * 0.5))
    print(label, tris, "triangles", len(data), "bytes", len(inputs), "materials")
print("All tiers share", len(set(shared.values())), "embedded atlas", next(iter(shared.values())))


# Test the exported vertex streams in the viewer's coordinate system.
import numpy as np
import subprocess

for path in sorted((root / "studio").glob("055*.glb")):
    raw = path.read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + n])
    blob = memoryview(raw)[28 + n :]

    def get(index):
        entry = gltf["accessors"][index]
        view = gltf["bufferViews"][entry["bufferView"]]
        base = entry.get("byteOffset", 0) + view.get("byteOffset", 0)
        width = {"VEC3": 3, "VEC2": 2, "SCALAR": 1}[entry["type"]]
        dtype = {5126: "f4", 5123: "u2", 5125: "u4"}[entry["componentType"]]
        return np.frombuffer(blob, dtype=dtype, count=entry["count"] * width, offset=base).reshape(-1, width)

    image = gltf["bufferViews"][gltf["images"][0]["bufferView"]]
    start = image.get("byteOffset", 0)
    atlas = bytes(blob[start : start + image["byteLength"]])
    assert atlas in subprocess.check_output(["zstd", "-dc", path.with_suffix(".blend")])
    # Verify load-bearing contacts in exported coordinates, where Y is up.
    streams = {
        gltf["materials"][p["material"]]["name"].split()[-1]: get(p["attributes"]["POSITION"])
        for p in gltf["meshes"][0]["primitives"]
    }
    for side in (-1, 1):
        steel = streams["galvanized"]
        foot = streams["rubber"]
        base = foot[np.abs(foot[:, 0] - side * 1.72) < 0.14]
        socket = steel[(abs(abs(steel[:, 0] - side * 1.72) - 0.116) < 1.0e-5) & (steel[:, 1] < 0.218)]
        rail = steel[(abs(steel[:, 0] - side * 1.9205) < 1.0e-5) & (abs(steel[:, 1] - 0.212) < 1.0e-5)]
        assert np.isclose(base[:, 1].max(), socket[:, 1].min())
        assert np.isclose(socket[:, 1].max(), rail[:, 1].min())
        for i in range(1, 10):
            x = side * (0.08 + 0.184 * i)
            wire = steel[np.abs(steel[:, 0] - x) < 0.005]
            assert 0.0048 < np.ptp(wire[:, 0]) < 0.007
            assert np.isclose(wire[:, 1].min(), 0.266) and np.isclose(wire[:, 1].max(), 1.963)
    for p in gltf["meshes"][0]["primitives"]:
        ix = get(p["indices"]).reshape(-1, 3)
        pos, nrm, uv = [get(p["attributes"][key]) for key in ["POSITION", "NORMAL", "TEXCOORD_0"]]
        tri = pos[ix]
        geom = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        areas = np.linalg.norm(geom, axis=1)
        assert np.min(areas) > 1e-8
        assert 0 < uv.min() and uv.max() < 1
        dots = np.einsum("ij,ikj->ik", geom, nrm[ix]) / areas[:, None]
        assert np.min(dots) > 0
        print(path.name, "min area", areas.min(), "min normal dot product", dots.min())


if __name__ == "__main__":
    import sys

    if "--renders" in sys.argv:
        from PIL import Image

        seen = set()
        for name in ("055", "055-medium", "055-high"):
            directory = root / "studio"
            stats = json.loads((directory / f"{name}.stats.json").read_text())
            assert stats["asset"] == spec["asset"]
            for key in ("lo", "hi"):
                assert np.max(abs(np.array(stats[key]) - spec[key])) < 0.002
            for view in ("front", "rear", "entry", "back", "left", "right"):
                img = directory / f"{name}-{view}.png"
                assert img.stat().st_mtime_ns >= (directory / f"{name}.blend").stat().st_mtime_ns
                with Image.open(img) as data:
                    data.load()
                    assert data.size == (800, 640)
                    pixels = np.asarray(data.convert("RGB"))
                    assert pixels.std() > 15
                    seen.add(sha256(pixels).digest())
        assert len(seen) == 18
        print("18 up-to-date, distinct 800 by 640 studio renders")
