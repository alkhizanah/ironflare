import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender", "suburb"))

import numpy as np

import lodchain

ERROR = float(os.environ.get("LOD_ERROR", "0.006"))
MIN_TRIS = int(os.environ.get("LOD_MIN_TRIS", "600"))
KEEP = float(os.environ.get("LOD_KEEP", "0.8"))


def one(path):
    out = path[:-4] + ".lod.glb"
    before = lodchain.tris(path)
    head, _ = lodchain.read(path)
    attrs = head["meshes"][0]["primitives"][0]["attributes"] if len(head["meshes"]) == 1 else {}

    if "POSITION" not in attrs or head["accessors"][attrs["POSITION"]]["componentType"] != 5126 or head.get("extensionsUsed"):
        return print("LOD", os.path.basename(path), before, "skipped")

    doc, prim, pos, nrm, col, uv, idx = lodchain.mesh(path)
    size = float(np.linalg.norm(pos.max(0) - pos.min(0)))

    if before < MIN_TRIS or len(doc["meshes"]) != 1 or len(doc["meshes"][0]["primitives"]) != 1:
        return print("LOD", os.path.basename(path), before, "skipped")

    doc, prim, p, nn, tuv, c, count, err = lodchain.simplify(path, ERROR * size)

    if count < 4 or count >= before * KEEP:
        return print("LOD", os.path.basename(path), before, count, "unchanged")

    lodchain.write(out, doc, prim, p, nn, tuv, c)
    print("LOD", os.path.basename(path), before, count, f"{err * 100:.1f}cm")


for f in sys.argv[1:]:
    try:
        one(f)
    except Exception as e:
        print("LOD", os.path.basename(f), "failed", e)
