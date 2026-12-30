import glob
import json
import os
import struct
import sys

sys.dont_write_bytecode = True
import numpy as np

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../src/client/assets/props/neon"))
WANT = {"wall_4x3": (4, 3.2, None), "roof_edge_4": (4, 1.1, 0.3), "corner_post_3": (None, 3.2, None), "quay_4": (4, 2, None), "rail_4": (None, 1.05, None), "stairs_3": (3, None, 6.4), "bridge_deck_4": (4, None, None), "pillar_5": (1.2, 4.8, 1.2), "road_deck_8": (8, None, 7), "container": (6, 2.6, 2.5), "kiosk": (3, None, None), "vending": (1, 1.9, None), "tram": (10, None, 2.54), "tram_rail_8": (8, None, None), "grate_12x5": (12, 5.6, None), "crate_a": (1.2, 1.2, 1.2), "crate_b": (1.6, 1.0, 1.0)}
total = {"hd": 0, "phone": 0, "far": 0}
bad = 0

for f in sorted(glob.glob(f"{OUT}/*.glb")):
    d = open(f, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    j, b = json.loads(d[20 : 20 + n]), d[28 + n :]
    kind = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}
    wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    p, m, uv, c, t = [np.frombuffer(b, kind[a["componentType"]], a["count"] * wide[a["type"]], j["bufferViews"][a["bufferView"]]["byteOffset"]).reshape(-1, wide[a["type"]]) for a in j["accessors"]]
    t = t.reshape(-1, 3)
    name = os.path.basename(f)
    stem = name.split(".")[0]
    total["hd" if ".hd." in name else "far" if ".far." in name else "phone"] += len(d)
    notes = []
    fn = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    area = np.linalg.norm(fn, axis=1)
    facing = np.einsum("ij,ij->i", fn / np.maximum(area, 1e-12)[:, None], m[t].mean(1))
    leaves = c[t[:, 0], 3] == 17

    if not all(np.isfinite(a).all() for a in (p, m, uv)):
        notes.append("not finite")

    if (np.abs(np.linalg.norm(m, axis=1) - 1) > 0.01).any():
        notes.append("normals")

    if c[:, 3].max() > 28 or (c[t, 3].min(1) != c[t, 3].max(1)).any():
        notes.append("layers")

    if (area < 1e-8).any():
        notes.append(f"{(area < 1e-8).sum()} thin triangles")

    if ((facing < 0) & ~leaves).any():
        notes.append(f"{((facing < 0) & ~leaves).sum()} flipped")

    if j["accessors"][4]["componentType"] == 5125:
        notes.append("32 bit indices")

    size = np.ptp(p, 0)

    for want, got in zip(WANT.get(stem, (None,) * 3), size):
        if want is not None and abs(want - got) > 0.02 and stem in WANT:
            notes.append(f"size {got:.2f} not {want}")

    if notes:
        bad += 1
        print(name, "; ".join(notes))

print(bad, "files with notes;", {k: f"{v / 1e6:.2f} MB" for k, v in total.items()})
