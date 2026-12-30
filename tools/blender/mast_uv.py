"""Restore the Japan mast's upper alloy UVs in a separate staging directory.

Run from the project root with Python 3 and an explicit staging directory.
Only the V coordinate of the telescoping mast changes. Keep the fitted
equipment, two straps, antenna, atlas, indices and baked vertex AO intact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


ROOT = Path("src/client/assets/props")
# V in atlas pixels. Reverse the panel at the two existing steps to keep
# the metal continuous. Vary the section lengths to avoid visible tiling.
ROWS = {3000: 7, 3050: 11, 6200: 212, 6250: 216, 8800: 42}
EXPECTED = {"": 126, ".lod1": 62, ".lod2": 37, ".lod3": 28, ".lod": 26}


def load(buf):
    end = 20 + struct.unpack_from("<I", buf, 12)[0]
    doc = json.loads(buf[20:end])
    assert len(doc["meshes"]) == len(doc["meshes"][0]["primitives"]) == 1
    part = doc["meshes"][0]["primitives"][0]

    def stream(key, fmt, code):
        ac = doc["accessors"][part["indices"] if key == "idx" else part["attributes"][key]]
        view = doc["bufferViews"][ac["bufferView"]]
        step = struct.calcsize(fmt)
        assert ac["componentType"] == code and view.get("byteStride", step) == step
        start = end + 8 + view.get("byteOffset", 0) + ac.get("byteOffset", 0)
        return start, list(struct.iter_unpack(fmt, buf[start:start + step * ac["count"]]))

    _, positions = stream("POSITION", "<fff", 5126)
    uv_base, uv = stream("TEXCOORD_0", "<ff", 5126)
    _, indices = stream("idx", "<H", 5123)
    it = iter(i for i, in indices)
    return positions, uv_base, uv, list(zip(it, it, it, strict=True))


def collapsed(uv, tris):
    n = 0
    for i, j, k in tris:
        a, b = uv[i]
        c, d = uv[j]
        e, f = uv[k]
        n += abs((c - a) * (f - b) - (e - a) * (d - b)) < 1e-12
    return n


def repair(src, level, rings):
    original = src.read_bytes()
    pos, offset, uv, indices = load(original)
    before = collapsed(uv, indices)
    assert before == EXPECTED[level], "source changed, inspect atlas before remapping"
    data = bytearray(original)
    touched = set()
    for i, ((x, y, z), (u, v)) in enumerate(zip(pos, uv, strict=True)):
        h = round(1000 * y)
        # The defect clamps all rings above the first step to the exact
        # 1.536px inset. The aerial shares a height but uses another row.
        if h not in ROWS or u >= 0.5 or abs(v * 512 - 1.536) > 0.001:
            continue
        cap = x*x + z*z < 0.0001
        assert not cap or h == 8800
        row = 34 if cap else ROWS[h]
        struct.pack_into("<f", data, offset + i * 8 + 4, row / 512)
        touched.add(i)
    new_pos, _, repaired, new_indices = load(data)
    assert pos == new_pos and indices == new_indices and len(data) == len(original)
    assert collapsed(repaired, indices) == 0
    assert all(a == b or (a[0] == b[0] and i in touched)
               for i, (a, b) in enumerate(zip(uv, repaired, strict=True)))
    assert all((i - offset) // 8 in touched and (i - offset) % 8 >= 4
               for i, (a, b) in enumerate(zip(original, data, strict=True)) if a != b)
    for p, source_uv, fixed_uv in zip(pos, uv, repaired, strict=True):
        assert rings.setdefault((p, source_uv), fixed_uv) == fixed_uv
    print(src.name, len(indices), "triangles,", len(touched), "V coordinates,",
          before, "-> 0 collapsed faces,", len(data), "bytes,", hashlib.sha256(data).hexdigest())
    return data


def main():
    args = argparse.ArgumentParser()
    args.add_argument("stage", type=Path)
    stage = args.parse_args().stage.resolve()
    assert not stage.is_relative_to(ROOT.resolve())
    rings, outputs = {}, {}
    for level in EXPECTED:
        path = Path("japan") / f"mast.hd{level}.glb"
        outputs[path] = repair(ROOT / path, level, rings)
    (stage / "japan").mkdir(parents=True, exist_ok=True)
    for path, data in outputs.items():
        (stage / path).write_bytes(data)


if __name__ == "__main__":
    main()
