"""Correct inward-oriented opaque bark strips, never leaf cards.

Run with python bark_winding.py SOURCE_PROPS DEST_PROPS. The adjacent
bark-paths.txt manifest is the list of nominal and active LOD assets for
the placement audit. No vertex attributes or AO indices are reordered.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import numpy as np


def unit(a):
    return a / np.maximum(1e-12, np.linalg.norm(a, axis=-1, keepdims=True))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def repair(raw):
    data = bytearray(raw)
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:end])
    for node in doc["nodes"]:
        assert np.min(node.get("scale", [1, 1, 1])) > 0
        if "matrix" in node:
            assert np.linalg.det(np.array(node["matrix"]).reshape(4, 4)[:3, :3]) > 0

    def attr(i):
        ac = doc["accessors"][i]
        v = doc["bufferViews"][ac["bufferView"]]
        offset = end + 8 + v.get("byteOffset", 0) + ac.get("byteOffset", 0)
        dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[ac["componentType"]])
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[ac["type"]]
        assert v.get("byteStride", dtype.itemsize * width) == dtype.itemsize * width
        return np.ndarray((ac["count"], width), dtype, data, offset)

    primitives = [p for m in doc["meshes"] for p in m["primitives"]]
    solids = [p for p in primitives if doc["materials"][p["material"]]["name"].endswith("_solid")]
    assert len(solids) == 1
    pr = solids[0]
    mat = doc["materials"][pr["material"]]
    assert mat.get("alphaMode", "OPAQUE") == "OPAQUE" and not mat.get("doubleSided")
    assert pr.get("mode", 4) == 4
    for other in primitives:
        if other is not pr:
            assert other["indices"] != pr["indices"]
            assert doc["materials"][other["material"]].get("alphaMode") == "MASK"
    faces = attr(pr["indices"]).reshape(-1, 3)
    attrs = pr["attributes"]
    p, n, uv = (attr(attrs[key]).astype(float) for key in ("POSITION", "NORMAL", "TEXCOORD_0"))
    assert np.allclose(np.linalg.norm(n, axis=1), 1, atol=0.01)
    # A seam duplicates the first sample of each circular cross section.
    # Independently test the normals against the centre of their own ring,
    # including small branches that do not radiate from the trunk centre.
    start = np.flatnonzero(uv[:, 0] == 0)
    assert start[0] == 0
    centres = np.empty_like(p)
    for i, j in zip(start, np.r_[start[1:], len(p)]):
        assert j - i >= 4 and np.allclose(p[i], p[j - 1], atol=1e-6)
        assert np.all(np.diff(uv[i:j, 0]) > 0)
        centres[i:j] = p[i:j - 1].mean(0)
    radial = unit(p - centres)
    agreement = np.sum(radial * n, axis=1)
    assert agreement.min() > 0.5, agreement.min()
    # Test coincidence in physical space, across UV seams and split indices.
    _, index = np.unique(np.round(p, 6), axis=0, return_inverse=True)
    physical = np.sort(index[faces], axis=1)
    assert len(np.unique(physical, axis=0)) == len(faces), "duplicate or intentional backs"
    assert (np.diff(physical, axis=1) > 0).all()

    def dot(triangles):
        a, b, c = p[triangles].transpose(1, 0, 2)
        g = np.cross(b - a, c - a)
        assert np.all(np.linalg.norm(g, axis=1) > 1e-12)
        return np.sum(unit(g) * n[triangles].mean(axis=1), axis=1)

    old = dot(faces)
    assert np.all(old < 0), "unexpected winding or already corrected"
    faces[:, [1, 2]] = faces[:, [2, 1]]
    new = dot(faces)
    assert (new > 0).all() and np.allclose(old, -new)
    fixed = bytes(data)
    # Undo the swaps in memory and compare the entire GLB. This verifies
    # normals, colors, UVs, leaf geometry and all material images together.
    faces[:, [1, 2]] = faces[:, [2, 1]]
    assert raw == data
    results = dict(source_sha256=digest(raw), repaired_sha256=digest(fixed),
                   triangles=len(faces), rings=len(start), vertices=len(p),
                   bytes=len(raw), min_outward=float(agreement.min()),
                   median_before=float(np.median(old)), median_after=float(np.median(new)),
                   min_after=float(new.min()), duplicates=0, changed_non_index_bytes=0)
    return fixed, results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    assert args.source.resolve() != args.output.resolve()
    metrics = {}
    for name in Path(__file__).with_name("bark-paths.txt").read_text().splitlines():
        assert Path(name).parent.as_posix() in {"battle", "undergrowth"}
        try:
            result, metrics[name] = repair((args.source / name).read_bytes())
        except Exception:
            print("Rejected:", name)
            raise
        out = args.output / name
        if args.verify:
            assert out.read_bytes() == result
        else:
            out.parent.mkdir(exist_ok=True, parents=True)
            if out.exists() and out.read_bytes() not in (result, (args.source / name).read_bytes()):
                raise ValueError("Changed output " + name)
            out.write_bytes(result)
    if args.report:
        args.report.write_text(json.dumps(metrics, indent=1, sort_keys=True))
    print("Verified" if args.verify else "Repaired", len(metrics), "files")
    for key in ("triangles", "vertices", "rings", "bytes"):
        print(key, sum(m[key] for m in metrics.values()))
    print("min outward normal", min(m["min_outward"] for m in metrics.values()))


if __name__ == "__main__":
    main()
