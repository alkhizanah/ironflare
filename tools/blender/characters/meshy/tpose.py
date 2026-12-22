import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from huemask import raw, read

src, fit, out = sys.argv[1:4]
d, b = read(src)
b = bytearray(b)
p = d["meshes"][0]["primitives"][0]["attributes"]
P, N, J, W = (raw(d, bytes(b), p[k]).astype(np.float64) for k in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"))
J = J.astype(int)
W /= W.sum(1, keepdims=True)
F = np.fromfile(fit, "<f4").reshape(-1, 3, 4)
M = np.einsum("vk,vkij->vij", W, F[J])
Q = np.einsum("vij,vj->vi", M, np.c_[P, np.ones(len(P))])
N = np.einsum("vij,vj->vi", M[:, :, :3], N)
N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)

for key, v in (("POSITION", Q), ("NORMAL", N)):
    a = d["accessors"][p[key]]
    view = d["bufferViews"][a["bufferView"]]
    at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    step = view.get("byteStride", 12)
    data = v.astype("<f4")

    for i in range(len(v)):
        b[at + i * step : at + i * step + 12] = data[i].tobytes()

a = d["accessors"][p["POSITION"]]
a["min"], a["max"] = Q.min(0).tolist(), Q.max(0).tolist()
text = json.dumps(d, separators=(",", ":")).encode()
text += b" " * (-len(text) % 4)
open(out, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(b)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(b), 0x004E4942) + b)
