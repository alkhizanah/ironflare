import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor

TARGETS = {
    "pilewall": {215: (102, 72, 58)},
    "core": {104: (136, 134, 129)},
    "spoil": {143: (108, 97, 84)},
    "tplate": {215: (114, 117, 118)},
}


def grade(path, groups):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])

    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            rgba = accessor(doc, data, 28 + length, primitive["attributes"]["COLOR_0"])

            for code, target in groups.items():
                mask = rgba[:, 3] == code

                if not mask.any():
                    continue

                color = rgba[mask, :3].astype(float)
                mean = color.mean(0)

                rgba[mask, :3] = np.rint(np.clip(color * (np.array(target) / np.maximum(mean, 1)), 0, 255))

    path.write_bytes(data)


if __name__ == "__main__":
    props = Path(sys.argv[1])

    for name, groups in TARGETS.items():
        for path in sorted(props.glob(name + ".glb")) + sorted(props.glob(name + ".lod*.glb")):
            grade(path, groups)
            print("graded", path.name)
