"""Place the upper shop wall in the unused part of the blind chart after street_finish.py."""

import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "islandkit"))
from harbour import accessor


def bake(path, out):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    part, = doc["meshes"][0]["primitives"]

    def stream(name):
        return accessor(doc, data, 28 + size, part["attributes"][name])

    xyz = stream("POSITION")
    normal = stream("NORMAL")
    color = stream("COLOR_0")
    uv = stream("TEXCOORD_0")
    indices = accessor(doc, data, 28 + size, part["indices"]).reshape(-1, 3)
    scale = np.iinfo(color.dtype).max / 64
    # Only the five front triangles between the second string course and cap.
    # Reject any exporter change that would also pull in return faces or trim.
    face = ((normal[:, 2] > .85) & (abs(xyz[:, 2] - 1.614) < .02)
            & (xyz[:, 1] > 6.075) & (np.rint(color[:, 3] / scale) == 2))
    selected = face[indices].all(axis=1)
    verts = np.unique(indices[selected])
    if selected.sum() != 5 or np.isin(indices[~selected], verts).any():
        raise ValueError(f"Unexpected panel topology in {path}")
    x, y = xyz[verts, :2].T
    uv[verts, 0] = (8 + (x + 2.03) * (240 / 4.01)) / 256
    uv[verts, 1] = (80 + (9.42 - y) * (168 / 3.32)) / 256
    color[verts, 3] = round(18 * scale)
    (out / path.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Use a separate output directory.")
    args.output.mkdir(parents=True, exist_ok=True)
    for suffix in ("", ".lod1", ".lod2"):
        bake(args.source / f"corner{suffix}.glb", args.output)
