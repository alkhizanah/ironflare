"""Finish the existing Forest Camp plank walls after the forest_roles bake."""
import json
from pathlib import Path
import struct
import sys

import numpy as np


def finish(path):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+size])
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]

    def attribute(index, dtype, width):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        offset = 28 + size + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(data, dtype, a["count"]*width, offset).reshape(-1, width)

    pos = attribute(attrs["POSITION"], np.float32, 3)
    colors = attribute(attrs["COLOR_0"], np.uint8, 4)
    tri = attribute(prim["indices"], np.uint16, 1).reshape(-1, 3)
    points = pos[tri]
    faces = np.cross(points[:,1]-points[:,0], points[:,2]-points[:,0])
    lengths = np.linalg.norm(faces, axis=1)
    normals = faces / np.maximum(lengths[:,None], 1e-8)
    centers = points.mean(axis=1)
    # Long wall boards and the door leaf get the vertical plank atlas layer.
    # Corner posts, door braces and sill ends retain their existing woodgrain.
    wall = ((colors[tri[:,0],3] == 88) & (np.abs(normals[:,1]) < .22) &
            (np.ptp(points[:,:,1], axis=1) > .85))
    wash = path.name.startswith("washhouse")
    z = 1.66 if wash else 1.2
    doors = wall & (normals[:,2] > .95) & (np.abs(centers[:,2]-z) < .025)
    for mask, tone in ((wall & ~doors, (163,137,107)), (doors, (103,140,125))):
        idx = np.unique(tri[mask])
        # Preserve the offline shading and weathering with a stepped stain.
        base = colors[idx,:3] @ [.3,.59,.11]
        gain = np.round(np.clip(.63+base/175,.64,1.32)*32)/32
        colors[idx,:3] = np.minimum(255,np.rint(gain[:,None]*tone)).astype(np.uint8)
        colors[idx,3] = 135 # existing planks layer (17)
    path.write_bytes(data)


if __name__ == "__main__":
    for name in ("washhouse", "outhouse"):
        for path in Path(sys.argv[1]).glob(name+"*.glb"):
            finish(path)
