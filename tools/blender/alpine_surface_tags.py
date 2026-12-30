"""Author finish.zig tags in the Alpine HD vertex colour stream.

python tools/blender/alpine_surface_tags.py BACKUP_ALPINE OUTPUT_ALPINE [--check]
Use the original polish-20261230/alpine directory as input. The script
changes only COLOR_0 alpha bytes on the body primitive, preserving the GLB
layout, vertex order, textures, snow primitives, RGB and external AO.
"""

import argparse
import hashlib
from pathlib import Path
import numpy as np
from alpine_frontier_relief import decode, get, texture

# Regions from each individual painted atlas in 256-unit image coordinates.
# S stone, W timber, P painted timber, E enamelled metal, M exposed metal.
TAGS = {"M": 254, "E": 252, "P": 251, "W": 250, "S": 249}
REGIONS = {
    "aframe": "W 140 109 226 173; W 0 47 187 62; W 115 73 215 87; W 44 102 142 173",
    "barn": "W 0 0 256 97; S 0 97 256 121; W 0 121 256 163; W 113 163 173 193; S 113 193 173 243; W 173 163 209 223",
    "base": "W 93 0 239 64; W 0 93 212 152; S 0 152 91 176; W 91 152 142 169; S 142 169 205 191; W 0 175 77 192; W 77 183 155 199; M 239 0 256 33; M 212 93 256 152",
    "cabin": "W 0 0 256 77; S 0 77 256 95; S 0 95 138 137; W 138 95 256 162; W 0 137 156 164; W 0 164 101 186; W 101 163 127 220; P 127 164 157 193; W 157 202 256 220",
    "chalet": "S 0 0 256 101; W 0 101 128 256; W 192 101 229 165; P 128 165 188 211; W 188 165 256 211; W 215 211 256 256",
    "logcabin": "W 0 0 256 96; S 0 96 256 104; W 0 104 256 132; W 0 132 112 187; W 112 132 177 164; W 177 132 213 200",
    "refuge": "S 0 0 256 29; W 0 29 256 102; W 0 102 199 145; W 173 145 199 174; S 112 145 172 159",
    "lookout": "W 0 0 176 137; W 176 0 256 51; S 176 51 228 75; M 176 75 226 96; W 135 137 168 211; W 198 185 256 211; W 0 211 256 235",
    "washhouse": "W 0 0 244 88; W 0 88 125 147; W 125 89 170 116; M 0 163 128 233",
    "patrol": "P 0 35 140 63; P 92 135 148 256; P 15 115 72 164; P 160 114 187 256; P 187 169 239 201; P 187 230 238 254; M 0 81 24 113",
    "ranger": "P 0 160 57 198; P 93 142 157 179; P 154 180 220 217; P 154 218 220 256; W 58 158 93 198; W 154 126 216 142; W 216 142 256 176",
    "starthut": "P 0 87 132 120; P 65 120 132 152; W 0 150 58 183; W 134 120 188 152; P 188 177 255 256; E 78 156 133 199; E 78 204 188 256",
    "top": "E 0 53 248 80; M 0 121 90 146; E 73 204 140 225; E 73 225 100 256; E 115 225 164 256; W 72 166 148 203; M 184 167 228 206",
    "akja": "E 0 77 256 162; E 0 25 36 47; E 92 31 167 47; M 232 45 249 77",
    "bench": "M 0 0 121 51; M 0 62 121 102; M 121 51 194 87; W 0 102 198 188; W 193 52 238 187; W 0 51 120 62",
    "boards": "E 0 80 152 113; E 105 33 176 56; E 0 217 69 256; E 167 145 231 182; E 152 15 250 29",
    "chair": "E 0 0 128 36; M 128 0 177 33; E 0 36 256 87; E 187 87 225 109; M 187 109 254 131; W 0 124 135 157; E 0 157 135 168; M 135 131 255 151",
    "drum": "E 0 0 194 91; W 194 0 256 91; M 0 91 124 153; W 124 91 201 128; W 43 154 129 173; M 0 194 256 256",
    "fence": "W 0 9 149 119; W 150 5 256 118; W 0 132 123 174; W 169 153 214 256; W 0 231 139 256",
    "finger": "W 0 64 217 118; P 0 118 246 161; P 0 161 183 205; M 0 205 170 217; W 0 232 198 256",
    "flood": "S 0 0 72 64; E 0 64 249 119; M 0 119 81 158; M 117 119 229 149; E 42 160 114 200; M 0 204 256 256",
    "mast": "E 83 0 159 56; M 159 0 211 36; E 235 0 256 20; M 0 86 225 114; M 0 114 98 135; M 0 135 139 147; S 159 36 243 69",
    "picnic": "W 100 0 224 24; W 101 24 167 84; W 100 94 122 147; W 122 86 151 142; W 181 157 250 256; W 224 56 256 146",
    "pylon": "S 58 0 117 53; E 0 58 255 109; M 45 109 123 150; S 123 109 244 135; E 123 136 174 155; E 0 155 229 175; M 29 187 211 194",
    "skirack": "W 0 101 135 161; W 0 161 256 199; W 0 199 160 256; W 0 28 54 39; M 195 53 232 66",
    "skis": "W 23 86 231 126; W 0 127 227 201; M 46 65 160 85",
    "toboggan": "W 0 4 148 108; W 0 108 154 193; W 154 81 245 178; M 0 196 151 209; M 0 237 151 249; W 153 178 219 256",
    "trough": "W 0 0 192 125; W 192 0 256 55; W 0 125 100 191; W 100 125 180 232; M 0 191 99 224; M 182 170 239 201",
    "wayfinder": "W 0 0 240 72; M 112 72 201 103; W 112 103 255 129; W 71 129 187 156; W 0 156 188 177; M 188 129 230 152; W 0 226 141 256",
}
# Preserve markAlpineWindows' regions, including whole adjoining components.
WINDOWS = {
    "barn": (1684, 1304, 2044, 1504),
    "cabin": (1260, 1300, 1800, 1500),
    "chalet": (1024, 1694, 1718, 2046),
    "logcabin": (1708, 1056, 1948, 1536),
    "refuge": (1600, 915, 2000, 1135),
}

SOURCES = {
    "aframe": "3649b322a2a23521cb48",
    "barn": "2a0bd4968a8cd8e70b6b",
    "base": "1cc03328e9646c2afa63",
    "cabin": "269d57866cac6155309e",
    "chalet": "fd046a797d41df044ca6",
    "logcabin": "3484c0cc4c45e759ebc7",
    "refuge": "0c9724d703f36ad34ff7",
    "lookout": "a87ffea188362d8d2677",
    "washhouse": "c73d3c23510f092238b8",
    "patrol": "a8c27f08e8b3de69b7f5",
    "ranger": "f164c8f46d0a149a3b01",
    "starthut": "7f54c7c6312e315af7bb",
    "top": "da14959dc03fd45e1186",
    "akja": "72be238e8c0249602fdb",
    "bench": "36b8d31b5166bfbad9af",
    "boards": "d076cd0c2802ccb5298a",
    "chair": "499bf85869aa7c9e33b1",
    "drum": "d2bb47c15daad69357db",
    "fence": "f6df2a1153590538a23a",
    "finger": "2842f8f0e20c0a3910fd",
    "flood": "f54b6d68e3bce965ef5f",
    "mast": "ac70fb80c51dc05b4117",
    "picnic": "5c08a5cf1cc4c0eecbba",
    "pylon": "bb77693328844412eb54",
    "skirack": "10b26c977b3303e2da0a",
    "skis": "364e6d5f3f306bac0fa6",
    "toboggan": "0cfbec866be380ba8772",
    "trough": "01cb88e64c5dc26d2958",
    "wayfinder": "50fbc52fa42a261e03cb",
}


def connected(count, tri):
    group = np.arange(count)
    while True:
        before = group.copy()
        low = group[tri].min(1)
        for i in range(3):
            np.minimum.at(group, tri[:, i], low)
        group = group[group]
        if np.array_equal(before, group):
            return np.unique(group, return_inverse=True)[1]


def bake(name, src):
    j, b = decode(src)
    m = j["meshes"][0]["primitives"][0]
    assert m["material"] == 0
    a = m["attributes"]
    uv = get(a["TEXCOORD_0"], j, b) * 256
    tri = get(m["indices"], j, b).reshape(-1, 3)
    col = get(a["COLOR_0"], j, b)
    assert col.dtype == np.uint8 and np.all(col[:, 3] == 255)
    ids = connected(len(uv), tri)
    size = ids.max() + 1
    lo = np.full((size, 2), np.inf)
    hi = -lo.copy()
    np.minimum.at(lo, ids, uv)
    np.maximum.at(hi, ids, uv)
    x, y = lo.T
    u, v = hi.T
    chosen = np.full(size, 255, dtype="u1")
    for region in REGIONS[name].split(";"):
        tag, *coords = region.split()
        lft, top, right, bottom = map(float, coords)
        mask = (x >= lft - 0.22) & (y >= top - 0.22) & (u <= right + 0.22) & (v <= bottom + 0.22)
        chosen[mask] = TAGS[tag]
    if name in WINDOWS:
        lft, top, right, bottom = np.array(WINDOWS[name]) / 8
        chosen[(x <= right) & (u >= lft) & (y <= bottom) & (v >= top)] = 255
    # A few trims have snow painted across one end. Exclude the entire
    # connected island if its bounding rectangle includes snow texels.
    image = np.asarray(texture(j, b, 0).convert("RGB").resize((512, 512)))
    snow = (image.min(2) > 184) & (image[:, :, 2] >= image[:, :, 0])
    total = np.pad(snow.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    x, y = np.floor(2 * lo).astype(int).clip(0, 511).T
    u, v = np.ceil(2 * hi).astype(int).clip(1, 512).T
    u = np.maximum(x + 1, u)
    v = np.maximum(y + 1, v)
    chosen[(total[v, u] - total[y, u] - total[v, x] + total[y, x]) > 0] = 255
    tags = chosen[ids]
    assert not np.any(np.ptp(tags[tri], axis=1))
    ac = j["accessors"][a["COLOR_0"]]
    view = j["bufferViews"][ac["bufferView"]]
    assert view["byteLength"] == 4 * len(tags) and not ac.get("byteOffset", 0)
    offset = len(src) - len(b) + view["byteOffset"] + 3
    data = bytearray(src)
    data[offset : offset + len(tags) * 4 : 4] = tags.tobytes()
    assert len(data) == len(src)
    # Detect a changed/interleaved layout before any output is installed.
    assert np.array_equal(get(a["COLOR_0"], j, decode(data)[1])[:, 3], tags)
    checked = bytearray(data)
    checked[offset : offset + len(tags) * 4 : 4] = col[:, 3].tobytes()
    assert bytes(checked) == src
    stats = {name: int(np.sum(tags[tri[:, 0]] == code)) for name, code in TAGS.items()}
    return bytes(data), stats, len(tri)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    for n in REGIONS:
        fname = n + ".hd.glb"
        src = (opts.source / fname).read_bytes()
        if not hashlib.sha256(src).hexdigest().startswith(SOURCES[n]):
            raise ValueError("Input layout changed: " + fname)
        data, stats, count = bake(n, src)
        print(n, count, sum(stats.values()), {k: v for k, v in stats.items() if v})
        if data == src:
            continue
        dest = opts.dest / fname
        if opts.check:
            assert data == dest.read_bytes(), n
        elif not dest.exists() or dest.read_bytes() == src:
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(data)
        elif dest.read_bytes() != data:
            raise ValueError("Edited output: " + fname)


if __name__ == "__main__":
    main()
