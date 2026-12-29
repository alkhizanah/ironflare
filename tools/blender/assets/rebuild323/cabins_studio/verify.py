"""Inspect exported data in place, including the bytes of every material's embedded atlas."""

from hashlib import sha256
import json
from pathlib import Path
import struct

import sys

unit = sys.argv[1]
assert unit in ("050", "051", "052")
root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())[unit]
shared = None
for tier, label in enumerate((unit, unit + "-medium", unit + "-high")):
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
    assert len(set(inputs.values())) == 1
    if unit == "051":
        finish = {
            m["name"]: m["pbrMetallicRoughness"]["roughnessFactor"] for m in document["materials"]
        }
        assert finish["cone reflective sleeve"] < finish["cone PVC"] < finish["cone rubber"]
    if shared is None:
        shared = inputs
    assert shared == inputs
    for key, op, reference in [
        ("min", min, [spec["lo"][0], spec["lo"][2], -spec["hi"][1]]),
        ("max", max, [spec["hi"][0], spec["hi"][2], -spec["lo"][1]]),
    ]:
        vals = [op(b[key][i] for b in bounds) for i in range(3)]
        assert max(abs(a - b) for a, b in zip(vals, reference)) < 0.002
    actual = json.loads((root / "before" / f"{unit}.stats.json").read_text())["triangles"]
    assert tris <= int(spec["cap"] * (1 + tier * 0.5) if tier else min(actual, spec["cap"]))
    print(label, tris, "triangles", len(data), "bytes", len(inputs), "materials")
print("All tiers share", len(set(shared.values())), "embedded atlas", next(iter(shared.values())))


# Test the exported vertex streams in the viewer's coordinate system.
import numpy as np
import subprocess

for path in sorted((root / "studio").glob(unit + "*.glb")):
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
        return np.frombuffer(blob, dtype=dtype, count=entry["count"] * width, offset=base).reshape(
            -1, width
        )

    image = gltf["bufferViews"][gltf["images"][0]["bufferView"]]
    start = image.get("byteOffset", 0)
    atlas = bytes(blob[start : start + image["byteLength"]])
    assert atlas in subprocess.check_output(["zstd", "-dc", path.with_suffix(".blend")])
    for p in gltf["meshes"][0]["primitives"]:
        ix = get(p["indices"]).reshape(-1, 3)
        pos, nrm, uv = [get(p["attributes"][key]) for key in ["POSITION", "NORMAL", "TEXCOORD_0"]]
        tri = pos[ix]
        assert np.allclose(np.linalg.norm(nrm, axis=1), 1, rtol=0.0001)
        assert np.min(abs(np.linalg.det(uv[ix][:, 1:] - uv[ix][:, :1]))) > 1e-10
        material = gltf["materials"][p["material"]]["name"]
        x, z, minus_y = pos.T
        if material == "cabins zinc":
            # Two separate stringers start at the original toe and bear on the landing edge.
            for y in (3.744, 2.099):
                assert np.any(
                    np.isclose(x, -9.25) & np.isclose(minus_y, y + 0.052) & np.isclose(z, 0.038)
                )
                assert np.any(
                    np.isclose(x, -2.05) & np.isclose(minus_y, y + 0.052) & np.isclose(z, 3.095)
                )
        elif material == "cabins glazing":
            # Two front windows, a door light and two rear windows on each of five offices.
            assert len(ix) == 50
        elif material == "cone reflective sleeve":
            assert np.isclose(z.min(), 0.29) and np.isclose(z.max(), 0.495)
            assert np.max(np.hypot(x, minus_y)) < 0.1
        elif material == "cone PVC":
            # Blind inner cone under the rolled mouth, with no flat orange lid over the hole.
            assert np.any(np.isclose(z, 0.668) & np.isclose(x, 0) & np.isclose(minus_y, 0))
            assert np.max(np.hypot(x[z > 0.74999], minus_y[z > 0.74999])) < 0.031
        elif material == "core cement":
            for sign in (-1, 1):
                pockets = np.isclose(minus_y, 0.107 * sign)
                assert np.unique(pos[pockets], axis=0).shape[0] == 16
        elif material == "core steel":
            # Nine starters in each of two rows have a horizontal retaining wire at 6.5 m.
            for sign in (-1, 1):
                for cx in np.linspace(-1.82, 1.82, 9):
                    assert np.any(
                        (abs(x - cx) < 0.022) & (abs(minus_y - sign * 0.08) < 0.022) & (z > 6.54)
                    )
        geom = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        areas = np.linalg.norm(geom, axis=1)
        assert np.min(areas) > 1e-8
        assert 0 < uv.min() and uv.max() < 1
        dots = np.einsum("ij,ikj->ik", geom, nrm[ix]) / areas[:, None]
        assert np.min(dots) > 0
        print(path.name, "min area", areas.min(), "min normal dot product", dots.min())


if __name__ == "__main__":
    if "--renders" in sys.argv:
        from PIL import Image

        seen = set()
        for name in (unit, unit + "-medium", unit + "-high"):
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
                    if unit == "052" and view in ("left", "right"):
                        # The wall is only 25 pixels wide end-on. Inspect its crown and two rows of steel.
                        assert pixels[35:85, 380:420].std() > 20
                        assert pixels[100:490, 394:407].mean() < pixels[100:490, 240:300].mean() - 10
                    else:
                        assert pixels.std() > 15
                    seen.add(sha256(pixels).digest())
        assert len(seen) == 18
        print("18 up-to-date, distinct 800 by 640 studio renders")
