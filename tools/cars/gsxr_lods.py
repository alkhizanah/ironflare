"""Rebuild the split GSXR far-LOD meshes from the shipped full-detail parts.

Run with MESHOPT_LIB set to a meshoptimizer shared library that supports
meshopt_SimplifyPermissive. Pass the GSXR asset directory and a staging directory.
"""

import argparse
import ctypes
from pathlib import Path
import sys

import numpy as np

import faithful

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "meshlod"))
from meshlod import read_glb


LOCK_BORDER = 1 << 0
PERMISSIVE = 1 << 5
FORK_HEAD = (0, 0.8797, 0.4350)  # Steering head in src/client/fleet.zig.
MOBILE_LIMIT = 15_000


def read_parts(path, translation=None):
    doc, blob = read_glb(path)
    parts = []
    for primitive in doc["meshes"][0]["primitives"]:
        attrs = primitive["attributes"]
        pos = faithful.accessor(doc, blob, attrs["POSITION"])
        if translation is not None:
            pos = pos + np.asarray(translation)
        # The exporter writes opaque white vertex color for these textured parts.
        if not np.all(faithful.accessor(doc, blob, attrs["COLOR_0"]) == 1):
            raise ValueError(f"{path} has nonwhite vertex color")
        parts.append({
            "pos": pos,
            "nrm": faithful.accessor(doc, blob, attrs["NORMAL"]),
            "uv": faithful.accessor(doc, blob, attrs["TEXCOORD_0"]),
            "idx": faithful.accessor(doc, blob, primitive["indices"]).ravel(),
            "material": primitive["material"],
        })
    return parts, doc["materials"]


def reduce(parts, target, lock_border, max_error):
    mesh = faithful.tag_merge(parts)
    # Weld exact duplicates while retaining discontinuities in normals, UVs
    # and materials.
    keys = np.column_stack((mesh["pos"], mesh["nrm"], mesh["uv"], mesh["mat"])).astype(np.float32)
    _, first, remap = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    indices = np.ascontiguousarray(remap[mesh["idx"]], dtype=np.uint32)
    for key in ("pos", "nrm", "uv", "mat"):
        mesh[key] = np.ascontiguousarray(mesh[key][first])

    positions = mesh["pos"]
    attributes = np.ascontiguousarray(np.column_stack((mesh["nrm"], mesh["uv"])))
    weights = np.array((0.35, 0.35, 0.35, 16, 16), dtype=np.float32)
    result = np.empty_like(indices)
    count = faithful.LIB.meshopt_simplifyWithAttributes(
        faithful.ptr(result, faithful.U32P), faithful.ptr(indices, faithful.U32P), len(indices),
        faithful.ptr(positions, faithful.F32P), len(positions), positions.strides[0],
        faithful.ptr(attributes, faithful.F32P), attributes.strides[0],
        faithful.ptr(weights, faithful.F32P), len(weights), None,
        target * 3, max_error, PERMISSIVE | lock_border, None,
    )
    if count > target * 3:
        raise ValueError(f"Could not reach {target} triangles at error {max_error}")

    mesh["idx"] = result[:count]
    return mesh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    body, body_materials = read_parts(args.assets / "body.glb", (0, 0, 0))
    fork, _ = read_parts(args.assets / "fork.glb", FORK_HEAD)
    front, front_materials = read_parts(args.assets / "wheelF.glb")
    rear, rear_materials = read_parts(args.assets / "wheelR.glb")

    # The renderer draws the far wheels separately and only draws the fork as
    # a separate part with the close body. Include the fork in the far body.
    models = (
        ("body.lod2", body + fork, body_materials, 11_675, LOCK_BORDER, 0.005),
        ("wheelF.far", front, front_materials, 1_465, 0, 0.1),
        ("wheelR.far", rear, rear_materials, 1_860, LOCK_BORDER, 0.1),
    )
    assert sum(model[3] for model in models) == MOBILE_LIMIT

    meshes = [reduce(parts, target, borders, error) for _, parts, _, target, borders, error in models]
    args.output.mkdir(parents=True, exist_ok=True)
    for (name, _, materials, _, _, _), mesh in zip(models, meshes, strict=True):
        for material in materials:
            material["pbrMetallicRoughness"].pop("baseColorTexture", None)
        count = faithful.write_multi(
            args.output / f"{name}.glb", name, mesh, range(len(materials)),
            {"materials": materials},
        )
        print(f"{name} {count} triangles")


if __name__ == "__main__":
    main()
