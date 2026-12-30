"""Apply timber response and restore the top bevel UV width on the Islands quay.

Supply the original Islands props directory and a separate output directory.
"""

import sys
from pathlib import Path

import numpy as np

from islands_finish import TIMBER, get, read, split


def collapsed(uv, tri):
    a, b, c = uv[tri].transpose(1, 0, 2)
    x, y = (b - a).T
    u, v = (c - a).T
    return abs(x * v - y * u) < 1e-10


def finish(src, dst):
    doc, data, raw = read(src)
    part = doc["meshes"][0]["primitives"][0]
    pos, uv, color = (get(doc, data, part["attributes"][k]) for k in ("POSITION", "TEXCOORD_0", "COLOR_0"))
    tri = get(doc, data, part["indices"]).reshape(-1, 3)
    _, inverse = np.unique(pos.round(5), axis=0, return_inverse=True)
    groups = split(inverse.ravel()[tri])
    # Two timber fenders on each side descend from the coping to the water.
    count = 0
    for group in np.unique(groups):
        idx = np.unique(tri[groups == group])
        low, high = pos[idx, 1].min(), pos[idx, 1].max()
        if abs(low + 1.555) > 0.01 or abs(high + 0.27) > 0.01:
            continue
        assert uv[idx, 0].min() > 0.87 and uv[idx, 0].max() < 0.92
        assert (color[idx, 3] == 255).all()
        color[idx, 3] = TIMBER
        count += 1
    assert count == 8 and not np.ptp(color[tri, 3], axis=1).any()
    # The bevel's outer edge was clamped to the same V as its inner edge.
    # Restore the adjacent chart's vertical texel density, about 200 px/m.
    flat = tri[collapsed(uv, tri)]
    k = np.unique(flat)
    assert np.all(color[k, 3] == TIMBER) and np.all(abs(pos[k, 1] + 0.27) < 0.01)
    uv[k, 1] += np.maximum(0, -0.27 - pos[k, 1]) * (200 / 2048)
    assert not collapsed(uv, tri).any()
    dst.write_bytes(raw)
    print(src.name, len(tri), len(flat), (color[:, 3] == TIMBER).sum())


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Keep original assets as inputs")
    output.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.glob("quay.hd*.glb")):
        finish(path, output / path.name)
