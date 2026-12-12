import json
import sys
from pathlib import Path

import numpy as np

work = Path(sys.argv[1])
cell = float(sys.argv[2])
x0, z0, x1, z1 = [float(v) for v in sys.argv[3:7]]
data = np.load(work / "scan.npz")
meta = json.loads((work / "scan.json").read_text())
nx = int(round((x1 - x0) / cell))
nz = int(round((z1 - z0) / cell))
top = np.full(nz * nx, -1e9, np.float32)
patterns = {}


def pattern(k):
    if k not in patterns:
        patterns[k] = np.array([(i / k, j / k) for i in range(k + 1) for j in range(k + 1 - i)], np.float32)

    return patterns[k]


for p in range(meta["parts"]):
    pos = data[f"pos{p}"]
    idx = data[f"idx{p}"]

    tris = pos[idx]
    edge = np.max(np.linalg.norm(tris[:, [1, 2, 0], ::2] - tris[:, :, ::2], axis=2), axis=1)
    ks = np.clip(np.ceil(edge / (cell * 0.6)), 2, 400).astype(np.int64)

    for k in np.unique(ks):
        ab = pattern(int(k))
        group = tris[ks == k]
        step = max(1, 2000000 // len(ab))

        for s in range(0, len(group), step):
            tri = group[s:s + step]
            a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
            pts = a[:, None] + (b - a)[:, None] * ab[None, :, :1] + (c - a)[:, None] * ab[None, :, 1:]
            pts = pts.reshape(-1, 3)
            ix = ((pts[:, 0] - x0) / cell).astype(np.int64)
            iz = ((pts[:, 2] - z0) / cell).astype(np.int64)
            ok = (ix >= 0) & (ix < nx) & (iz >= 0) & (iz < nz)
            np.maximum.at(top, iz[ok] * nx + ix[ok], pts[ok, 1])

top = top.reshape(nz, nx)
top[top < -1e8] = np.nan
np.save(work / "dsm.npy", top)
(work / "dsm.json").write_text(json.dumps({"x0": x0, "z0": z0, "cell": cell, "nx": nx, "nz": nz}))
print("dsm", top.shape, np.nanmin(top), np.nanmax(top), np.isnan(top).mean())
