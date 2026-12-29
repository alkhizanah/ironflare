"""Inspect exported data in place, including the bytes of every material's embedded atlas."""

from hashlib import sha256
import json
from pathlib import Path
import struct

import sys

unit = sys.argv[1]
assert unit in ("068", "069", "070")
root = Path.home() / "ssd/ironflare/rebuild323"
spec = json.loads((root / "spec.json").read_text())[unit]
shared = None
for tier, label in enumerate((unit, unit + "-medium", unit + "-high")):
    data = (root / "mif" / f"{label}.glb").read_bytes()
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

for path in sorted((root / "mif").glob(unit + "*.glb")):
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
        if material == "pilewall mill scale":
            for center in np.linspace(-48 / 13, 48 / 13, 13):
                for h in (-7.2, 0.37):
                    assert np.any((abs(x - center) < 0.017) & (minus_y >= 0.223) & np.isclose(z, h))
        if material == "pilewall weathered iron":
            for height in (-1, -3.4, -5.8):
                for center in (-3.2, -0.6, 2, 3.5):
                    assert np.any(
                        (abs(x - center) < 0.2)
                        & (abs(z - height) < 0.2)
                        & np.isclose(minus_y, 0.642)
                    )
            for center in (-2.48, 1.52):
                for h in (-3.525, -0.875):
                    assert np.any(
                        (abs(x - center) < 0.16) & np.isclose(z, h) & np.isclose(minus_y, 0.75)
                    )
        if material == "pipes cement":
            for i, (cx, cz) in enumerate(
                ((-1.13, 0.66), (0, 0.66), (1.13, 0.66), (-0.565, 1.63), (0.565, 1.63))
            ):
                start = -1.13 - (0.04 if i % 2 else 0)
                for d, radius in ((0.023, 0.423), (2.063, 0.56), (2.274, 0.463), (2.266, 0.423)):
                    h = cz - (0.073 * max(0, 1 - d / 2.063) if i >= 3 else 0)
                    delta = np.hypot(x - cx, z - h)
                    ring = np.isclose(delta, radius) & np.isclose(-minus_y, start + d)
                    assert np.unique(pos[ring], axis=0).shape[0] >= 15
                    assert np.all(delta[np.isclose(-minus_y, start + d)] > 0.42)
        if material == "precast open cuts":
            # Test the actual GLB image by projecting through the exported end triangles.
            from io import BytesIO
            from PIL import Image

            assert gltf["materials"][p["material"]]["alphaMode"] == "MASK"
            alpha = np.asarray(Image.open(BytesIO(atlas)).getchannel("A"))

            def sample(point, axis):
                plane = np.all(np.isclose(tri[:, :, axis], point[axis]), axis=1)
                flat = np.delete(tri[plane], axis, axis=2)
                inv = np.linalg.inv(flat[:, 1:] - flat[:, :1])
                wt = np.einsum("ij,ijk->ik", np.delete(point, axis) - flat[:, 0], inv)
                bary = np.column_stack((1 - wt.sum(axis=1), wt))
                hit = np.all(bary >= -1e-5, axis=1)
                assert hit.any()
                uv_hit = np.einsum("ni,nij->nj", bary[hit], uv[ix[plane][hit]])[0]
                col, row = np.floor(uv_hit * alpha.shape[::-1]).astype(int)
                return alpha[row, col]

            for layer in range(3):
                for y in (-0.38, 0.38):
                    lo = -1.884 if layer == 1 else -2.004
                    hi = (0.996 if y < 0 else 1.896) if layer == 2 else 2.004
                    for end in (lo, hi):
                        z0 = 0.17 + layer * 0.26
                        for dy in (-0.21, 0, 0.21):
                            for dz in (-0.042, 0, 0.042):
                                assert sample([end, z0 + dz, -y - dy], 0) < 128
                            assert sample([end, z0 + 0.064, -y - dy], 0) >= 128
                        for dy in (-0.29, -0.11, 0.11, 0.29):
                            assert sample([end, z0, -y - dy], 0) >= 128
                    if layer == 2:
                        for eye in (lo + 0.5, hi - 0.5):
                            assert sample([eye, 0.78, -y], 1) < 128
                            assert sample([eye, 0.78, -y + 0.08], 1) >= 128
        if material == "precast lift steel":
            assert z.min() > 0.755
            for cx, cy in ((-1.504, -0.38), (0.496, -0.38), (-1.504, 0.38), (1.396, 0.38)):
                assert np.any((abs(x - cx) < 0.06) & (abs(-minus_y - cy) < 0.02) & (z > 0.846))
        if material == "precast cast faces":
            for y in (-0.38, 0.38):
                for layer in range(3):
                    for dy in (-0.21, 0, 0.21):
                        dist = np.hypot(minus_y + y + dy, z - 0.17 - layer * 0.26)
                        bore = (dist > 0.054) & (dist < 0.064)
                        assert np.unique(pos[bore], axis=0).shape[0] >= 12
                        assert np.ptp(x[bore]) >= 2.999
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
            directory = root / "mif"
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
                    assert pixels.std() > 10
                    seen.add(sha256(pixels).digest())
        assert len(seen) == 18
        print("18 up-to-date, distinct 800 by 640 studio renders")
