"""Shade the fitted boardwalks and millwork on the finished Frontier kit."""

import argparse
from pathlib import Path
import struct
import json

import numpy as np

from finish import accessor, atlas, RECT


def finish_house(source, out):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    primitive, = doc["meshes"][0]["primitives"]

    def field(key):
        return accessor(doc, data, length + 28, primitive["attributes"][key])

    x, y, z = field("POSITION").T
    normal = field("NORMAL")
    color = field("COLOR_0")
    u, v = field("TEXCOORD_0").astype(float).T * (1024 / 65535)

    def chart(name):
        left, top, width, height = RECT[name]
        return (u > left) & (u < left+width) & (v > top) & (v < top+height)

    # Apply local occlusion on the lower parts of uprights, the backs of
    # shallow trims and the undersides of the canopy. Keep the sun dynamic.
    boards = chart("wood") | chart("pigmented_wood") | chart("shutter")
    masonry = chart("adobe") | chart("masonry") | chart("ashlar")
    pane = chart("pane")
    up = np.maximum(normal[:, 1], 0)
    under = np.maximum(-normal[:, 1], 0)
    toe = np.clip((.46-y)/.61, 0, 1)
    rgb = color[:, :3].astype(float)
    rgb[boards] *= (1.02 + .047*up - .24*under - .25*toe)[boards, None]
    rgb[boards] *= 1 - under[boards, None] * [.09, .036, .0]
    rgb[masonry] *= (.98 + .035*up - .16*under - .24*toe)[masonry, None]
    # The glass is opaque. Give adjacent bays a restrained difference
    # without changing the colour of their modelled muntins.
    bay = np.cos(1.42*x + 1.2*z + np.floor(y/3.3))
    rgb[pane] = [196, 215, 228] + bay[pane, None] * [14, 9, 4]
    changed = boards | masonry | pane
    color[changed, :3] = np.rint(np.clip(rgb[changed], 0, 255))
    (out / source.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("textures", type=Path)
    args = parser.parse_args()
    if args.originals.resolve() == args.output.resolve():
        parser.error("Keep a separate copy of the untreated kit.")
    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    atlas(args.textures)
    for path in sorted(args.originals.glob("house_*.glb")):
        finish_house(path, args.output)
