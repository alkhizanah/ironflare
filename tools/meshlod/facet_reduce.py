import os
import sys

sys.argv = sys.argv[:1] + []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import meshlod as m

src, dst, target, error = os.environ["SRC"], os.environ["DST"], int(os.environ.get("TRIS", "12000")), float(os.environ.get("ERR", "0.06"))
doc, blob = m.read_glb(src)
pos, nrm, col, idx = m.gather(doc, blob)
welded, src_of = m.weld(pos, col, idx)
wpos = np.ascontiguousarray(pos[src_of], np.float32)
wcol = np.ascontiguousarray(col[src_of], np.float32)
lock = m.protect_flags(wpos, wcol) if os.environ.get("LOCK", "1") == "1" else None
out, err = m.simplify(wpos, wcol, welded, target * 3, error, lock)
rp, rn, rc, ri = m.build_render(wpos, nrm, wcol, out, True, src_of)
mat = {"name": "kit", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 1}}
m.write_glb(dst, rp, rn, rc, ri, mat)
print("REDUCED", len(idx) // 3, "->", len(out) // 3, "err", round(err, 4))
