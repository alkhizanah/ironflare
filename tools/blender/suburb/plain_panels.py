"""Remove raised lettering from existing Suburb exports and their LODs.

The shop hardware, frames, curtain panels, bottles and mechanical controls are
separate surfaces. Keep these and remove the small appliqués from their faces.
Preserve the original vertex and AO order when shortening the index stream.
"""

import argparse
from pathlib import Path
import json
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components

HORIZONTAL = {
    "shop2": (2.52, 0.42),
    "shop3": (2.62, 0.42),
    "corner": (2.65, 0.45),
    "wide": (2.5, 0.45),
    "konbini": (2.73, 0.5),
}
PROPS = {
    "lantern",
    "lamp",
    "noren",
    "ramen",
    "vending",
    "board",
    "kanji",
    "signal",
    "pole",
    "postbox",
}


def marks(name, pts, origin):
    x, h, z = pts.mean(0)
    w, tall, d = np.ptp(pts, axis=0)
    if name in HORIZONTAL:
        front = origin[2] + 1.7
        y, high = HORIZONTAL[name]
        fascia = (
            y - 0.07 < h < y + high + 0.09
            and z > front + 0.055
            and w < 3.05
            and tall < high * 0.91
        )
        if name == "corner":
            fascia |= (
                2.60 < h < 3.2 and x > origin[0] + 2.055 and d < 2.5 and tall < 0.39
            )
        if name == "shop3":
            fascia |= (
                3.45 < h < 7.13
                and x > 1.50
                and z > front + 0.05
                and w < 0.18
                and d < 0.49
                and tall < 0.45
            )
        return fascia
    if name == "parlour":
        return z > origin[2] + 1.83 and 3.59 < h < 8.49 and tall < 3.6
    if name == "kanji":
        return (
            -0.31 < x < 0.16
            and 0.16 < h < 2.17
            and w < 0.38
            and tall < 0.40
            and abs(z) > 0.035
        )
    if name == "board":
        return abs(x) < 0.27 and 0.14 < h < 0.89 and w < 0.49 and tall < 0.11
    if name == "noren":
        return 0.17 < h < 0.54 and w < 0.22 and tall < 0.24
    if name == "lantern":
        return (
            abs(x) < 0.11 and 0.08 < h < 0.37 and z > 0.12 and w < 0.17 and tall < 0.12
        )
    if name == "ramen":
        return (1.47 < h < 1.71 and z > 0.47 and w < 0.18 and tall < 0.18) or (
            0.57 < h < 0.76 and 0.01 < x < 0.60 and z > 0.1 and w < 0.16 and tall < 0.15
        )
    if name == "lamp":
        return (2.96 < h < 3.51 and w < 0.19 and tall < 0.18) or (
            1.69 < h < 1.94 and w < 0.12 and tall < 0.07
        )
    if name == "signal":
        return 4.27 < h < 4.44 and x < -0.40 and w < 0.12 and tall < 0.107
    if name == "pole":
        return 1.96 < h < 2.39 and z > 0.17 and w < 0.19 and tall < 0.09
    if name == "vending":
        return (1.59 < h < 1.77 and z > 0.29 and w < 0.18 and tall < 0.14) or (
            0.43 < h < 0.70 and x < 0.15 and z > 0.29 and w < 0.52 and tall < 0.08
        )
    if name == "postbox":
        return (
            (0.72 < h < 0.87 and w < 0.15 and tall < 0.05)
            or (1.15 < h < 1.26 and w < 0.13 and tall < 0.09)
        ) and z > 0.185
    return False


def strip(source, target, origin):
    blob = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", blob, 12)[0]
    doc = json.loads(blob[20 : 20 + length])
    payload = 28 + length
    prim = doc["meshes"][0]["primitives"][0]
    pos = accessor(doc, blob, payload, prim["attributes"]["POSITION"])
    index = accessor(doc, blob, payload, prim["indices"]).reshape(-1, 3)
    keep = np.ones(len(pos), bool)
    for group in components(index, len(pos)):
        if len(group) > 1 and marks(source.name.split(".")[0], pos[group], origin):
            keep[group] = False
    selected = index[keep[index[:, 0]]]
    if len(selected) == len(index):
        target.write_bytes(blob)
        return 0
    index[: len(selected)] = selected
    acc = doc["accessors"][prim["indices"]]
    acc["count"] = selected.size
    if "min" in acc:
        acc["min"] = [int(selected.min())]
    if "max" in acc:
        acc["max"] = [int(selected.max())]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    binary = blob[20 + length :]
    target.write_bytes(
        struct.pack(
            "<5I", 0x46546C67, 2, 20 + len(text) + len(binary), len(text), 0x4E4F534A
        )
        + text
        + binary
    )
    return len(index) - len(selected)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("originals", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    for name in sorted(set(HORIZONTAL) | PROPS | {"parlour"}):
        b = (args.originals / (name + ".glb")).read_bytes()
        l = struct.unpack_from("<I", b, 12)[0]
        doc = json.loads(b[20 : 20 + l])
        prim = doc["meshes"][0]["primitives"][0]
        pos = accessor(doc, b, l + 28, prim["attributes"]["POSITION"])
        footing = pos[pos[:, 1] < pos[:, 1].min() + 0.13]
        origin = (footing.min(0) + footing.max(0)) * 0.5
        removed = sum(
            strip(f, args.output / f.name, origin)
            for f in args.originals.glob(name + ".*glb")
        )
        print(name, removed, "triangles removed")


if __name__ == "__main__":
    main()
