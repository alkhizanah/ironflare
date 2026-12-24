import csv, struct, sys

import numpy as np

source, target, share, local = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
rows = [r for r in csv.reader(open(source)) if r[1].split("/")[1] in ("fir.glb", "scotch.glb", "stand.glb")]
x, z, most, seen, cost = (np.array([float(r[i]) for r in rows]) for i in (2, 3, 6, 7, 8))
near = np.hypot(x[:, None] - x[None], z[:, None] - z[None]) < 35
held = near @ seen
lost = np.zeros(len(rows))
drop, total = [], 0.0

for i in np.argsort(seen / np.maximum(cost, 1e-9)):
    if total + seen[i] > share * seen.sum():
        break

    if most[i] >= 0.07 or (lost[near[i]] + seen[i] > local * held[near[i]]).any():
        continue

    lost[near[i]] += seen[i]
    total += seen[i]
    drop.append(i)

keys = sorted({(int(np.floor(x[i] * 4)) & 0xFFFF) << 16 | (int(np.floor(z[i] * 4)) & 0xFFFF) for i in drop})
open(target, "wb").write(struct.pack(f"<{len(keys)}I", *keys))
print(len(rows), "trees", len(drop), "dropped, cost saved", round(cost[drop].sum() / cost.sum(), 3), "visible lost", round(total / seen.sum(), 3), "worst spot", round((lost / held).max(), 3))
