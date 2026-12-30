"""Match distant leaf colours to the sky shading baked by japan_canopy.py.

Run on the finished Japan props directory, writing to an empty staging folder.
Use the same leaf charts, preserving branch RGB, normal, alpha and AO data.
"""

import sys
from pathlib import Path

import numpy as np

from islands_finish import get, read


def crown(file):
    doc, data, raw = read(file)
    part = doc["meshes"][0]["primitives"][-1]
    a = part["attributes"]
    v, uv, color = (get(doc, data, a[key]) for key in ("POSITION", "TEXCOORD_0", "COLOR_0"))
    faces = get(doc, data, part["indices"]).reshape(-1, 3)
    # These are the two chart layouts in vegetation/japan_canopy.py.
    leaf = uv[:, 0] > 0.225 if uv.dtype.kind == "f" else uv[:, 1] < 0.3 * 65535
    assert np.all(leaf[faces].all(1) == leaf[faces].any(1))
    tri = faces[leaf[faces].all(1)]
    a, b, c = v[tri].astype(float).transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    weights = np.bincount(tri.ravel(), weights=areas.repeat(3), minlength=len(v))
    return raw, color[:, :3], leaf, weights


def shade(source, output):
    for name in ("tree", "cherry", "maple", "olive", "potted"):
        _, near, _, area = crown(source / (name + ".glb"))
        target = np.average(near, weights=area, axis=0)
        for level in (1, 2):
            file = source / f"{name}.lod{level}.glb"
            raw, rgb, leaf, weight = crown(file)
            old = np.average(rgb, weights=weight, axis=0)
            gain = target / old
            # The tiny potted sprays have hundreds of almost-identical RGB
            # values. Rounding to multiples of four keeps those palettes compact.
            step = 4 if name in ("olive", "potted") else 1
            rgb[leaf] = (step * np.rint(rgb[leaf] * gain / step)).clip(0, 255)

            new = np.average(rgb, weights=weight, axis=0)
            assert np.max(abs(new - target)) < 1
            print(file.name, old.round(1), new.round(1), target.round(1))
            (output / file.name).write_bytes(raw)


if __name__ == "__main__":
    src, dst = map(Path, sys.argv[1:])
    if src.resolve() == dst.resolve():
        raise ValueError("Use a separate output directory")
    dst.mkdir(parents=True, exist_ok=True)
    shade(src, dst)
