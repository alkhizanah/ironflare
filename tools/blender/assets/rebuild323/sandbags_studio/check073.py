"""Inspect exported data in place, including the bytes of every material's embedded atlas."""

from hashlib import sha256
import json
from pathlib import Path
import struct

root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())["073"]
shared = None
for tier, label in enumerate(("073", "073-medium", "073-high")):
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
    assert tris <= int(min(1216, spec["cap"]) * (1 + tier * 0.5))
    print(label, tris, "triangles", len(data), "bytes", len(inputs), "materials")
print("All tiers share", len(set(shared.values())), "embedded atlas", next(iter(shared.values())))


# Test the exported vertex streams in the viewer's coordinate system.
import numpy as np
import subprocess

for path in sorted((root / "studio").glob("073*.glb")):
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
    for p in gltf["meshes"][0]["primitives"]:
        ix = get(p["indices"]).reshape(-1, 3)
        pos, nrm, uv = [get(p["attributes"][key]) for key in ["POSITION", "NORMAL", "TEXCOORD_0"]]
        tri = pos[ix]
        from PIL import Image, ImageDraw

        # Position welding is independent of UV seams on the exported triangles.
        groups = []
        for t in tri:
            vertices = set(tuple(v) for v in t)
            for old in groups[:]:
                if old & vertices:
                    groups.remove(old)
                    vertices |= old
            groups.append(vertices)
        assert len(groups) == 32
        middle = np.array([np.mean([min(v[1] for v in g), max(v[1] for v in g)]) for g in groups])
        assert list(np.histogram(middle, bins=[0, 0.22, 0.43, 0.68, 0.921, 1.21])[0]) == [6, 7, 6, 7, 6]
        for col, extent in ((0, 1.855), (2, 0.173)):
            w = round(960 * extent)
            coverage = Image.new("L", (w, 485))
            draw = ImageDraw.Draw(coverage)
            for t in tri:
                draw.polygon([(int(v[col] * 480 + w / 2), int((v[1] - 0.045) * 480)) for v in t], 255)
            assert np.asarray(coverage).all(), (
                path.name,
                col,
                "internal gaps",
                np.count_nonzero(np.asarray(coverage) == 0),
            )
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
        for name in ("073", "073-medium", "073-high"):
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
