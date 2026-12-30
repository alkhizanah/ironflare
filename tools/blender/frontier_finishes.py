"""Set HD finish tags for Frontier's yard, mine and water works.

Run python3 tools/blender/frontier_finishes.py BACKUP_FRONTIER OUTPUT_FRONTIER
using the original polish-20261230/frontier-extra directory. Pass --check to
compare existing assets. Each output differs solely in its vertex alpha bytes.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np

from alpine_frontier_relief import decode
from construction_finishes import islands

# Per-prop rectangles on a 256-unit grid. Require a whole connected piece
# to fit within the chart. Uncertain pieces and mixed charts stay matte.
# See src/client/finish.zig for the exact values.
TAG = {"M": 254, "R": 253, "E": 252, "P": 251, "W": 250, "S": 249, "G": 248}
CHARTS = {
    # Hoop strips at the foot of the atlas and dark iron ring end faces.
    "barrel": "W 0 0 256 256; R 0 243 256 256; R 53 98 185 227",
    # The box also contains sacks. Keep their fabric and tied necks matte.
    "box": "W 0 0 254 147; W 76 147 254 194; M 17 149 71 193; M 162 74 178 118",
    "chest": "W 0 0 256 256; P 0 6 124 103; P 7 161 114 239; P 124 75 208 153; P 125 153 222 240; P 179 22 256 87; M 70 102 123 126; R 145 248 236 256",
    "crate": "W 0 0 146 256; W 147 13 177 254; W 178 48 256 116; M 0 81 56 120; M 147 94 160 161; M 168 53 179 80",
    "deadtree": "W 0 0 256 256",
    "drift": "S 0 0 256 256",
    "gravel": "S 0 0 256 256",
    "headframe": "W 0 0 84 81; S 84 0 156 55; W 155 0 231 41; W 84 55 136 82; W 156 41 197 79; M 197 41 237 68; W 0 82 256 150",
    "lantern": "S 0 41 154 76; S 0 78 31 251; R 0 0 122 40; R 32 78 94 127; R 96 87 223 127; R 154 44 224 87; R 154 179 246 255; G 224 11 252 87; G 115 130 155 213; G 156 140 219 179; G 224 124 250 203",
    "orebin": "S 0 0 82 68; S 0 68 65 117; W 82 0 202 126; W 0 126 138 178; W 202 0 231 42; M 231 0 254 42",
    "pole": "W 0 10 203 37; W 0 37 80 256; W 81 44 218 105; W 81 117 176 166; W 81 167 183 256; G 176 124 202 167; S 203 105 241 256; S 184 189 203 256",
    "spoil": "S 0 0 256 22; S 0 43 173 256; W 174 53 242 256; W 156 195 187 256; M 149 204 155 255",
    # Planks repeat across the U seam. Only nails use the small square below.
    "walk": "W 0 0 380 256; R 131 228 157 251",
    # Stave tank, zinc roof, stone footings, pipe and fasteners.
    "watertower": "W 0 0 204 70; E 0 70 82 119; W 82 70 142 101; W 0 119 204 171; S 204 0 253 54; S 204 54 221 110; M 221 54 240 98; R 240 54 251 72",
    # Separate the worn painted blades, enamelled hub and oxidised lattice.
    "windmill": "S 0 0 55 58; E 55 0 92 58; E 92 0 152 39; E 152 0 242 32; M 242 19 256 31; R 0 58 218 87",
}
DIGEST = "738a1c8c5a016f0e30690632d5fcd977a9e0bc7a4f57119ac12a13adcddc3761"


def paint(name, raw):
    doc, data = decode(raw)
    (mesh,) = doc["meshes"]
    (pr,) = mesh["primitives"]
    attr = pr["attributes"]
    assert doc.get("materials", [{}])[pr.get("material", 0)].get("alphaMode", "OPAQUE") == "OPAQUE"
    dst = bytearray(raw)

    def view(idx, width):
        a = doc["accessors"][idx]
        v = doc["bufferViews"][a["bufferView"]]
        offset = len(raw) - len(data) + v.get("byteOffset", 0) + a.get("byteOffset", 0)
        dtype = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]])
        assert v.get("byteStride", width * dtype.itemsize) == width * dtype.itemsize
        return np.ndarray((a["count"], width), dtype=dtype, buffer=dst, offset=offset)

    uv = view(attr["TEXCOORD_0"], 2) * 256
    tri = view(pr["indices"], 1).reshape(-1, 3)
    alpha = view(attr["COLOR_0"], 4)[:, 3]
    assert alpha.dtype == np.uint8 and doc["accessors"][attr["COLOR_0"]]["normalized"]
    ids = islands(tri, len(uv))
    lo = np.full((len(ids), 2), np.inf)
    hi = -lo.copy()
    np.minimum.at(lo, ids, uv)
    np.maximum.at(hi, ids, uv)
    x, y = lo.T
    u, v = hi.T
    labels = np.full(len(ids), 255, np.uint8)
    for rect in CHARTS[name].split(";"):
        tag, *coords = rect.split()
        left, top, right, bottom = map(float, coords)
        use = (x >= left - 0.25) & (y >= top - 0.25) & (u <= right + 0.25) & (v <= bottom + 0.25)
        labels[use] = TAG[tag]
    old = alpha.copy()
    apply = ~np.isin(ids, ids[old != 255])
    alpha[apply] = labels[ids[apply]]
    assert not np.any(np.ptp(alpha[tri], axis=1))
    counts = np.bincount(255 - alpha[tri[:, 0]], minlength=8)
    result = bytes(dst)
    alpha[:] = old
    assert dst == raw
    return result, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Keep the original models in a separate directory")
    files = [f for n in CHARTS for f in sorted(args.source.glob(n + ".hd*.glb"))]
    digest = hashlib.sha256()
    for f in files:
        digest.update(f.read_bytes())
    if digest.hexdigest() != DIGEST:
        raise ValueError("Unexpected Frontier UV layout or LOD set")
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for f in files:
        raw = f.read_bytes()
        result, counts = paint(f.name.split(".")[0], raw)
        out = args.output / f.name
        if args.check:
            assert out.read_bytes() == result, f.name
        elif out.exists() and out.read_bytes() not in (raw, result):
            raise ValueError("Refusing to overwrite edits to " + f.name)
        elif result != raw:
            out.write_bytes(result)
        print(f.name, *counts)


if __name__ == "__main__":
    main()
