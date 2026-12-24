"""Opens baked prop shade on island roof floors and the lighthouse.

tools/propao.sh runs this after it bakes the islands map. It expects fresh .ao files.
python3 tools/blender/islandkit/open_shade.py KIT_FOLDER
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trim_colours

STOREY = 3.3
FLOOR = {"cube1p": 215, "cube2c": 215}
FAR_FLOOR = 230
BEACON = 0.55


def roof_vertices(path):
    blob = path.read_bytes()
    size = struct.unpack("<I", blob[12:16])[0]
    doc = json.loads(blob[20 : 20 + size])
    data = blob[28 + size :]
    part = doc["meshes"][0]["primitives"][0]
    node = doc["nodes"][0]
    place = trim_colours.read(doc, data, part["attributes"]["POSITION"]).astype(float)
    place = place * np.array(node.get("scale", [1, 1, 1])) + np.array(node.get("translation", [0, 0, 0]))
    faces = trim_colours.read(doc, data, part["indices"]).ravel().reshape(-1, 3)
    corner = place[faces]
    cross = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    height = corner[:, :, 1].mean(1)
    level = np.abs(height / STOREY - np.round(height / STOREY)) < 0.05
    flat = (cross[:, 1] / np.maximum(area * 2, 1e-9) > 0.9) & (area > 0.8) & level & (height > 1)

    return np.unique(faces[flat])


def main():
    kit = Path(sys.argv[1])
    for path in sorted(kit.glob("*.ao")):
        name, *rest = path.name.split(".")
        far = "lod1" in rest or "lod2" in rest
        shade = bytearray(path.read_bytes())
        if name == "light":
            for i in range(1, len(shade)):
                shade[i] = round(255 - (255 - shade[i]) * BEACON)
        elif name.startswith(("cube", "dome", "cave", "arch")) and (far or name in FLOOR):
            for i in roof_vertices(path.with_suffix(".glb")):
                shade[1 + i] = max(shade[1 + i], FAR_FLOOR if far else FLOOR[name])
        else:
            continue
        path.write_bytes(bytes(shade))


if __name__ == "__main__":
    main()
