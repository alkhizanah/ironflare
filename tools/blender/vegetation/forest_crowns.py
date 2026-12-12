"""Paint the Forest Camp kit's existing vertex colours at each LOD and rebake its cards."""
from pathlib import Path
import argparse
import json
import struct
import subprocess
import sys

import numpy as np

from impostors import accessor, bake, TOOLS

# Needle undersides, outer fans in skylight, and the newest growth on the tips.
TONES = {
    "pine": ((38, 59, 49), (92, 125, 98), (151, 167, 111)),
    "pines": ((36, 59, 51), (90, 124, 100), (150, 167, 118)),
    "young": ((48, 65, 45), (110, 136, 78), (175, 176, 104)),
    "oak": ((42, 57, 38), (101, 122, 69), (166, 161, 94)),
    "birch": ((56, 69, 43), (136, 151, 82), (197, 187, 108)),
    "maple": ((63, 60, 37), (144, 132, 71), (192, 157, 80)),
}


def paint(source, path, species):
    data = bytearray(source.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    blob = memoryview(data)[28 + size :]
    attr = doc["meshes"][0]["primitives"][0]["attributes"]
    x, y, z = accessor(doc, blob, attr["POSITION"]).T
    nx, ny, nz = accessor(doc, blob, attr["NORMAL"]).T
    acc = doc["accessors"][attr["COLOR_0"]]
    view = doc["bufferViews"][acc["bufferView"]]
    assert acc["type"] == "VEC4" and acc["componentType"] == 5121
    raw = np.ndarray((acc["count"], 4), dtype=np.uint8, buffer=blob,
                     offset=view.get("byteOffset", 0) + acc.get("byteOffset", 0),
                     strides=(view.get("byteStride", 4), 1))
    # Alpha identifies the material-library slice. Bark remains the kit's source colour.
    leaves = raw[:, 3] < 64
    h = y / y.max()
    r = np.hypot(x, z)
    envelope = np.maximum(.44, 1.8 * (1 - .69 * h))
    if species == "pines":
        # The three-tree asset has independent, overlapping crowns.
        r = np.minimum(r, np.minimum(np.hypot(x + 1.40, z + .73),
                                     np.hypot(x - 1.30, z - 1.07)))
    if species == "young":
        envelope *= .51
    ends = np.clip(r / envelope, 0, 1)
    mottling = np.sin(3.8 * x + 2.2 * y - 2.9 * z) * np.sin(1.8 * y + 3.1 * z)
    pigment = (raw[:, :3] @ [0.25, 0.63, 0.12] - 38) / 115
    if species in ("pine", "pines", "young"):
        # Retain the occlusion painted underneath every overlapping whorl in
        # the kit. The grey-green sunlit tips separate from blue shaded needles.
        light = .69 * pigment + .18 * ends + .12 * h + .10 * ny + .09 * mottling
        light += .05 * (nx * np.cos(2.4 * y) + nz * np.sin(2.4 * y))
    else:
        light = .53 * pigment + .19 * h + .19 * ny + .10 * np.clip(r / 2, 0, 1) + .08 * mottling
    low, mid, high = np.asarray(TONES[species])
    shade = np.clip(light * 1.72, 0, 1)[:, None]
    tips = np.clip((light - .56) / .44, 0, 1)[:, None]
    rgb = low + (mid - low) * shade + (high - mid) * tips
    raw[leaves, :3] = np.rint(rgb[leaves]).astype(np.uint8)
    path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="freshly exported forest prop kit and its LODs")
    parser.add_argument("output", type=Path, help="destination of the finished forest kit")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cards = []
    for species in TONES:
        base = args.source / (species + ".glb")
        for model in (base, *sorted(args.source.glob(species + ".lod*.glb"))):
            paint(model, args.output / model.name, species)
        cards.append(bake(args.output / base.name))
    subprocess.run([sys.executable, str(TOOLS / "etcpack.py"), *cards], check=True)
