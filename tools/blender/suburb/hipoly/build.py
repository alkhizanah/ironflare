import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import lod
import parts
from shape import save, weld
import props
import civic
import heavy
import plant
import refine
import works
import street

STEPS = ((0.010, 0), (0.030, 0), (0.080, 1), (0.200, 2), (0.500, 2))

ALL = {**works.ALL, **plant.ALL, **heavy.ALL, **civic.ALL, **refine.ALL, **street.ALL, **props.ALL}
REFINED = ()
if os.environ.get("KIT") == "construction":
    ALL |= {**works.ALL, **plant.ALL, **heavy.ALL, **refine.ALL}
    REFINED = refine.NAMES

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
total = 0
for name in sys.argv[2:] or [*street.ALL, *props.ALL]:
    full, shift = {}, None
    for level in {0} | {q for _, q in STEPS + refine.STEPS}:
        parts.QUALITY["level"] = level
        mesh, shift = ALL[name]()
        full[level] = weld(*mesh.arrays())
    parts.QUALITY["level"] = 0
    P, N, U, C, F = full[0]
    counts = []
    room = sorted(np.ptp(P, axis=0))[1] * 0.09
    steps = [(e, q) for e, q in (refine.STEPS if name in REFINED else STEPS) if e <= room]
    whole, slack = lod.compact(P, N, U, C, lod.order(F, len(P))), 0.001
    while len(whole[0]) > 65535:
        whole, slack = lod.simplify(full[0], slack), slack * 1.25
    chain = [(f"{name}.pc", whole)]
    chain += [(f"{name}.pc.lod{i + 1}", lod.simplify(full[q], e)) for i, (e, q) in enumerate(steps)]
    for file, arrays in chain:
        tris, verts, size = save(os.path.join(out, file + ".glb"), file, arrays, shift, name in REFINED)
        counts.append(tris)
        total += size
    open(os.path.join(out, name + ".pc.lods"), "w").write(" ".join("%.5f" % (4 * e) for e, _ in steps) + " chain\n")
    print(name, counts, "x %.3f..%.3f y ..%.3f z %.3f..%.3f" % (P[:, 0].min() + shift[0], P[:, 0].max() + shift[0], P[:, 2].max(), -P[:, 1].max() + shift[2], -P[:, 1].min() + shift[2]))
print("kb", total // 1024)
