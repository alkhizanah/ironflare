"""Shrink and dry the generated sage in place.

    python3 dry_sage.py <source directory> <output directory>

build.py makes these plants. Only positions and vertex colours change.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from terrace import TOP, view

PLANTS = {"sage_b": 0.70, "sage_far": 0.72, "straw": 0.86}
DRY = np.array([1.06, 0.88, 0.60])


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])

    for name, size in PLANTS.items():
        raw = bytearray((source / f"{name}.glb").read_bytes())
        length = struct.unpack("<I", raw[12:16])[0]
        doc = json.loads(raw[20:20 + length])
        data = memoryview(raw)[28 + length:]

        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                place, _ = view(doc, data, prim["attributes"]["POSITION"])
                tint, shade = view(doc, data, prim["attributes"]["COLOR_0"])
                place[:] = place * size
                top = TOP[shade["componentType"]]
                tint[:, :3] = np.clip(tint[:, :3].astype(float) / top * DRY, 0, 1) * top
                print(name, len(place), place.min(0), place.max(0))

        (target / f"{name}.glb").write_bytes(raw)


if __name__ == "__main__":
    main()
