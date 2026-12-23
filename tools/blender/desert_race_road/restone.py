"""Fit the circuit rocks to the ledge sheet.

    python3 restone.py <props directory> <output directory>

Triangles, positions and normals stay. The sheet is darker than the one before
it, so the vertex colours rise by LIFT. Ledge tops catch light, undersides lose
it, and wide scans repeat the sheet more often through their coordinates.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terrace import TOP, smooth, view

LIFT = 1.43
DENSITY = {"escarpment": 1.6, "mesa": 2.0, "broken_cliff": 1.25, "spire": 1.2}
ROCKS = {
    "frontier_ph": ("escarpment", "broken_cliff", "shelf", "fracture", "slab", "blocks", "shard", "talus", "mesa", "spire"),
    "frontier_bend": ("bend_cliff", "bend_shelf", "bend_block"),
    "frontier_sections": ("cut", "buttress"),
}


def fit(source, target, density):
    raw = bytearray(source.read_bytes())
    size = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + size])
    data = memoryview(raw)[28 + size:]

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            normal, face = view(doc, data, prim["attributes"]["NORMAL"])
            tint, shade = view(doc, data, prim["attributes"]["COLOR_0"])
            grid, entry = view(doc, data, prim["attributes"]["TEXCOORD_0"])
            up = normal[:, 1].astype(float) / TOP[face["componentType"]]
            tone = LIFT * (1 + 0.16 * smooth(0.35, 0.85, up)) * (1 - 0.42 * smooth(0.05, 0.55, -up))
            top = TOP[shade["componentType"]]
            colour = tint[:, :3].astype(float) / top * tone[:, None]
            colour = np.where(colour > 0.8, 0.8 + 0.2 * (1 - np.exp(-(colour - 0.8) / 0.2)), colour)
            tint[:, :3] = np.round(colour * top)

            if density != 1:
                if entry["componentType"] != 5126:
                    raise SystemExit(f"{source.name}: packed coordinates")

                grid[:] = grid * density

    target.write_bytes(raw)


if __name__ == "__main__":
    source, target = Path(sys.argv[1]), Path(sys.argv[2])

    for kit, names in ROCKS.items():
        (target / kit).mkdir(parents=True, exist_ok=True)

        for name in names:
            for path in sorted((source / kit).glob(f"{name}*.glb")):
                if path.name.split(".")[0] == name:
                    fit(path, target / kit / path.name, DENSITY.get(name, 1))
